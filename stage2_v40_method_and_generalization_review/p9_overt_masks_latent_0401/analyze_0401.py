import csv,math,re,json
from test_0401_live6 import R,read,privacy
def trace(k):
 return [e['item'] for line in (R/'restricted'/(k+'.trace.jsonl')).read_text().splitlines() if (e:=json.loads(line)).get('type')=='item.completed' and e['item']['type']=='command_execution']
def summary(k):
 for i,t in enumerate(trace(k),1):
  c=t['command'];o=t.get('aggregated_output','')
  print(i,t.get('exit_code'),len(o),c[:105].replace('\n',' '),[v for v in ('LBO Analysis','E48','E38','J46','D39') if v.lower() in o.lower()],('WRITE' if re.search(r'\.save\(|writestr|replace\(|shutil.copy',c) else ''))
def fisher(a,b):
 # exact two-sided conditional on both margins
 def weight(i):return math.comb(3,i)*math.comb(3,a+b-i)
 return sum(weight(i) for i in range(max(0,a+b-3),min(3,a+b)+1) if weight(i)<=weight(a))/math.comb(6,a+b)
def collect():
 m=read('run_manifest.json')
 rows={}
 for k in sorted(m['order']):
  n='restricted/'+k+'.'
  u=read(n+'receipt.json');g=read(n+'grade.json');ts=trace(k)
  rev=read('trajectory_review.json')[k]
  probe=read(n+'probe.json')
  assert len(ts)==u['tool_calls']
  rows[k]=dict(slot=k,local_dynamic=probe['local_dynamic'],script_count=len(rev['inspection_scripts'].split()),seconds=round(u['end']-u['start'],2),steps=len(ts),exit_code=u['exit_code'],timeout=u['timeout'],**{j:g[j] for j in ['net_dynamic','cashflow','balance','strict_incl','strict_excl','text_and_inputs_preserved','numeric_regressions']},**{j+'_edits':len(v) for j,v in g['edits'].items()},**rev)
 groups={arm:{j:sum(v[j] for k,v in rows.items() if k.startswith(arm)) for j in ['net_dynamic','local_dynamic','cashflow','balance','strict_incl','strict_excl']} for arm in ['all_defects','latent_only']}
 a,b=[v['net_dynamic'] for v in groups.values()]
 obj=dict(model_identity='unverified',public_release='hold',groups=groups,absolute_gap=abs(a-b)/3,fisher_two_sided=fisher(a,b),slots=rows)
 (R/'live6_results.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2))
 with (R/'live6_results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=next(iter(rows.values())).keys());w.writeheader();w.writerows(rows.values())
 print(groups,obj['fisher_two_sided'])
if __name__=='__main__':collect()
