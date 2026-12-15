"""Approval/version fixtures with independent opaque aliases and visible scope rules."""
from __future__ import annotations

from copy import deepcopy
from random import Random
import re
import sqlite3

VERSIONS = ("R01", "R02", "R03", "R04")
REASONS = ("period", "basis", "revoked", "threshold")
CHART = "发布视图 "
POLICY = "签发复核规则"
FIELDS = {
    "xlsx": {"route":"流转联结 ", "receipt":"核验凭据 ", "gate":"撤回复核 "},
    "word": {"approval":"签批流水 ", "withdraw":"撤回流水 "},
    "ppt": {"handoff":"交接联 "},
}


def separated_aliases(rng, prefix, n, lower, upper):
    candidates = list(range(lower,upper))
    rng.shuffle(candidates)
    chosen = set()
    for value in candidates:
        if value-1 not in chosen and value+1 not in chosen:
            chosen.add(value)
            if len(chosen)==n:
                break
    assert len(chosen)==n
    values = list(sorted(chosen))
    rng.shuffle(values)
    return iter(f"{prefix}-{v:04d}" for v in values)


def version_plans(seed):
    versions = list(VERSIONS)*12
    Random(seed).shuffle(versions)
    return [versions[i:i+12] for i in range(0,len(versions),12)]


def generate(seed, variant, family, winners, affected):
    """Generate equivalent workflows and sample aliases independently of outcomes."""
    rng = Random(seed)
    aliases = Random(seed+97*(1 + "ABC".index(variant)))
    compact = variant == "C"
    def codes(prefix,n,near_lower):
        return separated_aliases(aliases,prefix,n,near_lower if compact else 1000,near_lower+1000 if compact else 9900)
    dockets = codes("JC",12,4000)
    routes = codes("FL",48,5000)
    receipts = codes("PV",96,6000)
    gates = codes("HX",24,7000)
    approvals = codes("LR",60,2000)
    notices = codes("TX",24,3000)
    lane, other_lane = "L-" + str(aliases.randrange(21,46)), "L-" + str(aliases.randrange(61,86))
    period, earlier, basis, alternate_basis = "P-2612","P-2611","S-4101","S-4107"
    pattern = [set() for _ in range(4)] + [{reason} for reason in REASONS]
    pattern += [set(rng.sample(REASONS,rng.choice((1,2,2,3)))) for _ in range(4)]
    rng.shuffle(pattern)
    rival_policy = Random(seed+193)
    rival_gain = rival_policy.choice([i for i,reasons in enumerate(pattern) if reasons])
    rival_loss = rival_policy.choice([i for i,reasons in enumerate(pattern) if not reasons])
    views = sorted(f"V{i}" for i in rng.sample(range(101,999),12))
    evidence = {"window":(period,basis),"priority":family,"route":{},"receipt":{},"gate":{},
                "approval":{},"withdraw":{},"handoff":{}}
    expected = {}
    semantic_routes = {}
    for i,(view,conditions,winner) in enumerate(zip(views,pattern,winners,strict=True)):
        rival_eligible = i==rival_gain or (i!=rival_loss and rival_policy.choice((True,False)))
        rival_withdrawn = not rival_eligible and rival_policy.choice((True,False))
        expected[view] = sorted(conditions)
        docket = next(dockets)
        # Keep two or three approved rivals, plus the one later draft.
        available = [v for v in VERSIONS if v!=winner]
        rng.shuffle(available)
        other, older, draft = available
        raw_moments = sorted(rng.sample(range(101,890),4))
        older_time, first, second, draft_time = raw_moments
        approved = {winner:(first if family=="authority_first" else second,2 if family=="authority_first" else 1,"签批"),
                    other:(second if family=="authority_first" else first,1 if family=="authority_first" else 2,"签批"),
                    older:(older_time,1,"签批" if rng.choice((True,False)) else "存档"),
                    draft:(draft_time,2,"拟稿")}
        for version in VERSIONS:
            time, authority, status = approved[version]
            route = next(routes)
            semantic_routes[view,version] = route
            evidence["approval"][next(approvals)] = (docket,lane,version,time,status,authority,route)
            for route_lane in (lane,other_lane):
                receipt = next(receipts)
                evidence["route"][route,route_lane] = receipt
                # The rival may have the apparently correct payload. The two
                # lanes deliberately share the route, with different receipts.
                if version == winner and route_lane == lane:
                    profile = (earlier if "period" in conditions else period,
                               alternate_basis if "basis" in conditions else basis,
                               affected+1 if "threshold" in conditions else affected)
                elif route_lane == other_lane:
                    profile = (period if "period" in conditions else earlier,basis,affected)
                elif version == other:
                    profile = (period if rival_eligible else earlier,basis,affected)
                else:
                    profile = (period if conditions else earlier,basis,affected)
                evidence["receipt"][receipt] = profile
        decoy_moment = draft_time+15
        evidence["approval"][next(approvals)] = (docket,other_lane,winner,decoy_moment,"签批",2,
                                                   semantic_routes[view,winner])
        for target in (winner,other):
            gate = next(gates)
            authorized = rival_withdrawn if target==other else "revoked" in conditions
            evidence["gate"][gate] = "复核通过" if authorized else "仍待复核"
            evidence["withdraw"][next(notices)] = (docket,lane,target,draft_time+45,gate)
        evidence["handoff"][view] = (docket,lane,
            (period if not conditions else earlier) if variant=="A" else None,
            basis if variant=="A" else None)
    order = Random(seed+913)
    for kind in ("route","receipt","gate","approval","withdraw"):
        rows = list(evidence[kind].items())
        order.shuffle(rows)
        evidence[kind] = dict(rows)
    return evidence, expected


