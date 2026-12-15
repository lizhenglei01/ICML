"""One hotel dossier, eight dependent turns. No model calls or Office tooling."""
from collections import Counter
from copy import deepcopy
from itertools import product
from random import Random
import sqlite3

from office_selective_logic import engine, ensure, packed, sha, LANES
from office_evidence_gap import gaps

RUN = "office_ceiling_20261215"
PARSER = "ceiling/1"
SEED = 721503
N = 8
HOLD = "暂停"
ALLOW = "发布"
KEEP = "初版"
TIE = "终裁"
INITIAL = 890000
TICKET = "核可"
PENDING = "待核"


def design(seed=SEED):
    rng = Random(seed)
    ids = iter(rng.sample(range(1000, 9999), 600))
    def uid(prefix):
        return f"{prefix}-{next(ids)}"
    facts = {k:{} for k in ("signatures", "events", "checks", "estimates", "paths", "handoff")}
    facts["time_lanes"] = []
    parts = []
    missing = [uid("HX") for _ in range(6)]
    costs = [4, 7, 11, 14, 5, 9, 6, 7, 10, 12, 4, 8]
    # Eight coequal pairs are simultaneously live unless pending batch reviews
    # take effect. The four settled pairs have later, binding instructions.
    for i, num in enumerate(rng.sample(range(101, 999), 12)):
        view, docket, lane = f"V{num}", uid("JC"), LANES[i % 2]
        facts["handoff"][view] = docket, lane
        moment = rng.randint(340, 510)
        level = rng.choice((2,3))
        claims = []
        versions = rng.sample(("R01","R02","R03","R04"),2)
        for side,ver in enumerate(versions):
            sig, route, receipt = uid("LR"), uid("FL"), uid("PV")
            facts["signatures"][sig] = docket,lane,ver,moment,"签批",level,route
            facts["paths"][route,lane] = receipt
            period,basis,minimum = *engine.WINDOW,rng.choice((1,2))
            if side:
                if i%3 == 0: basis = "S-4107"
                elif i%3 == 1: period = "P-2611"
                else: minimum = 3
            facts["estimates"][receipt] = period,basis,minimum,costs[i]
            # A missing batch is shared by several views. Settled pairs also
            # contain gaps whose effects are superseded. Source order conveys nothing.
            h = missing[(i-4+side)%6]
            facts["events"][uid("TX")] = docket,lane,ver,925+side,"挂起",h
            hx = uid("HX")
            t = rng.randint(1000,1090) if i < 4 or i >= 10 else rng.randint(740,890)
            action = ("作废" if i in (1,3) else "挂起") if i < 4 and side else "解除"
            facts["events"][uid("TX")] = docket,lane,ver,t,action,hx
            facts["checks"][hx] = TICKET,t+20
            claims.append(sig)
        parts.append(claims)
    # Each view has one signature in each register. Neither source always grants.
    excel = [pair[side] for pair,side in zip(parts,rng.sample([0,1]*6,12),strict=True)]
    for k,x in facts.items():
        if isinstance(x,dict):
            seq = list(x.items())
            rng.shuffle(seq)
            facts[k] = dict(seq)
    # The events below are append-only. A later signed notice can invalidate
    # a previous batch result. It cannot revive a withdrawn reporting mandate.
    events = [
        dict(id="GD-581",op="issue",amount=1800000,book={"FY-301":11}),
        dict(id="BJ-142",op="receipt",temporary="GD-581",
             clear=rng.sample([facts["signatures"][pair[0]][0] for pair in parts[4:10]],6),pause=parts[0][0],
             review={missing[0]:PENDING,missing[1]:TICKET,missing[2]:PENDING}),
        dict(id="CX-704",op="withdraw",target="GD-581",drop=True),
        dict(id="GD-587",op="issue",amount=1750000,cap=11,
             review={missing[3]:TICKET,missing[4]:PENDING,missing[5]:TICKET}),
        dict(id="FC-220",op="receipt",review={missing[1]:None,missing[4]:TICKET}),
        dict(id="ZC-609",op="settle",only=parts[10][0],book_count_from=2,book_id="FY-517"),
        dict(id="CX-712",op="withdraw",target="GD-587",cancel_book="FY-301"),
        dict(id="GD-603",op="issue",amount_from=4,add=20000,cap_from=2,extra=5,
             review={missing[1]:TICKET},only=parts[11][1])
    ]
    return facts, sorted(excel), events


