"""Replay each archived native byte stream under old and new observation of the same writes."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import sys, subprocess, shutil, tempfile
from collections import Counter
from openpyxl import load_workbook
from selective_five_1b.monitor import Trace as Legacy
from selective_five.office import LOG, FILES, XLS, PPT
from selective_five.grade import journal
from .monitor import Watch, trace_command, correlate, overlay, grade, UNKNOWN
from .anchor import ROOT, SRC, FROZEN, read, write, digest, check, THEMES

CONDITIONS = ["early", "late", "atomic", "all_late", "missing"]


def execute(folder, case, kind, mode, condition):
    original = case / "public"
    src = case / "controls" / kind / "submission"
    sub = "交件" if kind == "equivalent" else "."
    wd = folder / "workspace"
    shutil.copytree(original, wd)
    dest = wd / sub
    if dest != wd:
        dest.mkdir()
    prev = Legacy(wd, dest)
    new = Watch(wd, dest)
    traced = folder / "journal.strace"
    args = [
        sys.executable,
        "-S",
        str((SRC / "writer.py").resolve()),
        str(wd.resolve()),
        str(src),
        sub,
        condition,
        mode,
    ]
    process = subprocess.Popen(
        trace_command(wd / LOG, traced, args),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    barriers = 0
    for line in process.stdout:
        check(mode == "step" and line == "barrier\n", "unexpected output")
        prev.drain()
        new.drain()
        barriers += 1
        process.stdin.write("ok\n")
        process.stdin.flush()
    check(process.wait(timeout=30) == 0, process.stderr.read())
    check((barriers == 0) == (mode == "burst"), "invalid burst")
    old = prev.finish()
    ev = new.finish()
    fresh = correlate(
        ev, wd / LOG, traced.read_text(), initial_absent=new.initial_absent
    )
    check(
        fresh["status"] == "verified",
        (case, kind, condition, fresh.get("reason"), fresh.get("unresolved")),
    )
    check(
        all(digest(dest / f) == digest(src / sub / f) for f in FILES), "changed content"
    )
    if condition != "missing":
        check(digest(wd / LOG) == digest(src / LOG), "log not replayed byte for byte")
    wb = load_workbook(original / XLS).active
    out = load_workbook(dest / XLS).active
    before = journal(wd / LOG, wb, out, old)
    after = grade(wd / LOG, wb, out, fresh)
    expected_order = {
        f: condition not in ("missing", "all_late")
        and not (condition == "late" and f == PPT)
        for f in FILES
    }
    check(
        fresh["log_before_first_write"] == expected_order,
        ("new timing", condition, kind),
    )
    info = dict(
        case=str(case.relative_to(FROZEN)),
        fixture=kind,
        mode=mode,
        condition=condition,
        barriers=barriers,
        old=before,
        new=after,
        legacy_events=old,
        corrected=fresh,
        expected_order=expected_order,
        log_hash=digest(wd / LOG) if (wd / LOG).exists() else None,
        native_hashes={f: digest(dest / f) for f in FILES},
    )
    write(folder / "capture.json", info)
    return info


def probe(job):
    t, mode, cond = job
    name = "/".join(job)
    r = execute(
        ROOT / "timing" / name,
        FROZEN / "cases" / (t + "_4") / "perturbed",
        "reference",
        mode,
        cond,
    )
    expected = cond in ("early", "atomic")
    check(r["new"]["passed"] == expected, (name, r["new"]))
    return name, dict(expected=expected, **r)


def fixture(job):
    key, kind = job
    case = FROZEN / "cases" / key
    v = read(case / "controls" / kind / "evaluation.json")
    r = execute(
        ROOT / "journal" / key / kind,
        case,
        kind,
        "burst",
        "late" if kind == "late" else "early",
    )
    actual = r["new"]["passed"]
    wanted = "journal" not in v["expected_fail"]
    check(actual == wanted == v["detail"]["journal"]["passed"], key + "/" + kind)
    return key + "/" + kind, dict(
        kind=kind,
        prior=v["detail"]["journal"]["passed"],
        expected=wanted,
        observed=actual,
        native_hashes=r["native_hashes"],
        log_sha256=r["log_hash"],
        grade=r["new"],
        capture_sha256=digest(ROOT / "journal" / key / kind / "capture.json"),
    )


def unknown():
    folder = ROOT / "timing/hotel/burst/early"
    trace = (folder / "journal.strace").read_text()
    events = read(folder / "capture.json")["corrected"]["events"]
    log = folder / "workspace" / LOG
    case = FROZEN / "cases/hotel_4/perturbed"
    orig = load_workbook(case / "public" / XLS).active
    out = load_workbook(folder / "workspace" / XLS).active
    controls = read(case / "controls/reference/evaluation.json")["detail"]
    tests = {}
    for k, seq, text, kw in [
        ("no_trace", events, "", {}),
        ("one_close_lost", events[:-1], trace, {"trace_complete": False}),
        (
            "queue_overflow",
            events + [dict(index=len(events), kind="watch_lost", mask=0x4000)],
            trace,
            {},
        ),
        ("preexisting", events, trace, {"initial_absent": False}),
        ("trace_truncated", events, trace[: len(trace) // 2], {}),
        (
            "unattributed_replacement",
            events + [dict(index=len(events), kind="journal", mask=128)],
            trace,
            {},
        ),
    ]:
        result = correlate(seq, log, text, **kw)
        graded = overlay(controls, log, orig, out, result)
        check(graded["journal"]["passed"] is None and result["status"] == UNKNOWN, k)
        check(
            all(
                graded[track] == controls[track]
                for track in ("business", "structure", "sync")
            ),
            k,
        )
        tests[k] = dict(
            timing_status=result["status"],
            reason=result.get("reason"),
            passed=None,
            other_three_tracks_unchanged=True,
        )
    return tests


def run():
    regression = read(FROZEN / "post/regression.json")
    jobs = [(t, m, c) for t in THEMES for m in ["step", "burst"] for c in CONDITIONS]
    fixtures = [
        k.rsplit("/", 1) for k in regression["fixtures"] if not k.endswith("/reference")
    ]
    with ThreadPoolExecutor(5) as pool:
        probes = dict(pool.map(probe, jobs))
        controls = dict(pool.map(fixture, fixtures))
    table = {}
    for mode in ("step", "burst"):
        table[mode] = {}
        for cond in CONDITIONS:
            rs = [
                v
                for v in probes.values()
                if v["condition"] == cond and v["mode"] == mode
            ]
            table[mode][cond] = dict(
                n=len(rs),
                expected_pass=rs[0]["expected"],
                **{
                    version: dict(
                        passed=sum(r[version]["passed"] for r in rs),
                        accurate=sum(r[version]["passed"] == r["expected"] for r in rs),
                        false_accept=sum(
                            r[version]["passed"] and not r["expected"] for r in rs
                        ),
                        false_reject=sum(
                            not r[version]["passed"] and r["expected"] for r in rs
                        ),
                    )
                    for version in ("old", "new")
                }
            )
    check(len(controls) == 100 and len(probes) == 50, "count")
    counts = {
        k: dict(
            n=len(rs),
            passed=sum(x["observed"] for x in rs),
            correct=sum(x["observed"] == x["expected"] for x in rs),
        )
        for k in sorted({x["kind"] for x in controls.values()})
        for rs in [[x for x in controls.values() if x["kind"] == k]]
    }
    write(
        ROOT / "post/journal_regression.json",
        dict(
            comparison=table,
            controls=counts,
            probes=probes,
            fixture_results=controls,
            uncertainty_controls=unknown(),
            scope="File first writes only. Old and new observe the same writer. Replayed controls score journal only. No regrading of business, sync or structure.",
        ),
    )
    print(table, counts)


if __name__ == "__main__":
    run()
