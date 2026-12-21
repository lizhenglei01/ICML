if __name__=="__main__": raise RuntimeError("Disabled in public audit snapshot")
"""Wave-2C follow-up. Never reopen the archived first nine slots.
Run from the project with python -m cfbench.agy_wave2c (read-only by default).
"""

import argparse, concurrent.futures, json, os, re, subprocess, sys, threading, time
from pathlib import Path
from cfbench.agy_checkpoint import (
    launch,
    digest,
    save,
    require,
    private,
    fcntl,
    checkpoint_id,
)

ROOT = (
    Path(__file__).resolve().parents[1]
    / "artifacts_research_archive/phase3_mechanism_local/pilot_v31_carbon18"
)
BASE = "REMOVED_LEDGER_DIGEST"


def inspect(root, slots):
    require(digest(root / "ledger.json") == BASE, "original ledger changed")
    original = json.loads((root / "ledger.json").read_text())
    require(
        original["dispatched"] == list(range(1, 10)) and len(slots) == 18,
        "slot mismatch",
    )
    require(
        digest(root.parent / "data_v31/randomized_schedule.json")
        == original["schedule_sha256"],
        "schedule changed",
    )
    calls = []
    for i, p in enumerate(sorted((root / "continuation").glob("call_*.json")), 10):
        r = json.loads(p.read_text())
        require(
            i <= 18
            and p.name == f"call_{i:02d}.json"
            and r["slot"] in range(10, 19)
            and r["case"] == slots[r["slot"] - 1]["case"],
            "bad journal",
        )
        calls.append(r)
    return calls


class Budget:
    def __init__(self, root, slots):
        self.root = root
        self.slots = slots
        self.folder = private(root / "continuation")
        self.lock = (root / "ledger.lock").open("a")
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.calls = inspect(root, slots)
        self.mutex = threading.Lock()
        self.stop = threading.Event()

    def next_slot(self):
        return 10 + sum(r["turn"] == 1 for r in self.calls)

    def reserve(self, s, n, cid):
        with self.mutex:
            number = 10 + len(self.calls)
            require(
                not self.stop.is_set() and number <= 18,
                "stopped or invocation cap reached",
            )
            require(
                10 <= s["slot"] <= 18 and self.slots[s["slot"] - 1] == s,
                "foreign or frozen slot",
            )
            prev = [r for r in self.calls if r["slot"] == s["slot"]]
            require(
                n == len(prev) + 1
                and (
                    (not prev and s["slot"] == self.next_slot() and not cid)
                    or (prev and cid)
                ),
                "replay or bad order",
            )
            r = dict(
                case=s["case"], slot=s["slot"], turn=n, resume_id=cid, time=time.time()
            )
            path = self.folder / f"call_{number:02d}.json"
            with path.open("x"):
                pass
            save(path, r)
            self.calls.append(r)


def quota(folder, label):
    p = subprocess.run(["agy", "usage"], capture_output=True, timeout=100)
    lines = [
        s
        for s in p.stdout.decode(errors="ignore").splitlines()
        if s.startswith("Gemini Models") and "%" in s
    ]
    save(folder / f"{time.time_ns()}_{label}.json", dict(rc=p.returncode, lines=lines))
    if label == "before":
        require(
            p.returncode == 0
            and len(lines) >= 2
            and all(int(re.search(r"(\d+)%", s)[1]) for s in lines),
            "quota missing or exhausted",
        )


def run(budget, mode, grade, stub=None):
    lo = threading.Semaphore(2)

    def one(slot, ready):
        s = budget.slots[slot - 1]
        a = budget.folder / s["case"] / "attempt_1"

        def debit(*args):
            budget.reserve(*args)

        try:
            r = launch(
                a, s, resume=mode != "next", reserve=debit, fake=stub, started=ready
            )
            if r["phase"] != "completed":
                budget.stop.set()
                return r["phase"]
            with lo:
                score = grade(s["case"], a / "work/output")
            save(a / "score.json", score)
            return score["primary_code"]
        except BaseException:
            budget.stop.set()
            raise
        finally:
            ready.set()

    start = budget.next_slot()
    todo = (
        range(start, min(19, start + 9 - len(budget.calls)))
        if mode == "next"
        else [int(mode)]
    )
    require(
        todo and len(budget.calls) < 9 and all(10 <= i <= 18 for i in todo),
        "no permitted calls",
    )
    with concurrent.futures.ThreadPoolExecutor(9) as pool:
        jobs = {}
        for i in todo:
            if budget.stop.is_set():
                break
            ready = threading.Event()
            jobs[i] = pool.submit(one, i, ready)
            ready.wait()
        return {i: f.result() for i, f in jobs.items()}


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--next", action="store_true")
    actions.add_argument("--resume", type=int, choices=range(10, 19))
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from safe_dispatch import SLOTS

    calls = inspect(ROOT, SLOTS)
    print("reserved", 9 + len(calls), "of 18")
    if not args.next and not args.resume:
        return
    from evaluate import grade

    require(
        __debug__
        and json.loads((ROOT / "resume_check/preflight.json").read_text())
        == fingerprint(),
        "preflight missing/stale",
    )
    budget = Budget(ROOT, SLOTS)
    quota(budget.folder, "before")
    try:
        print(run(budget, args.resume or "next", grade))
        require(not budget.stop.is_set(), "dispatch stopped")
    finally:
        quota(budget.folder, "after")


def fingerprint():
    return {
        p.name: digest(p)
        for p in [
            Path(__file__),
            Path(__file__).with_name("agy_checkpoint.py"),
            Path(__file__).with_name("agy_test_stub.py"),
            ROOT / "safe_dispatch.py",
            ROOT / "evaluate.py",
            ROOT / "verified_plan.json",
            Path(__file__).with_name("v31_confirmatory_6x3.py"),
        ]
    }


if __name__ == "__main__":
    main()
