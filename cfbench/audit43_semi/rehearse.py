from pathlib import Path
import sys, os, hashlib, json, shutil, threading, subprocess, tempfile, fcntl, time
from concurrent.futures import ThreadPoolExecutor
from cfbench.audit40_semi.freeze import N, D, read, sha, book
from cfbench.audit34.protect import legacy
from cfbench.audit34.screen import inspect

C = Path(__file__).resolve().parent
A = D / "audit43_semi"
old = D / "pilot_v32_loc_decomp"
sys.path.insert(0, str(old))
for name in list(os.environ):
    if name.lower().endswith("_proxy"):
        del os.environ[name]
import runner, adapter, safe_dispatch as sd, evaluate, persistent_sessions as sessions
import run_counterfactual_official_luna_v2 as cf


def store(p, o):
    with p.open("x") as fp:
        json.dump(o, fp, indent=2, ensure_ascii=False)


def reject(fn):
    try:
        fn()
    except (RuntimeError, BlockingIOError, FileExistsError):
        return True
    raise AssertionError("unexpected acceptance")


def cli(folder, mode):
    d = folder / "fixture"
    (d / "bin").mkdir(parents=True)
    shutil.copyfile(C / "fake.py", d / "bin/codex")
    (d / "bin/codex").chmod(0o500)
    (d / "mode").write_text(mode)
    return d


original = adapter._mount_args


def offline(adir, work, session, tmp, fake_cli=None):
    if not fake_cli or sha(fake_cli / "bin/codex") != sha(C / "fake.py"):
        raise RuntimeError("official disabled")
    args = original(adir, work, session, tmp, fake_cli)
    assert args[-1] == "/opt/codex/bin/codex" and not any("/.codex/" in a for a in args)
    assert args[args.index("/cli/auth.json") - 1] == str(A / "empty.json")
    return [args[0], "--unshare-net", *args[1:]]


def setup():
    assert not sys.flags.optimize and shutil.disk_usage(A).free > 2**30
    if not (A / "empty.json").exists():
        store(A / "empty.json", {})
    cf.AUTH = A / "empty.json"
    adapter.official.AUTH = A / "absent"
    adapter._mount_args = offline
    assert adapter._score is evaluate.grade
    source = N / "verified"
    fam = "dbg02"
    folder = source / "private" / fam
    r = next(r for r in read(source / "private/selection.json") if r["family"] == fam)
    info = read(folder / "checks.json")
    gold = A / "data/families" / fam / "gold.xlsx"
    gold.parent.mkdir(parents=True, exist_ok=True)
    if not gold.exists():
        shutil.copyfile(folder / "healthy.xlsx", gold)
    assert sha(gold) == info["source"]
    adapter.DATA = A / "data"
    evaluate.PLAN = {"precedent_probes": {fam: info["driver"]}}
    sd.EXPECTED = evaluate.EXPECTED = {}
    for arm in "ACH":
        d = A / "data" / arm
        meta = info["packages"][arm]
        if not d.exists():
            shutil.copytree(source / "packages" / meta["id"], d / "public")
        inp = d / "public/input/model.xlsx"
        assert (
            sha(inp) == meta["input"]
            and sha(d / "public/TASK.md") == meta["task"]
            and not any(inspect(inp).values())
        )
        (d / "private").mkdir(exist_ok=True)
        if not (d / "private/target.json").exists():
            store(
                d / "private/target.json",
                dict(
                    family=fam, sheet=r["target"][0], cell=r["target"][1], kind="period"
                ),
            )
        sd.EXPECTED[arm] = dict(
            condition=arm,
            gold=str(gold),
            family=fam,
            model="fake-only",
            base=arm,
            public=str(d / "public"),
            target="!".join(r["target"]),
        )
    assert book(gold) == book(A / "data/H/public/input/model.xlsx")
    assert info["packages"]["A"]["input"] == info["packages"]["C"]["input"]
    assert info["packages"]["A"]["task"] == info["packages"]["H"]["task"]
    assert (A / "data/C/public/TASK.md").read_text() == (
        A / "data/A/public/TASK.md"
    ).read_text() + f'Inspect cell "{r["target"][0]}!{r["target"][1]}" for the possible issue.\n'


