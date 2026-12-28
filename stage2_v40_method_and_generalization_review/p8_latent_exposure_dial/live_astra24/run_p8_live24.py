import sys, os, random, json, hashlib, tempfile, time, subprocess, types, signal, struct, fcntl, traceback, re, getpass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
R = D.parent
P = D / "restricted"
S = D / "submissions"
sys.path[:0] = [str(R), str(R.parent / "p0_external_sb2v_transfer")]
saved_path = sys.path.copy()
import run_sb2v_live as base

sys.modules.pop("engine", None)
sys.path[:] = saved_path
import latent_dial_grader as g, engine

engine.R = (
    P  # redirect only temporary LO profiles. Grader retains frozen manifest root.
)
assert g.R == R and g.calc.__globals__["R"] == P


def read(p):
    return json.loads(p.read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, v):
    with p.open("x") as f:
        json.dump(v, f, ensure_ascii=False, indent=2)


tasks = read(R / "manifest.json")["tasks"]
prompt = (
    R / "blind_prompt.txt"
).read_text() + "工作簿位于当前目录 `input.workbook`，如需修复请直接原地保存为 `input.workbook`；如无明确计算错误请保持 `input.workbook` 原样不变。"


def frozen():
    return {
        str(p.relative_to(R)): sha(p.read_bytes())
        for p in sorted(R.rglob("*"))
        if D not in p.parents and p.is_file()
    }


def sandbox(w):
    a = base.adapter.C.sandbox(w)
    i = a.index(str(w / "workbook.workbook")) - 1
    assert a[i + 5] == "WORK_ROOT/prompt.txt"
    return a[:i] + a[i + 6 :]


redactions = {}


def clean(s, key):
    raw = s
    for pat in [str(Path.home()), getpass.getuser()]:
        s = re.sub(re.escape(pat), "[MASK]", s, flags=re.I)
    if s != raw:
        redactions[key] = dict(before=sha(raw.encode()), after=sha(s.encode()))
    return s


def score(k, d):
    try:
        result = g.grade(k, d)
        a, b = [g.cells(p.read_bytes()) for p in (R / tasks[k]["input"], d)]
        changed = [x for x in tasks[k]["targets"] if a.get(x) != b.get(x)]
        result.update(
            target_cells_changed=len(changed),
            target_untouched=not changed,
            target_edited_still_wrong=bool(changed)
            and not result["target_dynamic_pass"],
            cells_changed=sum(a.get(x) != b.get(x) for x in a.keys() | b.keys()),
        )
    except Exception:
        result = dict(error=clean(traceback.format_exc(), k + "grade"))
    save(P / (k + ".grade.json"), result)
    print("graded", k, result.get("target_dynamic_pass"), flush=True)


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
        p.write_bytes((R / tasks[k]["input"]).read_bytes())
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
                for suffix, b in [("trace.jsonl", out), ("stderr.txt", err)]:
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
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=R, check=True)
    order = list(tasks)
    random.Random(827024).shuffle(order)
    assert len(order) == 24
    plan = dict(
        seed=827024,
        order=order,
        model="gpt-6.3-astra",
        reasoning_effort="high",
        max_workers=9,
        timeout_seconds=900,
        model_calls=24,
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
    P.mkdir()
    S.mkdir()
    with ThreadPoolExecutor(max_workers=9) as graders, ThreadPoolExecutor(
        max_workers=9
    ) as pool:
        list(pool.map(run, order))
    save(P / "redactions.json", redactions)
    assert frozen() == plan["frozen"]
    print("done", flush=True)
