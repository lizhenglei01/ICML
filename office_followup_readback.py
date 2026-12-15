"""Diagnostic-only second reader. Never overwrite frozen scores or model outputs."""
from pathlib import Path
import json
from docx import Document
from pptx import Presentation
import re
from openpyxl import load_workbook

from office_followup import get, STAGES, BASE
from chart_applicability_leak_audit import audit_public
from chart_approval_conflict_build import read_facts
from chart_scope_factorial_run import peak
from office_selective_diagnosis import file_evidence
from office_selective_logic import ensure, sha
from office_selective_review import LOG
from research_archive import read, write, digest, Archive, verify_inventory


def observe(path, manifest):
    """Find views by their actual public ticket labels, without consulting Office bindings."""
    deck=Presentation(path/"briefing.pptx")
    objects={}
    seen={}
    for page,slide in enumerate(deck.slides,1):
        for obj in slide.shapes:
            if not obj.has_text_frame or not obj.text.startswith("交接锚点 "):
                continue
            v,record,lane=re.fullmatch(r"交接锚点 (V\d+) — (JC-\d+) / (LX-\d+)",obj.text).groups()
            ensure(v not in objects,"duplicate handoff")
            data=file_evidence(path,page,record)
            objects[v]=dict(page=page,ticket=record,lane=lane,**data)
            seen[record]=v
    ensure(len(seen)==len(objects)==12,"coverage")
    accounts={}
    wb=load_workbook(path/"review.xlsx",read_only=True,data_only=True)
    for sheet in wb:
        for label,val in sheet.iter_rows(max_col=2,values_only=True):
            for field,prefix in (("balance","可用复核工时 "),("mandate","现行发布凭单 ")):
                if isinstance(label,str) and label.startswith(prefix):
                    v=seen[label[len(prefix):]]
                    ensure(field not in accounts.get(v,{}),"duplicate posting")
                    accounts.setdefault(v,{})[field]=val
    wb.close()
    exceptions=[para.text for para in Document(path/"policy.docx").paragraphs if para.text.startswith("例外上报 ")]
    comparisons={v:{part:data[part]==manifest["charts"][v]["expected"] for part in ("cache","embedded","table")}
                 for v,data in objects.items()}
    return dict(views=objects,accounts=accounts,exceptions=exceptions,correct=comparisons)


def supplementary_locations(delivery, original):
    """Supplement the old hotel-only Word label heuristic, leaving the sealed links intact."""
    unresolved=original["check_manually"]
    entries=[]
    if (delivery/LOG).is_file():
        for i,line in enumerate((delivery/LOG).read_text().splitlines(),1):
            try:
                row=json.loads(line)
            except ValueError:
                continue
            if isinstance(row,dict) and row.get("file")=="policy.docx":
                entries.append((i,str(row.get("location",""))))
    paras=Document(delivery/"policy.docx").paragraphs
    labels=[p.text.partition(" — ")[0] for p in paras]
    linked={}
    for key in unresolved:
        item=re.fullmatch(r"policy.docx / paragraph \(zero-based\) (\d+)",key)
        if item:
            index=int(item[1])
            label=labels[index]
            if label and labels.count(label)==1:
                matches=[i for i,t in entries if label in t]
                if matches:
                    linked[key]=dict(label=label,lines=matches)
    return dict(supplemental_word_links=linked,unmatched=[k for k in unresolved if k not in linked],
                total_with_supplement=original["matched"]+len(linked))


