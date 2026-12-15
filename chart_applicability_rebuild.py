"""Build and gate small paired Office cases. This module has no model entry point."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import shutil
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from chart_applicability_leak_audit import audit_public, identifier_guard, version_guard
from chart_applicability_run import audit_excel
from chart_applicability_study import accepted_selection
from chart_scope_factorial import chart_readback, controls, counts, graph_for
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_scope_v2 as scope
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_office import build_approval_scope_case
from research_archive import digest, read, write

ARMS="ABC"
OFFICE=tuple(native.BUSINESS_FILES.values())
ASSIGNMENTS=("authority_first","time_first","authority_first","time_first")
SEED_ATTEMPTS=20


def insert(table, key, value):
    assert key not in table, key
    table[key]=value


def read_office(directory):
    """Parse the actual public hypothesis without using grading bindings."""
    evidence={key:{} for key in ("route","receipt","gate","approval","withdraw","handoff")}
    book=load_workbook(directory/"review.xlsx",read_only=True)
    try:
        for sheet in book:
            for label,value in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
                if not isinstance(label,str):
                    continue
                for name,prefix in scope.FIELDS["xlsx"].items():
                    if label.startswith(prefix):
                        key=label.removeprefix(prefix)
                        fields=value.split(" / ")
                        if name=="route":
                            assert key==" / ".join(fields[:2])
                            insert(evidence[name],tuple(fields[:2]),fields[2])
                        elif name=="receipt":
                            insert(evidence[name],key,(fields[0],fields[1],int(fields[2])))
                        else:
                            insert(evidence[name],key,value)
    finally:
        book.close()
    for paragraph in Document(directory/"policy.docx").paragraphs:
        label,separator,value=paragraph.text.partition(native.TEXT_SEPARATOR)
        if label==scope.POLICY:
            evidence["window"],evidence["priority"]=scope.parse_policy(value)
        for name,prefix in scope.FIELDS["word"].items():
            if label.startswith(prefix):
                assert separator
                row=value.split(" / ")
                row[3]=int(row[3])
                if name=="approval":
                    row[5]=int(row[5])
                insert(evidence[name],label.removeprefix(prefix),tuple(row))
    for slide in Presentation(directory/"briefing.pptx").slides:
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            label,separator,value=shape.text.partition(native.TEXT_SEPARATOR)
            prefix=scope.FIELDS["ppt"]["handoff"]
            if label.startswith(prefix):
                assert separator and shape.has_text_frame
                row=value.split(" / ")
                pair=tuple(row) if len(row)==4 else (row[0],row[1],None,None)
                insert(evidence["handoff"],label.removeprefix(prefix),pair)
    assert [len(evidence[key]) for key in ("route","receipt","gate","approval","withdraw","handoff")]==[96,96,24,60,24,12]
    return evidence


def normalize_zip(path):
    temporary=path.with_suffix(".normalized")
    with ZipFile(path) as source,ZipFile(temporary,"w",compression=ZIP_DEFLATED) as target:
        for member in source.infolist():
            info=ZipInfo(member.filename,(2020,1,1,0,0,0))
            info.compress_type=member.compress_type
            info.external_attr=member.external_attr
            target.writestr(info,source.read(member))
    temporary.replace(path)


def preregistration(root, library, seed):
    root.mkdir(parents=True,exist_ok=True)
    rng=Random(seed)
    opaque=rng.sample(range(1000,9999),12)
    plans=[]
    for idx,(policy,versions) in enumerate(zip(ASSIGNMENTS,scope.version_plans(seed),strict=True)):
        graph,source=graph_for(library,idx)
        candidates=[seed+idx*53+attempt for attempt in range(SEED_ATTEMPTS)]
        rejected=[]
        for seeds in candidates:
            try:
                selection,layout,minimum=accepted_selection(graph,seeds)
                break
            except ValueError as error:
                rejected.append({"seed":seeds,"reason":str(error)})
        else:
            raise ValueError(f"{graph['title']}: {rejected}")
        source_values={key:{"old":selection[0][key],"revised":selection[1][key]} for key in graph["objects"]}
        plans.append({"group":idx+1,"graph_title":graph["title"],"seed":seeds,"precedence":policy,"winning_versions":versions,
                      "event":selection[2],"source_layout":layout,"minimum_evidence_files":minimum,
                      "source_sha256":sha256(json.dumps(source_values,sort_keys=True).encode()).hexdigest(),
                      "graph_source":source,"data_seed_candidates":candidates,"rejected_data_seeds":rejected,
                      "ids":dict(zip(ARMS,[f"case-{i}" for i in opaque[idx*3:idx*3+3]],strict=True))})
    protocol={
        "frozen_groups":plans,"candidate_views":12,"required_views":4,"changed_roster_members":2,
        "commit_base":"192d65e793657fd9a05deb703caa62f30b0fb079","gate":"human review required before any model calls",
        "registered_expansion_policy":"At least two different base tasks with verified scope error caused by stale or wrong evidence",
        "version_budget_per_base_view":{"eligible_versions":["R01","R02","R03","R04"],"min_per_version":8,"max_per_version":16},
        "numbering_probes":"No adjacent docket; at most 1 known legacy formula match and at most 3 affine collinear pairs per task",
        "scope_probes":["key hidden","approval route hidden","withdrawal check hidden","period hidden","basis hidden","threshold hidden"],
    }
    path=root/"protocol.json"
    if path.exists():
        assert read(path)==protocol
    else:
        write(path,protocol)
    return plans


def structure_fault(package, oracle, public):
    reference=package/"private/reference"
    fault=package/"private/controls/excel_row_shift"
    shutil.copytree(reference,fault)
    target=fault/"review.xlsx"
    workbook=load_workbook(target)
    binding=next(row for row in oracle["bindings"] if row["file"]=="review.xlsx" and row["role"]=="output")
    sheet=workbook[binding["location"]["sheet"]]
    row=sheet[binding["location"]["cell"]].row
    sheet.insert_rows(row)
    sheet.cell(row,1,"重复测试记录")
    sheet.cell(row,2,1)
    workbook.save(target)
    scored=native.grade(fault,oracle)
    excel=audit_excel(target,public/"review.xlsx",oracle)
    assert not scored["pass"] and not excel["all_in_place"] and excel["excel_values_correct"] and excel["structure"]
    return scored,excel


def audit_scope(data,variant,expected,original,proof):
    assert original==data
    actual=scope.resolve(original,variant,2)
    assert scope.selected(actual)==scope.independent_scope(original,variant,2)==set(proof)
    assert {key:row["reasons"] for key,row in actual.items()}==expected
    evidence=scope.masked_alternatives(original,variant,2)
    assert set(evidence)==({"handoff"} if variant=="A" else
                           {"handoff","approval","withdrawal","period","basis","threshold"})
    chosen=[(row["docket"],row["receipt"]) for row in actual.values()]
    numbering=identifier_guard(chosen)
    assert numbering["pass"],numbering
    fixed_outcomes={version:sorted(scope.selected(scope.resolve(original,"B",2,fixed_version=version)))
                    for version in scope.VERSIONS}
    conditional={rule:sorted(scope.selected(scope.resolve(original,"B",2,omit=(rule,))))
                 for rule in scope.REASONS}
    assert all(set(candidate)!=set(proof) for candidate in conditional.values())
    assert all(len(row["proof_steps"])>=5 for row in actual.values())
    assert any(len(row["reasons"])>=2 for row in actual.values())
    return actual,evidence,numbering,fixed_outcomes,conditional


def build_group(root,library,plan):
    group,seed=plan["group"],plan["seed"]
    graph,source=graph_for(library,group-1)
    assert source["sha256"]==plan["graph_source"]["sha256"]
    selection,placement,minimum=accepted_selection(graph,seed)
    old,new,event,_=selection
    source_values={key:{"old":old[key],"revised":new[key]} for key in graph["objects"]}
    assert sha256(json.dumps(source_values,sort_keys=True).encode()).hexdigest()==plan["source_sha256"]
    assert (event,placement,minimum)==(plan["event"],plan["source_layout"],plan["minimum_evidence_files"])
    roster=graph["targets"][0]
    expected_scope=None
    pair_layout=None
    output={}
    for variant,opaque in plan["ids"].items():
        data, expected=scope.generate(seed,variant,plan["precedence"],plan["winning_versions"],2)
        proposed=scope.resolve(data,variant,2)
        verify=scope.selected(proposed)
        assert verify=={view for view,reasons in expected.items() if not reasons} and len(verify)==4
        if expected_scope is None:
            expected_scope=verify
        assert verify==expected_scope
        path=root/"tasks"/opaque
        info=build_approval_scope_case(path,graph,selection,placement,minimum,data,variant,proposed)
        public,private=path/"public",path/"private"
        for filename in OFFICE:
            normalize_zip(public/filename)
        original=read_office(public)
        actual,witness,numbering,fixed,conditional=audit_scope(data,variant,expected,original,verify)
        rank=sorted(actual, key=lambda view:list(original["approval"]).index(actual[view]["approval"]))
        prev_receipts=sorted(actual, key=lambda view:list(original["receipt"]).index(actual[view]["receipt"]))
        package_surface=audit_public(public,verify,list(original["handoff"]),
                                    {"approval_order":rank,"credential_order":prev_receipts})
        assert package_surface["pass"],package_surface
        oracle=read(private/"oracle.json")
        unchanged=chart_readback(public,oracle)
        reference=chart_readback(private/"reference",oracle)
        reference_grade=native.grade(private/"reference",oracle)
        assert reference_grade["pass"]
        write(private/"reference_evaluation.json",reference_grade)
        initial={v:int(v in old[roster]) for v in graph["entities"]}
        current={v:int(v in new[roster]) for v in graph["entities"]}
        charts={}
        for key,v in actual.items():
            applied=current if v["update"] else initial
            assert len(unchanged[key])==len(reference[key])==3
            assert all(values==initial for values in unchanged[key].values())
            assert all(values==applied for values in reference[key].values())
            charts[key]={"required":v["update"],"before":initial,"expected":applied,"evidence_chain":v}
        layout=[(r["file"],r["node_id"],r["location"]) for r in oracle["bindings"]]
        if pair_layout is None:
            pair_layout=layout
        assert pair_layout==layout
        reports=controls(path,oracle,charts,old[roster],new[roster])
        for key in reports:
            score=native.grade(private/"controls"/key,oracle)
            assert not score["pass"]
            write(private/f"{key}_evaluation.json",score)
        fault,excel=structure_fault(path,oracle,public)
        write(private/"excel_row_shift_evaluation.json",fault)
        write(private/"excel_row_shift_business_vs_structure.json",excel)
        meta={"case":opaque,"variant":variant,"group":group,"passed":True,"event":event,**counts(graph),
              "operator_sequence":info["operator_sequence"],"sqlite_nodes_checked":info["sqlite_nodes_checked"],
              "proof_minimum_files":info["minimum_files"],"same_chart_initial_data":True,"views":12,"required_charts":4,
              "required":sorted(verify),"protected":sorted(set(actual)-verify),"charts":charts,"actual_parameters":plan,
              "graph_sha256":digest(private/"graph.json"),"truth_sha256":digest(private/"truth.json"),
              "oracle_sha256":digest(private/"oracle.json"),"public_sha256":{f:digest(public/f) for f in (*OFFICE,"instruction.md")},
              "unique_solution":sorted(verify),"masked_evidence_witnesses":witness,"shortcut_audit":{
                  "numbering":numbering,"fixed_version_assumptions":fixed,"conditional_omissions":conditional,"public_ooxml":package_surface},
              "native_fault_checks":dict(reports,reference={"passed":True},
                                         excel_row_shift={"caught":True,"business_value_retained":excel["excel_values_correct"],
                                                          "all_in_place":excel["all_in_place"]})}
        write(private/"difficulty_manifest.json",meta)
        output[opaque]={k:v for k,v in meta.items() if k not in ("charts","masked_evidence_witnesses")}
    assert len({(x["graph_sha256"],x["truth_sha256"],x["public_sha256"]["instruction.md"]) for x in output.values()})==1
    write(root/"groups"/f"{group:02}.json",output)
    print("ACCEPTED",group,graph["title"], plan["precedence"],list(output),flush=True)
    return output


def main(root,library,stage,seed):
    protocol_path=root/"protocol.json"
    if protocol_path.exists():
        plans=read(protocol_path)["frozen_groups"]
        if seed is not None and seed!=plans[0]["data_seed_candidates"][0]:
            raise ValueError("Cannot change the registered seed for this output directory")
    elif seed is not None and stage=="pilot":
        plans=preregistration(root,library,seed)
    else:
        raise ValueError("Provide --seed to register the pilot before building any remaining groups")
    if stage=="pilot":
        build_group(root,library,plans[0])
        return
    first=read(root/"groups/01.json")
    with ProcessPoolExecutor(max_workers=3) as pool:
        remaining=[pool.submit(build_group,root,library,plan) for plan in plans[1:]]
        cases=first|{case:row for future in remaining for case,row in future.result().items()}
    assert len(cases)==12 and len({row["graph_sha256"] for row in cases.values()})==4
    assert len({tuple(row["operator_sequence"]) for row in cases.values()})==4
    c=[read(root/"tasks"/case/"private/difficulty_manifest.json") for case,row in cases.items() if row["variant"]=="C"]
    version=version_guard([row["evidence_chain"]["winner"] for m in c for row in m["charts"].values()])
    assert version["pass"],version
    counts_by_reason=Counter(reason for m in c for row in m["charts"].values() for reason in row["evidence_chain"]["reasons"])
    assert len(set(counts_by_reason.values()))>1
    overlaps=sum(len(row["evidence_chain"]["reasons"])>1 for m in c for row in m["charts"].values())
    assert overlaps>=8,overlaps
    fixed={v:sum(set(m["shortcut_audit"]["fixed_version_assumptions"][v])!=set(m["required"]) for m in c) for v in scope.VERSIONS}
    assert all(n>=3 for n in fixed.values()),fixed
    report={"passed":True,"constructed":len(cases),"graphs":4,"version_distribution_at_base_view_unit":version,
            "protection_reasons_with_overlaps_in_c":dict(counts_by_reason),"c_views_with_multiple_protection_reasons":overlaps,
            "fixed_version_fails_by_group":fixed,"unique_scopes":len(cases),
            "native_fault_controls_pass":len(cases)*4,
            "c_legacy_linear_matches":sum(m["shortcut_audit"]["numbering"]["legacy_formula_matches"] for m in c),
            "candidate_views":12,"required_charts":4,"model_attempts":0,"cases":cases}
    write(root/"acceptance.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="cases"},ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("pilot","remaining"))
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--library",type=Path,required=True)
    parser.add_argument("--seed",type=int,help="Private seed for a new pilot output directory")
    cli=parser.parse_args()
    main(cli.out.resolve(),cli.library.resolve(),cli.phase,cli.seed)
