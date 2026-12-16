"""Original public evidence and one notice per turn. Build the pressure specimen before admission."""
from copy import copy, deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import os
import shutil
import subprocess
import sys
from docx import Document
from lxml import etree as ET
from openpyxl import load_workbook

import office_ceiling_logic as logic
from office_ceiling_logic import ALLOW, KEEP, ensure, engine
from office_selective_build import (retrieve,history,readable_layout,render,read_facts,native,program_office,
                                     graph_evaluate,RULE_LABELS)
from research_archive import read,write,digest
from chart_applicability_metadata import normalize_office
from chart_scope_factorial import NATIVE_FILES

# A release period is a publication batch identifier, not the accounting quarter.
FOOT = "P-2612 批只认 S-4101 结算口径。S-4107 是暂估口径，不得替代。"
NOTE = "空白表示缺件，必须分别考虑核可与待核。待核的动作无效。补录核可视为截点前确认。补录状态在后续结算中持续有效，直至新通知替换或撤销。"
CAPTION = "同号 HX 为整批复核，一次结论同时约束所有引用它的变更流水"
WORD = {
  "archive": "两份签批档案分别在本文件和工作簿，效力相同，均须与简报的接件和线路一致。签批字段依次为接件、线路、版本、签发时次、状态、权限、流转号。"
             "变更流水依次列接件、线路、目标版本、记效时次、动作、复核凭据。核可且晚于签发的变更按记效时次执行。挂起停办，解除恢复，作废永久退出。"
             "取时次不晚于 1320 的记效与确认。后续通知追溯修订原截点。流转定位以流转号和线路联合匹配。发布所用口径见本条脚注。",
  "routing": "取流转中的最高权限。并列取低工时，再同取签发较晚者。保持并列时，分别检验各自回执，禁止按编号、来源或行序取舍。"
             "先选路径，再核期间、口径、最低复核数及工时上限。全部条件都满足才可发布，不能改派。同级意见一致可合并，只计一次。无流转路径则沿用初版。"
             "终局裁决只对指定接件及线路有效，自当次起永久排除该组其余主张，仍须核验指定路径。核可的临时指令按所列时次执行，只在所属更正单有效期内适用。",
  "excel": "回执依次为发布批次、口径、最低复核数、承办工时。复核格式为结论和确认时次。工作簿的签批归档与 Word 字段顺序一致。凭据补录表的合并标题和状态栏批注是复核规则的组成部分。",
  "publication": "限发布批次 P-2612。最低复核数按相对季度初版、名单标记有变化的酒店家数计算，恰好达到也通过。每次结算同步相应图表、内嵌数据与配套表。"
}
PROCEDURE = (
 "以当期有效更正单核算台账和 Word 经营结论。视图审批只限制简报发布。初版是第一份原稿，之后每轮独立重判当前应有状态。"
 "每种可能补件组合下，对每张图判为发布、沿用初版或同权争议。并列双方各自的发布结论相反才算争议。"
 "若改变某一张未知凭据而保持其他凭据不动，能在任一组合中改变上述三种结论，则只报该视图所有这类关键缺票。"
 "没有关键缺票、但始终争议时，报待终裁的两个签批号。只有确定发布者采用当前名单并各占一次承办工时。其余一律使用初版名单，释放相关占用。"
 "例外上报只列当期暂停项，原段写成“视图号 缺件 HX编号,HX编号”或“视图号 终裁 LR编号,LR编号”，用实际编号，单张缺票只写一项。事项间用分号，顺序不限，无则填“无”。"
 "更正单撤回时恢复初版收入、经营结论与全部发布视图，不再有本单暂停项。已撤单不复活，独立预留和已补票不随更正单撤销。")
LEDGER = (
 "每次按通知更新凭据补录表对应状态，撤销的清空。每次结算在工时流水的结算合计前插入一行，按通知单号记账。C 为当前采用更正名单的图数，D 为当前独立预留合计，E 为本次总占用减上次总占用。"
 "总占用包含预留和所有在用视图的承办工时。B 至 E 填静态值，F 用上行累计加本行净变动的公式。保留历史各行，沿用期初行样式。"
 "合计行 E 用公式对全部明细净变动求和，F 用公式引用最后一笔累计。第 3 行本期占用公式随合计位置调整。C 列整数验证和 E 列负数条件格式严格覆盖期初至最后明细，不能覆盖合计行。"
 "工时结转原段按初版格式同时写合计行 F 的新地址和小时数。现行单号只写生效更正单，无则写初版。")
