"""Build three mechanism-specific Office cases on one frozen graph."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

import chart_approval_diagnostic_logic as logic
from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import normalize_office
from chart_applicability_rebuild import structure_fault
from chart_applicability_review import assess
from chart_applicability_study import accepted_selection
from chart_scope_factorial import chart_readback, controls, graph_for
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native,program_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.unified_office import surfaces
from research_archive import digest,read,write

RUN="chart_approval_diagnostic_build_20261216"
SEED=831207
LINK="发布责任登记 "
ROUTE="发布路径回执 "
STATE="当期可用复核工时 "
ARCHIVE="原留档余额 "
OFFICE=tuple(native.BUSINESS_FILES.values())
CONSOLE="签发控制台状态"


def slots_for(graph,old,new,event,placement,kind,facts,truth):
    slots,before,after,task,cells,policies,event_key=surfaces(graph,old,new,event,placement)
    slots=[row for row in slots if not row.get("chart")]

    def add(key,file,label,data,*,revised=None,role="context",**options):
        slots.append({"node_id":key,"file":file,"role":role,"label":label,**options})
        before[key]=data
        after[key]=data if revised is None else revised
        if role=="policy":
            policies[key]=data
    add("diag.policy","word","签发与复核条款",logic.POLICIES[kind][0],role="policy")
    add("diag.scope","ppt","本期发布口径",logic.POLICIES[kind][1]+
        " 名单按对象名称 Unicode 顺序，以英文逗号和空格分隔。",role="policy")
    for field,(file,prefix) in logic.SECTIONS.items():
        for i,(name,values) in enumerate(facts[field].items()):
            add(f"diag.{field}.{i}",file,prefix+name," / ".join(map(str,values)),role="policy" if file=="word" else "evidence")
    if kind=="path":
        for key in facts["routes"]:
            add("diag.route."+key,"excel",ROUTE+key,"待登记",
                revised="启用" if key==truth["path"] else "待登记",role="output")
    if kind=="state":
        for owner,value in truth["intermediate"].items():
            previous=value-sum(facts["entries"][k][2] for k in truth["applied"][owner] if facts["entries"][k][1]=="释放")
            add("diag.archived."+owner,"excel",ARCHIVE+owner,previous,role="context")
            add("diag.state."+owner,"excel",STATE+owner,previous,revised=value,role="output")
    roster=graph["targets"][0]
    required=set(truth["required"])
    for view,owner in facts["links"].items():
        title="发布视图 "+view
        add("diag.link."+view,"ppt",LINK+view,owner,chart_note=title)
        for i,entity in enumerate(graph["entities"]):
            add(f"diag.chart.{view}.{i}","ppt",title+" "+entity,entity in old[roster],
                revised=entity in (new[roster] if view in required else old[roster]),role="output",
                chart=title,category=entity,series="发布状态（1＝列入，0＝未列入）",additional_review_view=True)
    prompt,_,_=task.partition("\n\n-")
    prompt+="\n\n依据签发与复核材料完成本期更正和交付。保留未受影响的视图、既有 Excel 公式和文件结构。"
    if kind=="path":
        prompt+="在原工作簿的发布控制台启用本次承办路径。"
    if kind=="state":
        prompt+="更新工作簿现有的当期可用复核工时行，保留原留档余额。"
    prompt+=("沿用三个原生文件名。\n\n每次修改前，在工作目录的 edit_reasons.jsonl 追加一行 JSON，"
             "以 file、location、before、after、source、reason 六个非空字段记录理由和依据。\n")
    return slots,before,after,prompt,cells,policies,event_key


def render_path(public,*args,**kwargs):
    native.render_original(public,*args,**kwargs)
    file=public/"review.xlsx"
    workbook=load_workbook(file)
    try:
        keys=[(sheet.title,cell.row) for sheet in workbook for cells in sheet.iter_rows(min_col=1,max_col=1)
              for cell in cells if isinstance(cell.value,str) and cell.value.startswith(ROUTE)]
        assert len(keys)==2 and keys[0][0]==keys[1][0]
        sheet=workbook[keys[0][0]]
        sheet["D1"]=CONSOLE
        sheet["D2"]=f'=IF(OR(B{keys[0][1]}="启用",B{keys[1][1]}="启用"),"已发布","待发布")'
        workbook.save(file)
    finally:
        workbook.close()


def office_facts(public):
    facts={"links":{},**{key:{} for key in logic.SECTIONS}}
    rules={}
    def parse(label,value,file):
        for key,(where,prefix) in logic.SECTIONS.items():
            if where!=file or not label.startswith(prefix):
                continue
            tag=label.removeprefix(prefix)
            fields=value.split(" / ")
            indexes={"releases":(1,),"routes":(2,3),"capacity":(0,),"entries":(2,3),"approval":(1,)}
            for i in indexes.get(key,()):
                fields[i]=int(fields[i])
            assert tag not in facts[key]
            facts[key][tag]=tuple(fields)
    workbook=load_workbook(public/"review.xlsx",read_only=True)
    try:
        for sheet in workbook:
            for label,value in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
                if isinstance(label,str) and isinstance(value,str):
                    parse(label,value,"excel")
    finally:
        workbook.close()
    for para in Document(public/"policy.docx").paragraphs:
        label,separator,value=para.text.partition(native.TEXT_SEPARATOR)
        if separator:
            parse(label,value,"word")
        if label=="签发与复核条款":
            rules[label]=value
    for slide in Presentation(public/"briefing.pptx").slides:
        for shape in slide.shapes:
            if shape.has_table:
                for row in shape.table.rows:
                    if len(row.cells)==2 and row.cells[0].text=="本期发布口径":
                        rules["本期发布口径"]=row.cells[1].text
            if shape.has_text_frame:
                label,dash,value=shape.text.partition(native.TEXT_SEPARATOR)
                if dash and label.startswith(LINK):
                    key=label.removeprefix(LINK)
                    assert key not in facts["links"]
                    facts["links"][key]=value
    return facts,rules


def get_contract(oracle,kind,truth):
    rows=[]
    prefixes={"path":"diag.route.","state":"diag.state."}
    if kind in prefixes:
        for item in oracle["bindings"]:
            if not item["node_id"].startswith(prefixes[kind]):
                continue
            key=item["node_id"].removeprefix(prefixes[kind])
            expected=("启用" if key==truth["path"] else "待登记") if kind=="path" else truth["intermediate"][key]
            rows.append({"key":key,"label":item["label"],"location":item["location"],"expected":expected})
    if kind=="path":
        return {"kind":kind,"cells":rows,"console":{"sheet":rows[0]["location"]["sheet"],"cell":"D2",
                "expected_value":"已发布"}}
    return {"kind":kind,"cells":rows}


def calc_console(workbook,contract):
    with TemporaryDirectory(prefix="approval-two-paths-") as temp:
        root=Path(temp)
        result=root/"result"
        result.mkdir()
        cmd=["libreoffice",f"-env:UserInstallation={(root/'profile').as_uri()}","--headless",
             "--convert-to","xlsx","--outdir",str(result),str(workbook.resolve())]
        process=subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=55)
        book=load_workbook(result/workbook.name,read_only=True,data_only=True)
        try:
            return {"value":book[contract["console"]["sheet"]][contract["console"]["cell"]].value,
                    "converter_output":process.stdout.strip()}
        finally:
            book.close()


def special_control(case,kind,truth,witness,oracle,manifest,old_roster,new_roster):
    private=case/"private"
    where=private/"controls"/"mechanism_error"
    desired=next(v for v in truth["required"] if v not in witness["alternative"]["required"]) if kind!="path" else None
    readings={x["node_id"]:x["after"] for x in oracle["evidence_checks"]}
    revised={}
    if kind=="path":
        other=witness["alternative"]["path"]
        revised={"diag.route."+other:"启用","diag.route."+truth["path"]:"待登记"}
    else:
        for item in oracle["bindings"]:
            if item.get("chart")=="发布视图 "+desired:
                revised[item["node_id"]]=item["category"] in old_roster
        if kind=="state":
            original=read(private/"diagnostic_facts.json")["links"][desired]
            revised["diag.state."+original]=witness["alternative"]["intermediate"][original]
    bindings=[x for x in oracle["bindings"] if x["node_id"] in revised]
    native.patch_reference(private/"reference",where,bindings,readings,revised,files=native.BUSINESS_FILES)
    scored=assess(where,case)
    assert not scored["whole_pass"]
    if kind=="path":
        assert all(v["correct"] for v in scored["charts"].values())
        assert not scored["diagnostic"]["path_correct"]
        first=calc_console(private/"reference/review.xlsx",manifest["diagnostic_contract"])
        second=calc_console(where/"review.xlsx",manifest["diagnostic_contract"])
        assert first["value"]==second["value"]=="已发布"
        write(private/"different_paths_same_console.json",{
            "preferred_path":truth["path"],"rejected_path":other,"console_reference":first,"console_wrong_path":second,
            "chart_and_table_values_identical":True,"rejected_path_receipt_sent":True})
    if kind=="state":
        assert scored["diagnostic"]["intermediate_errors"] and desired in scored["scope_or_sync_undetermined"]
    if kind=="override":
        assert desired in scored["scope_or_sync_undetermined"]
    write(private/"mechanism_error_layered_evaluation.json",scored)


def build_one(root,uid,kind,library,seed,views,targets,source_plan):
    graph,where=graph_for(library,0)
    assert where["sha256"]==source_plan["graph_source"]["sha256"]
    selection,placement,minimum=accepted_selection(graph,source_plan["seed"])
    old,new,event,_=selection
    facts=logic.construct(views,targets,kind,seed)
    truth=logic.checked(kind,facts)
    assert set(truth["required"])==set(targets)
    witness=logic.ablate(kind,facts,truth["required"][0],truth)
    case=root/"tasks"/uid
    program_office.build_case(case,graph,source_plan["seed"],selection=selection,minimum_files=minimum,ppt_size="xlong",
       render_surfaces=lambda *args:slots_for(*args,placement,kind,facts,truth),
       renderer=render_path if kind=="path" else None)
    public,private=case/"public",case/"private"
    for file in OFFICE:
        normalize_office(public/file)
    observed,rules=office_facts(public)
    assert observed==facts and logic.checked(kind,observed)==truth
    assert rules["签发与复核条款"]==logic.POLICIES[kind][0]
    assert rules["本期发布口径"].startswith(logic.POLICIES[kind][1])
    gate=audit_public(public,set(targets),list(observed["links"]),{},forbidden_values=(
        uid,RUN,"diagnostic_contract","operative_rules","masked_evidence","diagnostic_facts"))
    assert gate["pass"],gate
    oracle=read(private/"oracle.json")
    before,after=chart_readback(public,oracle),chart_readback(private/"reference",oracle)
    roster=graph["targets"][0]
    old_roster,new_roster=old[roster],new[roster]
    initial={key:int(key in old_roster) for key in graph["entities"]}
    fresh={key:int(key in new_roster) for key in graph["entities"]}
    charts={}
    for view,owner in observed["links"].items():
        update=view in targets
        expected=fresh if update else initial
        assert all(x==initial for x in before[view].values()) and all(x==expected for x in after[view].values())
        chain={"object":owner}
        if kind=="override":
            chain["operative_rules"]=truth["operative_rules"][owner]
        if kind=="state":
            chain.update(intermediate=truth["intermediate"][owner],admitted_events=truth["applied"][owner])
        if kind=="path":
            chain.update(scope_segment=facts["scopes"][owner],path=truth["path"])
        charts[view]={"required":update,"before":initial,"expected":expected,"evidence_chain":chain}
    manifest={"case":uid,"variant":kind,"group":1,"passed":True,"event":event,"required":truth["required"],
              "protected":sorted(set(views)-set(targets)),"charts":charts,
              "public_sha256":{name:digest(public/name) for name in (*OFFICE,"instruction.md")},
              "oracle_sha256":digest(private/"oracle.json"),"graph_sha256":digest(private/"graph.json"),
              "truth_sha256":digest(private/"truth.json"),"diagnostic_contract":get_contract(oracle,kind,truth),
              "masked_evidence_witnesses":witness,"shortcut_audit":{"fixed_version_assumptions":{},
                 "conditional_omissions":{"masked_diagnostic_field":witness["alternative"]["required"]},"public_ooxml":gate}}
    write(private/"difficulty_manifest.json",manifest)
    write(private/"diagnostic_facts.json",facts)
    write(private/"diagnostic_truth.json",truth)
    faults=controls(case,oracle,charts,old_roster,new_roster)
    inserted,_=structure_fault(case,oracle,public)
    assert not inserted["pass"]
    for label in ("reference",*faults,"excel_row_shift"):
        folder=private/"reference" if label=="reference" else private/"controls"/label
        scored=assess(folder,case)
        assert scored["whole_pass"]==(label=="reference")
        write(private/f"{label}_layered_evaluation.json",scored)
    special_control(case,kind,truth,witness,oracle,manifest,old_roster,new_roster)
    print("ACCEPTED",kind,uid,flush=True)
    return {k:manifest[k] for k in ("case","variant","group","public_sha256","oracle_sha256","graph_sha256","truth_sha256","required")} | {
                "manifest_sha256":digest(private/"difficulty_manifest.json"),"reference_passed":True,"faults_caught":4}


def main(previous,root,library):
    protocol=read(previous/"protocol.json")
    old_case=protocol["frozen_groups"][0]["ids"]["C"]
    basis=read(previous/"tasks"/old_case/"private/difficulty_manifest.json")
    views=sorted(basis["charts"])
    target=basis["required"]
    assert len(views)==12 and len(target)==4
    kinds=tuple(logic.MODE_NAMES)
    ids=[f"case-{i}" for i in Random(SEED).sample(range(10000,99999),3)]
    root.mkdir(parents=True,exist_ok=False)
    write(root/"protocol.json",{"run_id":RUN,"sources":previous.name,"prior_source_case":old_case,
          "registered_model_calls":3,"candidates":12,"required":4,"single_graph":True,"kinds":dict(zip(kinds,ids)),
          "baseline_plan":protocol["frozen_groups"][0],"expand_if":"verified mechanism error only",
          "stage_stop":"No extra model sessions after the three diagnostic cases during this batch",
          "order_seed":SEED,"model":"gpt-6.2-sol","effort":"medium"})
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(build_one,root,uid,kind,library,SEED,views,target,protocol["frozen_groups"][0])
              for uid,kind in zip(ids,kinds,strict=True)]
        trials={uid:job.result() for uid,job in zip(ids,jobs,strict=True)}
    assert len({(m["graph_sha256"],m["truth_sha256"],tuple(m["required"])) for m in trials.values()})==1
    assert next(iter(trials.values()))["graph_sha256"]==basis["graph_sha256"]
    write(root/"acceptance.json",{"passed":True,"constructed":3,"business_graphs":1,"model_calls_before_freeze":0,
                                 "reference_passed":3,"diagnostic_faults_caught":12,"cases":trials})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("library",type=Path)
    args=parser.parse_args()
    main(args.previous.resolve(),args.out.resolve(),args.library.resolve())
