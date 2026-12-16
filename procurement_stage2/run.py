"""One experiment only. Randomized, nonoverlapping blocks, each with four isolated Codex workspaces."""

import sys, os, subprocess, shutil, time, threading, traceback
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from office_ceiling_run import probe, backend, utc_now, WriteMonitor, hashes
from p04a_run import cmd, context
from p04a_consistency import triple
from .core import *
from .grade import score


def code():
    files = list(Path("procurement_stage2").glob("*.py"))
    files += list(
        map(
            Path,
            [
                "p04a_run.py",
                "p04a_consistency.py",
                "memory_recalc.py",
                "repeat_evidence.py",
                "office_ceiling_run.py",
                "office_selective_run.py",
                "multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_agent.py",
            ],
        )
    )
    return {str(p): digest(p) for p in files}


def seal():
    require(not (ROOT / "protocol.json").exists() and not (ROOT / "trials").exists(), "do not rerun")
    require(git("rev-parse", "HEAD") == BASE, "base changed")
    tests = read(ROOT / "gate/regression.json")
    require(len(tests) == 9 and all(t["passed"] for t in tests), "offline regression")
    tables = baselines()
    validate_metrics(tables)
    gate = bypass()
    write(ROOT / "gate/quality_bypass.json", gate)
    require(cmd("low").count('model_reasoning_effort="low"') == 1, "effort")
    lock = dict(
        run_id=JOB,
        base=BASE,
        created=utc_now(),
        frozen_assets=locks(),
        code=code(),
        score_regression=tests,
        quality_bypass={k: v for k, v in gate.items() if k != "states"},
        baselines=tables,
        criteria=CRITERIA,
        seed=SEED,
        blocks=plan(),
        model=MODEL,
        commands={"low": cmd("low")},
        timeout=2400,
        grouping_basis="client_requested_effort",
        server_effort_echo="unverifiable",
        client_version=subprocess.check_output(["codex", "--version"], text=True).strip(),
        limitations=[
            "384/512 masks admit a quality shortcut; no claim of full reasoning from a correct total.",
            "67/72 output signatures collide. Trace required for a mechanism.",
            "One procurement substrate; pilot only. First-write monitoring is per file.",
        ],
        anonymous_mount="/mnt/workspace",
        new_calls_before_gate=0,
    )
    for name, h in lock["code"].items():
        p = ROOT / "frozen_code" / name
        p.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, p)
        require(digest(p) == h, "source copy")
    write(ROOT / "protocol.json", lock)
    (ROOT / "protocol.json").chmod(0o400)
    (ROOT / "protocol.sha256").write_text(digest(ROOT / "protocol.json"))
    print("SEALED", digest(ROOT / "protocol.json"), [[r["id"] for r in b] for b in lock["blocks"]])


def check():
    lock = read(ROOT / "protocol.json")
    require(digest(ROOT / "protocol.json") == (ROOT / "protocol.sha256").read_text(), "protocol drift")
    require(
        code() == lock["code"] and locks() == lock["frozen_assets"] and plan() == lock["blocks"],
        "gate drift",
    )
    return lock


