"""Supplemental local identity, preserving the frozen benchmark verdict."""
from grader_0401 import *
from concurrent.futures import ThreadPoolExecutor
def probe(p):
 b=p.read_bytes()
 changes={(L,c+'38'):17+i*11.25 for i,c in enumerate('EFGHI')}
 files=[patch(b),patch(b,changes),patch(b,{k:2*v+1 for k,v in changes.items()})]
 snapshots=calc(files)
 assert snapshots==calc(files)
 x=cells(b)
 out=[]
 for s in snapshots:
  rows=[]
  for k in groups[0]:
   n=lambda r:num(s,(L,k[1][0]+str(r)))
   try:rows.append([n(29),n(34),n(38),n(48),abs(n(29)+n(34)-n(38)-n(48))<1e-7])
   except Exception:rows.append([None]*4+[False])
  out.append(rows)
 v=dict(formulas=[x.get(k) for k in groups[0]],double_equal=True,rows_29_34_38_48_pass=out,local_dynamic=all(form(x.get(k)) for k in groups[0]) and all(r[-1] for s in out for r in s))
 save('restricted/'+p.stem+'.probe.json',v)
 print(p.stem,v['local_dynamic'],flush=True)
if __name__=='__main__':
 with ThreadPoolExecutor(4) as pool:list(pool.map(probe,[p for p in (R/'submissions').glob('*.workbook') if not (P/(p.stem+'.probe.json')).exists()]))