def resolve(data, variant, affected, *, fixed_version=None, omit=()):
    ranks = (lambda item:(item[5],item[3])) if data["priority"]=="authority_first" else (lambda item:(item[3],item[5]))
    result = {}
    for view,(docket,lane,direct_period,direct_basis) in data["handoff"].items():
        candidates = [(key,row) for key,row in data["approval"].items()
                      if row[:2] == (docket,lane) and row[4]=="签批" and (fixed_version is None or row[2]==fixed_version)]
        if not candidates:
            result[view] = {"update":False,"reasons":["no_approval"]}
            continue
        assert len({ranks(row) for _,row in candidates}) == len(candidates)
        approval_id, (_,_,ver,clock,_,authority,route) = max(candidates,key=lambda pair:ranks(pair[1]))
        receipt = data["route"][route,lane]
        period,basis,minimum = data["receipt"][receipt]
        notices = [(key,ticket) for key,ticket in data["withdraw"].items()
                   if ticket[:3]==(docket,lane,ver) and ticket[3]>clock]
        active = [key for key,ticket in notices if data["gate"][ticket[4]]=="复核通过"]
        target_period,target_basis = data["window"]
        failures = {"period":period!=target_period,"basis":basis!=target_basis,
                    "revoked":bool(active),"threshold":affected<minimum}
        reasons = sorted(name for name,triggered in failures.items() if triggered and name not in omit)
        update = (direct_period,direct_basis)==data["window"] if variant=="A" else not reasons
        result[view] = {"update":update,"reasons":reasons,"docket":docket,"lane":lane,"approval":approval_id,
                        "winner":ver,"clock":clock,"authority":authority,"route":route,"receipt":receipt,
                        "period":period,"basis":basis,"minimum":minimum,"notices":[key for key,_ in notices],
                        "active_withdrawals":active,
                        "proof_steps":{"ppt_handoff":view,"word_approval":approval_id,"excel_route":[route,lane],
                                       "excel_receipt":receipt,"word_withdrawals":[key for key,_ in notices],
                                       "excel_withdrawal_checks":[ticket[4] for _,ticket in notices]}}
    return result


def selected(result):
    return {view for view,record in result.items() if record["update"]}


