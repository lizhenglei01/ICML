"""Post-hoc readback of the two publication rounds. Does not call a model or change scores."""
from __future__ import annotations

import argparse
from collections import defaultdict
from io import BytesIO
import json
from pathlib import Path
import re

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from research_archive import digest, read, write


def single(items):
    result, = items
    return result


def read_public(folder):
    sheets = load_workbook(folder/"review.xlsx",data_only=True).worksheets
    paras = [p.text for p in Document(folder/"policy.docx").paragraphs]
    deck = Presentation(folder/"briefing.pptx")
    contacts = {}
    for page,slide in enumerate(deck.slides,1):
        for obj in slide.shapes:
            if obj.has_text_frame and obj.text.startswith("交接锚点 "):
                view,record,lane = re.fullmatch(r"交接锚点 (V\d+) — (JC-\d+) / (LX-\d+)", obj.text).groups()
                contacts[view] = [record,lane,page]
    terms = single(t.table for t in deck.slides[4].shapes if t.has_table)
    publication = single(r.cells[1].text for r in terms.rows if r.cells[0].text=="简报发布约定")
    return {"contacts":contacts, "word":paras, "data":list(sheets[0].values), "revision":sheets[1]["B4"].value,
            "rule":publication}


def alternative_orders(material, cap, delta):
    """Independently read public warrants. Compare two orders; everything else is held fixed."""
    positions, flows, reviews, receipts = {}, {}, {}, {}
    for i,(label,text) in enumerate(material["data"],1):
        if not isinstance(label,str) or not isinstance(text,str):
            continue
        fields = text.split(" / ")
        key = label.split()[-1]
        if label.startswith("流转定位 "):
            flows[tuple(fields[:2])] = (fields[2],i)
        elif label.startswith("拟执行回执 "):
            receipts[key] = (fields,i)
        elif label.startswith("操作复核 "):
            reviews[key] = (fields,i)
    authorized = single(re.findall(r"仅线路 (LX-\d+)",material["word"][74]))
    tc,period,basis = re.search(r"截点 (\d+)。承办回执限 (P-\d+)、(S-\d+)",material["rule"]).groups()
    tc = int(tc)
    events,signs = defaultdict(list),defaultdict(list)
    for para,text in enumerate(material["word"],1):
        if text.startswith(("签批归档 LR-","变更流水 TX-")):
            header,values = text.split(" — ")
            item = header.split()[-1]
            record,lane,version,clock,*rest = values.split(" / ")
            if item.startswith("LR-"):
                signs[record,lane].append((para,item,version,int(clock),*rest))
            else:
                action,check = rest
                (answer,when),row = reviews[check]
                events[record,lane,version].append(dict(id=item,paragraph=para,clock=int(clock),action=action,
                    check=check,review_row=row,review=answer,effective=answer=="核可" and max(int(when),int(clock))<=tc))
    for view,(record,lane,page) in material["contacts"].items():
        ranked = []
        for para,item,version,clock,status,level,flow in signs[record,lane]:
            ticket,flowrow = flows[flow,lane]
            (p,b,minimum,hours),row = receipts[ticket]
            changes = events[record,lane,version]
            actions = sorted((e['clock'],e['action']) for e in changes if e["effective"] and e['clock']>=clock)
            if len({t for t,_ in actions})!=len(actions):
                raise ValueError("The post-hoc fixture is limited to distinct event times")
            active = (status=="签批" and clock<=tc and not any(op=="作废" for _,op in actions)
                      and (not actions or actions[-1][1]=="解除") and (p,b)==(period,basis))
            if not active:
                continue
            ranked.append(dict(claim=item,para=para,version=version,time=clock,authority=int(level),flow=flow,
                flow_row=flowrow,receipt=ticket,receipt_row=row,minimum=int(minimum),hours=int(hours),actions=changes))
        def order(r):
            if lane==authorized:
                return -r["time"],-r["authority"],r["hours"]
            return -r["authority"],r["hours"],-r["time"]
        ranked.sort(key=order)
        if len({order(x) for x in ranked})!=len(ranked) or not ranked:
            raise ValueError("The two observed release rounds require a unique active highest claim")
        winner=ranked[0]
        first=next((x for x in ranked if x["minimum"]<=delta),None)
        positions[view]=dict(record=record,lane=lane,table_page=page-1,chart_page=page,
           decision="time_first" if lane==authorized else "authority_first",eligible_claims=ranked,
           mandated=winner["claim"],filtered=first["claim"] if first else None,
           priority_then_threshold=winner["minimum"]<=delta and winner["hours"]<=cap,
           threshold_then_priority=bool(first and first["hours"]<=cap))
    return positions


