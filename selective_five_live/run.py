"""One slot per frozen ID. No resume, no retry, no fallback to historical monitors."""

import os, shutil, tempfile, time, threading, traceback, subprocess, signal
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .env import (
    BASE,
    ROOT,
    PLAN,
    P,
    LABEL,
    GATE,
    locks,
    read,
    write,
    digest,
    stamp,
    git,
    check,
    cmd,
    context,
    Watch,
    backend,
    trace,
    correlate_live,
    environment,
)


def hashes(path):
    return {
        str(f.relative_to(path)): digest(f)
        for f in sorted(path.rglob("*"))
        if f.is_file() and not f.is_symlink()
    }


def worker(r, b, n, ready, order):
    t = ROOT / "trials" / r["task"]
    t.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
            home = Path(tmp)
            work, env, mounts = environment(t, r, home, True)
            check(hashes(work) == r["public_sha256"], "workspace drift")
            prompt = (work / "instruction.md").read_bytes()
            args = cmd("low")
            check(args == read(ROOT / "protocol.json")["client_args"], "args")
            ready.wait(timeout=120)
            check(order[n].wait(60), "order")
            with (t / "events.jsonl").open("xb") as out, (t / "stderr.log").open(
                "xb"
            ) as err:
                watch = Watch(work, work)
                start = time.monotonic()
                rec = dict(
                    id=r["task"],
                    batch=b,
                    position=n + 1,
                    started=stamp(),
                    client_args=args,
                    timeout_s=2400,
                    input_sha256=hashes(work),
                )
                write(t / "started.json", rec)
                p = subprocess.Popen(
                    trace(work, t, mounts + args),
                    stdin=subprocess.PIPE,
                    stdout=out,
                    stderr=err,
                    env=env,
                    start_new_session=True,
                )
                order[n + 1].set()
                print("START", b, r["task"], rec["started"], flush=True)
                try:
                    p.communicate(prompt, timeout=2400)
                    rc = p.returncode
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.communicate()
                    rc = "timeout"
                end = stamp()
                secs = time.monotonic() - start
                events = watch.finish()
            write(t / "observed.json", events)
            first = t / "first_delivery"
            shutil.copytree(work, first, symlinks=True)
            files = hashes(first)
            check(files == hashes(work), "delivery drift")
            for f in first.rglob("*"):
                if not f.is_symlink() and f.is_file():
                    f.chmod(0o400)
            info = backend.event_summary(t / "events.jsonl")
            write(t / "execution.json", info)
            cfg = context(home, t, "low")
            write(t / "effort.json", cfg)
            receipt = dict(
                **rec,
                ended=end,
                seconds=round(secs, 3),
                rc=rc,
                thread_ids=info["thread_ids"],
                completed=rc == 0
                and len(info["usage"]) == 1
                and len(info["thread_ids"]) == 1,
                usage=info["usage"],
                files=files,
                client_verified=cfg["client_verified"],
                events_sha256=digest(t / "events.jsonl")
            )
            write(t / "receipt.json", receipt)
            timing = correlate_live(t, work, events, rc == 0)
            write(t / "timing.json", timing)
            print(
                "END",
                r["task"],
                rc,
                receipt["completed"],
                cfg["client_verified"],
                round(secs),
                timing["status"],
                flush=True,
            )
    except Exception:
        order[n + 1].set()
        (t / "infrastructure.txt").write_text(traceback.format_exc())
        print("ERROR", r["task"], traceback.format_exc()[-600:], flush=True)


def run():
    gate = read(GATE / "passed.json")
    check(gate["anchors"] == locks() and git("rev-parse", "HEAD") == BASE, "lock")
    check(not (ROOT / "protocol.json").exists(), "single use")
    (ROOT / "trials").mkdir()
    src = {
        str(f): digest(f)
        for f in [
            Path(LABEL) / "env.py",
            Path(__file__).relative_to(Path.cwd()),
            Path("p04a_run.py"),
            Path("office_ceiling_run.py"),
            Path(backend.__file__).resolve().relative_to(Path.cwd()),
        ]
    }
    write(
        ROOT / "protocol.json",
        dict(
            frozen=stamp(),
            baseline=gate["anchors"],
            gate_sha256=digest(GATE / "passed.json"),
            code=src,
            client_args=cmd("low"),
            cli=subprocess.check_output(["codex", "--version"], text=True).strip(),
            plan=PLAN,
            config=P["future_if_approved"],
            metrics=P["metrics"],
            attribution=P["attribution"],
            allowed=40,
            additional_experiment_authorized=False,
            receipt="Raw root and declared or unique changed triple. No score-based selection. Unclear path pending. Journal unobservable => null.",
        ),
    )
    for b, batch in enumerate(PLAN, 1):
        check(all(digest(Path(f)) == h for f, h in src.items()), "drift")
        ready = threading.Barrier(8)
        order = [threading.Event() for _ in range(9)]
        order[0].set()
        with ThreadPoolExecutor(8) as pool:
            futures = [
                pool.submit(worker, r, b, n, ready, order) for n, r in enumerate(batch)
            ]
            for f in futures:
                f.result()
        print("CLOSED", b, stamp(), flush=True)
    write(
        ROOT / "stopped.json",
        dict(
            ended=stamp(),
            n=len(list((ROOT / "trials").glob("*/started.json"))),
            retries=0,
        ),
    )


if __name__ == "__main__":
    run()
