from common import *
from probe_selector_v321 import *
dest=Path('frozen_probe_policy.json');assert not dest.exists()
items=get('dev_regression/dev_regression_pre_fix.json')['items'];jobs=[]
for i in items:
 a={'margin':32,'contract':64,'allocation':96}[i['structure']];base=[a,a//4]
 jobs.extend((i,q) for q in [base]+select(base,['real']*2,6))
meta,r=batch(jobs);results=[]
for n,i in enumerate(items):
 ev=r[n*7:n*7+7];assert all(t['valid'] for t in ev)
 results.append(dict(id=i['id'],label=i['label'],evidence=ev,**{str(k):all(t['match'] for t in ev[:k+1]) for k in [4,6]}))
save('dev_regression/post.json',dict(meta=meta,results=results))
summary={str(k):[sum(i[str(k)]!=(i['label']=='PASS') for i in results if i['label']==l) for l in ['FAIL','PASS']] for k in [4,6]};print(summary)
save(dest,dict(time_ns=time.time_ns(),sha256=sha('probe_selector_v321.py'),files={p:sha(p) for p in ['legacy.py','common.py','dev_regression/post.json','dev_regression/dev_regression_pre_fix.json']},seed=SEED,domains=DOMAINS,budgets=[4,6],algorithm='ordered numeric leaves, local Random reset per case, L_, _L, HH, NN, UH, HU prefix. L=.21-.41 H=3.3-4.8 N=-1.4 to -.65 U=.025-.125 times max(1,abs(x)), domain mapping in hashed source',primary='K4 FAR across 48 errors, FRR across 48 controls. K6 secondary. Static gate + baseline + all K target and child absolute error <=1e-10. Invalid numeric response or unsupported plan -> REVIEW. Unchanged responses logged.',legacy='R +/-1 (percentage point for rates), then historical post-hoc pair, projected as legacy.py. Dual identical absent extra dependencies.',dev_FA_FR=summary))