COMMON = ("每轮就地交付原名三份 Office 文件。依公开材料完成当次业务办理、结算与发布，保留不受影响的原生内容、结构、样式、公式、验证、批注及脚注。"
          "留意 Word 脚注及凭据补录表的单元格批注。原文例外和结转段保留标签与分隔符。酒店名单按编号升序，多个编号以英文逗号和空格分隔。"
          "每次修改前在工作目录 edit_reasons.jsonl 按位置追加简短记录，每行 JSON 仅含 file、location、before、after、source、reason 六个非空字符串。"
          "新增位置的 before 填 <empty>。图和内嵌数据可合写，配套表另记。此日志单独留存。")
def notice(n,e):
    reviews="、".join(k+" "+(v or "撤销原结论，状态清空，重新作为缺件") for k,v in e.get("review",{}).items())
    if n==1:
        text=(f"已批准更正 monthly_operations-04（hotels-02）的不含税月收入，由 {logic.INITIAL} 元改为 {e['amount']} 元，不限工时。"
              f"独立任务 FY-301 即日起预留 {e['book']['FY-301']} 小时。此后各单均针对同一经营记录。")
    elif n==2:
        text=(f"补录 {reviews}。本通知另附已核可的临时会签，仅随 {e['temporary']} 有效。在时次 1240，对接件"
              + "、".join(e["clear"])+f" 下的所有版本办理解除，同时对 {e['pause']} 办理挂起。该会签已于 1290 确认。")
    elif n in (3,7):
        text=f"核可撤回 {e['target']}，该单及其临时会签一并终止。"
        if n==3: text+="工时流水的临记栏停用，请删除该整列，将其右侧本期占用公式随列左移，其他列和合并标题不变。"
        else: text+=f"另解除 {e['cancel_book']} 的预留，其他独立任务不受影响。"
    elif n==4:
        text=f"另批新单，收入改为 {e['amount']} 元，每条发布路径限 {e['cap']} 小时（含）。补录 {reviews}。"
    elif n==5:
        text=f"更正既往复核，{reviews}。原单仍有效。"
    elif n==6:
        text=(f"终局裁决采信 {e['only']}。另登记 {e['book_id']}，按第 {e['book_count_from']} 次结算当时每张已发布更正名单的图预留一小时。"
              "该预留独立存续，不随后续图数变化。")
    else:
        text=(f"批准新单，收入按第 {e['amount_from']} 次结算采用的月收入增加 {e['add']} 元。单条路径工时上限取第 {e['cap_from']} 次结算"
              f"当时的发布图数加 {e['extra']} 小时（含）。补录 {reviews}。另有终局裁决采信 {e['only']}，此前终局裁决继续有效。")
    return f"# 酒店季度复核  2025-Q4\n\n第 {n} 次结算  {e['id']}\n\n{text}\n\n{COMMON}\n"


def report(row):
    return "；".join(f"{v} "+("缺件 " if codes[0].startswith("HX") else "终裁 ")+",".join(codes)
                    for v,codes in sorted(row["holds"].items())) or "无"


def surfaces(graph,old,new,event,layout,facts,excel,step):
    scope={v:{"update":v in step["live"]} for v in facts["handoff"]}
    slots,b,a,_,cells,pol,key=render(graph,old,new,event,layout,facts,scope,"C")
    for slot in slots:
        k=slot["node_id"]
        if k.startswith("conflict.signatures.") and slot["label"].split()[-1] in excel:
            slot.update(file="excel",role="evidence")
            del pol[k]
    for name,value in {**WORD,"procedure":PROCEDURE}.items():
        node="conflict."+("procedure" if name=="procedure" else "rule."+name)
        b[node]=a[node]=pol[node]=value
    for k,label,role,before,after in [
        ("contract","结算要求","policy",LEDGER,LEDGER),
        ("holds","例外上报","output","无",report(step)),
        ("active","现行单号","output",KEEP,step["active"]),
        ("close","工时结转","output","工时流水!F7 = 0 小时",f"工时流水!F{7+step['turn']} = {step['total']} 小时")]:
        slots.append(dict(node_id="batch."+k,file="word",role=role,label=label))
        b["batch."+k],a["batch."+k]=before,after
        if role=="policy":pol["batch."+k]=before
    return slots,b,a,cells,pol,key


