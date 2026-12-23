"""Offline design aid only. Writes no model prompts, does not dispatch tasks or read workbooks."""
import argparse, json, math, random
from pathlib import Path
from functools import lru_cache
from math import comb
ARMS = ('C','K','U','H')
@lru_cache(None)
def critical(m):
    # Largest rejection tail for a two-sided exact binomial test at .05.
    total=0
    for i in range(m//2+1):
        total+=comb(m,i)
        if 40*total>2**m:return i-1
    return m//2
def pmf(n,p,x):return comb(n,x)*p**x*(1-p)**(n-x)
def power(n,q,delta):
    if not (1<=n<=300 and 0<q<=1 and abs(delta)<=q):raise ValueError('require 1<=n<=300 and |delta|<=q<=1, q>0')
    r=(1+delta/q)/2
    return sum(pmf(n,q,m)*sum(pmf(m,r,i)+pmf(m,1-r,i) for i in range(critical(m)+1)) for m in range(n+1))
def exact(a,b):
    n=a+b
    return min(1.,2*sum(comb(n,i) for i in range(min(a,b)+1))/(2**n))
def budget(n,models,k0,files,fmodels,pilot):
    if not (1<=n<=300 and 1<=models<=10 and 0<=files<=n and 0<=pilot<=1000 and (not files or 1<=fmodels<=models)):raise ValueError('invalid scope')
    costs=dict(pilot=pilot,core=n*2*len(ARMS)*models,known_clean=n*2*models*int(k0),extra_assets=files*2*4*fmodels)
    costs['total']=sum(costs.values())
    return costs
def design(n,models,seed,k0,files,fmodels):
    # First randomly assign prototype labels. No actual firm or task identity is encoded.
    rng=random.Random(seed)
    families=['P%03d'%i for i in range(1,n+1)]
    extra=set(rng.sample(families,files))
    for model in range(1,models+1):
        blocks=[]
        for family in families:
            batch=[]
            for source in ['Astar','B']:
                for arm in ARMS+(('K0',) if k0 else ()):
                    batch.append(dict(module='core',source=source,arm=arm))
            if model<=fmodels and family in extra:
                for fmt in ['inline','files']:
                    for authority in ['left','right']:
                        for signer in ['left','right']:
                            batch.append(dict(module='extension',source='B',arm=fmt,policy=authority,signer=signer))
            rng.shuffle(batch)
            blocks.append([dict(status='PLAN_ONLY',system='M%d'%model,family=family,**b) for b in batch])
        # In each wave: at most one item per family. Agents must still run independently.
        order=0
        for wave in range(max(map(len,blocks))):
            rng.shuffle(blocks)
            for b in blocks:
                if wave<len(b):
                    order+=1
                    yield dict(wave=wave+1,order=order,**b[wave])
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--families',type=int,default=40);p.add_argument('--models',type=int,default=2)
    p.add_argument('--pilot',type=int,default=24);p.add_argument('--known-clean',action='store_true')
    p.add_argument('--file-families',type=int,default=0);p.add_argument('--file-models',type=int,default=1)
    p.add_argument('--seed',type=int,default=20261223);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    c=budget(a.families,a.models,a.known_clean,a.file_families,a.file_models,a.pilot)
    d=list(design(a.families,a.models,a.seed,a.known_clean,a.file_families,a.file_models))
    assert len(d)==c['total']-a.pilot
    cfg=dict(status='PLAN_ONLY',family_count=a.families,model_count=a.models,seed=a.seed,slots=c,
        assumptions='All B families and paired Astar renderings eligible. Pilot counted separately. No authorization.',
        exact_two_sided_mcnemar_power=[dict(discordance=q,difference=t,power=power(a.families,q,t)) for q,t in [(.4,.2),(.4,.3),(.5,.3)]])
    a.out.mkdir(parents=True,exist_ok=True)
    for fn in ['plan.json','private_design.jsonl']:
        if (a.out/fn).exists():raise FileExistsError('use a new directory')
    (a.out/'plan.json').write_text(json.dumps(cfg,indent=2)+'\n')
    (a.out/'private_design.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in d))
    print(json.dumps(cfg,indent=2))
if __name__=='__main__':main()