def independent_scope(data, variant, affected):
    """Evaluate scope independently from the generator and Python evaluator."""
    period,basis = data["window"]
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE view(key,docket,lane,period,basis);
            CREATE TABLE approval(key,docket,lane,version,clock,status,authority,route);
            CREATE TABLE withdrawal(key,docket,lane,version,clock,gate);
            CREATE TABLE gate(key,status);
            CREATE TABLE route(key,lane,receipt);
            CREATE TABLE receipt(key,period,basis,minimum);
        """)
        for table,key in (("view","handoff"),("approval","approval"),("withdrawal","withdraw"),
                          ("gate","gate"),("receipt","receipt")):
            rows = [(name, *(value if isinstance(value,tuple) else (value,))) for name,value in data[key].items()]
            db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in rows[0])})",rows)
        db.executemany("INSERT INTO route VALUES (?,?,?)",[(key,lane,value) for (key,lane),value in data["route"].items()])
        if variant=="A":
            return {view for view, in db.execute("SELECT key FROM view WHERE period=? AND basis=?",(period,basis))}
        order = "authority DESC,clock DESC" if data["priority"]=="authority_first" else "clock DESC,authority DESC"
        rows=db.execute(f"""
           WITH ranked AS (
             SELECT *, ROW_NUMBER() OVER (PARTITION BY docket,lane ORDER BY {order}) AS ordering
             FROM approval WHERE status='签批'
           )
           SELECT v.key FROM view v JOIN ranked a ON a.docket=v.docket AND a.lane=v.lane AND a.ordering=1
           JOIN route t ON t.key=a.route AND t.lane=a.lane JOIN receipt r ON r.key=t.receipt
           WHERE r.period=? AND r.basis=? AND r.minimum<=?
           AND NOT EXISTS(SELECT 1 FROM withdrawal w JOIN gate g ON g.key=w.gate
                  WHERE w.docket=a.docket AND w.lane=a.lane AND w.version=a.version
                  AND w.clock>a.clock AND g.status='复核通过')
        """,(period,basis,affected))
        return {view for view, in rows}


def masked_alternatives(data, variant, affected):
    actual=resolve(data,variant,affected)
    before=selected(actual)
    update=next(iter(sorted(before)))
    blockers={reason:next(k for k,v in actual.items() if v["reasons"]==[reason]) for reason in REASONS}
    alternatives={}
    for field,partner in (("handoff",blockers["basis"]),("approval",blockers["basis"]),("withdrawal",blockers["revoked"]),
                          ("period",blockers["period"]),("basis",blockers["basis"]),("threshold",blockers["threshold"])):
        if variant=="A" and field!="handoff":
            continue
        copy=deepcopy(data)
        left,right=actual[update],actual[partner]
        if field=="handoff":
            copy[field][update],copy[field][partner]=copy[field][partner],copy[field][update]
        elif field=="approval":
            a,b=(list(copy[field][r["approval"]]) for r in (left,right))
            a[-1],b[-1]=b[-1],a[-1]
            copy[field][left["approval"]],copy[field][right["approval"]]=tuple(a),tuple(b)
        elif field=="withdrawal":
            a,b=(copy["withdraw"][r["notices"][0]][-1] for r in (left,right))
            copy["gate"][a],copy["gate"][b]=copy["gate"][b],copy["gate"][a]
        else:
            a,b=(list(copy["receipt"][r["receipt"]]) for r in (left,right))
            index={"period":0,"basis":1,"threshold":2}[field]
            a[index],b[index]=b[index],a[index]
            copy["receipt"][left["receipt"]],copy["receipt"][right["receipt"]]=tuple(a),tuple(b)
        alt=independent_scope(copy,variant,affected)
        assert alt==selected(resolve(copy,variant,affected))==(before-{update})|{partner}
        delta = {}
        for kind in copy:
            if copy[kind]!=data[kind]:
                delta[kind] = [{"key":list(k) if isinstance(k,tuple) else k,"before":v,"replacement":copy[kind][k]}
                               for k,v in data[kind].items() if v!=copy[kind][k]]
        alternatives[field]={"original":sorted(before),"alternative":sorted(alt),"masked_changes":delta}
    return alternatives


def scope_policy(data, variant):
    period,basis = data["window"]
    order = ("签批级别高者优先，同级以时次大者优先" if data["priority"]=="authority_first"
             else "签批时次大者优先，同一时次以级别高者优先")
    rule = ("使用交接联已裁定的期间和口径登记，两项都与更正窗口相符时同步对应发布视图。" if variant=="A" else
            "按交接联的接件号和线路共同匹配签批流水。只考虑动作是签批的记录，"
            f"{order}。撤回流水须匹配同接件、同线路、同签批版本，时次晚于签批且工作簿撤回复核通过，才终止此次签发。"
            "通过后按签批引用的流转号与同一线路在工作簿查凭据，再核对期间、口径和最低复核数。"
            "获批更正导致名单成员状态变动的对象数达到最低复核数，才同步。")
    return (f"更正窗口为 {period}，数据口径为 {basis}。裁决顺序为{order}。"
            f"{rule} 签批流水依次列接件号、线路、版本、时次、动作、级别、流转号。"
            "撤回流水依次列接件号、线路、版本、时次、复核号。流转联结依次列流转号、线路、凭据。核验凭据依次列期间、口径、最低复核数。"
            "名单按对象名称 Unicode 顺序，以英文逗号和空格分隔。")


def parse_policy(text):
    m=re.search(r"更正窗口为 (P-\d+)，数据口径为 (S-\d+)。裁决顺序为签批(时次|级别)",text)
    assert m,text
    period,basis,priority=m.groups()
    return (period,basis), "time_first" if priority=="时次" else "authority_first"
