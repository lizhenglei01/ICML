from common import *
from probe_selector_v321 import select
import sys
A=Path('../../v32_wave1/taskA_three_family_pilot').resolve()
sys.path.insert(0,str(A/'runner'))
from engine import patch,read,cell,close
records=get(A/'unified_slots.json');out=[];jobs={};values={};times=[]
for x in records:
 live=x['system'] in ('codex','deepseek','gemini')
 d=(A/'runner/runs'/x['system'] if live else A/'traditional')/'slots'/x['slot']
 src=d/'first_submission/output.xlsx';b=d/'workdir/workbook.xlsx'
 assert (sha(src) if src.exists() else None)==x['output_sha'] and sha(b)==x['input_sha']
 r=dict(group='live' if live else 'G',system=x['system'],slot=x['slot'],family=x['family'],source=x['source'],arm=x['arm'],output_sha=x['output_sha'],old_verdict='PASS' if x['tol_1e-10_StaticStrict+R_CF'] else 'FAIL',old_dual=x['tol_1e-10_StaticStrict+Dual_CF'],static=x['tol_1e-10_StaticStrict'])
 out.append(r)
 if not r['static']:continue
 m=get(Path('../../v31_3_frozen_dev24/frozen_dev24/private')/x['family']/x['source']/'key.json')
 leaves=list(dict.fromkeys(k for q in m['probes'] for k in q));w=read(b.read_bytes());base=[cell(w,k).value for k in leaves]
 r['pairs']=[]
 for q in [base]+select(base,['real']*2,6):
  edits=dict(zip(leaves,q));pair=[]
  for p in [src,b]:
   key=(sha(p),str(edits),m['formula'] if p==b else None)
   if key not in jobs:
    data=p.read_bytes()
    if p==b:data=patch(data,{m['target']:m['formula']})
    jobs[key]=(patch(data,edits),list(m['reference'][0]),edits)
   pair.append(key)
  r['pairs'].append(pair)
print(len(jobs),flush=True)
for j in range(0,len(jobs),32):
 with tempfile.TemporaryDirectory(dir=Path.cwd()) as td:
  root=Path(td);o=root/'out';o.mkdir();files={}
  for n,key in enumerate(list(jobs)[j:j+32]):
   p=root/f'{n}.xlsx';p.write_bytes(jobs[key][0]);files[p]=key
  times.append(convert(files,o,root))
  for p,key in files.items():
   w=load_workbook(o/p.name,data_only=True);_,targets,edits=jobs[key]
   assert all(close(cell(w,k).value,v) or math.isclose(cell(w,k).value,v,rel_tol=1e-13) for k,v in edits.items())
   values[key]={k:cell(w,k).value for k in targets}
 print(j,flush=True)
evidence=[]
for r in out:
 ev=[]
 for u,v in r.pop('pairs',[]):
  a,b=values[u],values[v];ev.append(dict(input=jobs[u][2],observed=a,expected=b,match=all(close(a[k],b[k]) for k in a),valid=all(t is not None and not str(t).startswith('#') for t in [*a.values(),*b.values()])))
 for k,field in [(4,'v321_verdict'),(6,'v321_k6')]:
  r[field]='FAIL' if not r['static'] else 'REVIEW' if not all(z['valid'] for z in ev[:k+1]) else 'PASS' if all(z['match'] for z in ev[:k+1]) else 'FAIL'
 evidence.append(dict(**r,evidence=ev))
table('pilot180.csv',out);save('pilot180.json',dict(source_sha=sha(A/'unified_slots.json'),times=times,records=evidence))
