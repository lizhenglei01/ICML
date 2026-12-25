"""Secondary audit of V3.3 A roster. No scoring, dispatch or manual inference.
A CSV row represents the adjudicated FIRST submission or an explicit missing slot.
All 64 frozen slots must appear once per system/protocol, even when not run.
"""
import argparse, csv, json, math
from collections import defaultdict, Counter
from verify_q24 import FAM, PUBLIC, parse, need

STATUSES=("pass","fail","no_delivery","infra","pending","not_run")
FIELDS=("system","protocol","slot_id","outcome")

def score(x):
    return None if x in ("infra","pending","not_run") else int(x=="pass")

def mcnemar(x,y):
    d=x+y
    return min(1.0,2*sum(math.comb(d,i) for i in range(min(x,y)+1))/2**d) if d else 1.0

def compare(ls):
    ok=[(x,y) for x,y in ls if None not in (x,y)]
    pos=sum(x>y for x,y in ok)
    neg=sum(x<y for x,y in ok)
    return dict(paired_families=len(ok),excluded_families=len(ls)-len(ok),
                first_only=pos, second_only=neg, tied=len(ok)-pos-neg,
                difference_pp=100*(pos-neg)/len(ok) if ok else None,
                exact_p_unadjusted=mcnemar(pos,neg) if ok else None)

def rate(xs):
    ok=[x for x in xs if x is not None]
    return dict(passed=sum(ok),evaluable=len(ok),excluded=len(xs)-len(ok))

def summarize(d):
    def v(f,s,t):
        return score(d[f,s,t])
    def psr(f,s):
        ab=[v(f,s,t) for t in "UH"]
        return None if None in ab else min(ab)
    out={"status_counts":dict(Counter(d.values())),"all_slots":rate(list(map(score,d.values())))}
    for s in ("B","Astar"):
        res={t:rate([v(f,s,t) for f in FAM]) for t in "CKUH"}
        keys=("both_pass","U_only","H_only","neither","missing_pair")
        counts=dict.fromkeys(keys,0)
        for f in FAM:
            u,h=v(f,s,"U"),v(f,s,"H")
            k="missing_pair" if None in (u,h) else keys[3-2*u-h]
            counts[k]+=1
        res["paired_states"]=counts
        res["PSR"]=rate([psr(f,s) for f in FAM])
        res["H_status_when_U_passed"]=dict(Counter(d[f,s,"H"] for f in FAM if v(f,s,"U")==1))
        for t in "CK":
            res[t+"_minus_U"]=compare([(v(f,s,t),v(f,s,"U")) for f in FAM])
        out[s]=res
    out["PSR_B_minus_Astar"]=compare([(psr(f,"B"),psr(f,"Astar")) for f in FAM])
    diff=[]
    for f in FAM:
        x=[v(f,s,t) for s in ("B","Astar") for t in "KU"]
        if None not in x:
            diff.append(x[0]-x[1]-x[2]+x[3])
    out["KU_layout_interaction"]={"families":len(diff),
        "difference_pp":100*sum(diff)/len(diff) if diff else None}
    return out

def calc(public,path):
    doc,digest=parse(public)
    need(digest==PUBLIC,"wrong public plan")
    idmap={r["id"]:(r["family"],r["source"],r["arm"]) for r in doc["A"]["ordered_slots_per_provider"]}
    groups=defaultdict(dict)
    with open(path,newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        need(tuple(reader.fieldnames or ())==FIELDS,"CSV header mismatch")
        for i,r in enumerate(reader,2):
            need(None not in r and all(r.get(c) for c in FIELDS),"blank/extra field "+str(i))
            need(r["system"] in doc["models"],"unrecognized system")
            need(r["outcome"] in STATUSES and r["slot_id"] in idmap,"unknown outcome or slot_id")
            g=groups[r["system"],r["protocol"]]
            key=idmap[r["slot_id"]]
            need(key not in g,"duplicate slot")
            g[key]=r["outcome"]
    need(bool(groups) and all(len(g)==64 for g in groups.values()),"supply every row; use not_run for unsent slots")
    return [dict(system=s,protocol=p,**summarize(d)) for (s,p),d in sorted(groups.items())]

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--public",required=True)
    ap.add_argument("--results",required=True)
    a=ap.parse_args()
    print(json.dumps(calc(a.public,a.results),indent=2,allow_nan=False))
