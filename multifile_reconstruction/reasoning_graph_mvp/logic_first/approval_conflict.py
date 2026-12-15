"""Approval history with independent state replay and evidence-removal witnesses."""
from __future__ import annotations

from copy import deepcopy
from random import Random
import sqlite3

from .approval_scope_v2 import generate as prior_register

CUTOFF=1320
WINDOW=("P-2612","S-4101")
EXCEL={"paths":"流转定位 ", "estimates":"拟执行回执 ", "checks":"操作复核 "}
WORD={"signatures":"签批归档 ", "events":"变更流水 "}
HANDOFF="交接锚点 "
RULES={
    "signatures":"签批归档字段依次为接件、线路、签批版本、签发时次、签批状态、权限级别、流转号。"
                 "进入签发台账的原件标为签批，拟稿与存档没有签发效力。该版本只对同接件、同线路有效。",
    "events":"变更流水依次列接件、线路、目标版本、记效时次、操作、复核凭据。"
             "操作仅归属相同接件、线路、目标版本；签发前的留痕不作用于该版本。挂起期间不能办理，解除可恢复；"
             "作废的原签批已退出流转，再收到解除也不恢复该签批。挂起和解除冲突时，以最后一次已认可的操作为准。",
    "routing":"签发路径只办理一条：先用仍在流转的最高权限级别，同级由预计工时最低的路径承办，"
              "工时相同用签发时次较晚者。留档保留所有候选，包括工时较短但不在本次有效范围的候选。"
              "承办路径选定后，其办理范围以自身回执为准。不得用另一份回执扩大本次发布。",
    "excel":"流转定位依次列流转号、线路、执行回执。拟执行回执依次列期间、数据口径、最低复核数、预计工时。"
            "操作复核依次列确认状态和确认时次。记效与复核确认均须在发布截点以内，且复核结论为核可，变更才纳入本次状态。",
    "publication":"本次发布截点为 1320，发布期间 P-2612，口径 S-4101。"
                  "承办路径的期间和口径须同时相符，名单状态变动的对象数须达到最低复核数，对应发布视图才纳入本次修订。"
                  "其他视图保存原发布内容。名单按对象名称 Unicode 顺序，以英文逗号和空格分隔。",
    "steps":"处理顺序：按交接锚点找齐同接件同线路签批件，逐版本核对 Excel 复核和 Word 变更，"
             "按截点还原挂起、解除、作废状态；从仍在流转的签批选择最高权限、工时最少、签发较晚的一条路径，"
             "最后核对该路线回执的期间、口径及复核数。",
}


def authored(seed, versions):
    source,_=prior_register(seed,"C","authority_first",versions,2)
    rng=Random(seed+2741)
    home_lane=next(iter(source["handoff"].values()))[1]
    near=("LX-7316","LX-7317")
    lane=lambda original:near[0] if original==home_lane else near[1]
    facts={key:{} for key in ("handoff","signatures","events","paths","estimates","checks")}
    count=0
    for view,(docket,old_lane,_,_) in source["handoff"].items():
        facts["handoff"][view]=(docket,lane(old_lane))
    for (route,old_lane),receipt in source["route"].items():
        facts["paths"][route,lane(old_lane)]=receipt
        period,basis,minimum=source["receipt"][receipt]
        facts["estimates"][receipt]=(period,basis,minimum,rng.randrange(2,37))
    for signature,(docket,old_lane,version,stamp,status,_,route) in source["approval"].items():
        channel=lane(old_lane)
        facts["signatures"][signature]=(docket,channel,version,stamp,status,rng.choice((1,2,2)),route)
        if status!="签批":
            continue
        tail=rng.choice((
            (("挂起",1050,"核可",1065),("解除",1200,"核可",1220)),
            (("挂起",1030,"核可",1050),("解除",1160,"待核",1180)),
            (("作废",1080,"核可",1090),("解除",1260,"核可",1280)),
            (("挂起",1120,"待核",1150),("作废",1370,"核可",1390)),
            (("挂起",1010,"核可",1020),("解除",1160,"核可",1375)),
            (("挂起",1080,"核可",1100),("解除",1210,"核可",1250),("挂起",1280,"核可",1300)),
        ))
        for action,moment,review,approved in tail:
            count+=1
            event=f"JL-{seed%1000:03d}-{count:03d}"
            ticket=f"FH-{rng.randrange(100000,999999)}"
            while ticket in facts["checks"]:
                ticket=f"FH-{rng.randrange(100000,999999)}"
            jitter=rng.randrange(0,8)
            facts["events"][event]=(docket,channel,version,moment+jitter,action,ticket)
            facts["checks"][ticket]=(review,approved+jitter)
    for label in ("events","checks"):
        shuffled=list(facts[label].items())
        rng.shuffle(shuffled)
        facts[label]=dict(shuffled)
    return facts


