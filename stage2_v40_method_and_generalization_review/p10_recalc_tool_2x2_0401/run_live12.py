import sys, os, random, json, hashlib, tempfile, time, subprocess, types, signal, struct, fcntl, traceback, re, getpass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
R = D.parent
P = D / "private"
S = D / "submissions"
sys.path[:0] = [str(R), str(R / "p0_external_sb2v_transfer")]
saved_path = sys.path.copy()
import run_sb2v_live as base

import grader_p10 as g, box, threading


def read(p):
    return json.loads(p.read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, v):
    with p.open("x") as f:
        json.dump(v, f, ensure_ascii=False, indent=2)


audit = read(D / "preflight_audit.json")
tasks = {
    f"{arm}_{tool}_b{b}": {"input": f"restricted/arm_{arm}.workbook"}
    for b in range(1, 4)
    for arm in ("TAB", "T")
    for tool in ("no_lo", "allow_lo")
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
            *D.glob("*.py"),
            D / "control.json",
            D / "passwd",
            D / "probes.json",
            D / "grader_selftest.json",
            D / "preflight_audit.json",
        ]
    }


redactions = {}


def clean(s, key):
    raw = s
    for pat in [str(Path.home()), getpass.getuser()]:
        s = re.sub(re.escape(pat), "[MASK]", s, flags=re.I)
    s = re.sub(
        r'(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|ROOT_home/[^/\s"]+|ROOT_Users/[^/\s"]+|ROOT_media/[^/\s"]+|sk-[\w-]{16,}',
        "[MASK]",
        s,
    )
    s = re.sub(
        r"(?i)/(?:tmp|work|opt|root|mnt|var\x2ftmp|run/user|private|packages)(?:/[\w.\-+]+)*\b",
        "[PATH]",
        s,
    )
    if s != raw:
        redactions[key] = dict(before=sha(raw.encode()), after=sha(s.encode()))
    return s


def score(k, d):
    try:
        result = g.livegrade(d.read_bytes(), gg, (D / tasks[k]["input"]).read_bytes())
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
                i = args.index("ROOT_home_worker/.codex/sessions")
                assert args[i - 2] == "--bind"
                args[i - 2 : i] = ["--tmpfs"]
                args[-3:-3] = [
                    "-c",
                    'shell_environment_policy.set.HOME="ROOT_home_worker"',
                    "-c",
                    'shell_environment_policy.set.TMPDIR="ROOT_tmp"',
                ]
                assert args[-4] == 'shell_environment_policy.set.TMPDIR="ROOT_tmp"'
                m.update(start=time.time(), workspace=Path(t).name)
                save(P / (k + ".start.json"), m)
                super().__init__(args, **kw)
                m.update(pgid=self.pid)
                self.lines = []
                self.errors = []

                def drain():
                    for line in self.stdout:
                        self.lines.append((time.time() - m["start"], line))

                self.threads = [
                    threading.Thread(target=drain),
                    threading.Thread(
                        target=lambda: self.errors.append(self.stderr.read())
                    ),
                ]
                for thread in self.threads:
                    thread.start()
                print("started", k, self.pid, flush=True)

            def communicate(self, *a, **kw):
                self.wait(timeout=kw.get("timeout"))
                for thread in self.threads:
                    thread.join()
                out = b"".join(v for t, v in self.lines)
                err = self.errors[0]
                m.update(end=time.time(), exit_code=self.returncode)
                assert p.is_file() and not p.is_symlink() and p.resolve() == p
                data = p.read_bytes()
                d = S / (k + ".workbook")
                with d.open("xb") as f:
                    f.write(data)
                d.chmod(0o555)
                if d.stat().st_mode & 0o222:
                    with d.open("rb") as f:
                        fcntl.ioctl(f, 0x40047211, struct.pack("I", 33))
                assert not d.stat().st_mode & 0o222
                m.update(
                    first_submission_locked=True,
                    locked_at=time.time(),
                    first_sha256=sha(data),
                )
                save(P / (k + ".lock.json"), m)
                save(P / (k + ".timing.json"), [round(t, 4) for t, v in self.lines])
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
            sandbox=lambda w: box.sandbox(w, "allow_lo" in k),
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
    assert all(sha((D / n).read_bytes()) == h for n, h in audit["freeze"].items())
    assert (
        sha(prompt.encode())
        == "e45fe70a8f113accf856561ab94ba563ea5f54eb3a13c3758b9b04830768d325"
    )
    rng = random.Random(20261228)
    order = []
    for i in range(3):
        block = list(tasks)[4 * i : 4 * i + 4]
        rng.shuffle(block)
        order += block
    assert len(set(order)) == 12
    gg = g.reference()
    plan = dict(
        seed=20261228,
        order=order,
        model="gpt-6.3-astra",
        reasoning_effort="high",
        max_workers=9,
        timeout_seconds=900,
        model_calls=12,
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
    with ThreadPoolExecutor(max_workers=3) as graders, ThreadPoolExecutor(
        max_workers=9
    ) as pool:
        list(pool.map(run, order))
    save(P / "redactions.json", redactions)

    print("done", flush=True)
