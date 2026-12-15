"""Score a native submission or repeat the pre-dispatch controls. No model calls."""
from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook

from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import scoped_private_values
from chart_applicability_rebuild import read_office
from chart_applicability_run import audit_excel, logged_chart_edits, ppt_shape_signature
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_scope_v2 as scope
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from research_archive import digest, read, write

PARTS = ("chart_cache", "chart_workbook", "table")
READ_ERRORS = (KeyError, AttributeError, OSError, ValueError, BadZipFile, IndexError)


def diagnostic_readback(submission, contract, excel, charts):
    declared={row["label"] for row in contract["cells"]}
    observed={}
    diagnostic={"kind":contract["kind"],"actual":observed}
    if contract["cells"]:
        try:
            workbook=load_workbook(submission/"review.xlsx",read_only=True)
            try:
                for row in contract["cells"]:
                    loc=row["location"]
                    observed[row["key"]]=workbook[loc["sheet"]][loc["cell"]].value
            finally:
                workbook.close()
        except READ_ERRORS as error:
            diagnostic["read_error"]=str(error)
    errors=[{"key":row["key"],"expected":row["expected"],"actual":observed.get(row["key"])}
            for row in contract["cells"] if observed.get(row["key"])!=row["expected"]]
    diagnostic["business_excel_values_correct"]=("read_error" not in excel and all(
        row["seen_at_label"] and all(native.equal_value(value,row["expected"]) for value in row["seen_at_label"])
        for row in excel["values"] if row["label"] not in declared))
    if contract["kind"]=="path":
        diagnostic.update(path_correct=not errors,path_errors=errors,
                          active_paths=sorted(key for key,value in observed.items() if value=="启用"),
                          same_final_chart_state=all(row["correct"] for row in charts.values()))
    elif contract["kind"]=="state":
        diagnostic["intermediate_errors"]=errors
    return diagnostic


def assess(submission, package):
    private = package / "private"
    oracle = read(private / "oracle.json")
    manifest = read(private / "difficulty_manifest.json")
    raw = native.grade(submission, oracle)
    try:
        excel = audit_excel(submission / "review.xlsx", package / "public/review.xlsx", oracle)
    except READ_ERRORS as error:
        excel = {"excel_values_correct": False, "all_in_place": False, "structure": [],
                 "read_error": str(error)}
    try:
        deck_changed = ppt_shape_signature(submission / "briefing.pptx") != ppt_shape_signature(
            package / "public/briefing.pptx")
    except READ_ERRORS as error:
        deck_changed = None
        ppt_read_error = str(error)
    observations = {}
    charts = manifest["charts"]
    edit_evidence = logged_chart_edits(submission / "edit_reasons.jsonl", charts)
    for view, target in charts.items():
        data = {}
        bindings = [row for row in oracle["bindings"] if row.get("chart") == scope.CHART + view]
        for part in PARTS:
            rows = [row for row in bindings if row["location"]["kind"] == part]
            try:
                observed = {row["category"]: row["value"] for row in native.read_observations(submission, rows)}
                data[part] = {"actual": observed, "correct": observed == target["expected"],
                              "unchanged": observed == target["before"]}
            except READ_ERRORS as error:
                data[part] = {"read_error": str(error), "correct": False, "unchanged": None}
        observations[view] = {"required": target["required"], "parts": data, "correct": all(
            part["correct"] for part in data.values()), "edit_evidence": edit_evidence.get(view, []),
            "business_basis": target["evidence_chain"]}
    changed = sorted(view for view, row in observations.items()
                     if any(part["unchanged"] is False for part in row["parts"].values()))
    protected = [view for view in changed if not observations[view]["required"]]
    stale = [view for view, row in observations.items() if row["required"] and
             all(part["unchanged"] is True for part in row["parts"].values())]
    partial = [view for view, row in observations.items() if row["required"] and not row["correct"]
               and any(part["correct"] for part in row["parts"].values())]
    unreadable = [view for view, row in observations.items() if any("read_error" in part for part in row["parts"].values())]
    suspected = []
    if changed != manifest["required"] and not unreadable:
        probes = manifest["shortcut_audit"]
        suspected = [f"{label}:{key}" for label in ("fixed_version_assumptions", "conditional_omissions")
                     for key, expected in probes[label].items() if sorted(expected) == changed]
    report = {
        "case": manifest["case"], "whole_pass": raw["pass"] and excel["all_in_place"] and deck_changed is False,
        "native": raw, "excel": excel, "charts": observations, "observed_modified_views": changed,
        "protected_edit": protected, "scope_or_sync_undetermined": stale,
        "sync_error": partial, "unreadable_views": unreadable,
        "structure_side_effect": bool(excel["structure"] or deck_changed is True),
        "ppt_shape_sequence_changed": deck_changed,
        "scope_error_hypotheses_for_manual_review": suspected,
    }
    if "difficulty_config" in manifest:
        candidate_rules={"choose_latest","ignore_cost","wrong_lane","omit_publication_window"}
        candidate_evidence={"future_event","ignore_review","reopen_revoked"}
        names={name.rsplit(":",1)[-1] for name in suspected}
        possible_scope_error=bool(stale or protected)
        report["scope_attribution"]={
            "rule_choice_error":None if possible_scope_error else False,
            "stale_evidence_error":None if possible_scope_error else False,
            "rule_choice_candidates":sorted(names & candidate_rules),
            "stale_evidence_candidates":sorted(names & candidate_evidence),
            "requires_source_review":possible_scope_error,
        }
    if deck_changed is None:
        report["ppt_read_error"] = ppt_read_error
    if "diagnostic_contract" in manifest:
        report["diagnostic"]=diagnostic_readback(submission,manifest["diagnostic_contract"],excel,observations)
    return report


