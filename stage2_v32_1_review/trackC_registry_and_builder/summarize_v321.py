from base import *
from collections import Counter
from openpyxl.formula import Tokenizer
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def metrics(rs):
 valid=[i for i in rs if i['valid_B']]
 return dict(candidates=len(rs),valid_B=len(valid),joint=sum(i['joint'] for i in valid),unique_B=len({i['u_sha256'] for i in valid}),unique_templates=len({i['template'] for i in valid}),unique_joint=len({i['u_sha256'] for i in valid if i['joint']}))
manifest=load('canonical_dev4_manifest.json')
allrows=[];budgets=[];books={}
for book,m in manifest.items():
 p=P/'cache'/book;pool=load(p/'pool.json')
 assert pool['source']==m['canonical_sanitized_sha256']
 rec=[]
 for i,k in enumerate(pool['targets']):
  x=load(p/str(i)/'result.json');s=x.get('score',{})
  assert x['index']==i and x['target']==k
  template=''.join(('RANGE' if ':' in t.value else 'REF') if t.subtype=='RANGE' else t.value for t in Tokenizer(x['formula']).items if t.type!='WHITE-SPACE')
  row=dict(book=book,canonical_sha256=pool['source'],index=i,target=k,operator=x['operator'],kind=x['template'],template=template,formula_json=js(x['formula']),fault_json=js(x['fault']),depth=x['depth'],scope=js(x['scope']),probes=js(x['probes']),static_pass=True,**{t:s.get(t,'not_evaluated') for t in ['stable','witness','unique','blank','identical','xml','edit','matched']},valid_B=x['valid'],joint=x['joint'],failure_stage=x['stage'],reason=x['reason'],judge_error=s.get('error',''),u_sha256=x['u_sha256'],ranks=js({seed:order.index(i)+1 for seed,order in pool['orders'].items()}))
  rec.append(row)
 books[book]=metrics(rec);allrows+=rec
 for seed,seq in pool['orders'].items():
  prev=0
  for cap in [1,2,4,8,16]:
   z=metrics([rec[i] for i in seq[:cap]])
   budgets.append(dict(book=book,seed=seed,budget=cap,**z,marginal_unique=z['unique_B']-prev))
   prev=z['unique_B']
write('all_static_candidates.csv',allrows);write('budget_curves.csv',budgets)
ab=[]
for x in load(P/'ablation.json'):
 s=x['score'];a=x['attempts']
 ab.append(dict(book=x['book'],canonical_sha256=x['canonical_sha256'],seed=x['seed'],method=x['method'],budget=8,sequence=js(x['sequence']),draws=len(a),attempts=js(a),target=s.get('target',''),U=x.get('files',{}).get('U',''),shared_stage=x.get('shared',{}).get('stage','primary'),shared_error=x.get('shared',{}).get('reject',''),reused=x.get('reused',False),**{k:s[k] for k in ['stable','unique','witness','valid','matched','joint']},judge_error=s.get('error','')))
write('ablation_fixed.csv',ab)
methods={t:dict(runs=len(group),valid=sum(i['valid'] for i in group),joint=sum(i['joint'] for i in group),unique_U=len({i['U'] for i in group if i['valid']})) for t in ('M2+','M3') for group in [[x for x in ab if x['method']==t]]}
dump('builder_summary.json',dict(methods=methods,books=books,total=metrics(allrows),failures=Counter(i['failure_stage'] for i in allrows if not i['joint']),model_calls=0))
