"""Freeze local native evidence. Public Git index includes only audit metadata."""

from pathlib import Path
from research_archive import Archive, verify_inventory
from selective_five_1c.anchor import PRIVATE
from .env import (
    ROOT,
    BASE,
    PLAN,
    LABEL,
    RUN,
    GATE,
    locks,
    read,
    write,
    git,
    digest,
    check,
)
from .run import hashes

DEST = PRIVATE / RUN
INDEX = Path("experiments") / LABEL


def seal():
    check(not DEST.exists(), "immutable")
    lock = read(ROOT / "protocol.json")
    check(
        lock["plan"] == PLAN
        and git("rev-parse", "HEAD") == BASE
        and locks() == lock["baseline"],
        "history",
    )
    check(all(digest(Path(k)) == h for k, h in lock["code"].items()), "dispatch")
    check(digest(GATE / "passed.json") == lock["gate_sha256"], "gate")
    results = read(ROOT / "post/results.json")
    check(len(results["rows"]) == 40, "missing")
    for row in results["rows"]:
        t = ROOT / "trials" / row["task"]
        check(
            hashes(t / "first_delivery") == row["receipt"]["files"]
            and digest(t / "events.jsonl") == row["receipt"]["events_sha256"],
            "first delivery",
        )
    write(
        ROOT / "post/controls.json",
        dict(
            baseline=lock["baseline"],
            frozen_files_unchanged=True,
            gate=read(GATE / "passed.json"),
            external_connectivity_only=[
                read(GATE / f)
                for f in ("external_connectivity.json", "external_sol.json")
            ],
            third_party_business_requests=0,
            offline_note=(ROOT / "offline_note.txt").read_text(),
        ),
    )
    a = Archive(LABEL, RUN, private_root=PRIVATE)
    for f in sorted(ROOT.rglob("*")):
        k = f.relative_to(ROOT)
        if not f.is_file() or "workspace" in k.parts or f.is_symlink():
            continue
        check(
            "auth.json" not in k.parts and not f.name.endswith(".env"), "no credentials"
        )
        a.add(f, k, "first_delivery" if "first_delivery" in k.parts else k.parts[0])
    for f in sorted(Path(LABEL).glob("*.py")):
        a.add(f, Path("source") / f, "code")
    keys = (
        "started",
        "ended",
        "duration_seconds",
        "peak_client_processes",
        "sessions",
        "client_verified",
        "server_effort_echo",
        "completed",
        "planned",
        "retries",
        "stage2_calls_on_tasks",
    )
    summary = {k: results[k] for k in keys}
    summary.update(
        anchor=BASE,
        lock_sha256=digest(ROOT / "protocol.json"),
        post_sha256={f.name: digest(f) for f in (ROOT / "post").glob("*.json")},
        historical_hashes_unchanged=True,
        monitor="1c unchanged, post-hoc write-event review kept separate",
        gates=["early", "late", "loss"],
        config="gpt-6.2-sol client low",
        third_party_connectivity_probes=2,
        results={
            route: {
                g: {
                    k: v[k]
                    for k in (
                        "tasks",
                        "pairs",
                        "actual_rows_predicted_columns",
                        "protected_error_rate",
                        "journal_content",
                        "supplementary_journal",
                    )
                }
                for g, v in gs.items()
            }
            for route, gs in results["groups"].items()
        },
    )
    a.seal("五主题选择性执行 · 40 次单轮盲测", "selective_execution", summary)
    pin = digest(DEST / "inventory.json")
    verify_inventory(DEST, pin)
    print("sealed", len(a.files), pin)


if __name__ == "__main__":
    seal()
