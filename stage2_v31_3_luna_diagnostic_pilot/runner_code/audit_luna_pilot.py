"""Read-only audit of locked submissions and paired Task G inputs."""

import json, random
from collections import Counter
from pathlib import Path
import v31_grade_and_stats as g

R = g.ROOT / "runs/pilot313_dev24_luna"
D = g.ROOT.parent / "v31_3_frozen_dev24/frozen_dev24"
G = (
    g.ROOT.parent
    / "v31_3_taskG_traditional_baselines/eval_frozen_dev24/taskG_baseline_results.json"
)


def rows(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def verify(archive_only=False):
    mp = (
        g.ROOT / "pilot313_old_freeze_manifest.json"
        if archive_only
        else D / "freeze_manifest.json"
    )
    manifest = g.load(mp)
    if not archive_only:
        assert all(g.sha(D / f) == h for f, h in manifest["hashes"].items())
    else:
        print(
            "Archive only: checking staged inputs and recorded private key hashes against the locked old manifest, without accessing rebuilt files."
        )
    roster = g.load(R / "roster.json")
    assert len(roster) == len({i["slot_id"] for i in roster}) == 24
    order = roster.copy()
    random.Random(20261223).shuffle(order)
    raw = rows(R / "slots_raw.jsonl")
    assert [r["slot_id"] for r in raw] == [i["slot_id"] for i in order]
    locks = {}
    for i, r in zip(order, raw):
        assert all(r[k] == v for k, v in i.items())
        s = R / "slots" / r["slot_id"]
        assert r == g.load(s / "slot_record.json")
        (a,) = (s / "attempts").iterdir()
        assert r == g.load(a / "record.json")
        assert (
            r["status"] == "completed"
            and r["model"] == "gpt-6-luna"
            and r["effort"] == "medium"
        )
        assert r["timeout"] == 900 and r["provider"] == "codex"
        assert (
            Path(r["key_path"])
            == D / "private" / r["family"] / r["source"] / "key.json"
        )
        assert (
            manifest["hashes"][str(Path(r["key_path"]).relative_to(D))] == r["key_hash"]
        )
        if not archive_only:
            assert g.sha(Path(r["key_path"])) == r["key_hash"]
        assert r["files"] == {
            "workbook.xlsx": r["input_hash"],
            "prompt.txt": r["prompt_hash"],
        }
        assert any(
            h == r["input_hash"]
            and manifest["hashes"].get(str(Path(f).with_name("prompt.txt")))
            == r["prompt_hash"]
            for f, h in manifest["hashes"].items()
            if f.endswith("/input.xlsx")
        )
        for f, h in r["files"].items():
            assert g.sha(s / "workdir" / f) == h
        arc = s / "first_submission"
        assert {p.name: g.sha(p) for p in arc.iterdir()} == r["first_submission"]
        cli = a / "cli_session"
        events = rows(cli / "events.jsonl")
        assert (cli / "returncode").read_text() == "0"
        assert (
            events[0]["thread_id"] == r["thread_id"]
            and events[-1]["type"] == "turn.completed"
        )
        cmds = [
            e["item"]
            for e in events
            if e["type"] == "item.completed"
            and e["item"]["type"] == "command_execution"
        ]
        assert len(cmds) == r["tool_calls"]
        locks[r["slot_id"]] = dict(
            first_submission=r["first_submission"],
            events=g.sha(cli / "events.jsonl"),
            stderr=g.sha(cli / "stderr.log"),
            commands=len(cmds),
            errors=[c["id"] for c in cmds if c["exit_code"] != 0],
            thread=r["thread_id"],
        )
    assert len({r["thread_id"] for r in raw}) == 24
    peak = max(
        sum(b["started"] <= a["started"] < b["finished"] for b in raw) for a in raw
    )
    assert peak == 9
    by = {
        (i["family"], i["source"], i["arm"]): i["input_hash"]
        for i in roster
        if i["arm"] in "UH"
    }
    task = g.load(G)
    assert Path(task["dataset"]) == D
    main = [z for z in task["rows"] if z["group"] == "main"]
    for z in main:
        assert z["input_sha"] == by[z["family"], z["source"], z["arm"]]
    assert len(by) == 12 and len(main) == 96
    for key, sm in task["summary"].items():
        if not key.startswith("main/"):
            continue
        _, src, solver = key.split("/")
        for arm in "UH":
            a = [
                z
                for z in main
                if z["source"] == src and z["solver"] == solver and z["arm"] == arm
            ]
            assert Counter(z["family"] for z in a) == Counter(
                {f: 5 if solver == "B0_Random" else 1 for f in manifest["families"]}
            )
            assert g.close(
                sum(z["grade"]["delivery_business"] for z in a) / len(a),
                sm[arm + "_delivery"],
            )
    audit = dict(
        slots=locks,
        peak=peak,
        elapsed=max(x["finished"] for x in raw) - min(x["started"] for x in raw),
        manifest=g.sha(mp),
        taskG=g.sha(G),
        baseline_rows=len(main),
    )
    lock = R / "first_submission_lock.json"
    assert audit == g.load(lock)
    print(
        peak,
        len(locks),
        audit["elapsed"],
        sum(i["commands"] for i in locks.values()),
        sum(len(i["errors"]) for i in locks.values()),
    )


def graded_audit():
    rr = rows(R / "graded.jsonl")
    assert len(rr) == 24
    assert Counter(len(r["first_submission"]) for r in rr) == {0: 2, 2: 22}
    old = {r["slot_id"]: r for r in rows(R / "pre_fix_graded.jsonl")}
    changed = [r for r in rr if old[r["slot_id"]] != r]
    assert [r["slot_id"] for r in changed] == ["a8bc39cf34379fbb97bc"]
    for branch in ("primary", "dual"):
        summary = g.load(R / (branch + "_summary.json"))
        assert (
            summary["status"]
            == Counter(r[branch + "_status"] for r in rr)
            == {"passed": 18, "failed_static": 6}
        )
        assert summary["budget"] == summary["effective"] == 72
        assert changed[0][branch + "_failure_type"] == "model_healthy_false_edit"
    assert all(r["primary_pass"] is r["dual_pass"] and not r["dual_review"] for r in rr)
    assert changed[0]["r_probe_count"] == changed[0]["dual_probe_count"] == 0
    totals = {}
    for r in rr:
        s = R / "slots" / r["slot_id"]
        assert r == g.load(s / "grade.json")
        assert (
            r["first_submission"] == g.load(s / "slot_record.json")["first_submission"]
        )
        for file, branch in [("primary_r_cf", "primary"), ("dual_cf", "dual")]:
            raw = g.load(s / (file + ".json"))
            for suffix in ["pass", "failure_type", "evidence", "scores", "status"]:
                field = branch + "_" + suffix
                assert raw[field] == r[field]
        assert r["pending_review"] and r["final_review"] is None
    for mode in g.MODES:
        totals[mode] = {}
        for t in g.TIERS:
            counts = {
                src: {
                    a: sum(
                        r["scores"][mode][t] is True
                        for r in rr
                        if r["arm"] == a and r["source"] == src
                    )
                    for a in "CKUH"
                }
                for src in ["B", "Astar"]
            }
            totals[mode][t] = counts
    audit = dict(
        counts=totals,
        dual_review=[r["slot_id"] for r in rr if r["dual_review"]],
        graded_sha256=g.sha(R / "graded.jsonl"),
        files={
            p: g.sha(g.ROOT / p)
            for p in [
                "engine.py",
                "v31_grade_and_stats.py",
                "v31_runner.py",
                "codex_adapter.py",
            ]
        },
    )
    assert g.load(R / "pilot_counts.json") == audit
    print(totals, audit["dual_review"])


def incident_audit():
    from engine import cold
    from openpyxl import load_workbook
    from engine import FormulaErrors

    incidents = {}
    for r in rows(R / "graded.jsonl"):
        if r["primary_pass"] and not r["dual_review"]:
            continue
        s = R / "slots" / r["slot_id"]
        b = s / "workdir/workbook.xlsx"
        out = s / "first_submission/output.xlsx"
        changes = {}
        if out.exists():
            a, c = load_workbook(b), load_workbook(out)
            for k in g.compare(a, c, [])["changes"]:
                changes[k] = [g.cell(w, k).value for w in (a, c)]
        events = rows(next(s.glob("attempts/*/cli_session/events.jsonl")))
        incidents[s.name] = dict(
            commands={
                i["id"]: i["exit_code"]
                for e in events
                if e["type"] == "item.completed"
                and (i := e["item"])["type"] == "command_execution"
            },
            delivered=out.exists(),
            changes=changes,
            machine=r["primary_failure_type"],
            attribution="Model",
        )
    assert len(incidents) == 6
    assert g.load(R / "incident_audit.json") == incidents
    print(incidents)
    s = R / "slots/a8bc39cf34379fbb97bc"
    b = (s / "workdir/workbook.xlsx").read_bytes()
    c = (s / "first_submission/output.xlsx").read_bytes()
    results = {}
    for name, data in [
        ("input", b),
        ("submission", c),
        ("recreate", g.patch(b, {"DCF!N36": "=N32/N34"})),
        ("restore", g.patch(c, {"DCF!N36": 61051})),
    ]:
        try:
            cold(data)
            results[name] = {}
        except FormulaErrors as e:
            results[name] = {x["cell"]: x["error"] for x in e.formula_errors}
    print(results)
    assert not results["input"] and not results["restore"]
    assert (
        results["submission"] == results["recreate"]
        and len(results["submission"]) == 12
    )
    errors = g.load(s / "grade.json")["formula_errors"]
    assert (
        len(errors) == 12
        and {i["cell"]: i["error"] for i in errors} == results["submission"]
    )
    assert g.load(R / "n36_causal_audit.json") == results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--archive-only",
        action="store_true",
        help="Verify staged inputs against the archived manifest after the source freeze has been replaced",
    )
    verify(parser.parse_args().archive_only)
    graded_audit()
    incident_audit()
