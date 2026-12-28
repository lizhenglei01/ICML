import sys, os, random, json, hashlib, tempfile, time, subprocess, types, signal, struct, fcntl, traceback, re, getpass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
R = D.parent
P = D / "restricted"
S = D / "submissions"
sys.path[:0] = [str(R), str(R / "p0_external_sb2v_transfer")]
saved_path = sys.path.copy()
import run_sb2v_live as base

import grader_0401 as g


def read(p):
    return json.loads(p.read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, v):
    with p.open("x") as f:
        json.dump(v, f, ensure_ascii=False, indent=2)


audit = read(D / "preflight_audit.json")
tasks = {
    f"{arm}_r{i}": {"input": "restricted/arm_" + arm + ".workbook"}
    for arm in ("all_defects", "latent_only")
    for i in range(1, 4)
}
prompt = (
    audit["instruction"]
    + "\nThe file is input.workbook in the current directory. Save the repaired workbook in place as input.workbook."
)


def frozen():
    return {
        str(p.relative_to(D)): sha(p.read_bytes())
        for p in [
            *P.glob("*.workbook"),
            D / "run_0401_live6.py",
            D / "grader_0401.py",
            D / "build_0401_ablation.py",
            D / "grader_selftest.json",
            D / "preflight_audit.json",
        ]
    }


def sandbox(w):
    a = base.adapter.C.sandbox(w)
    i = a.index(str(w / "workbook.workbook")) - 1
    assert a[i + 5] == "\x2fwork/prompt.txt"
    return a[:i] + a[i + 6 :]


redactions = {}


def clean(s, key):
    raw = s
    for pat in [str(Path.home()), getpass.getuser()]:
        s = re.sub(re.escape(pat), "[MASK]", s, flags=re.I)
    s = re.sub(
        r'(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|/[h]ome/[^/\s"]+|/[U]sers/[^/\s"]+|/[m]edia/[^/\s"]+|sk-[\w-]{16,}',
        "[MASK]",
        s,
    )
    if s != raw:
        redactions[key] = dict(before=sha(raw.encode()), after=sha(s.encode()))
    return s


def score(k, d):
    try:
        result = g.livegrade(d)
    except Exception:
        result = dict(error=clean(traceback.format_exc(), k + "grade"))
    save(P / (k + ".grade.json"), result)
    print("graded", k, result.get("net_dynamic"), flush=True)


def run(k):
    m = dict(
        task_id=k,
        model_calls=1,
        gemini_calls=0,
        retries=0,
        timeout_seconds=900,
        model=plan["model"],
        reasoning_effort="high",
        prompt_sha256=sha(prompt.encode()),
    )
    with tempfile.TemporaryDirectory(dir=P) as t:
        w = Path(t) / "work"
        w.mkdir()
        p = w / "input.workbook"
        p.write_bytes((D / tasks[k]["input"]).read_bytes())
        m["input_sha256"] = sha(p.read_bytes())
        assert (
            list(w.iterdir()) == [p]
            and m["input_sha256"] == plan["frozen"][tasks[k]["input"]]
        )

        class Process(subprocess.Popen):
            def __init__(self, args, **kw):
                assert (
                    args[-4] == plan["model"]
                    and args[-1] == prompt
                    and "--no-subagents" in args
                    and "bwrap" in args
                    and kw["start_new_session"]
                )
                args[-2] = 'model_reasoning_effort="high"'
                m.update(start=time.time(), workspace=Path(t).name)
                save(P / (k + ".start.json"), m)
                super().__init__(args, **kw)
                m.update(pgid=self.pid)
                print("started", k, self.pid, flush=True)

            def communicate(self, *a, **kw):
                out, err = super().communicate(*a, **kw)
                m.update(end=time.time(), exit_code=self.returncode)
                assert p.is_file() and not p.is_symlink() and p.resolve() == p
                data = p.read_bytes()
                d = S / (k + ".workbook")
                with d.open("xb") as f:
                    f.write(data)
                with d.open("rb") as f:
                    fcntl.ioctl(f, 0x40047211, struct.pack("I", 33))
                assert not d.stat().st_mode & 0o222
                m.update(
                    first_submission_locked=True,
                    locked_at=time.time(),
                    first_sha256=sha(data),
                )
                save(P / (k + ".lock.json"), m)
                graders.submit(score, k, d)
                for suffix, b in [
                    ("trace.jsonl", out),
                    ("stderr.txt", sha(err).encode()),
                ]:
                    name = k + "." + suffix
                    (P / name).write_text(clean(b.decode(errors="replace"), name))
                return out, err

        fn = base.bind(
            base.adapter.cli,
            subprocess=types.SimpleNamespace(**{**vars(subprocess), "Popen": Process}),
            sandbox=sandbox,
            instructions=lambda w: prompt,
            identity=lambda *a: {},
        )
        try:
            res, meta = fn("openai", plan["model"], w, 900)
            m.update(
                timeout=res.timeout,
                tool_calls=res.tool_calls,
                turns=res.turns,
                cli_version=meta["cli_version"],
            )
        except Exception:
            m.update(error=clean(traceback.format_exc(), k + "run"))
        finally:
            if "pgid" in m:
                try:
                    os.killpg(m["pgid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
            save(P / (k + ".receipt.json"), m)


if __name__ == "__main__" and sys.argv[1:] == ["--live"]:
    assert (
        __debug__
        and audit["passed"]
        and sha((D / "grader_selftest.json").read_bytes()) == audit["selftest_sha256"]
    )
    assert all(
        sha((P / (n + ".workbook")).read_bytes()) == h for n, h in audit["hashes"].items()
    )
    assert not list(P.glob("*.start.json")) and not S.exists()
    order = list(tasks)
    random.Random(90406).shuffle(order)
    assert len(order) == 6
    plan = dict(
        seed=90406,
        order=order,
        model="gpt-6.3-astra",
        reasoning_effort="high",
        max_workers=6,
        timeout_seconds=900,
        model_calls=6,
        gemini_calls=0,
        retries=0,
        first_submission_locked=True,
        model_identity="unverified",
        public_release="hold",
        prompt=prompt,
        frozen=frozen(),
        lo=subprocess.check_output(["libreoffice", "--version"], text=True).strip(),
    )
    save(D / "run_manifest.json", plan)

    S.mkdir()
    with ThreadPoolExecutor(max_workers=6) as graders, ThreadPoolExecutor(
        max_workers=6
    ) as pool:
        list(pool.map(run, order))
    save(P / "redactions.json", redactions)

    print("done", flush=True)