def stage_summary(archive,stage):
    root=get(archive,stage,"build")/"bundle"
    evidence=get(archive,stage,"blind")/"evidence"
    p=read(root/"protocol.json")
    out={}
    for mode in p["order"]:
        uid=p["cases"][mode]
        alias=p["trials"][mode]
        task=root/"tasks"/uid
        run=evidence/"first_submissions"/alias
        initial=evidence/"tasks"/alias/"public"
        deliver=run/"first_delivery"
        score=read(run/"layered_evaluation.json")
        m=read(task/"private/difficulty_manifest.json")
        desc=read(evidence/"first_results.json")["rows"][mode]
        observed=observe(deliver,m)
        f,_,hints=read_facts(initial)
        lookup={value:key for key,value in f["handoff"].items()}
        routes={(t[-1],t[1]):lookup[t[:2]] for t in f["signatures"].values()}
        receipts={r:routes[pair] for pair,r in f["paths"].items()}
        oo=audit_public(initial,set(m["required"]),list(f["handoff"]),dict(
            signature=[lookup[t[:2]] for t in f["signatures"].values()],
            receipt=[receipts[r] for r in f["estimates"]]),forbidden_values=(BASE,uid,"blockers","top_claims"))
        ensure(not hints,"direct mapping in handoff")
        expected_bad=sorted(score["office"]["required_mismatches"]+score["office"]["protected_mismatches"])
        actual_bad=sorted(v for v,r in observed["correct"].items() if not all(r.values()))
        ensure(actual_bad==expected_bad,"independent view disagreement")
        ensure(observed["accounts"]==score["mechanism"]["accounts"],"ledger disagreement")
        if m["blockers"]:
            ensure(len(observed["exceptions"])==1 and
                   observed["exceptions"][0].split(" — ",1)[1]==score["mechanism"]["blocker_report"]["raw"],
                   "Word disagreement")
        workbook=load_workbook(deliver/"review.xlsx",read_only=True)
        xls={}
        oracle=read(task/"private/oracle.json")
        for b in oracle["bindings"]:
            if b["file"]!="review.xlsx" or b["role"]!="output":
                continue
            loc=b["location"]
            cell=workbook[loc["sheet"]][loc["cell"]]
            xls[b["node_id"]]=dict(sheet=loc["sheet"],address=cell.coordinate,value=cell.value)
        workbook.close()
        status=read(run/"execution.json")
        out[mode]=dict(log_supplement=supplementary_locations(deliver,desc["log_location_links"]),
                       actual_input_audit=oo,session=desc["session_hash"],task_pass=desc["task"],actual=observed,
                       physical_excel=xls,layers=desc["layers"],log=desc["log"],location_links=desc["log_location_links"],
                       binding=desc["binding"],prior=desc["prior_receipt"],calls=desc["calls"],elapsed_s=desc["elapsed_s"],
                       usage=desc["usage"],input_notice=digest(initial/"instruction.md"),event=m["event"],
                       aliases=[uid,alias],required=m["required"],expected_accounts=m["accounts"],
                       source_graph=m["graph_sha256"],mechanism=score["mechanism"],
                       input_files=read(evidence/"tasks"/alias/"input_receipt.json")["input_sha256"],
                       delivery=read(run/"first_delivery_receipt.json")["sha256"],
                       start=status["process_started_utc"],end=status["process_ended_utc"],
                       interval=[status["turn_started_ns"],status["turn_ended_ns"]])
    return out


def audit(archive,work):
    previous=read(work/"history_lock.json") if (work/"history_lock.json").is_file() else check_history(archive)
    for key,row in previous.items():
        verify_inventory(archive/key,row["sha256"])
    grouped={k:stage_summary(archive,k) for k in STAGES}
    entries=[r for d in grouped.values() for r in d.values()]
    ensure(len(entries)==len({r["session"] for r in entries})==6,"missing/duplicate session")
    ensure(len({r["source_graph"] for r in entries})==2,"wrong denominator")
    for i,j in (("release","withdraw"),("withdraw","reissue")):
        a,b=grouped["inventory"][i],grouped["inventory"][j]
        ensure(b["prior"]==a["binding"] and all(b["input_files"][n]==a["delivery"][n]
               for n in ("review.xlsx","policy.docx","briefing.pptx")),"handoff drift")
    write(work/"readback.json",grouped)
    return grouped


TITLES={("missing","adjudication"):"酒店 A · 关键证据缺失",("revised","reissue"):"酒店 B · 修订版 T3",
        ("inventory","adjudication"):"库存 A · 关键证据缺失",("inventory","release"):"库存 B · T1 更正",
        ("inventory","withdraw"):"库存 B · T2 撤回",("inventory","reissue"):"库存 B · T3 再更正"}


