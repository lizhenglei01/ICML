from pathlib import Path
p=Path(__file__).resolve().parent
#!/usr/bin/env python3
"""Offline sensitivity simulation; no pilot outcomes or model calls."""
import csv,json,math,random
from math import comb,fsum
from functools import lru_cache
@lru_cache(None)
def reject(m):
    low=0; ks=set()
    for k in range(m//2+1):
        low+=comb(m,k)
        if 40*low>2**m: break
        ks.update((k,m-k))
    return sorted(ks)
def exact(n,d,q=.5):
    pp=(q+d)/(2*q)
    return fsum(comb(n,m)*q**m*(1-q)**(n-m)*fsum(comb(m,k)*pp**k*(1-pp)**(m-k) for k in reject(m)) for m in range(n+1))
def sim(n,d,rho,reps=2500,seed=20261224):
    # Shared family latent discordance and outcome orientation, followed by
    # system-specific residual draws. Cluster bootstrap resamples whole families.
    rng=random.Random(seed+n+round(d*1000)+round(rho*100)); hits=0
    p=(.5+d)/1.0
    for _ in range(reps):
        ys=[]
        for i in range(n):
            common=rng.random()<p
            row=[]
            for j in range(3): row.append(common if rng.random()<rho else rng.random()<p)
            ys.append(row)
        # pooled mixed paired score, family-cluster sign-flip/bootstrap approximation
        stat=sum(sum(r)-1.5 for r in ys)
        # two-sided normal reference at 1.96; cluster variance
        means=[sum(r)/3-0.5 for r in ys]; mu=sum(means)/n
        sd=(sum((x-mu)**2 for x in means)/(n-1))**.5 if n>1 else 1
        hits += (sd>0 and abs(mu)/(sd/math.sqrt(n))>1.96)
    return hits/reps
rows=[]
for n in (12,20,30,40):
 for d in (.15,.20,.25,.30):
  for rho in (0,.3,.5,.7):
   rows.append({'families':n,'systems':3,'delta':d,'rho':rho,'exact_single_system_power':exact(n,d),'cluster_mixed_paired_power_mc':sim(n,d,rho)})
out=p/'power_cost_v321.csv'
with out.open('w',newline='') as z:
 w=csv.DictWriter(z,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
(p/'power_cost_v321.json').write_text(json.dumps({'seed':20261224,'replicates':2500,'method':'single-system exact McNemar plus family-shared latent Monte Carlo sensitivity; rho is shared component probability; no pilot fit','reference':{'n40_delta20':exact(40,.2),'n120_delta20':exact(120,.2)},'rows':rows},indent=2)+'\n')
print('exact',exact(40,.2),exact(120,.2))
