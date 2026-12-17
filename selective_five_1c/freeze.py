"""Seal a separate evaluator and evidence, without republishing any original task."""

from research_archive import Archive
from .anchor import (
    ROOT,
    STORE,
    SRC,
    PRIVATE,
    LABEL,
    RUN,
    FROZEN,
    BASE,
    PARENT,
    Path,
    check,
    verify,
    stamp,
    read,
    write,
    digest,
    verify_inventory,
)
from selective_five_1b.config import BASE as ORIGINAL


def seal():
    check(
        not STORE.exists() and not (ROOT / "protocol.json").exists(), "already sealed"
    )
    before = read(ROOT / "before.json")
    after = verify()
    check(before == after, "source, case or historical drift")
    io = read(ROOT / "post/journal_regression.json")
    ident = read(ROOT / "post/identifiability_audit.json")
    check(
        len(io["probes"]) == 50
        and len(io["fixture_results"]) == 100
        and len(io["uncertainty_controls"]) == 6,
        "coverage",
    )
    for k, r in io["probes"].items():
        check(
            r
            == dict(
                expected=r["expected"], **read(ROOT / "timing" / k / "capture.json")
            ),
            k,
        )
        check(
            r["new"]["passed"] == r["expected"]
            and r["corrected"]["log_before_first_write"] == r["expected_order"],
            k,
        )
    for k, r in io["fixture_results"].items():
        check(
            r["capture_sha256"] == digest(ROOT / "journal" / k / "capture.json")
            and r["observed"] == r["prior"] == r["expected"],
            k,
        )
    check(set(ident["details"]) == set(after["tasks"]), "cases")
    write(
        ROOT / "post/freeze_check.json",
        dict(
            original_commit=ORIGINAL,
            stage_1b=BASE,
            review=PARENT,
            verified_at=stamp(),
            before_sha256=digest(ROOT / "before.json"),
            before_equals_after=True,
            history_manifests=17,
            history_records=7614,
            protocol_and_sources_unchanged=True,
            inputs_verified=40,
            after=after,
        ),
    )
    p = read(FROZEN / "protocol.json")
    src = {
        **p["source_sha256"],
        **{str(f): digest(f) for f in sorted(SRC.glob("*.py"))},
    }
    results = {f.name: digest(f) for f in sorted((ROOT / "post").glob("*.json"))}
    timing = dict(
        entry="selective_five_1c.monitor.overlay",
        version="1c",
        scope="Isolated child tree, single append writer, one order-preserving inotify queue. Native IN_MODIFY or MOVED_TO. Complete journal records tied to successful write bytes and CLOSE_WRITE. No polling-based reconstruction.",
        uncertain="timing_undetermined => journal.passed=null, report separately, no changes to business, sync, structure",
        requirements=[
            "Linux inotify",
            "strace -f -P journal path",
            "empty initial journal path",
            "explicit output directory",
        ],
    )
    protocol = dict(
        schema=3,
        stage="1c_offline",
        frozen_utc=stamp(),
        anchor=BASE,
        prior_protocol_sha256=after["protocol_sha256"],
        inputs=after["inputs"],
        approval_required=True,
        authorized_answer_calls=0,
        actual_answer_calls=0,
        source_sha256=src,
        monitor=timing,
        post_hoc_only=ident["summary"],
        results_sha256=results,
        **{
            k: p[k]
            for k in (
                "seed",
                "planned_only",
                "future_if_approved",
                "experiment",
                "attribution",
                "metrics",
            )
        }
    )
    write(ROOT / "protocol.json", protocol)
    a = Archive(LABEL, RUN, private_root=PRIVATE)
    for f in sorted(ROOT.rglob("*")):
        if f.is_file():
            k = f.relative_to(ROOT)
            a.add(f, k, k.parts[0] if len(k.parts) > 1 else "protocol")
    for f, h in src.items():
        check(digest(Path(f)) == h, f)
        a.add(Path(f), Path("source") / f, "frozen_source")
    a.seal(
        "五主题选择性执行 1c · 首写日志修复与可识别性诊断",
        "selective_execution",
        dict(
            base=BASE,
            review=PARENT,
            original=ORIGINAL,
            original_inventory=after["prior"]["previous"],
            answer_calls=0,
            historical_manifests=17,
            historical_records=7614,
            inputs_unchanged=True,
            approval_required=True,
            monitor=timing,
            monitor_sha256=digest(SRC / "monitor.py"),
            protocol_sha256=digest(STORE / "protocol.json"),
            results_sha256=results,
            comparison=io["comparison"],
            controls=io["controls"],
            diagnostics=ident["summary"],
        ),
    )
    pin = digest(STORE / "inventory.json")
    verify_inventory(STORE, pin)
    print(len(a.files), pin)


if __name__ == "__main__":
    seal()
