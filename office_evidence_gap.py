"""Public-evidence adjudication. Unknown reviews branch, they are never assumed pending."""
from copy import deepcopy
from itertools import product
from random import Random

from office_selective_logic import dual, engine, ensure, packed, probes, sha

RULE = ("签发与挂起、解除、作废的效力以操作复核记录为准。无复核记录不等于待核。"
        "若缺少复核记录，分别考虑操作在截点前获核可和未获核可两种可能。"
        "只有两种可能会改变是否发布时，才暂停相关视图，保留原图及配套表。"
        "若结论不变，照常办理。不得暂停其他复核。仅将实际暂停项填入“例外上报”原段，保留标签。"
        "每项写作“视图号暂停，缺操作复核 凭据号”，填入实际编号，多项用分号分隔。没有暂停项填“无”。")
ORDER_RULE = ("先按适用优先级从有效签批中选定承办路径，再用该路径的回执判断期间、口径、最低复核数和本单工时限制。"
              "不得按这些发布条件预筛或改派。")


def gaps(facts):
    return sorted({v[-1] for v in facts["events"].values()} - facts["checks"].keys())


def worlds(facts):
    """The cutoff reduces the unknown authorization state to a binary proposition per ticket."""
    missing = gaps(facts)
    ensure(len(missing) <= 3, "small-pilot limit for exhaustive enumeration")
    cases = []
    for bits in product((False, True), repeat=len(missing)):
        copy = deepcopy(facts)
        for ticket, approved in zip(missing, bits, strict=True):
            copy["checks"][ticket] = ("核可" if approved else "待核", engine.CUTOFF)
        py, sql = dual(copy)
        ensure(all(r["action"] != "hold" for r in py.values()), "adjudication ties outside missing-review pilot")
        cases.append((bits, copy, py, sql))
    return cases


def reconcile(facts, cases, index):
    """Project the actions that agree in all completions. Isolate exactly the pivotal reviews."""
    tickets = gaps(facts)
    combined = {}
    for view in facts["handoff"]:
        rows = {c[0]: c[index][view] for c in cases}
        actions = {k:r["action"] for k,r in rows.items()}
        base = deepcopy(next(iter(rows.values())))
        outcome = set(actions.values())
        if len(outcome)>1:
            needed = [ticket for i,ticket in enumerate(tickets) if any(
                a != actions[bits[:i]+(True,)+bits[i+1:]] for bits,a in actions.items() if not bits[i])]
            ensure(len(needed)==1, "require one identifiable missing document per blocked item")
            base = {"action":"hold","update":False,"winner":None,"path":None,"top_claims":[],
                    "reasons":["missing_review"],"blocker":{"missing_review":needed[0]}}
        base["completion_actions"] = [{"approved":[t for t,b in zip(tickets,bits) if b],"action":action}
                                      for bits,action in actions.items()]
        combined[view] = base
    return combined


def resolve(facts):
    cases = worlds(facts)
    py, sql = (reconcile(facts,cases,i) for i in (2,3))
    ensure({v:{k:x for k,x in d.items() if k not in ("histories","proof_steps")} for v,d in py.items()}==sql,
           "conditional SQL disagreement")
    return py,sql


def blockers(rows):
    return {v:row["blocker"] for v,row in rows.items() if row["action"]=="hold"}


def report(rows):
    return "；".join(f"{v}暂停，缺操作复核 {r['missing_review']}" for v,r in sorted(blockers(rows).items())) or "无"


def omit_reviews(facts, seed):
    """Drop one consequential review, plus one superseded review of a different view."""
    rng = Random(seed)
    rows = dual(facts)[0]
    initial = engine.chosen(rows)
    options = []
    for v,(jc,lane) in facts["handoff"].items():
        events = [e for e in facts["events"].values() if e[:2]==(jc,lane)]
        for e in events:
            if e[4]=="解除" and any(h[4]=="挂起" and h[3]<e[3] for h in events) and v not in initial:
                options.append((v,e[-1]))
    rng.shuffle(options)
    for view, ticket in options:
        extras = [e[-1] for e in facts["events"].values() if e[4]=="挂起" and
                  facts["checks"][e[-1]][0]=="核可" and e[:2] != facts["handoff"][view]
                  and any(x[:3]==e[:3] and x[3]>e[3] and x[4]=="解除" for x in facts["events"].values())]
        rng.shuffle(extras)
        for extra in extras:
            public = deepcopy(facts)
            for key in (extra,ticket):
                del public["checks"][key]
            py,_ = resolve(public)
            if blockers(py)=={view:{"missing_review":ticket}} and engine.chosen(py)==initial:
                return public
    raise ValueError("no pair of pivotal and non-pivotal omissions")