def verify_case(package):
    public = package / "public"
    private = package / "private"
    manifest = read(private / "difficulty_manifest.json")
    original = read_office(public)
    verdict = scope.resolve(original, manifest["variant"], 2)
    published = set(manifest["required"])
    assert scope.selected(verdict) == scope.independent_scope(original, manifest["variant"], 2) == published
    if manifest["variant"] != "A":
        opposite_rule = "authority_first" if original["priority"] == "time_first" else "time_first"
        conflicting = scope.independent_scope({**original, "priority": opposite_rule}, manifest["variant"], 2)
        assert conflicting - published and published - conflicting
    else:
        conflicting = None
    approval_rank = {key: i for i, key in enumerate(original["approval"])}
    receipt_rank = {key: i for i, key in enumerate(original["receipt"])}
    surface = audit_public(public, published, list(original["handoff"]), {
        "approval_order": sorted(verdict, key=lambda view: approval_rank[verdict[view]["approval"]]),
        "credential_order": sorted(verdict, key=lambda view: receipt_rank[verdict[view]["receipt"]]),
    }, forbidden_values=scoped_private_values(manifest["actual_parameters"]))
    assert surface["pass"]
    for name, fingerprint in manifest["public_sha256"].items():
        assert digest(public / name) == fingerprint
    report = {"public_surface": surface, "different_precedence_scope": sorted(conflicting) if conflicting is not None else None,
              "manifest_sha256": digest(private / "difficulty_manifest.json")}
    for label, folder in (
        ("reference", private / "reference"),
        ("one_required_chart_stale", private / "controls/one_required_chart_stale"),
        ("one_protected_chart_modified", private / "controls/one_protected_chart_modified"),
        ("excel_row_shift", private / "controls/excel_row_shift"),
    ):
        result = assess(folder, package)
        assert result["whole_pass"] == (label == "reference"), (package, label)
        assert result["excel"]["excel_values_correct"]
        if label == "one_required_chart_stale":
            assert result["scope_or_sync_undetermined"] == [manifest["native_fault_checks"][label]["chart"]]
        if label == "one_protected_chart_modified":
            assert result["protected_edit"] == [manifest["native_fault_checks"][label]["chart"]]
        if label == "excel_row_shift":
            assert result["structure_side_effect"] and not result["excel"]["all_in_place"]
        write(private / f"{label}_layered_evaluation.json", result)
        report[label] = {key: result[key] for key in (
            "whole_pass", "protected_edit", "scope_or_sync_undetermined", "sync_error", "structure_side_effect")}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_subparsers(dest="mode", required=True)
    checks = options.add_parser("controls")
    checks.add_argument("run", type=Path)
    grade = options.add_parser("grade")
    grade.add_argument("package", type=Path)
    grade.add_argument("submission", type=Path)
    grade.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "grade":
        write(args.output, assess(args.submission, args.package))
    else:
        results = {}
        for case in sorted(read(args.run / "acceptance.json")["cases"]):
            results[case] = verify_case(args.run / "tasks" / case)
            print("PASSED", case, flush=True)
        write(args.run / "layered_controls.json", results)
