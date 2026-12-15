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


def _describe(top, outcomes, no_active, histories=None):
    """Serialize already resolved claims. Identifiers only order the report."""
    top = sorted(top, key=lambda x: x["signature"])
    action = "hold" if len(outcomes) > 1 else ("update" if True in outcomes else "preserve")
    decision = {"action": action, "update": action == "update", "top_claims": top,
                "no_active_possible": no_active, "path": None, "winner": None,
                "reasons": sorted({r for item in top for r in item["reasons"]})}
    if histories is not None:
        decision["histories"] = histories
    if not top:
        decision["reasons"] = ["no_active"]
    if action == "hold":
        uncertain = [c for c in top if c["event_conflicts"]]
        decision["reasons"] = ["incompatible_claims"]
        decision["blocker"] = {
            "parties": [c["signature"] for c in top],
            "event_conflicts": sorted({e for c in uncertain for e in c["event_conflicts"]}),
            "missing_authorization": "同刻相反操作的确认顺序" if uncertain else "同级签批的终局裁决",
            "branches": [{"if_authorized": c["signature"], "receipt": c["receipt"],
                          "action": "update" if c["allows"] else "preserve"} for c in top]
                        + ([{"if_no_active": True, "action": "preserve"}] if no_active else [])}
    elif len(top) == 1 and not top[0]["event_conflicts"]:
        c = top[0]
        decision.update(winner=c["signature"], path=c["receipt"], version=c["version"], hours=c["hours"])
    return decision


def _state(accepted, reopen):
    # A terminal revocation dominates even at the same instant. A later valid
    # confirmation can resolve a simultaneous hold/release, never a revocation.
    groups = {}
    for when, event, action in accepted:
        groups.setdefault(when, {})[event] = action
    state, acted, conflicts = "流转", [], []
    for moment in sorted(groups):
        if state == "作废" and not reopen:
            break
        events = groups[moment]
        acted.extend(sorted(events))
        actions = set(events.values())
        conflicts = []
        if "作废" in actions:
            state = "作废"
        elif actions == {"挂起", "解除"}:
            state, conflicts = "待裁决", sorted(events)
        else:
            state = {"挂起": "挂起", "解除": "流转"}[next(iter(actions))]
    return state, acted, conflicts


def replay(facts, affected, mistake=None, *, fixed_version=None):
    result={}
    for view,(docket,lane) in facts["handoff"].items():
        candidates=[]
        histories={}
        for key,row in facts["signatures"].items():
            d,channel,version,signed,status,level,route=row
            if d!=docket or (channel!=lane and mistake!="wrong_lane") or status!="签批" or (fixed_version and version!=fixed_version):
                continue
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
            state, acted, conflicts = _state(accepted, mistake == "reopen_revoked")
            histories[key]={"signature":row,"state":state,"recognized_events":acted,
                            "event_conflicts": conflicts}
            if state not in ("流转", "待裁决"):
                continue
            receipt=facts["paths"][route,channel]
            period,basis,minimum,hours=facts["estimates"][receipt]
            if mistake=="choose_latest" or (channel in facts.get("time_lanes", ()) and mistake != "authority_only"):
                rank=(signed,level,-hours)
            elif mistake=="ignore_cost":
                rank=(level,signed,-hours)
            else:
                rank=(level,-hours,signed)
            reasons = [x for x, failed in (("period", period != WINDOW[0]), ("basis", basis != WINDOW[1]),
                       ("threshold", minimum > affected)) if failed and mistake != "omit_publication_window"]
            candidates.append((rank, {"signature": key, "receipt": receipt, "version": version,
                                      "hours": hours, "reasons": sorted(reasons),
                                      "allows": not reasons, "event_conflicts": conflicts}))
        # A disputed operation might disable its path. Retain every possible
        # leader down to the best guaranteed active rank, including all peers.
        floor = max((r for r,c in candidates if not c["event_conflicts"]), default=None)
        top = [c for r,c in candidates if floor is None or r >= floor]
        outcomes = {c["allows"] for c in top}
        if floor is None:
            outcomes.add(False)
        row = _describe(top, outcomes, floor is None, histories)
        row["proof_steps"] = {"handoff": [docket, lane], "claims": row["top_claims"]}
        key = row["winner"]
        if key is not None:
            signature = histories[key]["signature"]
            row["proof_steps"].update(signed_approval=key, route=[signature[-1], signature[1]],
                                      accepted_events=histories[key]["recognized_events"], receipt=row["path"])
        result[view] = row
    return result