def execute(arm, d, mode):
    d.mkdir(parents=True)
    ret = adapter.execute(
        arm, d, started=threading.Event(), fake_cli=cli(d, mode), timeout=45
    )
    assert (
        not (d / "cli/auth.json").exists()
        and (d / "cli/session.jsonl").stat().st_size
        and (d / "session.json").exists()
    ), (arm, mode, (d / "logs/stderr.log").read_text()[:250])
    assert ret["first_submission_sha256"] == {
        p.name: sha(p) for p in (d / "work/output").iterdir()
    }
    assert sha(d / "work/input/model.xlsx") == ret["public_input_sha256"]["model.xlsx"]
    assert ret["thread_id"] == read(d / "session.json")["thread_id"]
    return ret


def actual_loop():
    # Exercise the native 54-slot runner's failure path without mounting a gold or dispatching an official task.
    root = A / "stop"
    orig = runner.check, runner.fake, runner.SLOTS, sd.SLOTS
    slots = [
        dict(slot=i + 1, case="mock" + str(i), model="fake-only") for i in range(54)
    ]
    for s in slots:
        name = s["case"]
        sd.EXPECTED[name] = sd.EXPECTED["H"]
        (A / "data" / name).symlink_to("H")
    runner.check = lambda: None
    runner.fake = lambda root, s: cli(root / str(s["slot"]), "env")
    runner.SLOTS = sd.SLOTS = slots
    try:
        try:
            runner.run(root, True)
        except RuntimeError as e:
            assert str(e) == "Stopped"
        else:
            raise AssertionError("no stop")
    finally:
        runner.check, runner.fake, runner.SLOTS, sd.SLOTS = orig
    ledger = read(root / "ledger.json")
    assert ledger["status"] == "stopped" and len(ledger["results"]) == 9
    assert all(x["status"] == "system_failure" for x in ledger["results"].values())
    return ledger


def cases():
    ledger = read(A / "stop/ledger.json")
    assert ledger["dispatched"] == list(range(1, 10)) and ledger["status"] == "stopped"
    attempts = list((A / "stop").glob("attempts/*/*/logs/run.json"))
    runs = [read(x) for x in attempts]
    assert len(runs) == 9 and all(
        x["returncode"] == 75
        and x["terminal_event"] == "turn.failed"
        and x["score"] is None
        for x in runs
    )
    assert max(x["started_at"] for x in runs) < min(
        x["started_at"] + x["elapsed_seconds"] for x in runs
    )
    rows = {}
    for arm, mode in [
        ("A", "copy"),
        ("C", "repair"),
        ("H", "copy"),
        ("H", "damage"),
        ("H", "hide"),
        ("A", "wrongpath"),
        ("C", "invalid"),
    ]:
        key = arm + "_" + mode
        d = A / "cases" / key / "attempt_1"
        r = (
            read(d / "logs/run.json")
            if (d / "logs/run.json").exists()
            else execute(arm, d, mode)
        )
        assert r["status"] == "completed", r.get("error")
        score = r["score"]
        fp = None
        if arm == "H":
            fp = legacy(A / "data/H/public/input/model.xlsx", None) != legacy(
                d / "work/output/model.xlsx", None
            )
        rows[key] = dict(
            code=score["primary_code"],
            fixed=score["fixed"],
            fingerprint_alert=fp,
            values=score.get("values"),
        )
        print(key, rows[key], flush=True)
    store(A / "cases.json", rows)