def worker(rec, lock, ready, go, dispatched):
    t = ROOT / "trials" / rec["id"]
    t.mkdir()
    source = SOURCE / rec["arm"]
    work = t / "submission"
    work.mkdir()
    output = t / "completion"
    output.mkdir()
    for f in (*FILES, "instruction.md"):
        shutil.copyfile(source / f, work / f)
    inputs = {f.name: digest(f) for f in work.iterdir()}
    require(
        inputs
        == {f: lock["frozen_assets"]["inputs"][rec["arm"] + "/" + f] for f in (*FILES, "instruction.md")},
        "input drift",
    )
    args = cmd(rec["client_requested_effort"])
    env = backend.isolated_env()
    with TemporaryDirectory(dir="/dev/shm") as home:
        auth = Path(home)
        shutil.copyfile(
            Path(os.getenv("CODEX_HOME", Path.home() / ".codex")) / "auth.json", auth / "auth.json"
        )
        (auth / "auth.json").chmod(0o600)
        mounts, proof = probe(env, t, auth, work, output)
        (t / "preflight.txt").write_text(proof)
        trace = t / "events.jsonl"
        ready.wait(timeout=80)
        require(go.wait(timeout=110), "aborted")
        with trace.open("xb") as stdout, (t / "stderr.log").open("xb") as stderr, WriteMonitor(
            work
        ) as monitor:
            begin = utc_now()
            start = time.monotonic()
            launch = dict(**rec, started=begin, cmd=args, inputs=inputs, timeout=lock["timeout"])
            triple(rec, launch, None, lock)
            p = subprocess.Popen(
                mounts + args, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr, env=env
            )
            write(t / "started.json", launch)
            dispatched.set()
            try:
                p.communicate((source / "instruction.md").read_bytes(), timeout=lock["timeout"])
                rc = p.returncode
            except subprocess.TimeoutExpired:
                p.kill()
                p.communicate()
                rc = "timeout"
            end = utc_now()
            elapsed = time.monotonic() - start
        first = t / "first_delivery"
        first.mkdir()
        for f in (*FILES, LOG):
            src = work / f
            if src.is_file() and not src.is_symlink():
                shutil.copyfile(src, first / f)
                (first / f).chmod(0o400)
        cfg = context(auth, t, "low")
        write(t / "effort.json", cfg)
    info = backend.event_summary(trace)
    write(t / "execution.json", info)
    good = (
        rc == 0
        and len(info["thread_ids"]) == 1
        and len(info["usage"]) == 1
        and all((first / f).is_file() for f in FILES)
    )
    receipt = dict(
        **rec,
        started=begin,
        ended=end,
        seconds=round(elapsed, 3),
        returncode=rc,
        submitted=good,
        inputs=inputs,
        files=hashes(first),
        trace_sha256=digest(trace),
        usage=info["usage"],
        thread_ids=info["thread_ids"],
        client_verified=cfg["client_verified"],
        scorer_sha256=digest(Path("procurement_stage2/grade.py"))
    )
    write(t / "first_delivery_receipt.json", receipt)
    write(t / "timing.json", monitor.summary())
    print("SUBMISSION", rec["id"], good, cfg["client_verified"], elapsed, flush=True)
    if good:
        triple(rec, launch, cfg, lock)
        ev = score(first, source, monitor.summary(), t / "offline")
        write(t / "layered_evaluation.json", ev)
        write(t / "scoring_receipt.json", dict(sha256=digest(t / "layered_evaluation.json")))
        require(hashes(first) == receipt["files"], "submission drift")
        print("SCORED", rec["id"], ev["tracks"], flush=True)
    return receipt


def run():
    lock = check()
    (ROOT / "trials").mkdir()
    starts = []
    for block in lock["blocks"]:
        check()
        ready = threading.Barrier(5)
        with ThreadPoolExecutor(4) as pool:
            jobs = []
            for rec in block:
                go, started = threading.Event(), threading.Event()
                jobs.append((rec, go, started, pool.submit(worker, rec, lock, ready, go, started)))
            ready.wait(timeout=90)
            for r, go, started, f in jobs:
                go.set()
                require(started.wait(timeout=15), "start failure")
                obs = read(ROOT / "trials" / r["id"] / "started.json")
                starts.append(obs)
                write(ROOT / "dispatch.json", starts)
                print("START", r["id"], obs["started"], flush=True)
            result = [f.result() for *_, f in jobs]
        require(all(r["client_verified"] for r in result if r["submitted"]), "configuration")
    check()
    print("DONE", len(starts), flush=True)


if __name__ == "__main__":
    {"seal": seal, "run": run}[sys.argv[1]]()
