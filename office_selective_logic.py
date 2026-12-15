"""Small sealed conflict and rollback pilot. No model or Office access."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from random import Random
import sqlite3

from multifile_reconstruction.reasoning_graph_mvp.logic_first import approval_conflict as engine

BUILD = "office_selective_build_20261215"
BLIND = "office_selective_blind_20261215"
ORDER = ("adjudication", "release", "withdraw", "reissue")
SEED = 413816
PARSE_VERSION = "office-selective/1"
LANES = ("LX-7316", "LX-7317")
BASELINE = "初版"
SOURCE = "chart_approval_diagnostic_build_20261216"


def sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def ensure(condition, msg):
    if not condition:
        raise ValueError(str(msg))


def dual(facts):
    py = engine.replay(facts, 2)
    sql = engine.independent(facts, 2, details=True)
    reduced = {v:{k:d for k,d in row.items() if k not in ("proof_steps", "histories")} for v,row in py.items()}
    ensure(reduced == sql, "SQL and Python disagree about claims, evidence, action or blocker")
    return py, sql


def packed(facts):
    return {**facts, "paths": {"/".join(k):v for k,v in facts["paths"].items()}}


def make_facts(seed, series):
    rng = Random(seed)
    numbers = iter(rng.sample(range(1000, 9999), 320))
    def key(prefix):
        return f"{prefix}-{next(numbers)}"
    facts = {k:{} for k in ("handoff","signatures","events","checks","estimates","paths")}
    facts["time_lanes"] = [LANES[1]]
    budgets = {}
    views = [f"V{v}" for v in rng.sample(range(101,998),12)]
    versions = ["R01","R02","R03","R04"] * 3
    rng.shuffle(versions)
    lanes = list(LANES) * 6
    rng.shuffle(lanes)
    for i, view in enumerate(views):
        docket, lane = key("JC"), lanes[i]
        facts["handoff"][view] = (docket,lane)
        budgets[docket] = (rng.randrange(30,50), rng.randrange(1,6) if i%3 else 0)
        update = i < 4
        tied = i in (5,8) and not series
        first = versions[i]
        other = rng.choice(sorted(set(versions)-{first}))
        cost, alt_cost = rng.sample(range(3,19), 2)
        # Both are genuine signed claims on the same scope. One accepts the
        # observed count and one rejects it. No file includes a resolved map.
        when = rng.randrange(400,530)
        late = rng.randrange(540,710)
        for primary, ver in ((True,first),(False,other)):
            signature, route, receipt = key("LR"),key("FL"),key("PV")
            superior = primary == (lane == LANES[0])
            signed, level = (when,3) if superior or tied else (late,2)
            hours = cost if primary or tied else alt_cost
            threshold = rng.choice((1,2)) if primary==update else rng.choice((3,4))
            facts["signatures"][signature]=(docket,lane,ver,signed,"签批",level,route)
            facts["paths"][route,lane]=receipt
            facts["estimates"][receipt]=(*engine.WINDOW,threshold,hours)
            # Two reversals remove a nominally superior signature. Reverse the
            # original rank so the remaining party is still the intended one.
            events = []
            if i in (2,9):
                signed,level = ((late,2) if superior else (when,3))
                facts["signatures"][signature]=(docket,lane,ver,signed,"签批",level,route)
                if not primary:
                    events=[("作废","核可"),("解除","核可")]
            elif i in (0,4,10) and primary:
                events=[("挂起","核可"),("解除","核可")]
            elif i in (1,6,7,11) and primary:
                events=[("挂起","待核")]
            for j,(action,status) in enumerate(events):
                eid,hid=key("TX"),key("HX")
                moment=900+100*j+rng.randrange(0,30)
                facts["events"][eid]=(docket,lane,ver,moment,action,hid)
                facts["checks"][hid]=(status,moment+15)
    for section,values in facts.items():
        if isinstance(values,dict):
            items=list(values.items())
            rng.shuffle(items)
            facts[section]=dict(items)
    return facts, budgets


def probes(facts, rows, target):
    """All tests operate on public facts, without using a target to select a route."""
    top = engine.chosen(rows)
    swapped = deepcopy(facts)
    swapped["time_lanes"] = sorted(set(LANES)-set(facts["time_lanes"]))
    alternate = engine.chosen(dual(swapped)[0])
    unique, conflicting = [], {}
    field_values = {}
    def add(name, value, view):
        field_values.setdefault(name,{}).setdefault(str(value),set()).add(view)
    for v, d in rows.items():
        dock,lane=facts["handoff"][v]
        add("lane",lane,v)
        candidates = {}
        for k,h in d["histories"].items():
            _,_,ver,t,_,lvl,rt=h["signature"]
            p=facts["paths"][rt,lane]
            per,basis,cut,hours=facts["estimates"][p]
            for name, val in (("version",ver),("clock",t),("authority",lvl),("threshold",cut),
                              ("cost",hours),("period",per),("basis",basis),("state",h["state"])):
                add(name,val,v)
            if h["state"]=="流转" and (per,basis)==engine.WINDOW:
                candidates[k]=cut<=2
        if len(set(candidates.values()))>1:
            conflicting[v]=candidates
        if d["path"]:
            unique.append((dock,d["path"]))
    from chart_applicability_leak_audit import identifier_guard
    ids=identifier_guard(unique)
    fixed = {v:sorted(engine.chosen(engine.replay(facts,2,fixed_version=v))) for v in ("R01","R02","R03","R04")}
    by_rule = {k:sorted(engine.chosen(engine.replay(facts,2,k))) for k in
               ("authority_only","choose_latest","ignore_review","reopen_revoked")}
    # A one-field test sees a column, not the joined claim and decision.
    exact = []
    for key,values in field_values.items():
        for value,vs in values.items():
            if vs == target or set(rows)-vs == target:
                exact.append([key,value])
    for v in facts["handoff"]:
        ensure(len(rows[v]["histories"])==2, "incomplete signature pair")
    perm = deepcopy(facts)
    for k in perm:
        if isinstance(perm[k],dict):
            perm[k]=dict(reversed(list(perm[k].items())))
    perm["signatures"]={f"X-{i}":row for i,row in enumerate(perm["signatures"].values())}
    perm["events"]={f"Y-{i}":row for i,row in enumerate(perm["events"].values())}
    perm_result=dual(perm)[0]
    invariant=all(r["action"]==perm_result[v]["action"] for v,r in rows.items())
    return {"real_conflicts":conflicting,"real_count":len(conflicting),"identifier_guard":ids,
            "identifier_and_order_invariant":invariant,"fixed_version_assumptions":fixed,
            "conditional_omissions":by_rule,"swapped_priority":sorted(alternate),
            "single_field_exact":exact, "single_fields_checked":sorted(field_values),
            "pass":len(conflicting)>=8 and ids["pass"] and ids["legacy_formula_matches"]==0
            and invariant and not exact and bool(top-alternate) and bool(alternate-top)
            and all(set(x)!=top for x in fixed.values())
            and all(set(by_rule[k])!=top for k in ("authority_only","choose_latest"))}


def witnesses(facts,rows):
    """Two fully specified worlds per masked field. Verify only that field varies."""
    baseline=engine.chosen(rows)
    results={}
    def attempt(label,section,k,i,new):
        alt=deepcopy(facts)
        values=list(alt[section][k])
        before=values[i]
        values[i]=new
        alt[section][k]=tuple(values)
        resolved,_=dual(alt)
        scope=engine.chosen(resolved)
        if scope==baseline:
            return
        def mask(f):
            copy=deepcopy(f)
            r=list(copy[section][k])
            r[i]="?"
            copy[section][k]=tuple(r)
            return sha(packed(copy))
        ensure(mask(alt)==mask(facts), "unmasked evidence changed")
        results[label]={"field":[section,k,i],"from":before,"to":new,"visible_sha256":mask(facts),
                        "original":sorted(baseline),"alternative":sorted(scope),
                        "changed_actions":{v:[rows[v]["action"],r["action"]] for v,r in resolved.items()
                                           if rows[v]["action"]!=r["action"]}}
    for key,r in facts["signatures"].items():
        if "approval" not in results:
            attempt("approval","signatures",key,5,4 if r[5]==2 else 1)
        if "signature_time" not in results:
            attempt("signature_time","signatures",key,3,780)
    for key,r in facts["checks"].items():
        if "review" not in results:
            attempt("review","checks",key,0,"核可" if r[0]=="待核" else "待核")
    for key,r in facts["events"].items():
        if "withdrawal" not in results and r[4]=="作废":
            attempt("withdrawal","events",key,4,"挂起")
    for v in sorted(baseline):
        for label,i,x in [("period",0,"P-2611"),("basis",1,"S-4107"),("threshold",2,4)]:
            if label not in results:
                attempt(label,"estimates",rows[v]["path"],i,x)
    for v,d in rows.items():
        if d["action"]=="hold":
            for claim in d["top_claims"]:
                s=claim["signature"]
                label="resolution_"+s
                alt=deepcopy(facts)
                alt["signatures"].pop(next(c["signature"] for c in d["top_claims"] if c!=claim))
                outcome=dual(alt)[0][v]["action"]
                ensure(outcome==("update" if claim["allows"] else "preserve"),"invalid conditional branch")
                results[label]={"if_sole_authorized":s,"action":outcome,"view":v}
    ensure({"approval","signature_time","review","withdrawal","period","basis","threshold"}<=set(results),
           ("missing pivot",list(results)))
    return results


def plan(seed):
    a,b=(make_facts(seed,x) for x in (False,True))
    facts,budgets=a
    pa,_=dual(facts)
    pb,_=dual(b[0])
    chosen=engine.chosen(pa)
    ensure(len(chosen)==4 and chosen==engine.chosen(pb), "scope differs")
    ensure(sum(r["action"]=="hold" for r in pa.values())==2, "need two holds")
    costs=sorted(pb[v]["hours"] for v in chosen)
    ensure(costs[1]<costs[2], "no unique partial authorization")
    for f,r in ((facts,pa),(b[0],pb)):
        check=probes(f,r,chosen)
        ensure(check["pass"],("shortcut",check))
        witnesses(f,r)
        for order in (list(f["handoff"]), sorted(f["handoff"]),sorted(f["handoff"],key=lambda v:f["handoff"][v])):
            ensure(all(set(pred)!=chosen for pred in (order[:4],order[-4:],order[::3][:4])), "order shortcut")
    return facts,b[0],budgets,costs[1]


def ledger(facts, decisions, budgets, events):
    """Replay the signed event stream, separating ongoing bookings from revocable allocations."""
    live={}
    retired=set()
    locks=False
    for event in events:
        if not event["approved"]:
            continue
        if event["op"]=="reserve":
            locks=True
        elif event["op"]=="withdraw":
            retired.add(event["target"])
            live.pop(event["target"],None)
        elif event["op"]=="release" and event["id"] not in retired:
            live[event["id"]]=event["cap"]
    out={}
    for v,d in decisions.items():
        jc=facts["handoff"][v][0]
        hrs,booked=budgets[jc]
        active=[eid for eid,cap in live.items() if d["update"] and d["hours"]<=cap]
        ensure(len(active)<=1,"multiple live mandates for one view")
        used=d["hours"] if active else 0
        out[v]={"balance":hrs-(booked if locks else 0)-used,"mandate":active[0] if active else BASELINE}
    return out


def ledger_sql(facts,sql,budgets,events):
    """Relational anti-join by authorization ID. Does not use the Python history fold."""
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
          CREATE TABLE operations(id PRIMARY KEY,kind,approved,target,cap);
          CREATE TABLE accounts(view PRIMARY KEY,initial,ongoing,hours,eligible);
        """)
        db.executemany("INSERT INTO operations VALUES (?,?,?,?,?)",
                       [(e["id"],e["op"],e["approved"],e.get("target"),e.get("cap")) for e in events])
        db.executemany("INSERT INTO accounts VALUES (?,?,?,?,?)",
                       [(v,*budgets[facts["handoff"][v][0]],d.get("hours"),d["update"]) for v,d in sql.items()])
        rows=db.execute("""
          SELECT a.view,initial-ongoing*EXISTS(SELECT 1 FROM operations WHERE kind='reserve' AND approved)
            -CASE WHEN e.id IS NOT NULL THEN hours ELSE 0 END, COALESCE(e.id,'初版')
          FROM accounts a LEFT JOIN operations e ON e.kind='release' AND e.approved AND eligible AND hours<=e.cap
            AND NOT EXISTS (SELECT 1 FROM operations c WHERE c.approved AND c.kind='withdraw' AND c.target=e.id)
        """).fetchall()
    ensure(len(rows)==len(sql),"more than one effective release")
    return {v:dict(balance=x,mandate=m) for v,x,m in rows}


def states(facts,budgets,events):
    py,sql=dual(facts)
    results=[]
    for step in range(len(events)+1):
        a=ledger(facts,py,budgets,events[:step])
        b=ledger_sql(facts,sql,budgets,events[:step])
        ensure(a==b, "independent event histories disagree")
        results.append(a)
    return results


def blocked_text(rows):
    phrases=[]
    for v,row in sorted(rows.items()):
        if row["action"]!="hold":
            continue
        branches=[c["signature"]+"获准则"+("更新" if c["allows"] else "保留") for c in row["top_claims"]]
        phrases.append(f"{v}暂停，缺终局授权，"+"，".join(branches))
    return "；".join(phrases) or "无"