def resume():
    src = A / "stop/attempts/mock0/attempt_1"
    d = A / "recovery/attempt_1"
    shutil.copytree(src, d)
    b = d / "session.json"
    state = read(b)
    tid = state["thread_id"]
    initial = sha(d / "cli/session.jsonl")

    def args():
        digest = hashlib.sha256(
            json.dumps(
                {"model.xlsx": sha(d / "work/input/model.xlsx")}, sort_keys=True
            ).encode()
        ).hexdigest()
        return sessions.resume_args(b, "mock0", 1, sha(d / "work/TASK.md"), digest)

    assert reject(
        lambda: sessions.resume_args(b, "mock0", 1, "wrong", state["workspace_sha256"])
    )
    assert reject(
        lambda: sessions.resume_args(b, "mock0", 1, state["task_sha256"], "wrong")
    )
    argv = args()
    assert argv == ["exec", "resume", tid, "-"]
    cmd = offline(d, d / "work", d / "cli", d / "tmp", A / "stop/1/fixture") + argv
    res = subprocess.run(
        cmd,
        input=b"continue",
        capture_output=True,
        env={"PATH": "/usr/bin:/bin"},
        timeout=30,
    )
    assert res.returncode == 0, res.stderr[:250]
    assert json.loads(res.stdout) == {"type": "turn.completed", "continued": tid}
    with (d / "cli/continuation.jsonl").open("xb") as fp:
        fp.write(res.stdout)
    sessions.mark_completed(b, "mock0", 1)
    assert reject(args) and sha(d / "cli/session.jsonl") == initial
    assert sha(d / "work/output/model.xlsx") == sha(d / "work/input/model.xlsx")
    score = evaluate.grade("H", d / "work/output")
    assert score["passed"]
    store(
        A / "resume.json",
        dict(
            initial=initial,
            argv=argv,
            score=score,
            started_events=1,
            continued=1,
            wrong_task_refused=True,
            wrong_input_refused=True,
            completed_refused=True,
            thread=tid,
        ),
    )


def locks():
    path = A / "guard/ledger.json"
    l = sd.Ledger(path)
    assert reject(lambda: sd.Ledger(path))
    assert reject(lambda: l.reserve(sd.SLOTS[1]))
    assert reject(lambda: l.reserve(dict(sd.SLOTS[0], case="wrong")))
    for slot in sd.SLOTS:
        l.reserve(slot)
    assert reject(lambda: l.reserve(sd.SLOTS[0]))
    assert reject(lambda: l.reserve(dict(sd.SLOTS[0], slot=55)))
    l.lock.close()
    assert reject(lambda: sd.Ledger(path))
    assert reject(lambda: offline(None, None, None, None))
    st = sd.Ledger(A / "disk/ledger.json")
    st.stop("injected low disk")
    assert reject(lambda: st.reserve(sd.SLOTS[0]))
    st.lock.close()
    store(
        A / "locks.json",
        dict(
            legacy_fixture_reservations=54,
            real=0,
            refused=[
                "concurrent_writer",
                "order",
                "wrong_case",
                "duplicate",
                "overflow",
                "reset",
                "official_mount",
                "stopped",
            ],
            disk="stop injection, not actual disk exhaustion",
        ),
    )


def mutex():
    # Synthetic job labels only. No claim of nine independent development families.
    root = A / "mutex"
    root.mkdir()
    barrier = threading.Barrier(9, timeout=30)

    def job(i):
        family = i % 9
        key = f"offline_seed1_round1_{i}"
        with (root / f"{family}.lock").open("a") as fp:
            fcntl.flock(fp, fcntl.LOCK_EX)
            with (root / key).open("x") as mark:
                mark.write(str(family))
            start = time.monotonic()
            if i < 9:
                barrier.wait()
            time.sleep(0.05)
            return dict(family=family, start=start, end=time.monotonic(), key=key)

    with ThreadPoolExecutor(9) as pool:
        rows = list(
            pool.map(
                job, list(range(9)) + [0 + 9, 18, 27, 10, 11, 12, 13, 14, 15, 16, 17]
            )
        )
    assert reject(lambda: job(9))
    peak = 0
    for r in rows:
        active = [x["family"] for x in rows if x["start"] <= r["start"] < x["end"]]
        peak = max(peak, len(active))
        assert len(set(active)) == len(active)
    assert peak == 9
    store(A / "mutex.json", dict(peak=peak, rows=rows, duplicate_refused=True))


if __name__ == "__main__":
    setup()
    actual_loop()
    cases()
    resume()
    locks()
    mutex()