def file_evidence(folder, page, record):
    slides = Presentation(folder/"briefing.pptx").slides
    table = single(t.table for t in slides[page-2].shapes if t.has_table)
    chart = single(t.chart for t in slides[page-1].shapes if t.has_chart)
    book = load_workbook(BytesIO(chart.part.chart_workbook.xlsx_part.blob),data_only=True)
    issued = load_workbook(folder/"review.xlsx",data_only=True).worksheets[2]
    values = {"B"+str(i):val for i,(label,val) in enumerate(issued.values,1)
              if isinstance(label,str) and label.endswith(" "+record)}
    return {"table":{r.cells[0].text:int(r.cells[1].text) for r in list(table.rows)[1:]},
            "cache":dict(zip([c.label for c in chart.plots[0].categories],chart.series[0].values,strict=True)),
            "embedded":dict(list(book.active.values)[1:]),"accounts":values}


def audit(root):
    ids=read(root/"dispatch_freeze.json")["cases"]
    initial = root/"tasks"/ids["release"]/"public"
    source = root/"tasks"/ids["reissue"]/"public"
    material = read_public(source)
    if material!=read_public(initial):
        raise ValueError("public business rules, signatures, data or handoffs changed")
    proofs={}
    for k in ("release","reissue"):
        run=root/"first_submissions"/ids[k]
        seq = root/"tasks"/ids[k]/"public"
        prompt=(seq/"instruction.md").read_text()
        cap=int(re.search(r"不超过 (\d+) 小时",prompt)[1]) if k=="reissue" else float("inf")
        before=load_workbook(seq/"review.xlsx",data_only=True).worksheets[2]
        after=load_workbook(run/"first_delivery/review.xlsx",data_only=True).worksheets[2]
        delta=sum(before["B"+str(i)].value!=after["B"+str(i)].value for i in range(5,9))
        positions=alternative_orders(material,cap,delta)
        observed=[]
        for v,info in positions.items():
            orig=file_evidence(seq,info["chart_page"],info["record"])
            actual=file_evidence(run/"first_delivery",info["chart_page"],info["record"])
            if not (actual["table"]==actual["cache"]==actual["embedded"]):
                raise ValueError("partial chart difference, needs separate review")
            if actual["table"]!=orig["table"]:
                observed.append(v)
            info.update(before=orig,after=actual)
        expected=sorted(v for v,r in positions.items() if r["priority_then_threshold"])
        alternate=sorted(v for v,r in positions.items() if r["threshold_then_priority"])
        # Only now compare with the pre-registered private answer and the actual tool transcript.
        frozen=read(seq.parent/"private/difficulty_manifest.json")
        if expected!=sorted(frozen["required"]) or len(positions)!=12 or delta!=2:
            raise ValueError("independent calculation did not reproduce sealed answers")
        commands={}
        for line in (run/"events.jsonl").read_text().splitlines():
            event=json.loads(line)
            item=event.get("item",{})
            if event["type"]=="item.completed" and item.get("type")=="command_execution":
                commands[item["id"]]=item['command'].splitlines()
        step,lo,hi=("item_10",119,141) if k=="release" else ("item_7",83,103)
        proofs[k]=dict(views=positions,correct=expected,alternative=alternate,actual=sorted(observed),
                       changed_hotels=delta,observed_matches_alternative=sorted(observed)==alternate,
                       extra=sorted(set(observed)-set(expected)),missing=sorted(set(expected)-set(observed)),
                       events_sha256=digest(run/"events.jsonl"),item=step,lines={str(i):commands[step][i-1] for i in range(lo,hi+1)})
    return {"diagnostic_only":True,"model_calls":0,"score_changes":0,"same_policy_and_routes":True,
            "word":{str(i):material['word'][i-1] for i in (34,35,36,75)},
            "excel":material["revision"],"ppt":material["rule"],"rounds":proofs}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=audit(args.run)
    if args.output.exists() and read(args.output)!=result:
        raise ValueError("Will not replace an existing diagnosis")
    write(args.output,result)
    for k,r in result["rounds"].items():
        print(k,r["correct"],r["alternative"],r["actual"])