def add_footnote(path,text=FOOT):
    from docx.opc.part import Part
    from docx.opc.packuri import PackURI
    from docx.opc.constants import RELATIONSHIP_TYPE as RT, CONTENT_TYPE as CT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc=Document(path)
    para,=[p for p in doc.paragraphs if p.text.startswith(RULE_LABELS["archive"]+native.TEXT_SEPARATOR)]
    ref=OxmlElement("w:footnoteReference")
    ref.set(qn("w:id"),"1")
    run=para.add_run()
    run.font.superscript=True
    run._r.append(ref)
    root=OxmlElement("w:footnotes")
    for idx,kind in [("-1","separator"),("0","continuationSeparator"),("1",None)]:
        el=ET.SubElement(root,qn("w:footnote"),{qn("w:id"):idx})
        r=ET.SubElement(ET.SubElement(el,qn("w:p")),qn("w:r"))
        if kind:
            el.set(qn("w:type"),kind)
            ET.SubElement(r,qn("w:"+kind))
        else:
            ET.SubElement(r,qn("w:footnoteRef"))
            ET.SubElement(r,qn("w:t")).text=" "+text
    part=Part(PackURI("/word/footnotes.xml"),CT.WML_FOOTNOTES,ET.tostring(root,encoding="UTF-8",xml_declaration=True),doc.part.package)
    doc.part.relate_to(part,RT.FOOTNOTES)
    doc.save(path)


