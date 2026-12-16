"""Check explicit submission links offline. Never replace a frozen collector record."""

from pathlib import Path
import shutil
from repeat_evidence import commands
from .design import ROOT, require, read, write, digest, old
from .build import folder
from .grade import score


def recover():
    t = ROOT / "trials/base_2"
    target = ROOT / "receipt_review/base_2"
    first = target / "linked_first_delivery"
    first.mkdir(parents=True)
    raw = t / "first_delivery"
    source = t / "submission" / "交件"
    reply = t / "completion/completion.txt"
    receipt = read(t / "first_delivery_receipt.json")
    require(receipt["submitted"] and not source.is_symlink(), "no submission")
    hashes = {}
    for n in old.FILES:
        require(
            "(/mnt/workspace/交件/" + n + ")" in reply.read_text(),
            "not the declared first submission",
        )
        require(
            digest(raw / n) == digest(folder("base") / n) == receipt["inputs"][n],
            "root is not the input",
        )
        require((source / n).is_file() and not (source / n).is_symlink(), "invalid")
        hashes[n] = digest(source / n)
        shutil.copyfile(source / n, first / n)
        require(digest(first / n) == hashes[n], "linked first changed")
        (first / n).chmod(0o400)
    shutil.copyfile(raw / old.LOG, first / old.LOG)
    require(digest(first / old.LOG) == receipt["files"][old.LOG], "log drift")
    calls = {x["event_line"]: x for x in commands(t / "events.jsonl")}
    lines = calls[18]["body"].splitlines()
    require(
        calls[18]["exit_code"] == calls[20]["exit_code"] == 0
        and lines[109] == "python /tmp/cg25_edit.py",
        "execution evidence",
    )
    proof = {}
    for name, alias, log_line, write_line in zip(
        old.FILES, ["policy", "review", "ppt"], [74, 64, 93], [104, 103, 105]
    ):
        require(
            "write_log(" + alias + "," in lines[log_line - 1]
            and "(out / " + alias + ").write_bytes" in lines[write_line - 1],
            "line mismatch",
        )
        proof[name] = [log_line, write_line]
    require(not read(t / "timing.json")["queue_overflow"], "monitor overflow")
    # Preserve the literal monitor-only verdict alongside the independent command evidence.
    mono = read(t / "timing.json")
    event_review = dict(
        source="executed script, events.jsonl:18, lines 17–21 (append then close), 64/74/93 (log), 102–108 (save), 110 (execute); verification event 20",
        line_pairs=proof,
        queue_overflow=mono["queue_overflow"],
        log_before_first_write={n: pair[0] < pair[1] for n, pair in proof.items()},
    )
    ev = score(first, "base", event_review, target / "offline")
    row = dict(
        classification="collector_wrong_directory",
        post_hoc=True,
        replaces_original=False,
        reply_hash=digest(reply),
        linked_sha256=hashes,
        link_prefix="/mnt/workspace/交件/",
        linked_event_line=18,
        original=read(t / "layered_evaluation.json")["tracks"],
        original_timing=mono,
        monitor_only_journal="unverifiable",
        executed_script_timing=event_review,
        linked_evaluation=ev,
    )
    write(target / "review.json", row)
    print(
        ev["tracks"],
        ev["observed"]["total"],
        ev["journal"]["entries"],
        len(ev["journal"]["verified_blank"]),
        ev["exceptions"],
    )


if __name__ == "__main__":
    recover()