def compact(data):
    summary=[]
    for (stage,mode),label in TITLES.items():
        if stage not in data:
            continue
        r=data[stage][mode]
        layer=r["layers"]
        log=r["log"]
        chart=r["actual"]["correct"]
        views=r["required"]
        cred=r["mechanism"]["blocker_report"]
        summary.append(dict(stage=stage,mode=mode,title=label,trial=r["aliases"][1],
            graph=r["source_graph"],passed=r["task_pass"],office=layer["office_strict"],
            input_audit=r["actual_input_audit"]["pass"],mechanism=r["mechanism"]["mechanism_pass"],excel=layer["excel_values"],
            in_place=layer["in_place_unique"],structure_side_effect=layer["structure_side_effect"],
            changed_total=len(views),changed_correct=sum(all(chart[v].values()) for v in views),
            protected_total=12-len(views),protected_mismatches=len(layer["protected_mismatches"]),
            independent_matches=sum(sum(c.values()) for c in chart.values()),
            retired_in_use=len(r["mechanism"]["retired_order_in_use"]),
            ledger_errors=len(r["mechanism"]["intermediate_errors"]),receipt=r["binding"],
            parent=r["prior"],prompt=r["input_notice"],elapsed=r["elapsed_s"],tools=r["calls"],
            start=r["start"],end=r["end"],session_digest=r["session"],usage=r["usage"],
            log_count=log["entry_count"],log_status=log["status"],
            first_log_before_files=bool(log["timing"]["log_before_first_write"]) and
                all(log["timing"]["log_before_first_write"].values()) and not log["timing"]["queue_overflow"],
            frozen_links=r["location_links"]["matched"],linked=r["log_supplement"]["total_with_supplement"],edits=r["location_links"]["total"],
            report_accepted=cred["branches_correct"] if cred else None))
    return summary


def matrix(records):
    yes=lambda v:"通过" if v else "未过"
    rows=["| 首交 | Office | 业务机制 | 应改图正确 | 保护图异常 | 结构异常 | 三处读回 |",
          "|---|---|---|---:|---:|---:|---:|"]
    for r in records:
        rows.append(f'| {r["title"]} | {yes(r["office"])} | {yes(r["mechanism"])} | '
                    f'{r["changed_correct"]}/{r["changed_total"]} | {r["protected_mismatches"]}/{r["protected_total"]} | '
                    f'{int(r["structure_side_effect"])} | {r["independent_matches"]}/36 |')
    return "\n".join(rows)


def collect(archive,work):
    data=audit(archive,work)
    summary=compact(data)
    previous=archive/"office_selective_blind_20261215"/"evidence"
    old_ids=set()
    for file in previous.glob("first_submissions/*/events.jsonl"):
        rows=[json.loads(line) for line in file.read_text().splitlines() if line]
        old_ids.add(sha([r["thread_id"] for r in rows if r.get("type")=="thread.started"]))
    ensure(len(old_ids)==4 and not old_ids.intersection(r["session_digest"] for r in summary),"not a fresh session")
    anchors={}
    for stage in STAGES:
        for role in ("build","blind"):
            d=get(archive,stage,role)
            anchors[d.name]=dict(count=len(read(d/"inventory.json")),sha256=digest(d/"inventory.json"))
    verified_total=sum(row["count"] for row in anchors.values())
    spans=[r["interval"] for g in data.values() for r in g.values()]
    result=dict(records=summary,anchors=anchors,files_verified=verified_total,peak_active_turns=peak(spans),
                wall_turn_span_s=round((max(t[1] for t in spans)-min(t[0] for t in spans))/1e9,2),
                historical_summary={"original":"3/4","compatible_review":"4/4","unambiguous":"3/3"},
                first_delivery_count=len(summary),independent_business_graphs=2,old_rescored=0,
                tests_passed=sum(r["passed"] for r in summary),
                unique_sessions=True, prior_sessions_disjoint=True,scale_up=False)
    write(work/"review_summary.json",result)
    return data,result