def chosen(result):
    return {view for view,row in result.items() if row["update"]}


def independent(facts, affected, *, details=False):
    """Resolve from the public facts using relational windows instead of replaying Python states."""
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE time_lane(lane PRIMARY KEY);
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
        db.executemany("INSERT INTO time_lane VALUES (?)", [(x,) for x in facts.get("time_lanes", ())])
        rows = db.execute("""
          WITH valid AS (
            SELECT s.id,e.action,e.moment,e.id AS event_id,
              MAX(e.moment) OVER (PARTITION BY s.id) AS latest
            FROM sig s JOIN event e USING (docket,lane,version) JOIN gate g ON g.ticket=e.ticket
            WHERE e.moment>s.signed AND e.moment<=:cut AND g.confirmed<=:cut AND g.status='核可'
          ), states AS (
            SELECT id, MAX(action='作废') revoked,
              MAX(moment=latest AND action='挂起') paused,
              MAX(moment=latest AND action='解除') resumed,
              json_group_array(event_id) FILTER (WHERE moment=latest) ids
            FROM valid GROUP BY id
          ), ranked AS (
            SELECT v.id AS view, s.id AS sig, s.version, r.id AS receipt, r.hours,
                   r.period!=:period AS bad_period, r.basis!=:basis AS bad_basis, r.minimum>:n AS too_high,
                   COALESCE(e.paused,0) AS disputed,e.ids,
                   DENSE_RANK() OVER (PARTITION BY v.id ORDER BY
                     CASE WHEN s.lane IN (SELECT lane FROM time_lane) THEN s.signed END DESC,
                     s.level DESC,r.hours,s.signed DESC) AS priority
            FROM view v JOIN sig s USING (docket,lane)
            LEFT JOIN states e ON e.id=s.id
            JOIN path p ON p.route=s.route AND p.lane=s.lane JOIN receipt r ON r.id=p.receipt
            WHERE s.status='签批' AND COALESCE(e.revoked,0)=0
              AND (COALESCE(e.paused,0)=0 OR e.resumed=1)
          ), bounds AS (
            SELECT *, MIN(priority) FILTER (WHERE disputed=0) OVER (PARTITION BY view) AS guaranteed
            FROM ranked
          ), leaders AS (
            SELECT *, NOT (bad_period OR bad_basis OR too_high) AS allows
            FROM bounds WHERE guaranteed IS NULL OR priority<=guaranteed
          )
          SELECT view,sig,version,receipt,hours,bad_period,bad_basis,too_high,disputed,ids,allows,
                 guaranteed IS NULL, MAX(allows) OVER (PARTITION BY view),
                 MIN(allows) OVER (PARTITION BY view)
          FROM leaders
        """,dict(cut=CUTOFF,period=WINDOW[0],basis=WINDOW[1],n=affected))
        import json
        top = {k: [] for k in facts["handoff"]}
        outcomes = {}
        for v,s,ver,r,h,p,b,m,u,ids,ok,none,hi,lo in rows:
            reasons = [k for k, flag in (("basis", b), ("period", p), ("threshold", m)) if flag]
            top[v].append(dict(signature=s,receipt=r,version=ver,hours=h,reasons=reasons,
                               allows=bool(ok), event_conflicts=sorted(json.loads(ids)) if u else []))
            outcomes[v] = ({bool(hi), bool(lo) and not none}, bool(none))
        decisions = {v: _describe(items, *outcomes.get(v, ({False}, True))) for v,items in top.items()}
    if details:
        return decisions
    # Existing unambiguous callers consume the update-only mapping.
    return {v: (d["winner"], d["path"]) if d["winner"] is not None else
            tuple((c["signature"], c["receipt"]) for c in d["top_claims"])
            for v,d in decisions.items() if d["update"]}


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
