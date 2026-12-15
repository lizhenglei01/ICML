"""Layered post-delivery checks. A report is graded separately from the native office layer."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
from docx import Document
from openpyxl import load_workbook

from chart_applicability_review import assess, PARTS
from chart_applicability_run import ppt_shape_signature
from chart_scope_factorial import NATIVE_FILES
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first.edit_reasons import check_edit_reasons
from office_selective_logic import PARSE_VERSION, sha
from research_archive import digest, read

LOG = "edit_reasons.jsonl"
HOLD = "例外上报"
MANDATE = "现行发布凭单 "
BALANCE = "可用复核工时 "


def file_hashes(folder):
    return {n:digest(folder/n) for n in (*NATIVE_FILES,LOG) if (folder/n).is_file() and not (folder/n).is_symlink()}


def parse_report(text, required):
    # The policy requests a business sentence per disputed item. No per-view checklist.
    parts = [part for part in re.split("[；;。]", re.sub(r"\s+", "",text)) if part]
    observed = {}
    invalid = []
    for sentence in parts:
        gap = re.fullmatch(r"(V\d+)暂停[，,]缺操作复核(HX-\d+)",sentence)
        if gap and gap[1] not in observed:
            observed[gap[1]]={"missing_review":gap[2]}
            continue
        match = re.fullmatch(r"(V\d+)暂停[，,]缺终局授权[，,](LR-\d+)获准则(更新|保留)[，,](LR-\d+)获准则(更新|保留)",sentence)
        if not match or match[1] in observed or match[2]==match[4]:
            invalid.append(sentence)
            continue
        observed[match[1]]={match[2]:match[3],match[4]:match[5]}
    return {"raw":text,"expected":required,"observed":observed,"unparsed":invalid,
            "missing":sorted(required.keys()-observed.keys()), "false_hold":sorted(observed.keys()-required.keys()),
            "branches_correct":observed==required and not invalid,
            "conflicts_identified":set(observed)==set(required) and all(
                 (observed[v]==required[v] if "missing_review" in required[v] else set(observed[v])==set(required[v])) for v in required) and not invalid}


def actual_accounts(folder, manifest):
    book=load_workbook(folder/"review.xlsx",read_only=True)
    actual={}
    try:
        for k,where in manifest["account_locations"].items():
            actual[k]={field:book[t["sheet"]][t["cell"]].value for field,t in where.items()}
    finally:
        book.close()
    return actual


def evaluate(folder, case):
    m=read(case/"private/difficulty_manifest.json")
    native_score=assess(folder,case)
    raw=native_score["native"]
    charts=native_score["charts"]
    excel=native_score["excel"]
    required=set(m["required"])
    protected=set(m["protected"])
    allowed=set()
    report=None
    if m["blockers"]:
        report_binding=m["report_binding"]
        pos=report_binding["location"]["paragraph"]
        para=Document(folder/"policy.docx").paragraphs[pos].text
        label,sep,rest=para.partition(native.TEXT_SEPARATOR)
        report=parse_report(rest if label==HOLD and sep else "",m["blockers"])
        # Only the report text is scored outside Office. Protect its location,
        # label, metadata and all other Word paragraphs in the original grader.
        if label==HOLD and sep:
            for c in raw["checks"]:
                if c["object"]==f"policy.docx:paragraph:{pos}" and not c["pass"]:
                    stripped=lambda obj:{k:v for k,v in (obj or {}).items() if k!="text"}
                    if stripped(c["expected"])==stripped(c.get("observed")):
                        allowed.add(c["object"])
            allowed.add(report_binding["evidence_id"])
    native_errors=[x["object"] for x in raw["checks"] if not x["pass"] and x["object"] not in allowed]
    actual=actual_accounts(folder,m)
    errors=[{"view":key,"field":f,"expected":expected,"observed":actual[key].get(f)}
            for key,values in m["accounts"].items() for f,expected in values.items()
            if actual[key].get(f)!=expected]
    retired=m["retired"]
    revived=[k for k,a in actual.items() if a["mandate"] in retired]
    # Distinguish current use of a retired authorization from historical mentions.
    held=set(m["blockers"])
    wrong_authority=sorted(v for v in charts if v not in held and not charts[v]["correct"])
    blocked_edits=sorted(held & set(native_score["protected_edit"]))
    bad_protected=sorted(v for v in protected if not charts[v]["correct"])
    missed=sorted(v for v in required if not charts[v]["correct"])
    partial=sorted(v for v,d in charts.items() if not d["correct"] and
                   any(x["correct"] for x in d["parts"].values()))
    office_ok=bool(raw["checks"]) and not (native_errors or native_score["structure_side_effect"]
             or bad_protected or missed or native_score["unreadable_views"]) and excel["all_in_place"] and excel["excel_values_correct"]
    retired_chart_residual=[v for v in m["retired_only"] if not charts[v]["correct"]]
    mechanism_ok=not (wrong_authority or blocked_edits or errors or revived or retired_chart_residual)
    if report is not None:
        mechanism_ok=mechanism_ok and report["branches_correct"]
    mechanisms={"blocker_report":report,"unauthorized_edits":blocked_edits,
                "determinate_view_mismatches":wrong_authority,
                "authority_outcome_correct":not wrong_authority if report is not None else None,
                "intermediate_errors":errors,"accounts":actual,
                "retired_order_in_use":revived,"retired_only_view_mismatches":retired_chart_residual,
                "supersession_integrity":not (revived or retired_chart_residual) if retired else None,
                "mechanism_pass":mechanism_ok}
    layers={"office_strict":office_ok,"native_raw":raw["pass"],"separate_report_objects":sorted(allowed),
            "office_failed_objects":native_errors,"excel_values":excel["excel_values_correct"],
            "in_place_unique":excel["all_in_place"],"required_total":len(required),"required_mismatches":missed,
            "protected_total":len(protected),"protected_mismatches":bad_protected,
            "partial_sync":partial,"structure_side_effect":native_score["structure_side_effect"],
            "requires_attribution_review":bool(missed or bad_protected or not mechanism_ok)}
    changed={k for k in NATIVE_FILES if digest(folder/k)!=digest(case/"public"/k)}
    logs=check_edit_reasons(folder/LOG,set(NATIVE_FILES),changed)
    logs["timing"]="not_verified"
    logs["coverage_scope"]="modified files only, per-object evidence audited separately"
    return {"office":layers,"mechanism":mechanisms,"task_pass":office_ok and mechanism_ok,
            "logs":logs,"raw_evaluation":native_score}


def state_snapshot(folder, case, *, parent=None, input_files=None):
    """Bind the original bytes to the parsed business state. Never score byte equality."""
    m=read(case/"private/difficulty_manifest.json")
    oracle=read(case/"private/oracle.json")
    hashes=file_hashes(folder)
    evidence=native.read_observations(folder,oracle["bindings"])
    cells={r["evidence_id"]:r["value"] for r in evidence if r["file"]=="review.xlsx"}
    deck={part:{r["evidence_id"]:r["value"] for r in evidence if r["location"]["kind"]==part}
          for part in PARTS}
    word={r["evidence_id"]:r["value"] for r in evidence if r["file"]=="policy.docx"}
    book=load_workbook(folder/"review.xlsx",read_only=True)
    try:
        labels={s.title:[row[0] for row in s.iter_rows(min_col=1,max_col=1,values_only=True)] for s in book}
    finally:
        book.close()
    objects=native.snapshot(folder,tuple(NATIVE_FILES))
    protected={r["object"]:objects.get(r["object"]) for r in oracle["checks"] if r["group"]=="protected"}
    layers={"excel":cells,"location":labels,"intermediate":actual_accounts(folder,m),
            "word":word,"protected":protected,"geometry":ppt_shape_signature(folder/"briefing.pptx"),**deck}
    state={"parser":PARSE_VERSION,"parser_sha256":digest(Path(__file__)),
           "previous_delivery":parent,"input_files":input_files,"event_sha256":m["event_sha256"],"files":hashes,
           "parsed_from":{k:hashes[k] for k in NATIVE_FILES},
           "layers":{k:sha(v) for k,v in layers.items()},"log_sha256":hashes.get(LOG)}
    state["binding_sha256"]=sha(state)
    return state
