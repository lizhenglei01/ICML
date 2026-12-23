#!/usr/bin/env python3
"""Public parser: reads workbook cells/comments only; never opens private GT."""
import argparse, json, tempfile, shutil
from pathlib import Path
from openpyxl import load_workbook

def parse(path):
    found=set()
    w=load_workbook(path, data_only=False, read_only=False)
    for ws in w.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value,str):
                    for s in ('Approved','Draft'):
                        if s in c.value: found.add(s)
                if c.comment:
                    for s in ('Approved','Draft'):
                        if s in c.comment.text: found.add(s)
    return next(iter(found)) if len(found)==1 else 'AMBIGUOUS / NEEDS_VERIFICATION'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('variants',nargs='?',default=str(Path(__file__).parent/'variants')); ap.add_argument('--self-test',action='store_true'); args=ap.parse_args()
    root=Path(__file__).parent; files=sorted(Path(args.variants).glob('blind_*.xlsx'))
    gt=json.loads((root/'variants_private_gt.json').read_text()); truth={x['blind_id']:x for x in gt}
    records=[]
    with tempfile.TemporaryDirectory() as td:
      td=Path(td)
      for p in files:
        g=truth[p.name]; state=parse(p); w=load_workbook(p)
        if g['carrier']=='centralized_cell':
          t=w['Approval_Ledger']['A1']; t.value=''; t.comment=None
        else: w[g['sheet']][g['target']].comment=None
        q=td/p.name; w.save(q); removed=parse(q)
        records.append({'blind_id':p.name,'full':state,'expected':g['status'],'removed_carrier':removed,'removed_expected':'AMBIGUOUS / NEEDS_VERIFICATION'})
      mutations=[]
      for idx,src in enumerate(files[:2]):
        g=truth[src.name]; w=load_workbook(src); t=(w['Approval_Ledger']['A1'] if g['carrier']=='centralized_cell' else w[g['sheet']][g['target']])
        if g['carrier']=='centralized_cell': t.value=t.value.replace(g['status'],'Draft' if g['status']=='Approved' else 'Approved')
        else: t.comment.text=t.comment.text.replace(g['status'],'Draft' if g['status']=='Approved' else 'Approved')
        q=td/f'mut{idx}.xlsx'; w.save(q); mutations.append({'source':src.name,'result':parse(q),'expected':'Draft' if g['status']=='Approved' else 'Approved'})
    out={'count':len(records),'full_correct':sum(x['full']==x['expected'] for x in records),'deleted_ambiguous':sum(x['removed_carrier']==x['removed_expected'] for x in records),'mutations_correct':sum(x['result']==x['expected'] for x in mutations),'records':records,'mutations':mutations}
    (root/'independent_parser_ablation_results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps({k:v for k,v in out.items() if k not in ('records','mutations')},indent=2))
if __name__=='__main__': main()
