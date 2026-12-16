"""Single-use paired trial. Only the two public workspaces in the current block run concurrently."""

import sys, os, subprocess, shutil, time, threading
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from office_ceiling_run import probe, backend, utc_now, WriteMonitor, hashes
from p04a_run import cmd, context
from p04a_consistency import triple
from procurement_stage2.core import FILES, LOG, MODEL
from procurement_stage2.run import code as parent_code
from .design import JOB, ROOT, ARMS, require, read, write, locks, git, digest, PREDICT
from .build import folder
from .grade import score
from .analysis import summarize

SEED = 202612162326


def plan():
    rng = Random(SEED)
    blocks = []
    for n in range(1, 4):
        arms = list(ARMS)
        rng.shuffle(arms)
        blocks.append(
            [
                dict(id=f"{a}_{n}", arm=a, batch=n, client_requested_effort="low")
                for a in arms
            ]
        )
    return blocks


def code():
    files = [
        Path(__file__).parent / f
        for f in (
            "design.py",
            "build.py",
            "grade.py",
            "analysis.py",
            "run.py",
            "single_cell.mjs",
        )
    ]
    files += list(Path("procurement_stage1").glob("*.py"))
    return {
        **parent_code(),
        **{str(p.resolve().relative_to(Path.cwd())): digest(p) for p in files},
    }


def gates():
    pair = read(ROOT / "gate/pair.json")
    regression = read(ROOT / "gate/regression.json")
    require(
        len(regression) == 17 and all(r["passed"] for r in regression), "regression"
    )
    require(
        pair["source_locks"] == locks()
        and pair["dual_match"]
        and pair["predictions"] == PREDICT,
        "history",
    )
    require(
        all(
            digest(folder(a) / n) == pair["inputs"][a + "/" + n]
            for a in ARMS
            for n in (*FILES, "instruction.md")
        ),
        "asset drift",
    )
    return {
        f: digest(ROOT / "gate" / f)
        for f in ("shortcut.json", "pair.json", "regression.json")
    }


def seal():
    require(
        not (ROOT / "protocol.json").exists() and not (ROOT / "trials").exists(),
        "no reseal",
    )
    gate = gates()
    conf = dict(
        run_id=JOB,
        created=utc_now(),
        head=git("rev-parse", "HEAD"),
        base="3289e62",
        model=MODEL,
        server_effort_echo="unverifiable",
        commands={"low": cmd("low")},
        timeout=2400,
        seed=SEED,
        blocks=plan(),
        gate=gate,
        frozen_assets=read(ROOT / "gate/pair.json"),
        code=code(),
        model_calls_before_gate=0,
        design="Same P_A layout, one post-resolution checkpoint, only inspection score D14 changes. Three randomized blocks of two new isolated clients. No repeats.",
        criteria=dict(
            business="All six settlement rows including reports and total. No partial credit.",
            sync="Word winners, quantities, amounts and missing/disputed cases only. Three native slide surfaces vs delivered ledger.",
            structure="Read-only structures, original formula, network-isolated LibreOffice conversion plus two perturbations.",
            journal="Six fields, file coverage, before first write per file. Null before valid at documented originally empty changed ledger cells.",
            pair="Each matched block requires both business and sync plus correct 02/03/06, both totals. Structure and journal reported separately.",
            mechanism="Require positive trace of specific exclusions before category averaging, role of missing approval, and matching full outcome. Absent evidence = insufficient_evidence. Coincident signatures never identify a cause.",
            reproducible="Same confirmed business error in at least two independent erroneous submissions within one arm. A correct collision does not count. Otherwise partial failures unresolved. No additional calls.",
        ),
        cli_version=subprocess.check_output(["codex", "--version"], text=True).strip(),
    )
    for name, h in conf["code"].items():
        dst = ROOT / "frozen_code" / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, dst)
        require(digest(dst) == h, "frozen code")
    write(ROOT / "protocol.json", conf)
    (ROOT / "protocol.sha256").write_text(digest(ROOT / "protocol.json"))
    for p in [
        ROOT / "protocol.sha256",
        ROOT / "protocol.json",
        *(ROOT / "gate").glob("*.json"),
    ]:
        p.chmod(0o400)
    print(
        "SEALED",
        digest(ROOT / "protocol.json"),
        [[t["id"] for t in b] for b in conf["blocks"]],
        flush=True,
    )


