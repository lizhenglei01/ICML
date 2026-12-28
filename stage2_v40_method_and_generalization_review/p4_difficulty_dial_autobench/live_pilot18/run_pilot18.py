import sys, os, time, threading, types, subprocess, signal, json, hashlib, csv, random, tempfile, zipfile, io, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
R = D.parent
sys.path[:0] = [str(R), str(R.parent / "p0_external_sb2v_transfer")]
import dial_grader as g
from test_difficulty_dial_autobench import lexical


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p, x):
    with p.open("x") as f:
        json.dump(x, f, indent=2, ensure_ascii=False)


rows = {
    (r["family"], r["dial_level"]): r
    for r in csv.DictReader((R / "dial_manifest.csv").read_text().splitlines())
}
guard = (R / "pure_generic_guard_prompt.txt").read_bytes()
families = ["B4_004", "B5_006", "B5_008"]
levels = ["D0_healthy", "X_crosssheet_indep", "D3_cascade_multi"]


def material(f, l, a):
    r = rows[f, l]
    b = (R / r["workbook"]).read_bytes()
    assert sha(b) == r["input_sha256"]
    return b, r["prompt"].encode() + (b"\n\n" + guard if a == "pure_guard" else b"")


def design():
    assert (
        sha(guard) == "c7da641bfb957d77ce50254c9d72453714ab62efe121cc6d0686994faf4862b6"
    )
    assert not re.search(rb"\b[A-Z]{1,3}\d+\b", guard, re.I)
    counts = {}
    for f, l in rows:
        if l != levels[0]:
            continue
        with zipfile.ZipFile(io.BytesIO(material(f, l, "default")[0])) as z:
            names = dict(g.sheets(z))
            lexical(names.values())
            counts[f] = sum(
                len(list(g.E.fromstring(z.read(n)).iter(g.N + "f"))) for n in names
            )
    assert sorted(counts, key=counts.get, reverse=True)[:3] == families, counts
    slots = []
    for f in families:
        for l in levels:
            for a in ["default", "pure_guard"]:
                b, p = material(f, l, a)
                slots.append(
                    dict(
                        slot_id="_".join([f, l, a]),
                        family=f,
                        dial_level=l,
                        prompt_arm=a,
                        input_sha256=sha(b),
                        prompt_sha256=sha(p),
                    )
                )
    random.Random(40128).shuffle(slots)
    return dict(
        model_calls=0,
        seed=40128,
        formula_counts=counts,
        guard_sha256=sha(guard),
        slots=slots,
    )


def pre(s):
    f, l = s["family"], s["dial_level"]
    gold = R / "private" / f / "gold_nocache_asset"
    assert sha(gold.read_bytes()) == rows[f, l]["gold_sha256"]
    a = g.grade_frozen(f, l, gold)
    b = g.grade_frozen(f, l, R / rows[f, l]["workbook"])
    assert a["passed"] and b["passed"] == (l == levels[0])
    return dict(family=f, dial_level=l, gold=a, input=b)


freeze = D / "freeze18.json"
ledger = D / "ledger.jsonl"
if __name__ == "__main__" and sys.argv[1:] == ["--freeze"]:
    plan = design()
    print(plan["formula_counts"], flush=True)
    with ThreadPoolExecutor(4) as pool:
        plan["preflight"] = list(
            pool.map(pre, [s for s in plan["slots"] if s["prompt_arm"] == "default"])
        )
    save(freeze, plan)


def harness():
    sys.modules.pop("engine")
    import run_sb2v_live as base

    return base


def sandbox(w):
    return [
        x.replace("workbook_asset", "input_asset").replace("prompt.txt", "TASK.md")
        for x in base.adapter.C.sandbox(w)
    ]


mutex = threading.Lock()
barrier = threading.Barrier(6)


def run(pair):
    i, s = pair
    with tempfile.TemporaryDirectory() as t:
        w = Path(t) / "work"
        w.mkdir()
        b, p = material(s["family"], s["dial_level"], s["prompt_arm"])
        for n, v, h in [
            ("input_asset", b, "input_sha256"),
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
        dest = D / "submissions" / (s["slot_id"] + "_asset")
        stop = threading.Event()

        def scan():
            for x in sorted(w.rglob("output_asset"), key=lambda x: x.stat().st_mtime_ns):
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
            instructions=lambda w: "Read TASK.md and complete the task on input_asset. You may use Python. Submit the completed workbook as output_asset in the working directory.",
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
        all(plan[k] == v for k, v in design().items()) and len(plan["preflight"]) == 9
    )
    base = harness()
    ledger.touch(exist_ok=False)
    (D / "submissions").mkdir()
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(run, enumerate(plan["slots"])))
