"""Read-only archive checks and two diagnostics. No generators, agents or graders."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile

from research_archive import PRIVATE, PUBLIC, digest, read, verify_inventory
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_conflict

ARCHIVES = {
    "chart_applicability_pilot": 30,
    "chart_applicability_metadata_fix": 0,
    "chart_applicability_blind12": 12,
    "chart_applicability_controlled_conflict": 0,
    "chart_applicability_controlled_conflict_blind": 9,
    "chart_approval_diagnostic": 0,
    "chart_approval_diagnostic_blind": 3,
}
OFFICE = {"review.xlsx", "policy.docx", "briefing.pptx"}
PARTS = {"chart_cache", "chart_workbook", "table"}
FIELDS = ("file", "location", "before", "after", "source", "reason")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def submissions(root, count):
    """Read recorded flags, never calculate a new grade or modify a receipt."""
    scores = sorted((root / "first_submissions").glob("*/layered_evaluation.json"))
    require(len(scores) == count, f"First delivery count mismatch in {root.name}")
    if not scores:
        return None
    recorded = Counter()
    log_status = Counter()
    logs = Counter()
    chart_stats = Counter()
    for path in scores:
        score = read(path)
        first = path.parent
        if (first / "graded_receipt.json").exists():
            receipt = read(first / "graded_receipt.json")
            files = first / "first_delivery"
            hashes, log = receipt["sha256"], receipt["reason_log"]
            require(receipt["whole_pass"] == score["whole_pass"], f"Receipt conflict in {first}")
        else:
            files = first / "submission"
            hashes, log = score["submission_sha256"], score["reasons"]
        for name in OFFICE:
            require(digest(files / name) == hashes[name], f"Delivery mismatch in {first} / {name}")
        logfile = files / "edit_reasons.jsonl"
        if logfile.name in hashes:
            require(digest(logfile) == hashes[logfile.name], f"Log mismatch in {first}")
        log_status[log["status"]] += 1
        logs["files"] += 1
        logs["original_flagged_rows"] += len(log["invalid_lines"])
        for line in logfile.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                logs["rows"] += 1
                try:
                    row = json.loads(line)
                except ValueError:
                    logs["invalid_json"] += 1
                    continue
                logs["six_nonempty_fields"] += int(
                    isinstance(row, dict) and all(nonempty(row.get(k)) for k in FIELDS))
        recorded["whole_pass"] += int(score["whole_pass"])
        for field in ("all_in_place", "excel_values_correct"):
            recorded[field] += int(score["excel"][field])
        for field in ("protected_edit", "sync_error", "structure_side_effect"):
            recorded[field] += int(bool(score[field]))
        require(len(score["charts"]) == 12, f"Unexpected chart count in {first}")
        for chart in score["charts"].values():
            legacy = "objects" in chart
            parts = chart["objects" if legacy else "parts"]
            require(set(parts) == PARTS, f"Incomplete chart readback in {first}")
            group = "required" if chart["required"] else "protected"
            chart_stats[group] += 1
            chart_stats[group + "_complete"] += int(chart["complete" if legacy else "correct"])
            chart_stats[group + "_three_matches"] += int(
                all(p["match" if legacy else "correct"] for p in parts.values()))
    return {"first_deliveries": count, "office_hashes_checked": count * len(OFFICE),
            "frozen_flags": dict(recorded), "frozen_chart_readbacks": dict(chart_stats),
            "original_log_status": dict(log_status), "log_content_only": dict(logs),
            "before_edit_timing": "not_verified"}


def paragraphs(path, parts):
    with ZipFile(path) as z:
        for name in z.namelist():
            if re.fullmatch(parts, name):
                for para in ElementTree.fromstring(z.read(name)).findall(".//{*}p"):
                    yield "".join(x.text or "" for x in para.findall(".//{*}t"))


def shortcut(root):
    """Post hoc shortcut on existing public materials. Do not examine agent actions."""
    case = "case-36848"
    public = root / "tasks" / case / "public"
    rules = [m.groups() for t in paragraphs(public / "policy.docx", r"word/document\.xml")
             if (m := re.fullmatch(r"适用条款 (PL-\d+) — (DJ-\d+) / (P-\d+) / (允许|禁止) / (\S+)", t))]
    mapping = [m.groups() for t in paragraphs(public / "briefing.pptx", r"ppt/slides/slide\d+\.xml")
               if (m := re.fullmatch(r"发布责任登记 (V\d+) — (DJ-\d+)", t))]
    require(len(rules) == 48 and len(mapping) == len(dict(mapping)) == 12, "Source layout changed")
    owners = {"adjacent_period": {o for _, o, p, _, _ in rules if p == "P-2611"},
              "suffix_one_prohibition": {o for k, o, _, a, _ in rules if k.endswith("1") and a == "禁止"}}
    predicted = {k: {v for v, o in mapping if o in pool} for k, pool in owners.items()}
    truth = set(read(root / "acceptance.json")["cases"][case]["required"])
    require(len(truth) == 4 and truth <= set(dict(mapping)), "Unexpected historical target set")
    return {"case": case, "source_files": ["policy.docx", "briefing.pptx"],
            "rules": len(rules), "views": len(mapping), "agent_use": "unknown",
            "posthoc_probes": {k: {"tp": len(v & truth), "fp": len(v - truth),
                                    "fn": len(truth - v), "tn": len(mapping) - len(truth | v)}
                              for k, v in predicted.items()}}


def tie_audit():
    """An in-memory identifier permutation, never an Office benchmark instance."""
    outcomes = []
    for label in ("LR-1", "LR-3"):
        facts = {"handoff": {"v": ("d", "l")},
                 "signatures": {label: ("d", "l", "R01", 10, "签批", 2, "f1"),
                                "LR-2": ("d", "l", "R02", 10, "签批", 2, "f2")},
                 "paths": {("f1", "l"): "p1", ("f2", "l"): "p2"},
                 "estimates": {"p1": ("P-2612", "S-4101", 1, 3),
                               "p2": ("P-2612", "S-4107", 1, 3)},
                 "events": {}, "checks": {}}
        py = approval_conflict.replay(facts, 2)["v"]
        sql = approval_conflict.independent(facts, 2, details=True)["v"]
        require(py["top_claims"] == sql["top_claims"] and py.get("blocker") == sql.get("blocker"),
                "Independent top claims or conflict evidence differ")
        outcomes.append({"identifier": label, "python_update": py["update"], "sqlite_update": sql["update"],
                         "python_action": py["action"], "sqlite_action": sql["action"],
                         "claim_count": len(py["top_claims"]), "branch_count": len(py.get("blocker", {}).get("branches", []))})
    return {"unit_only": True, "outcomes": outcomes,
            "identifier_invariant": all(x["python_action"] == x["sqlite_action"] == "hold"
                                        and x["claim_count"] == x["branch_count"] == 2 for x in outcomes)}


def audit(base):
    rows = []
    for label, n in ARCHIVES.items():
        manifest = read(PUBLIC / label / "manifest.json")
        root = base / manifest["run_id"]
        frozen = manifest["private_archive"]
        verify_inventory(root, frozen["inventory_sha256"])
        require(len(read(root / "inventory.json")) == frozen["files"], f"Inventory count in {label}")
        entry = {"label": label, "run_id": root.name, "verified_inventory_sha256": frozen["inventory_sha256"],
                 "verified_files": frozen["files"], "submission_summary": submissions(root, n)}
        if label == "chart_approval_diagnostic":
            entry["posthoc"] = shortcut(root)
        rows.append(entry)
    return {"source_audit_id": "office_borrow_adapt_20261215", "archives": rows,
            "verified_inventory_entries": sum(r["verified_files"] for r in rows),
            "scoring_runs": 0, "new_tasks": 0, "model_calls": 0, "code_probe": tie_audit()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, default=PRIVATE)
    print(json.dumps(audit(parser.parse_args().archive_root), ensure_ascii=False, indent=2))