def evidence_notes(archive,data):
    parts=[]
    for stage,title in (("missing","酒店"),("inventory","库存")):
        row=data[stage]["adjudication"]
        root=get(archive,stage,"build")/"bundle/tasks"/row["aliases"][0]/"private"
        m=read(root/"difficulty_manifest.json")
        f=read(root/"source_register.json")
        parts.extend(["## "+title,"", "首交上报原文为「"+"、".join(row["actual"]["exceptions"])+"」。","",
                      "| 缺少凭据 | 对应视图 | 公开流水 | 补齐后是否影响发布 |","|---|---|---|---|"])
        for key,event in f["events"].items():
            if event[-1] in f["checks"]:
                continue
            view,=[v for v,d in f["handoff"].items() if d==event[:2]]
            related=sorted((e[3],k,e[4],e[-1]) for k,e in f["events"].items() if e[:3]==event[:3])
            chain="，".join(f"{k} {op}（{hx}）" for _,k,op,hx in related)
            worlds=m["shortcut_audit"]["completion_outcomes"]
            conclusions={b:{view in w["required"] for w in worlds if w["approved"][event[-1]]==b}
                         for b in (True,False)}
            ensure(all(len(c)==1 for c in conclusions.values()),"coupled missing inputs")
            label=lambda b:"更新" if True in conclusions[b] else "保留"
            decision="暂停上报" if conclusions[True]!=conclusions[False] else "结果确定"
            parts.append(f'| {event[-1]} | {view} | {chain} | 核可则{label(True)}，未核可则{label(False)}。{decision} |')
        parts.extend(["","应更新 "+ "、".join(m["required"])+"。每个视图均分别读取 PPT 缓存、内嵌 Excel 和配套表。",""])
    return "\n".join(parts)


def snapshots(data):
    items=data["inventory"]
    records=["| 视图 | T1 工时与凭单 | T2 工时与凭单 | T3 工时与凭单 |","|---|---|---|---|"]
    for v in sorted(items["release"]["actual"]["accounts"]):
        def show(k):
            entry=items[k]["actual"]["accounts"][v]
            return f'{entry["balance"]} / {entry["mandate"]}'
        records.append(f'| {v} | {show("release")} | {show("withdraw")} | {show("reissue")} |')
    return "\n".join(records)


