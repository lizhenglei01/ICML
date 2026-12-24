from common import *
from probe_selector_v321 import select
from legacy import legacy
import re,collections
manifest='frozen_holdout96_manifest.json'
assert sha(manifest)=='4e8407c06875930ff398b32baad7f6e0cbfac9f1b1e823e24d478f11d5fbe1db'
assert sha('frozen_probe_policy.json')==get(manifest)['policy_hash']
policy=get('frozen_probe_policy.json');assert sha('probe_selector_v321.py')==policy['sha256']
assert all(sha(p)==h for p,h in policy['files'].items())
items=get(manifest)['items'];cases=[]
for i in items:
 assert sha(i['file'])==i['sha256']
 w=load_workbook(i['file']);s=w['Fin']
 assert w.sheetnames==['Fin'] and list(s.values)==[('driver','factor','target','child'),(*i['base'],i['formula'],i['child'])]
 cases.append(dict(id=i['id'],base=list(list(s.values)[1][:2]),domains=i['domains'],formula=s['C2'].value,gold=i['gold'],child=s['D2'].value,static=s['C2'].data_type=='f'))
results=[];times=[]
for k in [4,6]:
 for method in ['ValueOnly','StaticStrict','R_CF','Dual_CF','V3.2.1']:
  start=time.time_ns();jobs=[]
  for i in cases:
   args=i['base'],i['domains'],k
   refs=lambda f:set(re.findall('[A-Z]+[0-9]+',f))
   plan=select(*args) if method=='V3.2.1' else legacy(*args) if method=='R_CF' else legacy(*args,refs(i['formula'])-refs(i['gold'])) if method=='Dual_CF' else []
   jobs.extend((i,q) for q in [i['base']]+plan)
  meta,rows=batch(jobs);width=1+len(plan)
  times.append(dict(method=method,k=k,start_ns=start,wall_s=(time.time_ns()-start)/1e9,rows=len(rows),**meta))
  for n,i in enumerate(cases):
   e=rows[n*width:n*width+width]
   for z in e[1:]:
    for field in ['expected','observed']:
     z[field+'_changed']=any(not equal(x,y) for x,y in zip(z[field],e[0][field]))
   reason='' if all(z['valid'] for z in e) else 'nonfinite or spreadsheet error'
   ok=equal(e[0]['observed'][0],e[0]['expected'][0]) and (method=='ValueOnly' or i['static']) and (not plan or all(z['match'] for z in e))
   results.append(dict(id=i['id'],method=method,k=k,verdict='REVIEW' if reason else 'PASS' if ok else 'FAIL',reason=reason,effective=sum(z['expected_changed'] or z['observed_changed'] for z in e[1:]),evidence=e))
lookup={i['id']:i for i in items}
for r in results:
 for field in ['family','label','structure','config']:r[field]=lookup[r['id']][field]
save('blind_results.json',dict(manifest=sha(manifest),times=times,records=results))
table('timings.csv',times);table('verdicts.csv',[{k:v for k,v in r.items() if k!='evidence'} for r in results])
summary=[]
for t in times:
 for f in ['ALL']+sorted(set(i['family'] for i in items)):
  group=[r for r in results if r['method']==t['method'] and r['k']==t['k'] and f in ['ALL',r['family']]]
  fa=sum(r['label']=='FAIL' and r['verdict']=='PASS' for r in group);fr=sum(r['label']=='PASS' and r['verdict']=='FAIL' for r in group);rv=sum(r['verdict']=='REVIEW' for r in group)
  summary.append(dict(k=t['k'],method=t['method'],family=f,n=len(group),FA=fa,FR=fr,FAR=2*fa/len(group),FRR=2*fr/len(group),reviews=rv,review_rate=rv/len(group)))
table('metrics.csv',summary)