def check():
    conf = read(ROOT / "protocol.json")
    require(
        digest(ROOT / "protocol.json") == (ROOT / "protocol.sha256").read_text(),
        "protocol",
    )
    require(
        conf["gate"] == gates() and conf["code"] == code() and conf["blocks"] == plan(),
        "freeze drift",
    )
    return conf


def worker(rec, lock, ready, go, dispatched):
    t = ROOT / "trials" / rec["id"]
    t.mkdir()
    source = folder(rec["arm"])
    work = t / "submission"
    work.mkdir()
    output = t / "completion"
    output.mkdir()
    for f in (*FILES, "instruction.md"):
        shutil.copyfile(source / f, work / f)
    inputs = {f.name: digest(f) for f in work.iterdir()}
    require(
        inputs
        == {
            f: lock["frozen_assets"]["inputs"][rec["arm"] + "/" + f]
            for f in (*FILES, "instruction.md")
        },
        "input drift",
    )
    args = cmd(rec["client_requested_effort"])
    env = backend.isolated_env()
    with TemporaryDirectory(dir="/dev/shm") as home:
        auth = Path(home)
        shutil.copyfile(
            Path(os.getenv("CODEX_HOME", Path.home() / ".codex")) / "auth.json",
            auth / "auth.json",
        )
        (auth / "auth.json").chmod(0o600)
        mounts, proof = probe(env, t, auth, work, output)
        (t / "preflight.txt").write_text(proof)
        trace = t / "events.jsonl"
        ready.wait(timeout=80)
        require(go.wait(timeout=110), "aborted")
        with trace.open("xb") as stdout, (t / "stderr.log").open(
            "xb"
        ) as stderr, WriteMonitor(work) as monitor:
            begin = utc_now()
            start = time.monotonic()
            launch = dict(
                **rec, started=begin, cmd=args, inputs=inputs, timeout=lock["timeout"]
            )
            triple(rec, launch, None, lock)
            p = subprocess.Popen(
                mounts + args,
                stdin=subprocess.PIPE,
                stdout=stdout,
                stderr=stderr,
                env=env,
            )
            write(t / "started.json", launch)
            dispatched.set()
            try:
                p.communicate(
                    (source / "instruction.md").read_bytes(), timeout=lock["timeout"]
                )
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
        scorer_sha256=digest(Path("procurement_indirect/grade.py")),
    )
    write(t / "first_delivery_receipt.json", receipt)
    write(t / "timing.json", monitor.summary())
    print("SUBMISSION", rec["id"], good, cfg["client_verified"], elapsed, flush=True)
    if good:
        triple(rec, launch, cfg, lock)
        ev = score(first, rec["arm"], monitor.summary(), t / "offline")
        write(t / "layered_evaluation.json", ev)
        write(
            t / "scoring_receipt.json",
            dict(sha256=digest(t / "layered_evaluation.json")),
        )
        require(hashes(first) == receipt["files"], "submission drift")
        print("SCORED", rec["id"], ev["tracks"], flush=True)
    return receipt


def run():
    lock = check()
    (ROOT / "trials").mkdir()
    starts = []
    for block in lock["blocks"]:
        check()
        ready = threading.Barrier(3)
        with ThreadPoolExecutor(2) as pool:
            jobs = []
            for rec in block:
                go, started = threading.Event(), threading.Event()
                jobs.append(
                    (
                        rec,
                        go,
                        started,
                        pool.submit(worker, rec, lock, ready, go, started),
                    )
                )
            ready.wait(timeout=90)
            for r, go, started, f in jobs:
                go.set()
                require(started.wait(timeout=15), "start failure")
                obs = read(ROOT / "trials" / r["id"] / "started.json")
                starts.append(obs)
                write(ROOT / "dispatch.json", starts)
                print("START", r["id"], obs["started"], flush=True)
            result = [f.result() for *_, f in jobs]
        require(
            all(r["client_verified"] for r in result if r["submitted"]), "configuration"
        )
    check()
    print("DONE", len(starts), flush=True)

    write(ROOT / "post/paired_results.json", summarize(lock))


if __name__ == "__main__":
    {"seal": seal, "run": run}[sys.argv[1]]()
