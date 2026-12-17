"""Stage 1b is offline. Its source and output directories are separate from all previous jobs."""

import json, hashlib
from random import Random
from pathlib import Path
from datetime import datetime, timezone
from research_archive import git, write, read, digest, verify_inventory
from selective_five.lock import locks, PRIVATE, check, RUN as PREVIOUS
from selective_five.model import THEMES, GO, NO, HOLD

BASE = "bd8340988ab8f93db7904afc511241fcdc6fa7c9"
LABEL = "selective_five_1b"
RUN = LABEL + "_20261217"
ROOT = Path("artifacts") / RUN
STORE = PRIVATE / RUN
OLD = PRIVATE / PREVIOUS
SRC = Path(LABEL)
SEED = 2026121701
VERSIONS = ("base", "perturbed")
STRATEGIES = [
    "reference",
    "no_rank",
    "individual_rank",
    "reserve_slot",
    "reserve_slot_proper_rank",
    "prefer_grant",
]
GROUPED = {"hotel", "inventory", "logistics"}
REVERSE = sorted(Random(SEED).sample(list(THEMES), 3))
CERTAIN = sorted(Random(SEED + 1).sample(list(THEMES), 3))
MAX_TRIES = 12000
TRIALS = [(t, g) for t in THEMES for g in range(1, 5)]
HOLDOUT_NAMES = ["one_missing_at_once", "qualifiers_only_mean", "frozen_competitors"]


def now():
    return datetime.now(timezone.utc).isoformat()


def fp(x):
    return hashlib.sha256(
        json.dumps(
            x, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def history():
    meta = json.loads(git("show", BASE + ":experiments/selective_five/manifest.json"))
    pin = meta["private_archive"]["inventory_sha256"]
    verify_inventory(OLD, pin)
    before = read(OLD / "before.json")
    check(
        len(before) == 17
        and sum(x["count"] for x in before.values()) == 7614
        and locks() == before,
        "old inventories",
    )
    check(
        all(
            digest(Path(k)) == v
            for k, v in read(OLD / "protocol.json")["source_sha256"].items()
        ),
        "old source hash",
    )
    return dict(previous=pin, files=len(read(OLD / "inventory.json")), history=before)


def register():
    target = ROOT / "registration.json"
    check(
        not target.exists() and git("rev-parse", "HEAD") == BASE and not STORE.exists(),
        "cannot overwrite",
    )
    prior = history()
    write(ROOT / "before.json", prior["history"])
    write(
        target,
        dict(
            anchor=BASE,
            registered_at=now(),
            history=prior,
            answer_calls=0,
            seed=SEED,
            selection="per theme and configuration, random draw of ledger fields in registered intervals; take the first valid pair; stop on exhaustion",
            generate_limit=MAX_TRIES,
            programs=STRATEGIES,
            reverse_G1=REVERSE,
            positive_G3=CERTAIN,
            gates=[
                "G1 reverse >=2 independent themes with prefer_grant suppressed",
                "G3 base subject has both GO and NO across themes",
                "G4 grouped themes all expose individual_rank",
                "both reserve variants fail in >=2 themes each and >=2 common themes",
                "equivalent 0/40 false rejects",
            ],
            extra="Each G4 must break no_rank; unchanged historical graph, exact HOLD counts 0/0 0/1 0/1 1/2; G4 first holds only source, then one extra. At least one editable executor and rejection per version.",
            holdout=HOLDOUT_NAMES,
            holdout_gate="Run once after immutable archive and Git anchor. Complete shortcut = any held-out incorrect program matches 40/40 full outputs. Stop either way. Also disclose per-scope ceiling and collisions.",
            metrics="Exact status, execution amount and evidence codes for every key including closed, plus total. Pair requires both versions. Object denominators 240 and 200 editable. This is decision matching, not Office or model accuracy.",
            source={
                n: digest(SRC / n)
                for n in ["config.py", "programs.py", "candidates.py", "holdout.py"]
            },
        ),
    )


if __name__ == "__main__":
    register()
