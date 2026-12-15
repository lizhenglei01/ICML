"""T3 only. Read four public files, without a graph, submission, stored GT or grader.

Two explicitly specified readings are evaluated. Their linguistic admissibility is
a human audit, not inferred from agreement with an existing answer.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

FILES = {"instruction.md", "review.xlsx", "policy.docx", "briefing.pptx"}


def one(xs):
    result, = xs
    return result


def roster(operations, targets, profiles, changed, amount):
    totals = defaultdict(lambda: [0, 0])
    for key, row in operations.items():
        hotel = row["归属酒店编号"]
        totals[hotel][0] += amount if key == changed else row["当月实际营业收入"]
        totals[hotel][1] += row["当月实际经营成本"]
    if set(totals) != set(profiles):
        raise ValueError("unmatched hotel")
    rates = defaultdict(list)
    eligible = {}
    for hotel, (revenue, cost) in totals.items():
        group = profiles[hotel]
        target, ceiling = targets[group]["季度营业收入目标"], targets[group]["季度经营成本上限"]
        rates[group].append(Fraction(revenue, target))
        if revenue >= target and cost <= ceiling:
            eligible[hotel] = ceiling - cost
    means = {key: sum(values)/len(values) for key, values in rates.items()}
    top = min(means, key=lambda key: (-means[key], key))
    hotels = sorted(h for h in eligible if profiles[h] == top)
    return dict(totals=dict(totals), means={k:str(v) for k,v in means.items()},
                top=top, hotels=hotels, headroom=sum(eligible[h] for h in hotels))


def decide(claims, later_first, count, cap, screen_first):
    # Both hypotheses apply the *new order's hours cap* only after selection.
    active = [c for c in claims if c["active"] and (not screen_first or count >= c["minimum"])]
    if not active:
        return {"claim":None, "publish":False, "hours":0, "reason":"no_candidate"}

    def rank(c):
        if later_first:
            return c["time"], c["power"], -c["hours"]
        return c["power"], -c["hours"], c["time"]

    best = max(map(rank, active))
    c = one(x for x in active if rank(x)==best)  # no unresolved tie in T3
    reasons = []
    if count < c["minimum"]:
        reasons.append("minimum")
    if c["hours"] > cap:
        reasons.append("hours")
    return {"claim":c["id"], "publish":not reasons, "hours":0 if reasons else c["hours"],
            "reason":"+".join(reasons) or "published"}


def audit(folder):
    if {p.name for p in folder.iterdir()} != FILES or any((folder/n).is_symlink() for n in FILES):
        raise ValueError("expected the four regular public files only")
    prompt = (folder/"instruction.md").read_text()
    doc = Document(folder/"policy.docx")
    paragraphs = {i:p.text for i,p in enumerate(doc.paragraphs,1)}
    deck = Presentation(folder/"briefing.pptx")
    records, terms, review, _ = load_workbook(folder/"review.xlsx", data_only=True).worksheets
    approved = re.search(r"已另行批准新单 (\S+?)，收入改为 (\d+) 元",prompt)
    order, amount = approved[1], int(approved[2])
    cap = int(re.search(r"工时不超过 (\d+) 小时",prompt)[1])
    operation = re.search(r"复核对象为 (\S+?)（",prompt)[1]
    lane = re.search(r"仅线路 (LX-\d+) 获",paragraphs[75])[1]
    if not ("签发较晚者优先" in terms["B4"].value and "主规以权限较高者为准" in paragraphs[35]
            and "超限不改派" in paragraphs[36]):
        raise ValueError("unknown business policy")
    profiles, views = {}, {}
    for page, slide in enumerate(deck.slides,1):
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text.startswith("交接锚点 "):
                view, ticket, line = re.fullmatch(r"交接锚点 (V\d+) — (JC-\d+) / (LX-\d+)",shape.text).groups()
                views[view]=(ticket,line,page)
            if shape.has_table:
                for row in shape.table.rows:
                    key, val = (c.text for c in row.cells)
                    if key.startswith("参评酒店 · "):
                        profiles[key.split(" · ")[1]]=val
                    if key=="简报发布约定":
                        rule=val
    cutoff, period, basis = re.search(r"截点 (\d+)。承办回执限 (P-\d+)、(S-\d+)",rule).groups()
    cutoff=int(cutoff)
    data=defaultdict(dict)
    links, receipts, checks, reserves = {}, {}, {}, {}
    for n, (label,val) in enumerate(records.values,1):
        if not label:
            continue
        if label.startswith(("酒店月度经营台账 · ", "季度经营目标档 · ")):
            _,key,field = label.split(" · ")
            data[key][field.split("（")[0]]=val
        elif label.startswith("流转定位 "):
            flow,line,ref=val.split(" / ")
            links[flow,line]=(ref,n)
        elif label.startswith("拟执行回执 "):
            receipts[label.split()[-1]]=(val.split(" / "),n)
        elif label.startswith("操作复核 "):
            checks[label.split()[-1]]=(val.split(" / "),n)
        elif label.startswith("原始额度及常规预留 "):
            reserves[label.split()[-1]]=tuple(map(int,val.split(" / ")))
    operations={k:r for k,r in data.items() if k.startswith("monthly_operations-")}
    if operation not in operations or operation not in review["A4"].value:
        raise ValueError("correction key missing or wrong")
    old=roster(operations,data,profiles,operation,review["B4"].value)
    new=roster(operations,data,profiles,operation,amount)
    shown=sorted(label.split()[0] for label,x in review.values if label and "是否列入发布名单" in label and x==1)
    if old["hotels"]!=shown or len(views)!=12:
        raise ValueError("published initial state does not match inputs")
    count=len(set(old["hotels"]) ^ set(new["hotels"]))
    versions, events = defaultdict(list), defaultdict(list)
    for n,text in paragraphs.items():
        if text.startswith(("签批归档 LR-","变更流水 TX-")):
            label,fields=text.split(" — ")
            key=label.split()[-1]
            ticket,line,version,time,*rest=fields.split(" / ")
            if key.startswith("LR-"):
                versions[ticket,line].append((key,n,version,int(time),*rest))
            else:
                op,check=rest
                (state,when),row=checks[check]
                events[ticket,line,version].append(dict(id=key,para=n,time=int(time),operation=op,
                    review=check,review_row=row,answer=state,valid=state=="核可" and max(int(time),int(when))<=cutoff))
    result={}
    for view,(ticket,line,page) in views.items():
        claims=[]
        for key,n,version,clock,status,power,flow in versions[ticket,line]:
            log=events[ticket,line,version]
            active_ops=[e for e in log if e["valid"] and e["time"]>=clock]
            valid=status=="签批" and clock<=cutoff and not any(e["operation"]=="作废" for e in active_ops)
            if active_ops and valid:
                last=max(e["time"] for e in active_ops)
                valid=one({e["operation"] for e in active_ops if e["time"]==last})=="解除"
            ref,linkrow=links[flow,line]
            (p,b,minimum,hours),row=receipts[ref]
            claims.append(dict(id=key,para=n,power=int(power),time=clock,flow=flow,link_row=linkrow,
                               receipt=ref,receipt_row=row,minimum=int(minimum),hours=int(hours),
                               active=valid and (p,b)==(period,basis),events=log))
        opening,reserved=reserves[ticket]
        obj=dict(ticket=ticket,lane=line,page=page,claims=claims,opening=opening,reserved=reserved)
        for name,screen in [("post",False),("pre",True)]:
            d=decide(claims,line==lane,count,cap,screen)
            d.update(balance=opening-reserved-d["hours"],mandate=order if d["publish"] else "初版",
                     roster=new["hotels"] if d["publish"] else old["hotels"])
            obj[name]=d
        result[view]=obj
    return dict(files={n:sha256((folder/n).read_bytes()).hexdigest() for n in sorted(FILES)},
                source_text=dict(prompt=prompt,word={str(i):paragraphs[i] for i in (34,35,36,75)},
                                 excel=terms["B4"].value,ppt=rule),
                original=old,corrected=new,changed=count,cap=cap,order=order,amount=amount,
                operations=len(operations),views=result,
                scopes={mode:sorted(v for v,r in result.items() if r[mode]["publish"]) for mode in ("post","pre")})


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),ensure_ascii=False,indent=2,sort_keys=True))
