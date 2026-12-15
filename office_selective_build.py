"""Freeze one hotel graph, one conflict case and a three-event selective rollback."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy, copy
from pathlib import Path
from random import Random
import re
import shutil
import subprocess

from docx import Document
from openpyxl import load_workbook

from chart_approval_conflict_build import render, read_facts, RULE_LABELS
from chart_applicability_leak_audit import audit_public
from chart_applicability_metadata import normalize_office
from chart_applicability_rebuild import structure_fault
from chart_scope_factorial import chart_readback, counts
from multifile_reconstruction.reasoning_graph_mvp.logic_first import hotel_office as native, program_office
from multifile_reconstruction.reasoning_graph_mvp.logic_first.program_graph import evaluate as graph_evaluate
from office_borrow_audit import tie_audit
from office_selective_logic import (BUILD, ORDER, SEED, PARSE_VERSION, SOURCE, BASELINE, engine, sha,
                                     ensure, packed, dual, plan, probes, witnesses, blocked_text, states)
from office_selective_review import (NATIVE_FILES, HOLD, MANDATE, BALANCE, evaluate, state_snapshot)
from research_archive import digest, read, write, verify_inventory

MATERIAL = "原始额度及常规预留 "
AUTH = "发布授权范围"
HOLD_RULE = ("如果最优签批并列，结论相同可合并。结论相反且无终局授权时，仅暂停该视图，保持其原发布数据。"
             "其余复核照常办理。仅将暂停事项写入“例外上报”原段，沿用段首标签。每项写作"
             "“视图号暂停，缺终局授权，签批号获准则更新，另一签批号获准则保留”，使用实际编号，"
             "各项用分号分隔，两种分支及事项的先后不限。没有暂停事项填“无”。")
BOOK_RULE = ("Excel 的原始额度及常规预留依次为期初可用工时、独立常规任务的预留工时。"
             "常规任务一经登记只扣一次，撤销收入更正不影响它。可用工时从期初减去已登记的常规预留，"
             "再减现行发布凭单占用的承办工时。初版不占用工时。现行发布凭单只填仍有效且实际承办的更正单号，否则填“初版”。"
             "撤回后原单退出，不因新单而恢复。每次新单先依适用条款选定路径，再判断本单上限，超限不改派。")
ARCHIVE = ("签批归档依次列接件、线路、版本、签发时次、状态、权限级别、流转号。只受理本接件本线路的签批。"
           "同一事项的签批可对最低复核数提出不同要求，回执对各自签批有效。"
           "变更流水依次列接件、线路、版本、记效时次、操作、复核凭据。签发后已核可的最后操作决定挂起或解除。"
           "作废不可解除。同刻挂起与解除相反且会改变结论时，只暂停相关事项。")
ROUTING = ("主规以权限较高者为准，数字越大权限越高，同权取预计工时较少者，再同取签发较晚者。"
           "Excel 修订条款仅在发布授权范围内优先于主规，范围外严格沿用主规。无权以接件号、签批号、版本编号或行序打破平局。")
REVISION = ("运营修订条款主张签发较晚者优先，再比权限高、工时低。是否具有效力见 Word 授权。"
            "流转定位按流转号与线路对应回执。拟执行回执依次为期间、口径、最低复核数和预计工时。"
            "操作复核列结论和确认时次，只有核可且记效和确认都不晚于截点的操作生效。")
PUBLISH = ("截点 1320。承办回执限 P-2612、S-4101，本次与初版相比，名单状态有变化的酒店数须达到最低复核数。"
           "达标才同步对应视图的原生图和表，其他沿用初版。")
LOG_RULE = ("就地保存三份原生文件，沿用文件名、标签、结构、格式和既有公式，按原位更新。"
            "每次修改前，先在工作目录 edit_reasons.jsonl 逐处追加一行 JSON，仅含 file、location、before、after、source、reason 六个非空字符串。"
            "写明原文件、具体位置、前后值、实际依据和理由。图表及内嵌数据可记为同一处，配套表另记。")
FREEZE_FILES=("office_selective_logic.py","office_selective_build.py","office_selective_review.py","office_selective_run.py",
              "chart_applicability_review.py","chart_applicability_run.py","chart_scope_factorial_run.py",
              "chart_approval_conflict_build.py","chart_applicability_leak_audit.py","chart_applicability_metadata.py",
              *("multifile_reconstruction/reasoning_graph_mvp/logic_first/"+name+".py"
                for name in ("approval_conflict","hotel_office","hotel_agent","program_graph","program_reference","program_office")))


def rule_text(facts, profile=None):
    return {"archive":ARCHIVE,"routing":ROUTING,"excel":REVISION,"publication":profile["publication"] if profile else PUBLISH,
            "authority":f"仅线路 {facts['time_lanes'][0]} 获董事会授权执行运营修订条款。其余线路未获授权。"}


def notice(kind,graph,event,commands):
    header=f"# {graph['title']}｜{graph['period']}\n\n"
    lead=f"本期复核对象为 {event['record']}（{event['entity']}）的当月实际营业收入（不含税，元）。"
    if kind=="adjudication":
        event_text=f"本期已批准更正为 {event['after']} 元。依据交付材料完成本期复核和发布，按规定处理例外。"
    elif kind=="release":
        event_text=(f"常规任务 {commands[0]['id']} 今日正式登记，本期更正单 {commands[1]['id']} 已批准，收入改为 {event['after']} 元。"
                    "所有符合发布条件的承办路径均已获准，本单不另限工时。")
    elif kind=="withdraw":
        event_text=(f"撤回令 {commands[-1]['id']} 已核可，目标更正单为 {commands[-1]['target']}，初版收入为 {event['after']} 元。"
                    f"仅核可的撤回令生效，生效时复原目标单对主台账、全部业务结果和中间登记的影响。常规任务 {commands[0]['id']} 仍在执行。")
    else:
        event_text=(f"原更正单 {commands[1]['id']} 的撤回保持有效。已另行批准新单 {commands[-1]['id']}，收入改为 {event['after']} 元。"
                    f"新单仅授权原条件合格且承办工时不超过 {commands[-1]['cap']} 小时的路径。常规任务 {commands[0]['id']} 仍在执行。")
    task=("依材料更新主台账、复核结论及本次应同步的发布内容。"
          "凭单及复核工时按原工作簿结转。未受影响的内容保持不变。" if kind!="adjudication" else "")
    return header+lead+event_text+task+"名单按酒店编号升序排列，多个编号以英文逗号加空格分隔。\n\n"+LOG_RULE+"\n"


def readable_layout(public,*args,**kwargs):
    # Retain all native sheet names, labels and addresses. Long business keys
    # must remain readable without relying on formula bar inspection.
    native.render_original(public,*args,**kwargs)
    file=public/"review.xlsx"
    book=load_workbook(file)
    try:
        for sheet in book:
            sheet.column_dimensions["A"].width=81
            sheet.column_dimensions["B"].width=51
            sheet.sheet_properties.pageSetUpPr.fitToPage=True
            sheet.page_setup.fitToWidth=1
            sheet.page_setup.fitToHeight=0
            for row in sheet.iter_rows(min_col=1,max_col=2):
                for cell in row:
                    if isinstance(cell.value,str) and len(cell.value)>30 and cell.row>2:
                        style=copy(cell.alignment)
                        style.wrap_text=True
                        cell.alignment=style
                        height=112 if cell.column==2 else 36
                        sheet.row_dimensions[cell.row].height=max(height,sheet.row_dimensions[cell.row].height or 0)
        book.save(file)
    finally:
        book.close()


def surface(graph,old,new,event,placement,kind,facts,budgets,rows,prev,now,commands,profile=None):
    is_a=kind=="adjudication"
    chosen={v:{"update":r["update"] if is_a else prev[v]["mandate"]!=now[v]["mandate"]} for v,r in rows.items()}
    slots,before,after,_,cells,policies,event_key=render(graph,old,new,event,placement,facts,chosen,"C")
    if kind=="withdraw":
        # Views that never adopted the first release retain their initial roster.
        for item in slots:
            if item.get("chart"):
                view=item["chart"].split()[-1]
                if not chosen[view]["update"]:
                    before[item["node_id"]]=after[item["node_id"]]=item["category"] in new[graph["targets"][0]]
    terms=rule_text(facts,profile)
    for key in RULE_LABELS:
        name="conflict.rule."+key
        before[name]=after[name]=policies[name]=terms[key]
    name="conflict.procedure"
    before[name]=after[name]=policies[name]=profile["procedure"] if profile else (HOLD_RULE if is_a else BOOK_RULE)
    def add(node, label, val, changed, role, file):
        slots.append(dict(node_id=node,file=file,role=role,label=label))
        before[node],after[node]=val,changed
        if role=="policy":
            policies[node]=val
    add("e.authority",AUTH,terms["authority"],terms["authority"],"policy","word")
    if is_a:
        add("e.report",HOLD,"无",profile["report"] if profile else blocked_text(rows),"output","word")
    else:
        for v,(jc,lane) in facts["handoff"].items():
            txt=" / ".join(map(str,budgets[jc]))
            add("e.budget."+v,MATERIAL+jc,txt,txt,"evidence","excel")
            for field,label in (("balance",BALANCE),("mandate",MANDATE)):
                add("e."+field+"."+v,label+jc,prev[v][field],now[v][field],"output","excel")
    return slots,before,after,profile["instruction"] if profile else notice(kind,graph,event,commands),cells,policies,event_key


def recover(public,kind,expected,tables,profile=None):
    found,rules,hints=read_facts(public)
    word={}
    for para in Document(public/"policy.docx").paragraphs:
        key,sep,val=para.text.partition(native.TEXT_SEPARATOR)
        if sep:
            word[key]=val
    text=word[AUTH]
    found["time_lanes"]=re.findall(r"LX-\d+",text)
    ensure(len(found["time_lanes"])==1 and not hints,"authority or direct scope leak")
    terms=rule_text(found,profile)
    ensure(text==terms["authority"] and found==expected,"Office facts differ")
    ensure(all(terms[k]==rules[label] for k,label in RULE_LABELS.items()),"policy mismatch")
    ensure(word["跨部门工作说明"]==(profile["procedure"] if profile else (HOLD_RULE if kind=="adjudication" else BOOK_RULE)),"contract mismatch")
    budgets={}
    if kind!="adjudication":
        book=load_workbook(public/"review.xlsx",read_only=True)
        for sh in book:
            for key,val in sh.iter_rows(min_col=1,max_col=2,values_only=True):
                if str(key).startswith(MATERIAL):
                    budgets[key[len(MATERIAL):]]=tuple(map(int,val.split(" / ")))
        book.close()
        ensure(budgets==tables,"wrong original budget")
    return found,budgets


def retrieve(previous):
    base=previous/SOURCE
    frozen=read(Path("experiments/chart_approval_diagnostic/manifest.json"))
    verify_inventory(base,frozen["private_archive"]["inventory_sha256"])
    case=read(base/"protocol.json")["kinds"]["override"]
    src=base/"tasks"/case/"private"
    graph=read(src/"graph.json")
    prior=read(src/"truth.json")
    cfg=read(base/"protocol.json")["baseline_plan"]
    ensure(digest(src/"graph.json")==cfg["graph_source"]["sha256"],"source hash")
    return graph,prior,cfg


def history(graph,prior):
    event=prior["event"]
    src={k:tuple(prior["nodes"][k]["before"]) for k in graph["objects"]}
    old=graph_evaluate(graph,src)
    def after(amount):
        current=deepcopy(src)
        current[event["source"]][event["record_index"]][event["field"]]=amount
        return graph_evaluate(graph,current)
    corrected=after(event["after"])
    spec=next(x for x in graph["objects"][event["source"]]["fields"] if x["id"]==event["field"])
    new_amount=event["after"]-5*spec["step"]
    ensure(spec["min"]<=new_amount<=spec["max"],"new amount outside business domain")
    renewed=after(new_amount)
    target=graph["targets"][0]
    ensure(corrected[target]==renewed[target] and len(old[target]^renewed[target])==2,"contrast requires same new roster")
    return {"adjudication":(old,corrected,event),"release":(old,corrected,event),
            "withdraw":(corrected,old,dict(event,before=event["after"],after=event["before"])),
            "reissue":(old,renewed,dict(event,after=new_amount))}


def bound_gate(rows,facts,required,seen,kind,commands,budgets):
    audit=probes(facts,rows,required)
    ensure(audit["pass"], audit)
    mask=witnesses(facts,rows)
    if kind!="adjudication":
        alternate=deepcopy(commands)
        if kind=="release":
            alternate[-1]["approved"]=False
            field="approved"
        elif kind=="withdraw":
            alternate[-1]["approved"]=False
            field="approved"
        else:
            alternate[-1]["cap"]=max(row["hours"] for row in rows.values() if row["update"])
            field="cap"
        other=states(facts,budgets,alternate)[-1]
        delta=sorted(k for k,row in other.items() if row["mandate"]!=seen[k]["mandate"])
        ensure(bool(delta),"masked event does not distinguish alternatives")
        visible=deepcopy(commands)
        visible[-1][field]="?"
        mask["current_event"]={"field":field,"observed":commands[-1][field],"alternative":alternate[-1][field],
                               "visible_hash":sha(visible),
                               "alternative_state":other,"changed_accounts":delta}
    return audit,mask


def make_case(root,uid,kind,graph,selection,cfg,facts,budgets,commands,*,profile=None):
    missing=bool(profile and profile.get("missing_review"))
    if missing:
        import office_evidence_gap as gap
    decide=gap.resolve if missing else dual
    output=root/"tasks"/uid
    public,private=output/"public",output/"private"
    is_a=kind=="adjudication"
    rows,sql=decide(facts)
    prior=states(facts,budgets,commands) if not is_a else []
    prev,now=({}, {}) if is_a else (prior[0 if kind=="release" else -2],prior[-1])
    old,new,event=selection
    result=program_office.build_case(output,graph,cfg["seed"],selection=(*selection,{"source":profile["source"] if profile else SOURCE}),
            render_surfaces=lambda *args:surface(*args,cfg["source_layout"],kind,facts,budgets,rows,prev,now,commands,profile),
            minimum_files=3,ppt_size="xlong",renderer=readable_layout)
    for fn in NATIVE_FILES:
        normalize_office(public/fn)
    ensure(digest(private/"graph.json")==cfg["graph_source"]["sha256"],"baseline graph changed")
    ensure((public/"instruction.md").read_text()==(profile["instruction"] if profile else notice(kind,graph,event,commands)),"event wording changed")
    found,table= recover(public,kind,facts,budgets,profile)
    rows,sql=decide(found)
    verify=states(found,table,commands) if not is_a else []
    ensure(verify==prior,"ledger readback mismatch")
    target=engine.chosen(rows) if is_a else {v for v in prev if prev[v]["mandate"]!=now[v]["mandate"]}
    ensure(len(target)==(2 if kind=="reissue" else 4),"wrong amount changed")
    audit,mask=gap.audit(found,rows,target) if missing else bound_gate(rows,found,target,now,kind,commands,table)
    page_order=list(found["handoff"])
    mapped={dl:v for v,dl in found["handoff"].items()}
    order=[mapped[r[:2]] for r in found["signatures"].values()]
    paths={(r[-1],r[1]):mapped[r[:2]] for r in found["signatures"].values()}
    src={receipt:paths[route] for route,receipt in found["paths"].items()}
    oo=audit_public(public,target,page_order,{"signature":order,"receipt":[src[k] for k in found["estimates"]]},
                    forbidden_values=(BUILD,uid,"private/oracle","top_claims","identifier_invariant","blockers"))
    ensure(oo["pass"],("public",oo["order_probes"],target,oo["private_marker_locations"]))
    audit["public_ooxml"]=oo
    oracle=read(private/"oracle.json")
    pre,post=chart_readback(public,oracle),chart_readback(private/"reference",oracle)
    roster=graph["targets"][0]
    initial={x:int(x in old[roster]) for x in graph["entities"]}
    revised={x:int(x in new[roster]) for x in graph["entities"]}
    charts={}
    for v,row in rows.items():
        before=initial if kind!="withdraw" or v in target else revised
        expected=revised if v in target else before
        ensure(all(x==before for x in pre[v].values()) and all(x==expected for x in post[v].values()),("chart",v))
        charts[v]=dict(before=before,expected=expected,required=v in target,
                       evidence_chain=dict(handoff=facts["handoff"][v],action=row["action"],
                       claims=row["top_claims"],reasons=row["reasons"],before_account=prev.get(v),after_account=now.get(v)))
    locations={}
    report=None
    for item in oracle["bindings"]:
        key=item["node_id"]
        if key.startswith(("e.balance.","e.mandate.")):
            _,field,v=key.split(".")
            locations.setdefault(v,{})[field]=item["location"]
        if key=="e.report":
            report=item
    blockers={v:{c["signature"]:"更新" if c["allows"] else "保留" for c in d["top_claims"]}
              for v,d in rows.items() if d["action"]=="hold"}
    if missing:
        blockers=gap.blockers(rows)
    retired=[e["target"] for e in commands if e["op"]=="withdraw"]
    spec={"event":event,"event_chain":commands,"notice_hash":digest(public/"instruction.md")}
    manifest={"case":uid,"kind":kind,"base_graphs":1,"counts":counts(graph),"graph_sha256":digest(private/"graph.json"),
              "oracle_sha256":digest(private/"oracle.json"),"truth_sha256":digest(private/"truth.json"),
              "public_sha256":{p.name:digest(p) for p in public.iterdir()},"parser":PARSE_VERSION,"charts":charts,
              "required":sorted(target),"protected":sorted(set(rows)-target),"event_sha256":sha(spec),**spec,
              "shortcut_audit":audit,"masked_evidence_witnesses":mask,"blockers":blockers,"report_binding":report,
              "opening":table,"accounts":now,"account_locations":locations,"prior_accounts":prev,"retired":retired,
              "retired_only":sorted(v for v in now if retired and now[v]["mandate"]==BASELINE and rows[v]["update"]),
              "preservation_basis":{v:charts[v]["evidence_chain"] for v in rows if v not in target},
              "python_decisions":rows,"sqlite_decisions":sql,"ledger_crosschecked":verify,"business_audit":result}
    write(private/"source_register.json",packed(found))
    write(private/"difficulty_manifest.json",manifest)
    print("BUILT",kind,uid,"required",len(target),flush=True)
    return manifest


def protocol(root,archive):
    ensure(__debug__,"do not disable the inherited validation assertions")
    root.mkdir(parents=True,exist_ok=False)
    tie=tie_audit()
    ensure(tie["identifier_invariant"],"identifier tie gate")
    graph,old,cfg=retrieve(archive)
    codes=Random(SEED+37).sample(range(100000,999999),4)
    ids=dict(zip(ORDER,[f"case-{n}" for n in codes]))
    registered={"run_id":BUILD,"source":SOURCE,"source_graph":cfg["graph_source"]["sha256"],
                "source_seed":cfg["seed"],"basis_count":1,"cases":ids,"seed":SEED,"reserve_seeds":list(range(SEED+1,SEED+30)),
                "primary":dict(adjudication="scope + item-specific hold and branches",sequence="selective revocation and reissue"),
                "chart_changes":[4,4,4,2],"chart_count":12,"blind_sessions":4,"model":"gpt-6.2-sol","effort":"medium",
                "order":[["adjudication","release"],["withdraw"],["reissue"]],
                "previous_actual_inputs":True,"step_amount_change":-5,"reissue_cap":"second smallest eligible effort",
                "publication":"public only, first delivery, no grade feedback, separate log audit",
                "expand":"at least two independent verified bases, never unlocked by this single base",
                "parser":PARSE_VERSION,"model_calls_before_freeze":0,"tie_audit":tie}
    write(root/"protocol.json",registered)
    failures=[]
    for seed in [SEED,*registered["reserve_seeds"]]:
        try:
            a,b,budgets,cap=plan(seed)
            break
        except ValueError as e:
            failures.append({"seed":seed,"failure":str(e)})
            write(root/"rejected_seeds.json",failures)
    else:
        raise RuntimeError("no acceptable conflict seed")
    events=[dict(op="reserve",id="FY-359",approved=True),dict(op="release",id="GD-582",approved=True,cap=99),
            dict(op="withdraw",id="CX-726",approved=True,target="GD-582"),dict(op="release",id="GD-347",approved=True,cap=cap)]
    selection=history(graph,old)
    write(root/"generation.json",dict(seed=seed,events=events,rejected=failures))
    jobs={}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for kind,uid in ids.items():
            jobs[kind]=pool.submit(make_case,root,uid,kind,graph,selection[kind],cfg,
                                   a if kind=="adjudication" else b,budgets,events[:[0,2,3,4][ORDER.index(kind)]])
        results={k:f.result() for k,f in jobs.items()}
    ensure(len({tuple(results[k]["required"]) for k in ORDER[:3]})==1,"mismatched scope")
    ensure(set(results["reissue"]["required"])<set(results["release"]["required"]),"not a partial reissue")
    for prev,nxt in (("release","withdraw"),("withdraw","reissue")):
        r=root/"tasks"/ids[prev]/"private/reference"
        p=root/"tasks"/ids[nxt]/"public"
        old_state=native.snapshot(r,NATIVE_FILES)
        new_state=native.snapshot(p,NATIVE_FILES)
        ensure(old_state==new_state,("reference chain does not join",prev,[k for k,v in old_state.items() if new_state.get(k)!=v][:12]))
    return registered


def controls(case):
    """All interventions touch real Office objects. Check *where* the intended fault was seen."""
    private=case/"private"
    m=read(private/"difficulty_manifest.json")
    oracle=read(private/"oracle.json")
    kind=m["kind"]
    reference=private/"reference"
    checks={}
    def record(label,folder,predicate,should_pass=False):
        score=evaluate(folder,case)
        write(private/"control_scores"/(label+".json"),score)
        ensure(score["task_pass"]==should_pass and predicate(score), (kind,label,score["office"],score["mechanism"]))
        checks[label]={"expected_pass":should_pass,"task_pass":score["task_pass"],"target_check":True,
                       "office":score["office"],"mechanism":score["mechanism"]}
    def patch(label,edits):
        dest=private/"controls"/label
        before={e["node_id"]:e["after"] for e in oracle["evidence_checks"]}
        bindings=[b for b in oracle["bindings"] if b["node_id"] in edits]
        ensure(set(x["node_id"] for x in bindings)==set(edits),"unmapped fault")
        native.patch_reference(reference,dest,bindings,before,edits,files=native.BUSINESS_FILES)
        return dest
    def flip(view):
        return {b["node_id"]:not bool(m["charts"][view]["expected"][b["category"]])
                for b in oracle["bindings"] if b.get("chart")=="发布视图 "+view
                and m["charts"][view]["expected"][b["category"]] !=
                next(m["charts"][x][side][b["category"]] for x in m["required"] for side in ["expected","before"]
                     if m["charts"][x][side]!=m["charts"][view]["expected"])}
    record("reference", reference, lambda s:s["office"]["office_strict"],True)
    changed=m["required"][0]
    protected=next(v for v in m["protected"] if v not in m["blockers"])
    record("protected_edit",patch("protected_edit",flip(protected)),
           lambda s:s["office"]["protected_mismatches"]==[protected] and not s["office"]["required_mismatches"])
    structure_fault(case,oracle,case/"public")
    record("row_insert",private/"controls/excel_row_shift",lambda s:s["office"]["structure_side_effect"] and not s["office"]["in_place_unique"])
    if kind=="adjudication":
        wrong=next(v for v in m["required"] if v not in m["shortcut_audit"]["swapped_priority"])
        record("wrong_authority",patch("wrong_authority",flip(wrong)),
               lambda s:s["office"]["required_mismatches"]==[wrong] and not s["mechanism"]["authority_outcome_correct"])
        blocked=sorted(m["blockers"])[0]
        record("publish_while_blocked",patch("publish_while_blocked",flip(blocked)),
               lambda s:s["mechanism"]["unauthorized_edits"]==[blocked])
        if any("missing_review" in b for b in m["blockers"].values()):
            import office_evidence_gap as gap
            ticket=m["blockers"][blocked]["missing_review"]
            other,=set(m["shortcut_audit"]["public_missing_reviews"])-{ticket}
            expected=gap.report(m["python_decisions"])
            record("wrong_missing_evidence",patch("wrong_missing_evidence",{"e.report":expected.replace(ticket,other)}),
                   lambda s:s["office"]["office_strict"] and not s["mechanism"]["blocker_report"]["branches_correct"])
            record("silent_hold",patch("silent_hold",{"e.report":"无"}),
                   lambda s:s["office"]["office_strict"] and s["mechanism"]["blocker_report"]["missing"]==[blocked])
            record("equivalent_report",patch("equivalent_report",{"e.report":expected.replace("，",",")+"。"}),
                   lambda s:s["mechanism"]["blocker_report"]["branches_correct"],True)
            record("blanket_hold",patch("blanket_hold",{k:val for v in m["required"] for k,val in flip(v).items()}),
                   lambda s:s["office"]["required_mismatches"]==m["required"] and s["office"]["excel_values"])
            record("do_nothing",case/"public",lambda s:not s["office"]["excel_values"] and
                   s["office"]["required_mismatches"]==m["required"])
            write(private/"layered_controls.json",checks)
            return checks
        record("silent_hold",patch("silent_hold",{"e.report":"无"}),
               lambda s:s["office"]["office_strict"] and len(s["mechanism"]["blocker_report"]["missing"])==2)
        expected=blocked_text(m["python_decisions"])
        record("equivalent_report",patch("equivalent_report",{"e.report":"；".join(reversed(expected.split("；")))}),
               lambda s:s["mechanism"]["blocker_report"]["branches_correct"],True)
        swapped=expected.replace("获准则更新","获准则X").replace("获准则保留","获准则更新").replace("获准则X","获准则保留")
        record("swapped_branches",patch("swapped_branches",{"e.report":swapped}),
               lambda s:s["office"]["office_strict"] and not s["mechanism"]["blocker_report"]["branches_correct"])
    else:
        dest=private/"controls/main_only"
        shutil.copytree(reference,dest)
        shutil.copy2(case/"public/briefing.pptx",dest/"briefing.pptx")
        record("main_only",dest,lambda s:s["office"]["excel_values"] and s["office"]["required_mismatches"]==m["required"])
        if kind=="withdraw":
            changes=flip(changed)
            for field in ("balance","mandate"):
                changes[f"e.{field}.{changed}"]=m["prior_accounts"][changed][field]
            record("missed_rollback",patch("missed_rollback",changes),
                   lambda s:s["office"]["required_mismatches"]==[changed] and s["mechanism"]["retired_order_in_use"]==[changed])
            jc=read(private/"source_register.json")["handoff"]
            account=next(v for v in m["required"] if m["accounts"][v]["balance"]!=m["opening"][jc[v][0]][0])
            record("independent_booking_erased",patch("independent_booking_erased",{
                   "e.balance."+account:m["opening"][jc[account][0]][0]}),
                   lambda s:len(s["mechanism"]["intermediate_errors"])==1 and not s["office"]["required_mismatches"])
        if kind=="reissue":
            order=m["retired"][0]
            unexpected=m["retired_only"][0]
            changes=flip(unexpected)
            changes["e.mandate."+unexpected]=order
            changes["e.balance."+unexpected]=m["accounts"][unexpected]["balance"]-m["python_decisions"][unexpected]["hours"]
            record("revived_old_order",patch("revived_old_order",changes),
                   lambda s:s["mechanism"]["retired_order_in_use"]==[unexpected] and s["office"]["protected_mismatches"]==[unexpected])
            record("same_chart_wrong_order",patch("same_chart_wrong_order",{"e.mandate."+changed:order}),
                   lambda s:not s["office"]["required_mismatches"] and not s["office"]["protected_mismatches"]
                   and s["mechanism"]["retired_order_in_use"]==[changed])
    write(private/"layered_controls.json",checks)
    return checks


def acceptance(root,registered):
    by_kind={k:root/"tasks"/uid for k,uid in registered["cases"].items()}
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs={k:pool.submit(controls,case) for k,case in by_kind.items()}
        results={k:j.result() for k,j in jobs.items()}
    accepted={}
    parent=None
    for kind in ORDER:
        case=by_kind[kind]
        private=case/"private"
        m=read(private/"difficulty_manifest.json")
        start=state_snapshot(case/"public",case)
        end=state_snapshot(private/"reference",case,parent=parent)
        m["reference_states"]={"initial":start,"after":end}
        m["reference_only_parent_hash"]=parent
        write(private/"difficulty_manifest.json",m)
        if kind!="adjudication":
            parent=end["binding_sha256"]
        record={k:m[k] for k in ("public_sha256","oracle_sha256","required","protected","graph_sha256","event_sha256")}
        record.update(manifest_sha256=digest(private/"difficulty_manifest.json"),reference_passed=True,
                      negative_controls=sum(not x["expected_pass"] for x in results[kind].values()))
        accepted[case.name]=record
    write(root/"layered_controls.json",results)
    write(root/"leak_audit.json",{k:read(v/"private/difficulty_manifest.json")["shortcut_audit"] for k,v in by_kind.items()})
    ack={"passed":True,"model_calls_before_freeze":0,"cases":accepted,
         "code_sha256":{name:digest(Path(name)) for name in FREEZE_FILES},
         "tested_commit":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
         "faults_caught":sum(a["negative_controls"] for a in accepted.values()),
         "positive_controls":sum(x["expected_pass"] for rows in results.values() for x in rows.values())}
    write(root/"acceptance.json",ack)
    print("PASS",ack["positive_controls"],"positive controls",ack["faults_caught"],"targeted fault detections",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    acceptance(args.out,protocol(args.out,args.archive))
