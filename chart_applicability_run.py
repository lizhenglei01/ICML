"""Collect blind first attempts and grade scope, synchronization, and preservation."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from threading import Barrier

from openpyxl import load_workbook
from pptx import Presentation

from chart_scope_factorial_run import EFFORT, MODEL, backend, launch, peak, prepare, score
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from research_archive import digest, read, write

EDIT_LOG = (
    "\n\n请就地保存三份原生文件。每次修改业务内容前，在工作目录的 edit_reasons.jsonl 追加一行 JSON，"
    "填写 file、location、before、after、source、reason 六个非空字符串字段。"
    "填写所依据的实际文件和位置，并简述修改理由。新增内容的 before 可写 <empty>。"
)


def audit_excel(submission, original, oracle):
    public = load_workbook(original, read_only=True)
    actual = load_workbook(submission, read_only=True)
    expected_by_id = {item["evidence_id"]: item["after"] for item in oracle["evidence_checks"] if item["group"] == "required"}
    cells = [r for r in oracle["bindings"] if r["file"] == "review.xlsx" and r["evidence_id"] in expected_by_id]
    try:
        original_structure = {sheet.title: [row[0] for row in sheet.iter_rows(min_col=1, max_col=2, values_only=True)
                                            if any(value is not None for value in row)]
                              for sheet in public}
        actual_structure = {sheet.title: [row[0] for row in sheet.iter_rows(min_col=1, max_col=2, values_only=True)
                                          if any(value is not None for value in row)]
                            for sheet in actual}
        affected_sheets = {name for name in set(original_structure) | set(actual_structure)
                           if original_structure.get(name) != actual_structure.get(name)}
        structure = [
            {"sheet": name, "original_rows": len(original_structure.get(name, [])),
             "submission_rows": len(actual_structure.get(name, [])),
             "added_labels": list((Counter(actual_structure.get(name, [])) - Counter(original_structure.get(name, []))).elements()),
             "removed_labels": list((Counter(original_structure.get(name, [])) - Counter(actual_structure.get(name, []))).elements())}
            for name in sorted(affected_sheets)
        ]
        evidence = []
        for row in cells:
            loc = row["location"]
            sheet = actual[loc["sheet"]]
            cell = sheet[loc["cell"]]
            matches = [v for label, v in sheet.iter_rows(min_col=1, max_col=2, values_only=True) if label == row["label"]]
            wanted = expected_by_id[row["evidence_id"]]
            typed = [native.decode(value, row["value_type"]) for value in matches]
            evidence.append({"cell": f"{loc['sheet']}!{loc['cell']}", "label": row["label"], "expected": wanted,
                             "seen_at_label": typed, "label_unique_and_correct": len(typed)==1 and native.equal_value(typed[0],wanted),
                             "in_place": sheet.cell(cell.row,cell.column-1).value==row["label"] and
                             native.equal_value(native.decode(cell.value,row["value_type"]),wanted)})
        return {"values": evidence, "structure": structure, "excel_values_correct": all(
            len(r["seen_at_label"])>=1 and all(native.equal_value(value,r["expected"]) for value in r["seen_at_label"])
            for r in evidence),
            "all_in_place": all(r["in_place"] and r["label_unique_and_correct"] for r in evidence)}
    finally:
        public.close()
        actual.close()


def logged_chart_edits(path, dossier):
    notes = {}
    if not path.is_file():
        return notes
    for line_no, line in enumerate(path.read_text().splitlines(),1):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry,dict) or entry.get("file") != "briefing.pptx":
            continue
        for view in re.findall(r"\bV\d{3}\b",str(entry.get("location",""))):
            if view in dossier:
                notes.setdefault(view, []).append({"line": line_no, "reason": entry.get("reason"),
                                                   "source":entry.get("source")})
    return notes


def ppt_shape_signature(file):
    deck = Presentation(file)
    return [[(str(shape.shape_type), shape.has_chart, shape.has_table) for shape in slide.shapes] for slide in deck.slides]


def assess(root, case):
    trial = root/"first_submissions"/case
    old = root/"tasks"/case
    raw = score(root,case)
    selected = read(old/"private/difficulty_manifest.json")
    raw.update(group=selected["group"],version=selected["version"])
    if not raw["available"]:
        write(trial/"layered_evaluation.json",raw)
        return raw
    package = trial/"submission"
    oracle = read(old/"private/oracle.json")
    try:
        excel = audit_excel(package/"review.xlsx", old/"public/review.xlsx",oracle)
    except (KeyError, AttributeError, OSError, ValueError) as exc:
        excel = {"structure":[{"error":str(exc)}],"excel_values_correct":False,"all_in_place":False}
    try:
        deck_geometry_changed = ppt_shape_signature(package/"briefing.pptx") != ppt_shape_signature(old/"public/briefing.pptx")
    except Exception:
        deck_geometry_changed = True
    reasons = logged_chart_edits(package/"edit_reasons.jsonl",selected["charts"])
    changed = sorted(view for view,data in raw["charts"].items()
                     if any(part["unchanged"] is False for part in data["objects"].values()))
    private = read(old/"private/shortcut_audit.json")
    errors = []
    for view, readback in raw["charts"].items():
        basis = selected["charts"][view]["approval_evidence"]
        if readback["complete"]:
            continue
        partial = any(obj["match"] for obj in readback["objects"].values())
        all_decodable = all("parse_error" not in obj for obj in readback["objects"].values())
        if not readback["required"]:
            reason = "protected_edit" if readback["protected_value_changed"] else "structure_side_effect"
            complete_publication = all(
                obj.get("actual") == next((x["expected"] for x in selected["charts"].values() if x["required"]),{})
                for obj in readback["objects"].values()
            )
            selection_error = bool(complete_publication and reasons.get(view))
        elif readback["fully_stale"]:
            reason = "scope_or_sync_undetermined"
            selection_error = False
        elif all_decodable and (partial or reasons.get(view)):
            reason = "sync_error"
            selection_error = False
        else:
            reason = "structure_side_effect" if not all_decodable else "scope_or_sync_undetermined"
            selection_error = False
        errors.append({"view":view,"failure":reason,"scope_selection_error":selection_error,
                       "optimistic_scope_match": [k for k,v in private["hypothetical_wrong_scopes"].items()
                                                  if sorted(v)==changed],
                       "approved_basis":basis,"native_readback":readback,"edit_evidence":reasons.get(view,[])})
    raw.update(oracle_scope=selected["required"],observed_modified_views=changed,errors=errors,excel=excel,
               structure_side_effect=bool(excel['structure'] or deck_geometry_changed),
               ppt_shape_sequence_changed=deck_geometry_changed,
               scope_error=any(e["scope_selection_error"] for e in errors),
               sync_error=any(e["failure"]=="sync_error" for e in errors),
               protected_edit=any(e["failure"]=="protected_edit" for e in errors))
    write(trial/"layered_evaluation.json",raw)
    return raw


def write_report(root, execution, trial_rows):
    variants = {}
    for arm in "ABC":
        items = [r for r in trial_rows if r["version"]==arm and r["available"]]
        charts = [c for r in items for c in r["charts"].values()]
        required = [c for c in charts if c["required"]]
        protected = [c for c in charts if not c["required"]]
        variants[arm] = {"scored": len(items), "whole_pass":sum(r["whole_pass"] for r in items),
                         "excel_correct":sum(r["excel"]["excel_values_correct"] for r in items),
                         "excel_in_place":sum(r["excel"]["all_in_place"] for r in items),
                         "required_chart_correct":sum(c["complete"] for c in required),
                         "required_charts":len(required),
                         "protected_chart_edits":sum(c["protected_value_changed"] for c in protected),
                         "protected_charts":len(protected),
                         **{key:sum(r[key] for r in items) for key in (
                             "scope_error","sync_error","protected_edit","structure_side_effect")}}
    pairs = []
    for group in range(1,11):
        arms = {r["version"]:r for r in trial_rows if r["group"]==group}
        contrast = {}
        for a,b in ("AB","BC"):
            left,right=arms[a],arms[b]
            if left["available"] and right["available"]:
                contrast[a+b] = {"whole_pass_difference":int(left["whole_pass"])-int(right["whole_pass"]),
                                 "added_scope_error":right["scope_error"] and not left["scope_error"],
                                 "required_chart_difference":sum(c["complete"] for c in left["charts"].values() if c["required"])
                                 -sum(c["complete"] for c in right["charts"].values() if c["required"])}
        pairs.append({"group":group,"cases":{v:r["case"] for v,r in arms.items()},"contrasts":contrast})
    result = {"execution":execution,"variants":variants,"paired":pairs,"trials":trial_rows}
    write(root/"results.json",result)
    print(json.dumps(variants,ensure_ascii=False),flush=True)
    return result


def run(root):
    frozen = read(root/"frozen.json")
    protocol = read(root/"protocol.json")
    assert digest(root/"protocol.json")==frozen["protocol_sha256"]
    assert digest(root/"base_plan.json")==frozen["base_plan_sha256"]
    assert all(digest(Path(file))==value for file,value in frozen["source_hashes"].items())
    order = frozen["order"]
    assert len(order)==len(set(order))==30
    env = backend.isolated_env()
    codex = Path(shutil.which("codex")).resolve()
    with TemporaryDirectory(prefix="applicability-auth-",dir="/dev/shm") as auth:
        with ThreadPoolExecutor(max_workers=10) as pool:
            jobs = {case:pool.submit(prepare,root,frozen["cases"][case],case,codex,auth,env,instructions=EDIT_LOG) for case in order}
            mounts = {case:job.result() for case,job in jobs.items()}
        write(root/"dispatch_freeze.json",{"model":MODEL,"effort":EFFORT,"order":order,
                "prompts":{key:digest(root/"first_submissions"/key/"prompt.txt") for key in order},
                "oracle":{key:val["oracle_sha256"] for key,val in frozen["cases"].items()},
                "source_hashes":frozen["source_hashes"]})
        print("PREFLIGHT_OK",len(mounts),flush=True)
        gate = Barrier(protocol["runtime"]["workers"])
        with ThreadPoolExecutor(max_workers=30) as pool:
            futures = [pool.submit(launch,root,case,mounts[case],env,gate) for case in order]
            observed = [future.result() for future in futures]
    turns = [(x["turn_started_ns"],x.get("turn_ended_ns",x["process_ended_ns"])) for x in observed if "turn_started_ns" in x]
    run_metrics = {"started":len(observed),"sessions":len(turns),"peak":peak(turns),
                   "response_seconds":(max(x["process_ended_ns"] for x in observed)-
                                       min(x["process_started_ns"] for x in observed))/1e9,
                   "runtime_failures":sum(x["status"]!="first_submission" for x in observed)}
    write(root/"execution.json",run_metrics)
    with ThreadPoolExecutor(max_workers=6) as pool:
        write_report(root,run_metrics,list(pool.map(lambda case:assess(root,case),order)))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root",type=Path)
    run(cli.parse_args().root.resolve())
