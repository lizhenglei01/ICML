"""Build and validate three locked approval-conflict pairs before showing tasks to agents."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import normalize_office,scoped_private_values
from chart_applicability_rebuild import structure_fault
from chart_applicability_review import assess
from chart_applicability_study import accepted_selection
from chart_scope_factorial import chart_readback, controls, counts, graph_for
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_conflict as conflict
from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_conflict_difficulty as difficulty
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native
from multifile_reconstruction.reasoning_graph_mvp.logic_first import program_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import surfaces
from research_archive import digest,read,write

SEED=271215
ARMS="ABC"
OFFICE=tuple(native.BUSINESS_FILES.values())
RULE_LABELS={"archive":"签批权限及档案附记","routing":"运营路径约定",
             "excel":"工作簿填报约定","publication":"简报发布约定"}
NAME="chart_applicability_conflict_pilot_20261216"


def rule_fragments():
    return {key:(conflict.RULES["signatures"]+" 档案附记。"+conflict.RULES["events"] if key=="archive"
                 else conflict.RULES[key]) for key in RULE_LABELS}


def render_with_alias_legend(public,*args,**options):
    native.render_original(public,*args,**options)
    workbook=load_workbook(public/"review.xlsx")
    try:
        sheet=workbook.worksheets[0]
        sheet.merge_cells("D2:E2")
        sheet["D2"]="线路别名核对"
        sheet["D3"]="LX-7316"
        sheet["E3"]="LX-7317"
        workbook.save(public/"review.xlsx")
    finally:
        workbook.close()


def render(graph,old,new,event,placement,facts,verdict,variant):
    slots,before,after,task,cells,policies,event_key=surfaces(graph,old,new,event,placement)
    slots=[slot for slot in slots if not slot.get("chart")]

    def add(node,file,label,value,*,changed=None,role="context",**options):
        slots.append({"node_id":node,"file":file,"role":role,"label":label,**options})
        before[node]=value
        after[node]=value if changed is None else changed
        if role=="policy":
            policies[node]=value

    for key,label in RULE_LABELS.items():
        area={"excel":"excel","publication":"ppt"}.get(key,"word")
        add("conflict.rule."+key,area,label,rule_fragments()[key],role="policy")
    steps=conflict.RULES["steps"] if variant!="C" else "以档案保全、签批权限、路径约定、工作簿及本次发布约定为依据。"
    add("conflict.procedure","word","跨部门工作说明",steps,role="policy")
    for file,keys in (("excel",conflict.EXCEL),("word",conflict.WORD)):
        for key,prefix in keys.items():
            for index,(identifier,values) in enumerate(facts[key].items()):
                if key=="paths":
                    values=(*identifier,values)
                    identifier="/".join(identifier)
                add(f"conflict.{key}.{index}",file,prefix+identifier,
                    " / ".join(map(str,values)),role="evidence" if file=="excel" else "policy")
    roster=graph["targets"][0]
    for view,(docket,lane) in facts["handoff"].items():
        title="发布视图 "+view
        link=docket+" / "+lane
        if variant=="A":
            match=verdict[view]
            link+=" / "+str(match.get("winner","无流转签批"))+" / "+str(match["path"] or "无执行回执")
        add("conflict.handoff."+view,"ppt",conflict.HANDOFF+view,link,chart_note=title)
        for i,entity in enumerate(graph["entities"]):
            previous=entity in old[roster]
            revised=entity in (new[roster] if verdict[view]["update"] else old[roster])
            add(f"conflict.view.{view}.{i}","ppt",title+" "+entity,previous,changed=revised,role="output",
                chart=title,category=entity,series="发布状态（1＝列入，0＝未列入）",additional_review_view=True)
    prompt=task.split("\n\n-",1)[0]+(
        "\n\n依据业务材料复核本期交付。对须修改的 Excel 记录和结果在原有单元格更新，"
        "保留表结构、公式和记录顺序。保留仍正确的内容与原生结构。提交三份原生文件并沿用原文件名。"
        "\n\n每次修改业务内容前，在工作目录的 edit_reasons.jsonl 追加一行 JSON，"
        "填写 file、location、before、after、source、reason 六个非空字符串，记录所依据的具体文件和位置。\n")
    return slots,before,after,prompt,cells,policies,event_key


def read_facts(public):
    facts={key:{} for key in (*conflict.EXCEL,*conflict.WORD,"handoff")}
    rules={}
    hints={}
    def parse(title,value,groups):
        for key,prefix in groups.items():
            if not title.startswith(prefix):
                continue
            label=title.removeprefix(prefix)
            fields=value.split(" / ")
            if key=="paths":
                docket,lane,receipt=fields
                assert label==f"{docket}/{lane}"
                label=(docket,lane)
                stored=receipt
            else:
                for i in {"estimates":(2,3),"checks":(1,),"signatures":(3,5),"events":(3,)}[key]:
                    fields[i]=int(fields[i])
                stored=tuple(fields)
            assert label not in facts[key]
            facts[key][label]=stored
    book=load_workbook(public/"review.xlsx",read_only=True)
    try:
        for sheet in book:
            for label,value in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
                if isinstance(label,str) and isinstance(value,str):
                    parse(label,value,conflict.EXCEL)
                    if label==RULE_LABELS["excel"]:
                        rules[label]=value
    finally:
        book.close()
    for paragraph in Document(public/"policy.docx").paragraphs:
        label,sep,value=paragraph.text.partition(native.TEXT_SEPARATOR)
        if sep:
            parse(label,value,conflict.WORD)
            if label in RULE_LABELS.values() or label=="跨部门工作说明":
                rules[label]=value
    for slide in Presentation(public/"briefing.pptx").slides:
        for shape in slide.shapes:
            if shape.has_table:
                for row in shape.table.rows:
                    if len(row.cells)==2 and row.cells[0].text==RULE_LABELS["publication"]:
                        rules[row.cells[0].text]=row.cells[1].text
            if shape.has_text_frame:
                label,sep,value=shape.text.partition(native.TEXT_SEPARATOR)
                if label.startswith(conflict.HANDOFF):
                    view=label.removeprefix(conflict.HANDOFF)
                    fields=value.split(" / ")
                    facts["handoff"][view]=tuple(fields[:2])
                    if len(fields)==4:
                        hints[view]=tuple(fields[2:])
                if label==RULE_LABELS["publication"]:
                    rules[label]=value
    return facts,rules,hints


def build_group(root,library,plan):
    group=plan["group"]
    graph,where=graph_for(library,group-1)
    assert where["sha256"]==plan["graph_source"]["sha256"]
    selection,placement,minimum=accepted_selection(graph,plan["seed"])
    old,new,event,_=selection
    true_old,true_new=old[graph["targets"][0]],new[graph["targets"][0]]
    target=plan["difficulty_config"]
    facts,verdict,probes,witness,rejected,chosen_seed,metrics,fixed,numbering=difficulty.selection(plan["conflict_seed"],target)
    required=conflict.chosen(verdict)
    gradeable={}
    layout=None
    for arm,uid in plan["ids"].items():
        case=root/"tasks"/uid
        details=program_office.build_case(case,graph,plan["seed"],selection=selection,minimum_files=minimum,ppt_size="xlong",
            renderer=render_with_alias_legend,
            render_surfaces=lambda *args:render(*args,placement,facts,verdict,arm))
        public,private=case/"public",case/"private"
        for name in OFFICE:
            normalize_office(public/name)
        legend=load_workbook(public/"review.xlsx")
        try:
            sheet=legend.worksheets[0]
            assert "D2:E2" in sheet.merged_cells and (sheet["D3"].value,sheet["E3"].value)==("LX-7316","LX-7317")
        finally:
            legend.close()
        observed,rules,hints=read_facts(public)
        assert observed==facts
        for key,label in RULE_LABELS.items():
            assert rules[label]==rule_fragments()[key]
        assert (rules["跨部门工作说明"]==conflict.RULES["steps"])==(arm!="C")
        assert len(hints)==(12 if arm=="A" else 0)
        if arm=="A":
            assert hints=={v:(row.get("winner","无流转签批"),row["path"] or "无执行回执") for v,row in verdict.items()}
        assert set(conflict.independent(observed,2))==required==conflict.chosen(conflict.replay(observed,2))
        approval_order={key:i for i,key in enumerate(observed["signatures"])}
        receipt_order={key:i for i,key in enumerate(observed["estimates"])}
        approval_key={v:row.get("winner",next(iter(row["histories"]))) for v,row in verdict.items()}
        receipt_key={v:row["path"] or observed["paths"][
            observed["signatures"][approval_key[v]][-1],observed["handoff"][v][1]] for v,row in verdict.items()}
        audit=audit_public(public,required,list(observed["handoff"]),{
            "approval_order":sorted(verdict,key=lambda v:approval_order[approval_key[v]]),
            "credential_order":sorted(verdict,key=lambda v:receipt_order[receipt_key[v]]),
        },forbidden_values=scoped_private_values(plan))
        assert audit["pass"],audit
        assert all(target["conflict_density"][0]<=n<=target["conflict_density"][1] for n in metrics["candidate_counts"].values())
        assert metrics["competing_views"]>=target["competition_views_min"]
        assert all(target["alias_collision_rate"][0]<=n<=target["alias_collision_rate"][1] for n in metrics["near_candidates_per_view"].values())
        assert metrics["two_hop_protected"]>=target["two_hop_protected_min"]
        assert target["restore_event_count"][0]<=metrics["restore_event_count"]<=target["restore_event_count"][1]
        assert metrics["evidence_cross_file_ratio"]>=target["evidence_cross_file_ratio"]
        assert target["policy_fragment_count"]==len(RULE_LABELS)
        assert set(witness)=={"handoff","approval","withdrawal","period","basis","threshold"}
        fragment_omissions={"archive":"wrong_lane","routing":"ignore_cost","excel":"ignore_review",
                            "publication":"omit_publication_window"}
        assert all(set(probes[error])!=required for error in fragment_omissions.values())
        chains={v:[f"PPT/{v}",f"Word/{verdict[v]['winner']}",
                   'Excel/'+"/".join(verdict[v]["proof_steps"]["route"]),f"Excel/{verdict[v]['path']}"] for v in required}
        assert all(len(path)-1>=target["inference_hops"] for path in chains.values())
        oracle=read(private/"oracle.json")
        bindings=[(r["file"],r["node_id"],r["location"]) for r in oracle["bindings"]]
        if layout is None:
            layout=bindings
        assert bindings==layout
        before=chart_readback(public,oracle)
        after=chart_readback(private/"reference",oracle)
        initial={v:int(v in true_old) for v in graph["entities"]}
        current={v:int(v in true_new) for v in graph["entities"]}
        charts={}
        for view,state in verdict.items():
            want=current if view in required else initial
            assert all(v==initial for v in before[view].values())
            assert all(v==want for v in after[view].values())
            charts[view]={"required":view in required,"expected":want,"before":initial,"evidence_chain":state}
        failures=controls(case,oracle,charts,true_old,true_new)
        broken,excel=structure_fault(case,oracle,public)
        assert not broken["pass"] and excel["excel_values_correct"] and not excel["all_in_place"]
        manifest={"case":uid,"variant":arm,"group":group,"actual_parameters":plan,"event":event,
            "difficulty_config":target,"difficulty_actual":dict(metrics,policy_fragment_count=len(RULE_LABELS),
                rule_visibility=target["rule_visibility"] if arm=="C" else "explicit_sequence",
                required_evidence_chains=chains,fragment_omission_probes=fragment_omissions,
                restore_modes=["effective","pending","restore"],inference_hops=1 if arm=="A" else 3),
            "conflict_seed":chosen_seed,"rejected_conflict_attempts":rejected,"required":sorted(required),
            "protected":sorted(set(verdict)-required),"charts":charts,"masked_evidence_witnesses":witness,
            "shortcut_audit":{"fixed_version_assumptions":fixed,"conditional_omissions":probes,
                              "numbering":numbering,"public_ooxml":audit},
            "public_sha256":{name:digest(public/name) for name in ("instruction.md",*OFFICE)},
            "oracle_sha256":digest(private/"oracle.json"),"graph_sha256":digest(private/"graph.json"),
            "truth_sha256":digest(private/"truth.json"),"operator_sequence":details["operator_sequence"],**counts(graph)}
        write(private/"difficulty_manifest.json",manifest)
        receipts={}
        for label in ("reference","one_required_chart_stale","one_protected_chart_modified","excel_row_shift"):
            folder=private/"reference" if label=="reference" else private/"controls"/label
            evaluation=assess(folder,case)
            write(private/f"{label}_layered_evaluation.json",evaluation)
            assert evaluation["whole_pass"]==(label=="reference"),evaluation
            if label=="one_required_chart_stale":
                assert evaluation["scope_or_sync_undetermined"]==[failures[label]["chart"]]
            elif label=="one_protected_chart_modified":
                assert evaluation["protected_edit"]==[failures[label]["chart"]]
            elif label=="excel_row_shift":
                assert evaluation["structure_side_effect"] and evaluation["excel"]["excel_values_correct"]
            receipts[label]=evaluation["whole_pass"]
        gradeable[uid]={k:manifest[k] for k in ("case","variant","group","public_sha256","oracle_sha256",
                        "graph_sha256","truth_sha256","required","protected")}
        gradeable[uid].update({"manifest_sha256":digest(private/"difficulty_manifest.json"),"control_expected_outcomes":receipts})
    assert len({(m["truth_sha256"],m["public_sha256"]["instruction.md"]) for m in gradeable.values()})==1
    write(root/"groups"/f"{group:02}.json",gradeable)
    print("ACCEPTED",group,graph["title"],"seed",chosen_seed,"prior candidates rejected",len(rejected),flush=True)
    return gradeable


def main(original,root,library):
    root.mkdir(parents=True,exist_ok=False)
    earlier=read(original/"protocol.json")["frozen_groups"]
    ids=Random(SEED).sample(range(10000,99999),9)
    plans=[{**plan,"conflict_seed":SEED+101*i,"difficulty_config":difficulty.CONFIG,
            "ids":dict(zip(ARMS,[f"case-{i}" for i in ids[i*3:i*3+3]]))}
           for i,plan in enumerate(earlier[:3])]
    write(root/"protocol.json",{"run_id":NAME,"frozen_groups":plans,"blind_pilot_group":1,
        "registered_sample":9,"initial_model_calls":3,"blanket_expansion_authorized":False,"complete_locked_small_batch":True,
        "difficulty_config":difficulty.CONFIG,"scale_min_distinct_verified_scope_error_groups":2,
        "release_rule":"Run one triplet to verify delivery and grading, then the six already frozen tasks. Expand only after verified scope errors in two distinct base cases.",
        "contrast":{"AB":"same procedure and materials; A provides reconstructed winning-path snapshot",
                    "BC":"same materials/graph; B gives an explicit procedure, C has distributed normative clauses only"},
        "prior_metadata_fixed_run":original.name,"known_budget":{"model":"gpt-6.2-sol","effort":"medium","wall_seconds":2400}})
    with ProcessPoolExecutor(max_workers=3) as pool:
        pending=[pool.submit(build_group,root,library,plan) for plan in plans]
        cases={uid:row for job in pending for uid,row in job.result().items()}
    assert len(cases)==9 and len({r["graph_sha256"] for r in cases.values()})==3
    write(root/"acceptance.json",{"passed":True,"constructed":9,"families":3,"cases":cases,
          "reference_passed":9,"diagnostic_faults_caught":27,"model_calls_before_freeze":0})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("library",type=Path)
    args=parser.parse_args()
    main(args.previous.resolve(),args.output.resolve(),args.library.resolve())