def commands(events):
    """Reconstruct the effective mandate, bookings, remedies and latest reviews."""
    active = None
    dead,booked,review,only = set(), {}, {}, []
    for e in events:
        if e["op"]=="withdraw":
            ensure(active and active["id"]==e["target"],"withdrawal is not targeted")
            dead.add(e["target"])
            active = None
        if e["op"]=="issue":
            ensure(not active and e["id"] not in dead,"revived or overlapping mandate")
            active = e
        booked.update(e.get("book",{}))
        if "cancel_book" in e:
            del booked[e["cancel_book"]]
        if "only" in e:
            only.append(e["only"])
        review.update(e.get("review",{}))
    return active,booked,review,only,sorted(dead)


def sql_commands(events):
    """Separate temporal anti-joins and last-write semantics."""
    with sqlite3.connect(":memory:") as db:
        db.execute("create table cmd(n integer, kind, k, v)")
        for n,e in enumerate(events):
            rows=[("order",e["id"],n)] if e["op"]=="issue" else []
            if "target" in e: rows.append(("order",e["target"],None))
            if "cancel_book" in e: rows.append(("book",e["cancel_book"],None))
            if "only" in e: rows.append(("grant",e["only"],1))
            for kind in ("review","book"):
                rows.extend((kind,k,v) for k,v in e.get(kind,{}).items())
            db.executemany("insert into cmd values (?,?,?,?)", [(n,*r) for r in rows])
        def latest(kind):
            return dict(db.execute("""select k,v from cmd a where kind=? and
                not exists(select 1 from cmd b where a.k=b.k and a.kind=b.kind and b.n>a.n)
                order by n,k""", (kind,)))
        active=[events[i] for i in latest("order").values() if i is not None]
        return (active[0] if active else None,{k:v for k,v in latest("book").items() if v is not None},
                latest("review"),list(latest("grant")),sorted(k for k,v in latest("order").items() if v is None))


def configure(facts, decisions, events):
    active,books,reviews,authority,dead=decisions
    data=deepcopy(facts)
    for ticket,status in reviews.items():
        if status: data["checks"][ticket]=status,engine.CUTOFF
    for order in events:
        if active and order.get("temporary")==active["id"]:
            hx="HX-专项"
            data["checks"][hx]=TICKET,1290
            for sig,(jc,lane,ver,*_) in data["signatures"].items():
                if jc in order["clear"] or sig==order["pause"]:
                    data["events"]["专项-"+sig]=(jc,lane,ver,1240,"挂起" if sig==order["pause"] else "解除",hx)
    for key in authority:
        claim=data["signatures"][key]
        for other,row in list(data["signatures"].items()):
            if row[:2]==claim[:2] and key!=other:
                data["signatures"][other]=(*row[:4],"存档",*row[5:])
    return data


def collapse(outcomes, tickets):
    """Unknowns matter only when changing one bit changes a possible verdict."""
    result={}
    for view in next(iter(outcomes.values())):
        choices={bits:world[view] for bits,world in outcomes.items()}
        kinds={x[0] for x in choices.values()}
        pivotal=[h for i,h in enumerate(tickets) if any(not bits[i] and
                 choices[bits[:i]+(1,)+bits[i+1:]][0]!=row[0] for bits,row in choices.items())]
        if pivotal:
            action,why=HOLD,pivotal
        elif kinds=={TIE}:
            action,why=HOLD,sorted(next(iter(choices.values()))[2])
        else:
            ensure(len(kinds)==1,"indeterminate action")
            action,why=next(iter(kinds)),[]
        charges={x[1] for x in choices.values()}
        ensure(action!=ALLOW or len(charges)==1,"uncertain booking")
        result[view]=dict(action=action,reasons=why,hours=next(iter(charges)) if action==ALLOW else 0)
    return result