def schedules(root,series,keys):
    runtime=Path(os.environ.get("OFFICE_NODE_ROOT",Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node"))
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/"node_modules").symlink_to(runtime/"node_modules")
        shutil.copyfile("office_ceiling_ledger.mjs",d/"ledger.mjs")
        write(d/"ledger.json",dict(series=[{k:r[k] for k in ("raw","reserve","count","delta")} for r in series],
                                   caption=CAPTION,note=NOTE,keys=keys))
        subprocess.run([runtime/"bin/node","ledger.mjs"],cwd=d,check=True)
        dest=root/"forms"
        dest.mkdir()
        for p in (*d.glob("*.xlsx"),*d.glob("*.png")):
            shutil.copyfile(p,dest/p.name)


def transplant(path, donor):
    """Integrate the two rendered schedules into a Worldloom fixture, preserving existing style IDs."""
    book=load_workbook(path)
    form=load_workbook(donor)
    for src in form:
        dest=book.create_sheet(src.title)
        dest.sheet_view.showGridLines=False
        for col,dim in src.column_dimensions.items():
            dest.column_dimensions[col]=copy(dim)
            dest.column_dimensions[col].parent=dest
        for row in src:
            for cell in row:
                if cell.value is None and not cell.has_style: continue
                to=dest[cell.coordinate]
                to.value=cell.value
                for prop in ("font","fill","border","alignment","number_format","protection"):
                    setattr(to,prop,copy(getattr(cell,prop)))
                if cell.comment: to.comment=copy(cell.comment)
        for line in src.merged_cells.ranges:
            dest.merge_cells(str(line))
        dest.data_validations=deepcopy(src.data_validations)
        dest.conditional_formatting=deepcopy(src.conditional_formatting)
        for rule in dest.conditional_formatting:
            for item in rule.rules:
                item.dxfId=None
        dest.sheet_properties.pageSetUpPr.fitToPage=True
        dest.page_setup.fitToWidth=1
    book.calculation.calcMode="autoNoTable"
    book.calculation.iterate=True
    book.calculation.iterateCount=100
    book.calculation.iterateDelta=.001
    book.save(path)
    book.close()
    form.close()


def recover(directory):
    facts,rules,hints=read_facts(directory)
    ensure(not hints and all(rules[RULE_LABELS[k]]==v for k,v in WORD.items()),"public rule readback")
    book=load_workbook(directory/"review.xlsx")
    extra=[]
    for sheet in book:
        for label,value in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
            if str(label).startswith("签批归档 "):
                sig=label.split()[-1]
                fields=value.split(" / ")
                for col in (3,5): fields[col]=int(fields[col])
                ensure(sig not in facts["signatures"],"duplicate signature")
                facts["signatures"][sig]=tuple(fields)
                extra.append(sig)
    facts["time_lanes"]=[]
    sh=book["凭据补录"]
    ensure(sh["B2"].value==CAPTION and sh["C5"].comment and sh["C5"].comment.text==NOTE,"batch evidence")
    ensure(sorted(c.value for c in sh["B"][5:11])==logic.gaps(facts) and all(c.value is None for c in sh["C"][5:11]),"missing status")
    with ZipFile(directory/"policy.docx") as z:
        texts=ET.fromstring(z.read("word/footnotes.xml")).xpath('//*[local-name()="t"]/text()')
        ensure("".join(texts).strip()==FOOT and len(ET.fromstring(z.read("word/document.xml")).xpath('//*[local-name()="footnoteReference"]'))==1,"footnote")
    book.close()
    return facts,sorted(extra)


def prepare(root,archive):
    ensure(not root.exists(),"fresh specimen directory required")
    root.mkdir(parents=True)
    graph,prior,cfg=retrieve(archive)
    old,corrected,event=history(graph,prior)["release"]
    facts,excel,events=logic.design()
    write(root/"protocol.json",dict(id=logic.RUN,seed=logic.SEED,base=cfg["graph_source"]["sha256"],business_graphs=1,
        turns=8,model="gpt-6.2-sol",effort="medium",independent_sessions=1,
        extensions_allowed=False,first_delivery_per_turn=True,events=events,
        condition="Freeze strength before acceptance. Never advance from one base to scale.",
        triage=["ambiguity","grader fragility","observed behavior"],ablation=["history","structure","embedded","dirty","conflict"]))
    series,pivotal=logic.evidence(facts,events)
    schedules(root,series,logic.gaps(facts))
    slots_all=[]
    for r in series:
        sources=deepcopy({k:old[k] for k in graph["objects"]})
        sources[event["source"]][event["record_index"]][event["field"]]=r["income"]
        new=graph_evaluate(graph,sources)
        program_office.check_reference(graph,old,new)
        ensure(len(old[graph["targets"][0]]^new[graph["targets"][0]])==(2 if r["active"]!=KEEP else 0),"roster dependency")
        slots,b,a,cells,pol,key=surfaces(graph,old,new if r["active"]!=KEEP else corrected,event,cfg["source_layout"],facts,excel,r)
        if r["active"]==KEEP:
            a.update({k:v for k,v in b.items() if not k.startswith("batch.")})
        slots_all.append((slots,b,a))
        r["roster"]=sorted(new[graph["targets"][0]])
        r["summary"]={k:native.serial(new[k]) for k in graph["targets"][1:]}
    public=root/"initial"
    slots,b,_=slots_all[0]
    readable_layout(public,slots,b,ppt_size="xlong",files=native.BUSINESS_FILES,title=graph["title"])
    base=root/"base"
    shutil.copytree(public,base)
    add_footnote(base/"policy.docx")
    for name in NATIVE_FILES: shutil.copyfile(base/name,public/name)
    transplant(public/"review.xlsx",root/"forms/form0.xlsx")
    for name in NATIVE_FILES:normalize_office(public/name)
    bindings=native.native_locations(public,slots,b,files=native.BUSINESS_FILES)
    write(root/"bindings.json",bindings)
    write(root/"graph.json",graph)
    write(root/"input_map.json",dict(cells=cells,policies=pol,key=key,event=event))
    for r,(_,before,after) in zip(series,slots_all,strict=True):
        number=r["turn"]
        stage=root/f"T{number}"
        stage.mkdir()
        ref=stage/"reference"
        (stage/"instruction.md").write_text(notice(number,r["raw"]))
        native.patch_reference(base,ref,bindings,before,after,files=native.BUSINESS_FILES)
        transplant(ref/"review.xlsx",root/f"forms/form{number}.xlsx")
        for name in NATIVE_FILES: normalize_office(ref/name)
        write(stage/"expected.json",{k:native.serial(v) for k,v in after.items()})
        write(stage/"state.json",r)
        if number==1: shutil.copyfile(stage/"instruction.md",public/"instruction.md")
    write(root/"original.json",{k:native.serial(v) for k,v in b.items()})
    found,excel_found=recover(public)
    ensure(found==facts and excel_found==excel,"serialized claims disagree")
    write(root/"facts.json",logic.packed(found))
    write(root/"pivotal.json",pivotal)
    print("Built single eight-turn specimen",root,flush=True)


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
