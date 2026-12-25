"""ICML V3.3 • 196c14b. Check a roster, not the right to use it.
Offline Python 3.10+. No calls, writes, workbook parsing or automatic approval.
Never print paths, prompts, credentials or workbook contents.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

PUBLIC = "f2c133ec2ed89b18cb7d13ce32e1b9932e7441f0411f8723ab7316e8d31b043c"
REPORTED_PRIVATE = "51125734869763bb83493ea57383c0fe7acbd6534193ed639e5dc6d04316b846"
PROJECTION = "14684ffded9706849ca78dad675aee6177fe9eb352fe888b8386e6fafa650707"
COLS = ("family","source","arm","id","input_sha256","prompt_sha256")
FAM = ("F063","G015","B4_007","B4_015","B4_020","B4_022","B4_029","B5_003")

def need(cond, label):
    if not cond:
        raise ValueError(label)

def unique(pairs):
    d = dict(pairs)
    need(len(d)==len(pairs),"duplicate_json_key")
    return d

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True,
                      separators=(",",":"), allow_nan=False).encode()

def parse(p):
    b=Path(p).read_bytes()
    d=json.loads(b, object_pairs_hook=unique)
    a=d["A"]
    need(a["families"]==list(FAM) and a["strict_checks"]==10,"family_mismatch")
    need(a["completed"]=={"openai":64} and a["pending"]=={"deepseek":64,"gemini":64}
         and a["pending_total"]==128,"scope_changed")
    need(d["B"]["dispatch"] is False and d["B"]["owner_approval_required"] is True,
         "B_roster_not_held")
    rows=a["ordered_slots_per_provider"]
    need([(r["family"],r["source"],r["arm"]) for r in rows] ==
         [(f,s,t) for f in FAM for s in ("B","Astar") for t in "CKUH"], "order")
    need(len({r["id"] for r in rows})==64, "duplicate_id")
    for i in range(0,64,4):
        c,k,u,h=rows[i:i+4]
        need(k["input_sha256"]==u["input_sha256"],"K_U_workbook_mismatch")
        need(u["prompt_sha256"]==h["prompt_sha256"],"U_H_prompt_mismatch")
        need(u["input_sha256"]!=h["input_sha256"],"identical_U_H_workbooks")
    psha=sha(canonical([{k:r[k] for k in COLS} for r in rows]))
    need(psha==PROJECTION,"projection_changed")
    return d,sha(b)

def scrub(d):
    d=json.loads(canonical(d))
    for row in d["A"]["ordered_slots_per_provider"]:
        need(isinstance(row["directory"],str) and row["directory"],"missing_directory")
        row["directory"]="REDACTED"
    return canonical(d)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--public",required=True,help="Published morning_24n_plan.json (raw Git bytes)")
    ap.add_argument("--local",help="Optional unchanged original private plan, read-only")
    opts=ap.parse_args()
    pub,hpub=parse(opts.public)
    need(hpub==PUBLIC,"public_bytes_mismatch")
    need(all(r["directory"]=="REDACTED" for r in pub["A"]["ordered_slots_per_provider"]),
         "public_not_redacted")
    result=dict(public_sha256=hpub, families=8,slots_per_provider=64,
                projection_sha256=PROJECTION,local_checked=False,
                dispatch_authorized=False,workbook_contents_checked=False,
                adapter_and_visible_contract_checked=False)
    code=0
    if opts.local:
        local,hloc=parse(opts.local)
        result.update(local_checked=True,local_sha256=hloc,
                      reported_private_sha_matches=(hloc==REPORTED_PRIVATE),
                      only_directory_or_format_diff=(scrub(local)==scrub(pub)))
        code=0 if result["reported_private_sha_matches"] and result["only_directory_or_format_diff"] else 2
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return code

if __name__=="__main__":
    try:
        rc=main()
    except (ValueError,TypeError,KeyError,OSError,IndexError,OverflowError) as ex:
        print(json.dumps({"recheck_required":True,"error_type":type(ex).__name__,
                          "dispatch_authorized":False}))
        rc=2
    sys.exit(rc)
