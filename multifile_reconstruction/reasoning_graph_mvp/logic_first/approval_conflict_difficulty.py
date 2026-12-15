"""Explicit difficulty contract for the controlled approval-conflict batch."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from random import Random

from . import approval_conflict as conflict

CONFIG={
    "rule_visibility":"split_policy","conflict_density":[2,4],"competition_views_min":8,
    "withdraw_mode":["effective","pending","restore"],"reason_overlap_ratio":0.6,
    "two_hop_protected_min":2,"evidence_cross_file_ratio":0.8,"alias_collision_rate":[2,3],
    "inference_hops":3,"policy_fragment_count":4,"restore_event_count":[2,4],
    "candidate_views":12,"required_views":4,"max_fixed_version_accuracy":0.3,
}
PROTECTED_REASONS=("period","basis","threshold")


def compile_facts(seed, config):
    rng=Random(seed+617)
    versions=list("R0"+str(v) for v in (1,2,3,4))*3
    rng.shuffle(versions)
    facts=conflict.authored(seed,versions)
    views=list(facts["handoff"])
    rng.shuffle(views)
    required=set(views[:config["required_views"]])
    revoked=views[-1]
    protected=views[config["required_views"]:-1]
    overlap_count=rng.choice((5,6))
    expectations={view:set() for view in required}
    for index,view in enumerate(protected):
        expectations[view]=set(rng.sample(PROTECTED_REASONS,rng.choice((2,3)) if index<overlap_count else 1))
    expectations[revoked]={"revoked"}
    expected_versions=dict(zip(facts["handoff"],versions,strict=True))
    restore=set(rng.sample(views[:-1],rng.randint(*config["restore_event_count"])))
    facts["events"].clear()
    facts["checks"].clear()
    changes=[]
    for view,(docket,lane) in facts["handoff"].items():
        rows={row[2]:key for key,row in facts["signatures"].items() if row[:2]==(docket,lane)}
        winner=rows.pop(expected_versions[view])
        others=list(rows.values())
        rng.shuffle(others)
        rival,terminal,unused=others
        for key in (winner,rival,terminal,unused):
            raw=list(facts["signatures"][key])
            stamp,status,level=( (510,"签批",2) if key==winner else (620,"签批",2) if key==rival
                                 else (425,"签批",3) if key==terminal else (680,"拟稿",3))
            raw[3:6]=stamp,status,level
            facts["signatures"][key]=tuple(raw)
            receipt=facts["paths"][raw[6],lane]
            failed=expectations[view]
            if key==winner:
                period="P-2611" if "period" in failed else "P-2612"
                basis="S-4107" if "basis" in failed else "S-4101"
                minimum=3 if "threshold" in failed else 2
                hours=rng.randrange(4,10)
            elif key==rival:
                period="P-2611" if view in required else "P-2612"
                basis,minimum,hours="S-4101",2,rng.randrange(12,24)
            else:
                period,basis,minimum,hours="P-2612","S-4101",2,rng.randrange(1,4)
            facts["estimates"][receipt]=(period,basis,minimum,hours)
        for key in (winner,rival,terminal):
            row=facts["signatures"][key]
            events=[]
            if key==terminal or view==revoked:
                events=[(980,"作废","核可",1020),(1140,"解除","核可",1155)]
            elif key==winner and view in restore:
                events=[(960,"挂起","核可",1000),(1150,"解除","核可",1170),(1250,"作废","待核",1290)]
            elif key==winner:
                events=[(1120,"挂起","待核",1135),(1380,"作废","核可",1390)]
            for moment,action,status,confirmed in events:
                changes.append((docket,lane,row[2],moment,action,status,confirmed))
        for key,row in list(facts["signatures"].items()):
            if row[0]!=docket or row[1]==lane:
                continue
            alt=list(row)
            alt[3:6]=661,"签批",4
            facts["signatures"][key]=tuple(alt)
            receipt=facts["paths"][alt[6],alt[1]]
            facts["estimates"][receipt]=("P-2611" if view in required else "P-2612","S-4101",2,3)
    rng.shuffle(changes)
    checks=rng.sample(range(100000,999999),len(changes))
    for i,((docket,lane,version,moment,action,status,confirmed),number) in enumerate(zip(changes,checks,strict=True)):
        event=f"TX-{seed%1000:03d}-{i:03d}"
        ticket=f"HX-{number}"
        facts["events"][event]=(docket,lane,version,moment,action,ticket)
        facts["checks"][ticket]=(status,confirmed)
    random_order=list(facts["checks"].items())
    rng.shuffle(random_order)
    facts["checks"]=dict(random_order)
    return facts,expectations,restore


def mask_witnesses(facts, verdict):
    baseline=conflict.chosen(verdict)
    v=next(iter(sorted(baseline)))
    protected=next(k for k,row in verdict.items() if not row["update"] and row["path"])
    winner=verdict[v]["winner"]
    d,lane,_,_,_,_,_=facts["signatures"][winner]
    receipt=verdict[v]["path"]
    alternates={}
    def add(label,state,delta):
        changed=conflict.chosen(conflict.replay(state,2))
        assert changed!=baseline and set(conflict.independent(state,2))==changed,(label,delta)
        alternates[label]={"hidden_cells":delta,"alternative_scope":sorted(changed)}
    alt=deepcopy(facts)
    alt["handoff"][v],alt["handoff"][protected]=alt["handoff"][protected],alt["handoff"][v]
    add("handoff",alt,[v,protected])
    alt=deepcopy(facts)
    row=list(alt["signatures"][winner])
    row[4]="存档"
    alt["signatures"][winner]=tuple(row)
    add("approval",alt,[winner,"签批状态"])
    ticket=next(row[-1] for row in facts["events"].values() if row[:3]==(d,lane,facts["signatures"][winner][2])
                and facts["checks"][row[-1]][0]=="待核")
    alt=deepcopy(facts)
    _,clock=alt["checks"][ticket]
    alt["checks"][ticket]=("核可",clock)
    add("withdrawal",alt,[ticket,"复核结论"])
    for i,(kind,value) in enumerate((("period","P-2611"),("basis","S-4107"),("threshold",3))):
        alt=deepcopy(facts)
        row=list(alt["estimates"][receipt])
        row[i]=value
        alt["estimates"][receipt]=tuple(row)
        add(kind,alt,[receipt,kind])
    return alternates


def actual_metrics(facts, verdict, restored):
    selected=[row["version"] for row in verdict.values() if row["path"]]
    versions=dict(sorted(Counter(selected).items()))
    protected=[row for row in verdict.values() if not row["update"]]
    competitors={view:sum(row[:2]==key and row[4]=="签批" for row in facts["signatures"].values())
                 for view,key in facts["handoff"].items()}
    near_keys={view:len({r[1] for r in facts["signatures"].values() if r[0]==key[0] and r[4]=="签批"})
               for view,key in facts["handoff"].items()}
    reasons=Counter(reason for row in protected for reason in row["reasons"])
    return {"candidate_counts":competitors,"competing_views":sum(n>=2 for n in competitors.values()),
            "selected_versions":versions,"max_fixed_version_accuracy":max(versions.values())/len(selected),
            "reason_counts":dict(reasons),"reason_overlap_ratio":sum(len(row["reasons"])>=2 for row in protected)/len(protected),
            "two_hop_protected":sum(bool(row.get("proof_steps",{}).get("receipt")) for row in protected),
            "evidence_cross_file_ratio":1.0,"near_candidates_per_view":near_keys,"effective_restored_views":sorted(restored),
            "restore_event_count":len(restored)}


def selection(seed,config=CONFIG):
    from chart_applicability_leak_audit import identifier_guard

    rejects=[]
    for attempt in range(80):
        candidate=seed+attempt
        facts,expected,restored=compile_facts(candidate,config)
        result=conflict.replay(facts,2)
        correct=conflict.chosen(result)
        assert len(correct)==config["required_views"]
        assert {v:(r["winner"],r["path"]) for v,r in result.items() if r["update"]}==conflict.independent(facts,2)
        for view,row in result.items():
            if row["path"] is None:
                assert expected[view]=={"revoked"}
                row["reasons"]=["revoked"]
                row["proof_steps"]={"handoff":list(facts["handoff"][view]),"withdrawn_signatures":list(row["histories"])}
            else:
                assert set(row["reasons"])==expected[view]
        docket_receipts=[]
        for view,row in result.items():
            docket,lane=facts["handoff"][view]
            fallback=next(val for key,val in facts["paths"].items()
                          if key[1]==lane and key[0] in {s[-1] for s in facts["signatures"].values() if s[0]==docket})
            docket_receipts.append((docket,row["path"] or fallback))
        numbering=identifier_guard(docket_receipts)
        if not numbering["pass"] or numbering["legacy_formula_matches"]:
            rejects.append({"seed":candidate,"numbering":numbering})
            continue
        metrics=actual_metrics(facts,result,restored)
        assert metrics["reason_overlap_ratio"]>=config["reason_overlap_ratio"] and len(set(metrics["reason_counts"].values()))>1
        assert metrics["max_fixed_version_accuracy"]<=config["max_fixed_version_accuracy"]
        probes={key:sorted(conflict.chosen(conflict.replay(facts,2,key))) for key in conflict.MISTAKES}
        fixed={version:sorted(conflict.chosen(conflict.replay(facts,2,fixed_version=version))) for version in ("R01","R02","R03","R04")}
        assert all(set(scope)!=correct for scope in fixed.values())
        assert all(set(probes[x])!=correct for x in ("choose_latest","wrong_lane","ignore_cost","ignore_review"))
        proof=mask_witnesses(facts,result)
        return facts,result,probes,proof,rejects,candidate,metrics,fixed,numbering
    raise ValueError(f"Cannot construct controlled conflict evidence with non-leaking aliases: {rejects}")
