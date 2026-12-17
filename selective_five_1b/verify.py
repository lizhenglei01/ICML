"""One-shot holdout. All output goes outside the frozen construction archive."""

from pathlib import Path
from research_archive import git, read, write, verify_inventory, digest, Archive
from .config import (
    BASE,
    LABEL,
    PRIVATE,
    STORE,
    OLD,
    HOLDOUT_NAMES,
    check,
    history,
    now,
    SRC,
)
from .comparison import data, compare
from .freeze import PUBLIC, ARTIFACTS

REVIEW = LABEL + "_review"
RECEIPT = REVIEW + "_20261217"
DIR = PRIVATE / RECEIPT
INDEX = Path("experiments") / REVIEW


def review():
    meta = PUBLIC / "manifest.json"
    commit = git("log", "-1", "--format=%H", "--", str(meta))
    check(
        commit
        and git("rev-parse", commit + "^") == BASE
        and git("show", commit + ":" + str(meta)).strip() == meta.read_text().strip(),
        "no prior commit",
    )
    pin = read(meta)["private_archive"]["inventory_sha256"]
    verify_inventory(STORE, pin)
    protocol = read(STORE / "protocol.json")
    check(
        protocol["frozen_before_holdout"] and protocol["actual_answer_calls"] == 0,
        "not frozen",
    )
    check(
        all(digest(Path(f)) == h for f, h in protocol["source_sha256"].items()),
        "code drift",
    )
    check(history() == protocol["registration"]["history"], "old files")
    check(not DIR.exists() and not INDEX.exists(), "already evaluated")
    # Acquire a write-once marker before the only import of the withheld implementations.
    DIR.mkdir(mode=0o700, exist_ok=False)
    started = now()
    from .holdout import run

    result = read(STORE / "precheck.json")
    for tag, source in [("old", OLD), ("new", STORE)]:
        ds = data(source)
        for method in HOLDOUT_NAMES:
            result["scores"][tag][method] = compare(ds, method, run)
    shortcuts = [
        k for k, v in result["scores"]["new"].items() if v["complete_shortcut"]
    ]
    verify_inventory(STORE, pin)
    check(history() == protocol["registration"]["history"], "historical drift")
    result.update(
        holdout=dict(
            freeze_commit=commit,
            started=started,
            completed=now(),
            source_sha256=digest(SRC / "holdout.py"),
            registration_sha256=digest(STORE / "registration.json"),
            frozen_inventory_sha256=pin,
            strategies=HOLDOUT_NAMES,
            complete_shortcuts=shortcuts,
            stop=True,
            release=False,
            generated_after_freeze=0,
        ),
        hashes={
            k: digest(STORE / k)
            for k in [
                "inventory.json",
                "protocol.json",
                *["post/" + n for n in ARTIFACTS],
            ]
        },
        denominator=protocol["registration"]["metrics"],
        history_unchanged=True,
        answer_calls=0,
    )
    a = Archive(REVIEW, RECEIPT, private_root=PRIVATE)
    for name in ARTIFACTS:
        a.add(STORE / "post" / name, "post/" + name, "frozen_copy")
    a.add(
        STORE / "inventory.json",
        "post/inventory.json",
        "original_pre_holdout_inventory",
    )
    a.add(STORE / "protocol.json", "protocol.json", "frozen_copy")
    a.derived("post/strategy_comparison.json", result, "holdout_result")
    a.seal(
        "五主题选择性执行 · 1b 独立留出复核",
        "selective_execution",
        dict(
            answer_calls=0,
            freeze_commit=commit,
            freeze_inventory=pin,
            comparison=digest(DIR / "post/strategy_comparison.json"),
            complete_shortcuts=shortcuts,
            post_freeze_edits=0,
            release=False,
        ),
    )
    verify_inventory(DIR, digest(DIR / "inventory.json"))
    print("stopped", shortcuts)
    for k, s in result["scores"]["new"].items():
        print(k, [s[m]["correct"] for m in ("tasks", "pairs", "objects")])


if __name__ == "__main__":
    review()