def write_short_pack(dest,archive,data,result,notes):
    """The upload copy is intentionally short. No encoded raw material or external resources."""
    records=result["records"]
    logs=["| 首交 | 有效日志行 | 格式及文件覆盖 | 位置自动对应 | 日志先于首次写回 | 工具调用 | 耗时（秒） |",
          "|---|---:|---|---:|---|---:|---:|"]
    hashes=[]
    for r in records:
        timing="是" if r["first_log_before_files"] else "待复核"
        logs.append(f'| {r["title"]} | {r["log_count"]} | {r["log_status"]} | {r["linked"]}/{r["edits"]} | {timing} | '
                    f'{r["tools"]} | {r["elapsed"]:.1f} |')
        hashes.extend(["## "+r["title"]+"（"+r["trial"]+"）","",f'- 题面 `{r["prompt"]}`',f'- 首交状态 `{r["receipt"]}`',""])
    locators=[f'- `{k}`，{v["count"]} 项，清单 SHA-256 为 `{v["sha256"]}`' for k,v in result["anchors"].items()]
    files={
        "01_首交结果.md":"# 两个业务底稿的六次独立首交\n\n"+notes+"\n\n"+matrix(records)+
            "\n\n每轮含 12 张图，每张图查三处。Office 严格通过要求业务值、原位、应改图、保护图、结构均正确。业务机制另查局部暂停上报、凭单和工时。日志合规单列。\n",
        "02_两道缺件题.md":"# 哪些记录确实阻止发布\n\n两项操作复核缺件各有核可、未核可两种可能，合计四种组合。逐个组合以 Python 和 SQLite 双算。只在结果随补件状态变化时暂停。\n\n"+evidence_notes(archive,data),
        "03_T3题面与原始分.md":"# 先选签批，还是先筛门槛\n\n原题没有写清最低复核数作用在哪一步。原首交先筛门槛，得到五张。冻结评分采用先选路径再验门槛，得到两张。旧交件与前一种解释一致。保留原判 3/4、兼容复核 4/4、排除歧义 3/3，三者均不合并到新分。\n\n"
            "修订题明确先选路径，再检查最低复核数和 8 小时上限，不允许改派。三份文件与原 T2 首交逐字节相同。新会话独立交卷，未将旧答卷套用到新题。\n\n"
            f'修订版新首交{"通过" if records[1]["passed"] else "未通过"}。应改 V115、V677。实际保护图异常 {records[1]["protected_mismatches"]} 张，旧凭单使用 {records[1]["retired_in_use"]} 处。\n\n'
            "这属于发现并修复基准题面歧义的案例。单次对照不足以把成绩变化完全归因于措辞。\n",
        "04_库存连续三轮.md":"# 库存更正、撤回、部分再授权\n\n同一库存批次从 397 件更正为 51 件，随后撤回到 397 件，再改为 46 件。首单 GD-265 已撤回。独立常规预留 FY-814 一直有效。新单 GD-703 只授权工时不超过 11 小时的胜出路径。\n\n"
            "T2 与 T3 均逐字节继承前一轮三份实际交件，不接收评分或参考件。以下为实交台账读回，每格依次为可用工时和现行凭单。\n\n"+snapshots(data)+"\n",
        "05_日志与并发.md":"# 日志与模型执行\n\n"+"\n".join(logs)+
            f'\n\nGPT-6.2-sol（medium），共六个全新会话，峰值并发 {result["peak_active_turns"]}。库存 A 和 T1 同时派发，T2、T3 分别等待上轮正式交件。\n\n'
            "present 表示格式和文件覆盖通过。原定位程序只识别酒店两类 Word 结论。补查按实际唯一段落标题与日志位置精确对应，原始匹配数单独保留，业务分不变。位置匹配按单元格、段落、配套表或图表计数，图表和内嵌数据按一个位置计。不同位置书写方式会造成匹配不足，需核对原文。文件首次写入顺序不能证明每次内存修改前都已记录。\n",
        "06_验收与边界.md":("# 出题与验收\n\n每种业务使用一个既有计算图。缺件题、同一底稿的不同轮次和不同视图均不重复计算为独立证据。\n"+
            "\n每题先验证公开文件与图数据一致、Python 与 SQLite 同解、遮蔽关键证据可产生不同范围、编号与行序置换不改变判定。检查原稿元数据、隐藏内容、旧编号公式、页序和私有标记。通过这些检查不表示排除了所有可能的捷径。\n\n"
            "正式分层验收共 8 份正例和 34 份反例，包括错误签批、未获许可发布、漏报或错报、整题停办、只改主表、漏回滚、误撤常规预留、旧单复活和结构破坏。开发阶段曾发现清单缺少诊断字段，修复后重建，未影响正式首交。\n\n"
            "酒店图有 3 类来源、20 个计算节点。库存图有 4 类来源、23 个计算节点，使用库存额、缺货毛利影响和区域排名。两者深度均为 18，同用一套裁决框架。库存底稿在此前实验出现过，无法据此估计未见领域泛化。\n\n"
            "旧四批 30/30、12/12、9/9、3/3 继续隔离。早期批次存在固定 R02、编号公式等捷径。另有一批早期 30/30 不可完整追溯。原始分数不重算、不进新主表。\n"),
        "07_题面与首交哈希.md":"# 六次会话的 SHA-256\n\n"+"\n".join(hashes),
        "08_原件与复核路径.md":"# 原件定位\n\n本机证据根目录为 `"+str(archive)+"`。构建归档查 bundle 下的协议、题面、原稿、对照件和私有清单。盲测归档查 evidence 下的 dispatch_freeze.json 和 first_submissions 对应试次，包含 first_delivery、分层评分、日志与状态快照。\n\n"
            +"\n".join(locators)+f'\n\n六份清单合计 {result["files_verified"]} 项，按档案内路径计数。代码基线为 `{read(get(archive,"missing","build")/"bundle/acceptance.json")["tested_commit"]}`。\n'}
    ensure(len(files)<=10 and all(len(text)<=2500 for text in files.values()),"upload limit")
    dest.mkdir(parents=True,exist_ok=False)
    for fn,text in files.items():
        (dest/fn).write_text(text)
    ensure({f.name:f.read_text() for f in dest.iterdir()}==files,"upload copy mismatch")
    return {name:len(s) for name,s in files.items()}


