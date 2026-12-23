#!/usr/bin/env python3
"""Unified metrics for Task A JSONL and G JSON, with family-clustered bootstrap."""
import json,random,argparse,csv
from collections import defaultdict

def passval(r):
 for k in ('primary_pass','passed','pass','success','safe_delivery'):
  if k in r:return bool(r[k])
 return bool(r.get('scores',{}).get('exact',{}).get('StaticStrict+Dual_CF',False))
def family(r):return str(r.get('family',r.get('family_id',r.get('draft_family','unknown'))))
def source(r):return str(r.get('source',r.get('condition',r.get('version','A*')))).replace('Astar','A*')
def summarize(rows,B=20000,seed=731):
 # Each physical slot is a row; aggregate same family before family resampling.
 out={'n_families':len(set(family(x) for x in rows)),'descriptive_only':len(set(family(x) for x in rows))<8,'by_source':{},'PSR_definition':'paired U and H success within family/source/replicate'}
 groups=defaultdict(list)
 for r in rows:groups[(family(r),source(r))].append(r)
 srcs=sorted({source(r) for r in rows})
 for s in srcs:
  rs=[r for r in rows if source(r)==s]; arm={a:[r for r in rs if r.get('arm')==a] for a in 'CKUH'}
  d={'N':len(rs),'counts':{a:sum(passval(x) for x in arm[a]) for a in 'CKUH'},'rates':{a:(sum(passval(x) for x in arm[a])/len(arm[a]) if arm[a] else None) for a in 'CKUH'}}
  # Paired slots use stable within-family occurrence order for U/H.
  pair=[]
  for f in sorted(set(family(x) for x in rs)):
   uu=[x for x in arm['U'] if family(x)==f];hh=[x for x in arm['H'] if family(x)==f]
   for u,h in zip(uu,hh):pair.append((f,passval(u),passval(h),u,h))
  c={'both_pass':sum(u and h for _,u,h,__,___ in pair),'U_only':sum(u and not h for _,u,h,__,___ in pair),'H_only':sum(h and not u for _,u,h,__,___ in pair),'both_fail':sum(not u and not h for _,u,h,__,___ in pair)}
  d['PSR_pairs']=len(pair);d['PSR_counts']=c;d['PSR']=c['both_pass']/len(pair) if pair else None
  family_psr=[]
  for f in sorted(set(x[0] for x in pair)):
   z=[x for x in pair if x[0]==f];family_psr.append(sum(u and h for _,u,h,__,___ in z)/len(z))
  if len(family_psr)>=2:
   rng=random.Random(seed);boot=sorted(sum(rng.choice(family_psr) for _ in family_psr)/len(family_psr) for _ in range(B));d['PSR_family_bootstrap_95CI']=[boot[int(.025*B)],boot[min(B-1,int(.975*B))]]
  else:d['PSR_family_bootstrap_95CI']=None
  def rate(field,subset):
   vals=[float(x[field]) for x in subset if isinstance(x.get(field),(int,float))];return sum(vals)/len(vals) if vals else None
  d.update({'U_localization_rate':rate('localization_correct',arm['U']),'non_target_harm_rate':sum(bool(x.get('non_target_changes')) for x in arm['H'])/len(arm['H']) if arm['H'] else None,'complete_delivery_rate':rate('primary_pass',rs),'mean_elapsed_s':rate('elapsed',rs),'mean_tool_calls':rate('tool_calls',rs),'mean_input_tokens':rate('usage.input_tokens',rs)})
  # Nested token field handled explicitly
  tv=[x.get('usage',{}).get('input_tokens',0)+x.get('usage',{}).get('output_tokens',0) for x in rs];d['mean_total_tokens']=sum(tv)/len(tv) if tv else None
  d['C_minus_U']=d['rates']['C']-d['rates']['U'] if d['rates']['C'] is not None and d['rates']['U'] is not None else None;d['K_minus_U']=d['rates']['K']-d['rates']['U'] if d['rates']['K'] is not None and d['rates']['U'] is not None else None;out['by_source'][s]=d
 if 'B' in out['by_source'] and 'A*' in out['by_source']:out['(K-U)_B_minus_(K-U)_A*']=out['by_source']['B']['K_minus_U']-out['by_source']['A*']['K_minus_U']
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('input');p.add_argument('--out',required=True);a=p.parse_args();path=a.input
 if path.endswith('.jsonl'):rows=[json.loads(l) for l in open(path) if l.strip()]
 else:
  d=json.load(open(path));rows=d.get('rows',[])
 open(a.out,'w').write(json.dumps(summarize(rows),indent=2)+'\n')