def simulate(facts, events, *, verify=True, fixed=None):
    state = commands(events)
    if verify:
        ensure(state==sql_commands(events),"event history mismatch")
    active,booked,_,_,dead = state
    data=configure(facts,state,events)
    tickets=gaps(data)
    ensure(len(tickets)<=8, "too many unknowns")
    cap=active.get("cap",999) if active else 0
    py,sql={},{}
    for bits in product((0,1), repeat=len(tickets)):
        world=deepcopy(data)
        for h,b in zip(tickets,bits,strict=True):
            world["checks"][h]=(TICKET if b else PENDING,engine.CUTOFF)
        rows=engine.replay(world,2,fixed_version=fixed)
        py[bits]={}
        for v,r in rows.items():
            claims=r["top_claims"]
            can={c["allows"] and c["hours"]<=cap for c in claims} or {False}
            hours={c["hours"] for c in claims}
            ensure(len(hours)<=1,"coequal paths must have same cost")
            verdict=TIE if len(can)>1 else ALLOW if True in can else KEEP
            py[bits][v]=(verdict,next(iter(hours),0) if verdict==ALLOW else 0,
                         sorted(c["signature"] for c in claims) if verdict==TIE else [])
        if verify:
            independent=engine.independent(world,2,details=True)
            sql[bits]={}
            for v,r in independent.items():
                high=r["top_claims"]
                affordable=any(c["hours"]<=cap for c in high)
                status={ "preserve":KEEP, "update":ALLOW, "hold":TIE }[r["action"]] if affordable else KEEP
                sql[bits][v]=(status,high[0]["hours"] if status==ALLOW else 0,
                              sorted(c["signature"] for c in high) if status==TIE else [])
            ensure(py[bits]==sql[bits],("independent path mismatch",bits))
    result=collapse(py,tickets)
    if verify:
        # Relational projection, independent of the Python pivotal-bit scan.
        with sqlite3.connect(":memory:") as db:
            db.execute("create table w(v, b integer, status, h)")
            db.executemany("insert into w values(?,?,?,?)",
                [(v,sum(x<<i for i,x in enumerate(bits)),s,h) for bits,world in sql.items() for v,(s,h,_) in world.items()])
            for v,n,s,h in db.execute("select v,count(distinct status),min(status),max(h) from w group by v"):
                changed=[k for i,k in enumerate(tickets) if db.execute(
                    "select 1 from w a join w b on a.v=b.v and b.b=a.b+? where a.v=? and (a.b & ?)=0 and a.status<>b.status limit 1",
                    (1<<i,v,1<<i)).fetchone()]
                ensure(result[v]["action"]==(HOLD if n>1 or s==TIE else s)
                       and result[v]["hours"]==(h if n==1 else 0)
                       and (not changed or result[v]["reasons"]==changed),"SQL projection")
    return dict(items=result,active=active["id"] if active else KEEP,
                income=active["amount"] if active else INITIAL,booked=booked,retired=dead,
                missing=tickets,worlds=[dict(bits=list(b),decisions={v:x[0] for v,x in w.items()}) for b,w in py.items()],
                independent_verified=verify)


def timeline(facts,events,*,verify=True):
    prefix,history=[],[]
    for t,raw in enumerate(events,1):
        e=deepcopy(raw)
        if "book_count_from" in e: e["book"]={e["book_id"]:history[e["book_count_from"]-1]["count"]}
        if "amount_from" in e: e["amount"]=history[e["amount_from"]-1]["income"]+e["add"]
        if "cap_from" in e: e["cap"]=history[e["cap_from"]-1]["count"]+e["extra"]
        prefix.append(e)
        state=simulate(facts,prefix,verify=verify)
        scope=sorted(v for v,d in state["items"].items() if d["action"]==ALLOW)
        previous=history[-1] if history else {"live":[],"total":0}
        reserve=sum(state["booked"].values())
        total=reserve+sum(r["hours"] for r in state["items"].values())
        state.update(turn=t,raw=raw,expanded=e,count=len(scope),live=scope,reserve=reserve,
                     edits=sorted(set(scope)^set(previous["live"])),total=total,delta=total-previous["total"],
                     holds={v:r["reasons"] for v,r in state["items"].items() if r["action"]==HOLD})
        history.append(state)
    return history


def evidence(facts,events):
    track=timeline(facts,events)
    basic=track[0]
    ids=basic["missing"]
    # Witnesses name only completions agreeing on every other ticket.
    matrix={tuple(c["bits"]):c["decisions"] for c in basic["worlds"]}
    pivotal={}
    for i,key in enumerate(ids):
        rows={}
        for b,d in matrix.items():
            if b[i]: continue
            other=b[:i]+(1,)+b[i+1:]
            for v,s in d.items():
                if matrix[other][v]!=s:
                    rows.setdefault(v,[list(b),list(other),s,matrix[other][v]])
        pivotal[key]=rows
    return track,pivotal