def replay(facts, affected, mistake=None, *, fixed_version=None):
    result={}
    for view,(docket,lane) in facts["handoff"].items():
        candidates=[]
        histories={}
        for key,row in facts["signatures"].items():
            d,channel,version,signed,status,level,route=row
            if d!=docket or (channel!=lane and mistake!="wrong_lane") or status!="签批" or (fixed_version and version!=fixed_version):
                continue
            acted=[]
            accepted=[]
            for event,(ed,el,ev,when,action,ticket) in facts["events"].items():
                if (ed,el,ev)!=(d,channel,version) or when<=signed:
                    continue
                review,confirmed=facts["checks"][ticket]
                if mistake not in ("future_event","ignore_review") and max(when,confirmed)>CUTOFF:
                    continue
                if mistake=="ignore_review" and when>CUTOFF:
                    continue
                if review!="核可" and mistake!="ignore_review":
                    continue
                accepted.append((when,event,action))
            state="流转"
            for _,event,action in sorted(accepted):
                if state=="作废" and mistake!="reopen_revoked":
                    break
                state={"挂起":"挂起","解除":"流转","作废":"作废"}[action]
                acted.append(event)
            histories[key]={"signature":row,"state":state,"recognized_events":acted}
            if state!="流转":
                continue
            receipt=facts["paths"][route,channel]
            period,basis,minimum,hours=facts["estimates"][receipt]
            if mistake=="choose_latest":
                rank=(signed,level,-hours)
            elif mistake=="ignore_cost":
                rank=(level,signed,-hours)
            else:
                rank=(level,-hours,signed)
            candidates.append((rank,key,receipt,period,basis,minimum,hours))
        if not candidates:
            result[view]={"update":False,"path":None,"histories":histories,"reasons":["no_active"]}
            continue
        _,key,receipt,period,basis,minimum,hours=max(candidates)
        reasons=[x for x,failed in (("period",period!=WINDOW[0]),("basis",basis!=WINDOW[1]),
                                   ("threshold",minimum>affected)) if failed]
        if mistake=="omit_publication_window":
            reasons=[]
        d,channel,version,_,_,_,route=histories[key]["signature"]
        result[view]={"update":not reasons,"path":receipt,"winner":key,"version":version,"hours":hours,
                      "histories":histories,"reasons":reasons,
                      "proof_steps":{"handoff":[d,channel],"signed_approval":key,"route":[route,channel],
                                     "accepted_events":histories[key]["recognized_events"],"receipt":receipt}}
    return result


def chosen(result):
    return {view for view,row in result.items() if row["update"]}


