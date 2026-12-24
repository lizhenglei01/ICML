#!/usr/bin/env python3
"""Record owner-entered decisions for the 16 anonymous manual audits."""
import argparse, csv, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent.parent / 'v32_1_remediation' / 'trackC_registry_and_builder' / 'anonymous_blind_manual_audit_v321.csv'
OUT_CSV = HERE / 'anonymous_blind_manual_audit_v321_signed.csv'
OUT_JSON = HERE / 'anonymous_blind_manual_audit_v321_signed_summary.json'
ID_RE = re.compile(r'^[0-9a-f]{24}$')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--reviewer', required=True, help='human reviewer identifier')
    ap.add_argument('--decisions', help='JSON object: audit ID -> pass/reject')
    ap.add_argument('--guide', help='completed Markdown guide with [x] pass/reject boxes')
    args=ap.parse_args()
    if bool(args.decisions)==bool(args.guide): ap.error('provide exactly one of --decisions or --guide')
    rows=list(csv.DictReader(SOURCE.open(encoding='utf-8-sig',newline='')))
    if len(rows)!=16 or any(r['status']!='pending' for r in rows): raise ValueError('source must contain 16 pending rows')
    if args.decisions:
        decisions=json.loads(Path(args.decisions).read_text(encoding='utf-8'))
    else:
        text=Path(args.guide).read_text(encoding='utf-8')
        decisions={}
        for block in re.split(r'(?=^## [0-9]{2} — )',text,flags=re.M):
            m=re.search(r'^## ([0-9a-f]{24})',block,re.M)
            if not m: continue
            marks=re.findall(r'\[([ xX])\] (通过|拒绝)',block)
            chosen=[v for mark,v in marks if mark.lower()=='x']
            if len(chosen)!=1: raise ValueError(f'{m.group(1)} must have exactly one checked decision')
            decisions[m.group(1)]=chosen[0]
    ids={r['audit_id'] for r in rows}
    if set(decisions)!=ids: raise ValueError('decisions must cover exactly the 16 source IDs')
    norm={'通过':'pass','拒绝':'reject','pass':'pass','reject':'reject'}
    if any(v not in norm for v in decisions.values()): raise ValueError('decision values must be pass/reject or 通过/拒绝')
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    raw=SOURCE.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
    fields=list(rows[0])+['reviewer','review_date']
    for r in rows:
        r['decision']=norm[decisions[r['audit_id']]]; r['reviewer']=args.reviewer; r['review_date']=stamp; r['status']='signed'
    with OUT_CSV.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    summary={'reviewer':args.reviewer,'reviewed_at_utc':stamp,'source_sha256':digest,'count':len(rows),'passed':sum(norm[v]=='pass' for v in decisions.values()),'rejected':sum(norm[v]=='reject' for v in decisions.values()),'signed_csv':OUT_CSV.name}
    OUT_JSON.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Wrote {OUT_CSV.name} and {OUT_JSON.name}')
if __name__=='__main__': main()