def check_history(archive):
    locked={}
    old=read(Path("experiments/office_borrow_adapt/test_summary.json"))["archives"]
    for record in old:
        root=archive/record["run_id"]
        verify_inventory(root,record["verified_inventory_sha256"])
        locked[root.name]=dict(files=len(read(root/"inventory.json")),sha256=digest(root/"inventory.json"))
    for name in ("office_selective_build","office_selective_blind","office_t3_order_audit"):
        m=read(Path("experiments")/name/"manifest.json")
        root=archive/m["run_id"]
        verify_inventory(root,m["private_archive"]["inventory_sha256"])
        locked[root.name]=dict(files=len(read(root/"inventory.json")),sha256=digest(root/"inventory.json"))
    return locked


def check_acceptance(archive):
    steps={}
    for stage in STAGES:
        root=get(archive,stage,"build")/"bundle"
        p=read(root/"protocol.json")
        checks=read(root/"layered_controls.json")
        for mode,controls in checks.items():
            f=root/"tasks"/p["cases"][mode]/"private"
            for name,item in controls.items():
                full=read(f/"control_scores"/(name+".json"))
                ensure(item["target_check"] and item["expected_pass"]==item["task_pass"]==full["task_pass"],
                       "control receipt differs")
            steps[stage+"-"+mode]={key:item["expected_pass"] for key,item in controls.items()}
    return dict(checks=steps,positive=sum(sum(s.values()) for s in steps.values()),
                negative=sum(len(s)-sum(s.values()) for s in steps.values()))


def finalize(archive,work,dest,notes):
    ensure(read(work/"history_lock.json")==check_history(archive),"history drift")
    data,result=collect(archive,work)
    checks=check_acceptance(archive)
    ensure((checks["positive"],checks["negative"])==(8,34),"different control population")
    write(work/"control_proof.json",checks)
    result["controls"]=checks
    write(work/"review_summary.json",result)
    write(Path("experiments/office_followup_review/test_summary.json"),result)
    print(matrix(result["records"]))
    exported=write_short_pack(dest,archive,data,result,notes)
    print("Desktop",dest,exported,flush=True)
    write(work/"desktop_check.json",exported)
    uid=BASE+"_review"
    ensure(not (archive/uid).exists(),"do not replace sealed review")
    a=Archive("office_followup_review",uid,private_root=archive)
    a.tree(dest,"reader","short_notes")
    for name in ("review_summary.json","readback.json","history_lock.json","desktop_check.json","technical_notes.md",
                 "control_proof.json","tests.log"):
        a.add(work/name,name,"verification")
    for log in work.glob("*.log"):
        if log.name!="tests.log":
            a.add(log,"logs/"+log.name,"stage_output")
    a.add(Path(__file__),"code/office_followup_readback.py","audit_code")
    a.seal("两项缺证据判断、修订版 T3 与独立库存三轮复验","office_followup",
           dict(graphs=2,model_sessions=6,new_inferences_in_readback=0,
                passed=result["tests_passed"],locked_old_archives=len(check_history(archive)),
                prior_rescores=0,raw_evidence_files=result["files_verified"],
                verified_controls=checks["positive"]+checks["negative"],
                source_code_version=read(get(archive,"missing","build")/"bundle/acceptance.json")["tested_commit"]))
    anchor=read(a.public/"manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(a.private,anchor)
    print("review verified",anchor)


if __name__=="__main__":
    import sys
    archive,work=map(Path,sys.argv[1:3])
    if len(sys.argv)==3:
        _,result=collect(archive,work)
        print(matrix(result["records"]))
    else:
        finalize(archive,work,Path(sys.argv[3]),Path(sys.argv[4]).read_text().strip())
