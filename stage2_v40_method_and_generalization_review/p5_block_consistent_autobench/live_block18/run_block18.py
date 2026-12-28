import sys, os, time, threading, types, subprocess, signal, json, hashlib, csv, random, tempfile, zipfile, io, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
R = D.parent
sys.path[:0] = [str(R), str(R.parent / "p0_external_sb2v_transfer")]
import block_grader as bg
import engine as g


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p, x):
    with p.open("x") as f:
        json.dump(x, f, indent=2, ensure_ascii=False)


families = "B5_006 C030 G019 B4_012 B5_030 B7_023".split()
arms = "A_single_outlier B_whole_block C_multi_block_crosssheet".split()
prompt = b"Audit the workbook for formula, calculation or reference defects. Correct only confirmed defects and preserve valid formulas. Save output.workbook unchanged if no genuine defects exist. Otherwise save the corrected workbook as output.workbook."


def book(f, a):
    return R / "private" / f / (a + ".workbook")


def design():
    sums = {
        n: h
        for h, n in (
            line.split(None, 1) for line in (R / "SHA256SUMS").read_text().splitlines()
        )
    }
    slots = []
    for f in families:
        for a in arms:
            path = book(f, a)
            h = sha(path.read_bytes())
            assert sums[str(path.relative_to(R))] == h
            slots.append(
                dict(
                    family=f,
                    arm=a,
                    slot_id=f + "_" + a,
                    input_sha256=h,
                    prompt_sha256=sha(prompt),
                    gold_sha256=sha(bg.source(f).read_bytes()),
                )
            )
    random.Random(40129).shuffle(slots)
    return dict(
        model_calls=0,
        seed=40129,
        slots=slots,
        prompt_sha256=sha(prompt),
        model="gpt-6.3-astra",
        reasoning_effort="high",
        timeout_seconds=900,
        max_workers=6,
        model_identity="unverified",
        public_release="hold",
        Gemini=0,
        retries=0,
    )


def pre(s):
    f, a = s["family"], s["arm"]
    gold = bg.grade_frozen(f, a, bg.source(f))
    broken = bg.grade_frozen(f, a, book(f, a))
    assert gold["passed"] and not broken["passed"]
    print(s["slot_id"], flush=True)
    return dict(slot_id=s["slot_id"], gold=gold, broken=broken)


freeze = D / "freeze18.json"
ledger = D / "ledger.jsonl"
if __name__ == "__main__" and sys.argv[1:] == ["--freeze"]:
    plan = design()
    assert "7.3.7.2" in subprocess.check_output(["libreoffice", "--version"], text=True)
    with ThreadPoolExecutor(4) as pool:
        plan["preflight"] = list(pool.map(pre, plan["slots"]))
    save(freeze, plan)


def harness():
    sys.modules.pop("engine")
    import run_sb2v_live as base

    return base


def sandbox(w):
    return [
        x.replace("workbook.workbook", "input.workbook").replace("prompt.txt", "TASK.md")
        for x in base.adapter.C.sandbox(w)
    ]


mutex = threading.Lock()
barrier = threading.Barrier(6)


def run(pair):
    i, s = pair
    with tempfile.TemporaryDirectory() as t:
        w = Path(t) / "work"
        w.mkdir()
        b, p = book(s["family"], s["arm"]).read_bytes(), prompt
        for n, v, h in [
            ("input.workbook", b, "input_sha256"),
            ("TASK.md", p, "prompt_sha256"),
        ]:
            (w / n).write_bytes(v)
            assert sha((w / n).read_bytes()) == s[h]
        assert len(list(w.iterdir())) == 2
        m = dict(
            **s,
            model="gpt-6.3-astra",
            reasoning_effort="high",
            model_calls=1,
            Gemini=0,
            retries=0,
            model_identity="unverified",
            public_release="hold",
            first_sha256=None
        )
        dest = D / "submissions" / (s["slot_id"] + ".workbook")
        stop = threading.Event()

        def scan():
            for x in sorted(w.rglob("output.workbook"), key=lambda x: x.stat().st_mtime_ns):
                try:
                    if (
                        not x.is_file()
                        or x.is_symlink()
                        or not x.resolve().is_relative_to(w)
                    ):
                        continue
                    data = x.read_bytes()
                    with zipfile.ZipFile(io.BytesIO(data)) as z:
                        if z.testzip() or not list(g.sheets(z)):
                            continue
                        for n, _ in g.sheets(z):
                            g.E.fromstring(z.read(n))
                except Exception:
                    continue
                with dest.open("xb") as f:
                    f.write(data)
                m.update(first_sha256=sha(data), locked_at=time.time())
                return True

        def watch():
            while True:
                done = stop.wait(0.02)
                try:
                    if scan() or done:
                        return
                except FileNotFoundError:
                    continue

        watcher = threading.Thread(target=watch)

        class Process(subprocess.Popen):
            def __init__(self, argv, **kw):
                assert (
                    argv[-4] == m["model"]
                    and "--no-subagents" in argv
                    and "bwrap" in argv
                    and kw["start_new_session"]
                )
                argv[-2] = 'model_reasoning_effort="high"'
                if i < 6:
                    barrier.wait(timeout=60)
                m.update(start=time.time())
                super().__init__(argv, **kw)
                m.update(pgid=self.pid)
                watcher.start()

        proxy = types.SimpleNamespace(**{**vars(subprocess), "Popen": Process})
        fn = base.bind(
            base.adapter.cli,
            subprocess=proxy,
            sandbox=sandbox,
            instructions=lambda w: prompt.decode(),
            identity=lambda *a: {},
        )
        try:
            res, _ = fn("openai", m["model"], w, 900)
            m.update(
                exit_code=res.exit_code,
                timeout=res.timeout,
                turns=res.turns,
                tool_calls=res.tool_calls,
            )
        finally:
            if "pgid" in m:
                try:
                    os.killpg(m["pgid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stop.set()
                watcher.join()
        m.update(end=time.time())
        with mutex:
            with ledger.open("a") as f:
                f.write(json.dumps(m) + "\n")
            print(i, m["exit_code"], m["turns"], bool(m["first_sha256"]), flush=True)


if __name__ == "__main__" and sys.argv[1:] == ["--live"]:
    plan = read(freeze)
    assert (
        all(plan[k] == v for k, v in design().items()) and len(plan["preflight"]) == 18
    )
    base = harness()
    ledger.touch(exist_ok=False)
    (D / "submissions").mkdir()
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(run, enumerate(plan["slots"])))