def independent(facts, affected):
    """Resolve from the public facts using relational windows instead of replaying Python states."""
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE view(id,docket,lane);
            CREATE TABLE sig(id,docket,lane,version,signed,status,level,route);
            CREATE TABLE event(id,docket,lane,version,moment,action,ticket);
            CREATE TABLE gate(ticket,status,confirmed);
            CREATE TABLE path(route,lane,receipt);
            CREATE TABLE receipt(id,period,basis,minimum,hours);
        """)
        for table,key,size in (("view","handoff",3),("sig","signatures",8),("event","events",7),
                               ("gate","checks",3),("receipt","estimates",5)):
            db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in range(size))})",
                           [(name,*value) for name,value in facts[key].items()])
        db.executemany("INSERT INTO path VALUES (?,?,?)",[(route,lane,key) for (route,lane),key in facts["paths"].items()])
        rows=db.execute("""
          WITH valid AS (
            SELECT s.id,e.action,e.moment,e.id AS event_id
            FROM sig s JOIN event e USING (docket,lane,version) JOIN gate g ON g.ticket=e.ticket
            WHERE e.moment>s.signed AND e.moment<=? AND g.confirmed<=? AND g.status='核可'
          ), states AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY moment DESC,event_id DESC) AS seq,
                MAX(action='作废') OVER (PARTITION BY id) AS revoked
            FROM valid
          ), ranked AS (
            SELECT v.id AS view,s.id AS sig,r.id,r.period,r.basis,r.minimum,
                   ROW_NUMBER() OVER (PARTITION BY v.id ORDER BY s.level DESC,r.hours,s.signed DESC,s.id DESC) AS rank
            FROM view v JOIN sig s USING (docket,lane)
            LEFT JOIN states e ON e.id=s.id AND e.seq=1
            JOIN path p ON p.route=s.route AND p.lane=s.lane JOIN receipt r ON r.id=p.receipt
            WHERE s.status='签批' AND COALESCE(e.revoked,0)=0 AND COALESCE(e.action,'')!='挂起'
          )
          SELECT view,sig,id,period,basis,minimum FROM ranked WHERE rank=1
        """,(CUTOFF,CUTOFF))
        winners={v:(s,r) for v,s,r,p,b,m in rows if (p,b)==WINDOW and m<=affected}
    return winners


MISTAKES=("future_event","ignore_review","reopen_revoked","wrong_lane","ignore_cost","choose_latest","omit_publication_window")


def witnesses(facts, result, affected):
    """Find an observed receipt or review cell whose value changes the scope if it is hidden."""
    expected=chosen(result)
    found={}
    for view in sorted(result):
        records=result[view]["histories"]
        receipt=result[view]["path"]
        if receipt and "receipt_hours" not in found:
            variant=deepcopy(facts)
            row=variant["estimates"][receipt]
            variant["estimates"][receipt]=(*row[:3],row[-1]+100)
            alternative=chosen(replay(variant,affected))
            if alternative!=expected:
                assert alternative==set(independent(variant,affected))
                found["receipt_hours"]={"hidden_id":receipt,"original":row[-1],"alternative":row[-1]+100,
                                         "scope":sorted(alternative)}
        if "review_status" not in found:
            for key in sorted(records):
                ids=records[key]["recognized_events"]
                for event in ids:
                    ticket=facts["events"][event][-1]
                    variant=deepcopy(facts)
                    status,clock=variant["checks"][ticket]
                    variant["checks"][ticket]=("待核",clock)
                    alternative=chosen(replay(variant,affected))
                    if alternative!=expected:
                        assert alternative==set(independent(variant,affected))
                        found["review_status"]={"hidden_id":ticket,"original":status,"alternative":"待核",
                                                 "scope":sorted(alternative)}
                        break
                if "review_status" in found:
                    break
        if len(found)==2:
            break
    return found


def select(seed,versions):
    rejects=[]
    for attempt in range(80):
        facts=authored(seed+attempt,versions)
        verdict=replay(facts,2)
        target=chosen(verdict)
        probes={mistake:sorted(chosen(replay(facts,2,mistake))) for mistake in MISTAKES}
        differs={key for key,values in probes.items() if set(values)!=target}
        if len(target)!=4 or len(differs)<5 or not {"wrong_lane","ignore_cost"}<=differs:
            rejects.append({"seed":seed+attempt,"required":len(target),"distinguishing_probes":sorted(differs)})
            continue
        proof=witnesses(facts,verdict,2)
        if len(proof)!=2:
            rejects.append({"seed":seed+attempt,"missing_masked_witnesses":True})
            continue
        assert {v:(row["winner"],row["path"]) for v,row in verdict.items() if row["update"]}==independent(facts,2)
        return facts,verdict,probes,proof,rejects,seed+attempt
    raise ValueError(f"Conflict evidence did not meet the registered gates: {rejects}")
