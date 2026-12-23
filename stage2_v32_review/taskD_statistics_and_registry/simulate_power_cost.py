#!/usr/bin/env python3
"""Pure synthetic Monte Carlo: exact two-sided McNemar and family bootstrap."""
import random,math,json,csv
from pathlib import Path

def binom_cdf(k,n):return sum(math.comb(n,i) for i in range(k+1))/2**n
def mcnemar_p(b,c):
 n=b+c
 if n==0:return 1.0
 return min(1.0,2*min(binom_cdf(min(b,c),n),1-binom_cdf(max(b,c)-1,n)))
def sim(n,delta,reps=600,seed=5,models=3,discord=.5):
 rng=random.Random(seed+n+int(delta*1000));m_sig=fb_sig=0; valid=0
 # PSR paired outcomes: discordant mass fixed at 0.5; net improvement delta.
 p10=(discord-delta)/2;p01=(discord+delta)/2
 for _ in range(reps):
  fam=[];b=c=0
  for f in range(n):
   aa=bb=0
   for model in range(models):
    x=rng.random()
    if x<p10:b+=1;aa+=1
    elif x<discord:c+=1;bb+=1
   fam.append((aa,bb))
  if mcnemar_p(b,c)<.05:m_sig+=1
  dif=[(v-u)/models for u,v in fam];est=sum(dif)/n
  # family percentile bootstrap CI, cluster resampling
  boots=[]
  for z in range(60):boots.append(sum(rng.choice(dif) for _ in range(n))/n)
  boots.sort();lo=boots[int(.025*60)];hi=boots[int(.975*60)]
  if lo>0 or hi<0:fb_sig+=1
 return {'mcnemar_power':m_sig/reps,'family_bootstrap_power':fb_sig/reps,'replicates':reps,'effect_assumption':{'delta':delta,'discordance_probability':discord,'p_B_only':p10,'p_Astar_only':p01},'model_slots_clustered_within_family':models}

def main():
 out=[]
 for n in [12,20,30,40]:
  for d in [.15,.20,.25,.30]:
   s=n*3*4; power=sim(n,d)
   out.append({'families':n,'models':3,'effect_pp':round(d*100),'slots_four_state':s,'optional_extension_2_extra_arms_slots':s*1.5,'lo_runs':s,'api_cost_usd_sensitivity':{'low':round(s*.002,2),'mid':round(s*.01,2),'high':round(s*.02,2)},'wall_hours_at_5min_per_slot':round(s*5/60,2),**power})
 p=Path(__file__).parent;(p/'power_cost_sensitivity.json').write_text(json.dumps(out,indent=2)+'\n')
 with open(p/'power_cost_sensitivity.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['families','models','effect_pp','slots_four_state','optional_extension_2_extra_arms_slots','lo_runs','wall_hours_at_5min_per_slot','mcnemar_power','family_bootstrap_power']);w.writeheader();w.writerows([{k:r[k] for k in w.fieldnames} for r in out])
 print(json.dumps({'rows':len(out),'output':'power_cost_sensitivity.json'}))
if __name__=='__main__':main()
