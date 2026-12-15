"""Reproduce the rejected old date metadata and prove the patch preserved business assets."""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import (
    CORE_PART, DATE_TAGS, EMBEDDED_OFFICE, FIXED_DATES, normalized_office_bytes, scoped_private_values, xml_root,
)
from chart_applicability_rebuild import read_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_scope_v2 as scope
from research_archive import digest, read, write


def core_without_dates(content):
    root=xml_root(content)
    for tag in DATE_TAGS.values():
        for child in root.findall(tag):
            root.remove(child)
    return etree.tostring(root,method="c14n")


def changed_ooxml_parts(before, after):
    changed=[]
    with ZipFile(BytesIO(before)) as original, ZipFile(BytesIO(after)) as revised:
        assert original.namelist()==revised.namelist()
        for name in original.namelist():
            old_part=original.read(name)
            new_part=revised.read(name)
            if old_part==new_part:
                continue
            if name==CORE_PART:
                assert core_without_dates(old_part)==core_without_dates(new_part), name
                changed.append(name)
            else:
                assert EMBEDDED_OFFICE.fullmatch(name), name
                changed.extend(f"{name}/{path}" for path in changed_ooxml_parts(old_part,new_part))
    return changed


def replay_surface(directory,manifest):
    original=read_office(directory)
    verdict=scope.resolve(original,manifest["variant"],2)
    assert scope.selected(verdict)==set(manifest["required"])
    approval_rank={key:i for i,key in enumerate(original["approval"])}
    receipt_rank={key:i for i,key in enumerate(original["receipt"])}
    return audit_public(directory,set(manifest["required"]),list(original["handoff"]),{
        "approval_order":sorted(verdict,key=lambda view:approval_rank[verdict[view]["approval"]]),
        "credential_order":sorted(verdict,key=lambda view:receipt_rank[verdict[view]["receipt"]]),
    },forbidden_values=scoped_private_values(manifest["actual_parameters"]))


def compare_runs(original_run,revised_run):
    old=read(original_run/"acceptance.json")
    new=read(revised_run/"acceptance.json")
    assert old["cases"].keys()==new["cases"].keys() and len(new["cases"])==12
    assert digest(original_run/"protocol.json")==digest(revised_run/"protocol.json")
    per_case={}
    olds=[]
    for uid,entry in new["cases"].items():
        earlier=original_run/"tasks"/uid
        latest=revised_run/"tasks"/uid
        previous_manifest=read(earlier/"private/difficulty_manifest.json")
        revised_manifest=read(latest/"private/difficulty_manifest.json")
        for field in ("actual_parameters","charts","required","protected","masked_evidence_witnesses","unique_solution"):
            assert previous_manifest[field]==revised_manifest[field], (uid,field)
        old_audit=replay_surface(earlier/"public",previous_manifest)
        new_audit=replay_surface(latest/"public",revised_manifest)
        assert not old_audit["pass"] and not old_audit["fixed_metadata_pass"]
        assert new_audit["pass"] and new_audit["private_boundary_pass"]
        olds.append(old_audit["metadata"]["review.xlsx"]["document_dates"]["modified"])
        files={}
        for filename,final_sha in entry["public_sha256"].items():
            a=earlier/"public"/filename
            b=latest/"public"/filename
            assert old["cases"][uid]["public_sha256"][filename]==digest(a) and final_sha==digest(b)
            if filename=="instruction.md":
                assert a.read_bytes()==b.read_bytes()
                parts=[]
            else:
                parts=changed_ooxml_parts(a.read_bytes(),b.read_bytes())
                assert parts and normalized_office_bytes(a.read_bytes())==b.read_bytes()
            files[filename]={"original_sha256":digest(a),"revised_sha256":digest(b),"changed_xml_parts":parts}
        identical={}
        for filename in ("graph.json","truth.json","oracle.json","visibility.json","source_cell_map.json"):
            a=earlier/"private"/filename
            b=latest/"private"/filename
            assert digest(a)==digest(b), (uid,filename)
            identical[filename]=digest(b)
        per_case[uid]={"group":revised_manifest["group"],"variant":revised_manifest["variant"],
            "prior_rejected_by_metadata_gate":True,"revised_passed_public_audit":True,
            "private_boundary_pass":new_audit["private_boundary_pass"],
            "old_xlsx_document_dates":old_audit["metadata"]["review.xlsx"]["document_dates"],
            "new_document_dates":{name:row["document_dates"] for name,row in new_audit["metadata"].items()},
            "files":files,"unchanged_private_business_fingerprints":identical}
    assert len(set(olds))>1
    layered=read(revised_run/"layered_controls.json")
    assert layered.keys()==new["cases"].keys()
    reference=sum(case["reference"]["whole_pass"] for case in layered.values())
    faults={label:sum(not case[label]["whole_pass"] for case in layered.values()) for label in
            ("one_required_chart_stale","one_protected_chart_modified","excel_row_shift")}
    assert reference==12 and set(faults.values())=={12}
    return {"pass":True,"model_calls":0,"blind_dispatch_authorized":False,"metadata_policy":FIXED_DATES,
            "prior_rejected":12,"revised_accepted":12,"public_office_files_checked":36,
            "public_prompt_files_unchanged":12,"private_boundary_passed":12,"reference_passed":reference,
            "diagnostic_faults_rejected":faults,"cases":per_case}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_run",type=Path)
    parser.add_argument("revised_run",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=compare_runs(args.original_run,args.revised_run)
    write(args.output,result)
    print({key:value for key,value in result.items() if key!="cases"})