def _behavior(facts):
    rows,_ = resolve(facts)
    return {v:[r["action"],r.get("blocker",{})] for v,r in rows.items()}


def mask_proof(facts, rows):
    """Change only one still-observable field per witness, keeping both absent reviews unknown."""
    original = engine.chosen(rows)
    witnesses = {}
    def attempt(label,area,key,col,new):
        alt = deepcopy(facts)
        data = list(alt[area][key])
        prior = data[col]
        data[col] = new
        alt[area][key] = tuple(data)
        result,_ = resolve(alt)
        other = engine.chosen(result)
        if other == original:
            return
        def mask(source):
            source=deepcopy(source)
            row=list(source[area][key])
            row[col]="?"
            source[area][key]=tuple(row)
            return sha(packed(source))
        ensure(mask(facts)==mask(alt),"mask changed other facts")
        witnesses[label]=dict(field=[area,key,col],before=prior,after=new,masked_sha256=mask(facts),
                              original=sorted(original),alternative=sorted(other))
    for k,r in facts["signatures"].items():
        if "approval" not in witnesses:
            attempt("approval","signatures",k,5,4 if r[5]==2 else 1)
        if "time" not in witnesses:
            attempt("time","signatures",k,3,780)
    for k,r in facts["events"].items():
        if r[4]=="作废" and "withdrawal" not in witnesses:
            attempt("withdrawal","events",k,4,"挂起")
    for k,r in facts["checks"].items():
        if "review" not in witnesses:
            attempt("review","checks",k,0,"核可" if r[0]=="待核" else "待核")
    for name,i,x in [("period",0,"P-2611"),("basis",1,"S-4107"),("threshold",2,4)]:
        attempt(name,"estimates",rows[sorted(original)[0]]["path"],i,x)
    ensure(len(witnesses)==7,"missing key evidence witness")
    return witnesses


def audit(facts, rows, target):
    cases = worlds(facts)
    ensure(len(cases)==4 and len(target)==4 and len(blockers(rows))==1,"partial intervention failed")
    blocked, = blockers(rows)
    # Validate the counterfactual in which the disputed view stays unchanged. Separately
    # recompute every shortcut on the *incomplete* corpus, without assuming this completion.
    exemplar=next(c for c in cases if engine.chosen(c[2])==target)
    diagnostic=probes(exemplar[1],exemplar[2],target)
    ensure(diagnostic["pass"], "identifier, sorting or single-field shortcut")
    candidates = {}
    for rule in ("authority_only","choose_latest","R01","R02","R03","R04"):
        scopes=[engine.chosen(engine.replay(c[1],2,fixed_version=rule) if rule.startswith("R")
                              else engine.replay(c[1],2,rule)) for c in cases]
        sure=set.intersection(*scopes)
        ensure(sure!=target, "fixed choice reproduces the full target")
        candidates[rule]=sorted(sure)
    swapped=deepcopy(facts)
    from office_selective_logic import LANES
    swapped["time_lanes"]=sorted(set(LANES)-set(facts["time_lanes"]))
    swap_scope=engine.chosen(resolve(swapped)[0])
    ensure(swap_scope-target and target-swap_scope, "authority policy ineffective")
    expected=_behavior(facts)
    for step in ("rows","identifiers","both"):
        perm=deepcopy(facts)
        for key,value in list(perm.items()):
            if isinstance(value,dict) and step!="identifiers":
                perm[key]=dict(reversed(list(value.items())))
        if step!="rows":
            for key,prefix in (("signatures","LR"),("events","TX")):
                names=sorted(perm[key])
                reverse=dict(zip(names,reversed(names)))
                perm[key]={reverse[k]:v for k,v in perm[key].items()}
        ensure(_behavior(perm)==expected,"tie broken by "+step)
    completions=[{"approved":dict(zip(gaps(facts),c[0])),"required":sorted(engine.chosen(c[2])),
                  "sql_required":sorted(engine.chosen(c[3]))} for c in cases]
    ensure({tuple(c["required"]) for c in completions}=={tuple(sorted(target)),tuple(sorted(target|{blocked}))},
           "missing review did not flip exactly one decision")
    audit={"fixed_version_assumptions":{k:v for k,v in candidates.items() if k.startswith("R")},
           "conditional_omissions":{k:v for k,v in candidates.items() if not k.startswith("R")},
           "pass":True,"completion_probes":diagnostic,"identifier_and_order_invariant":True,
           "shortcut_scopes":candidates,"swapped_priority":sorted(swap_scope),"public_missing_reviews":gaps(facts),
           "completion_outcomes":completions,"hold":blocked,"unique_compliant_actions":expected}
    mask=mask_proof(facts,rows)
    mask["missing_review"]={"visible_sha256":sha(packed(facts)),"worlds":completions}
    return audit,mask
