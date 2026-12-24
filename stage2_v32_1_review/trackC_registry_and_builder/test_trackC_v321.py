from base import *
import re,collections,zipfile
def test():
 check('after');assert load(P/'before.json')==load(P/'after.json')
 files=rows('reconciled_61_families_70_files.csv')
 reps={x['file_id'] for x in files if x['is_representative']=='1'}
 ref={Path(k).name:v for k,v in load(P/'before.json').items() if Path(k).parent.name.startswith('sealed_')}
 assert len(files)==len(ref)==70 and ref=={x['filename']:x['sha256'] for x in files}
 assert len(reps)==61 and reps=={x['family_id'] for x in files}
 assert {x for x in reps if x.startswith('src_')}=={i['asset_id'] for i in rows(next(D.glob('v31_cold*/*.csv')))}
 assert {x for x in reps if x.startswith('C')}=={i['group'] for i in load(next(D.glob('v31_merged*/sealed*json')))}
 assert {i['file_id'] for i in files if i['family_id']=='src_020'}=={'src_020','src_044','src_048','src_057','src_058'}
 assert {'src_054','src_055'}<=reps and len({i['merged_family_id'] for i in files})==60
 assert all(x[k]=='sealed_pending' for x in files for k in load('reconciled_registry_summary.json')['grants'])
 a=rows('ablation_fixed.csv');e=rows('all_static_candidates.csv');curves=rows('budget_curves.csv')
 assert len(a)==24 and len(curves)==260
 m=load('canonical_dev4_manifest.json')
 for book,b in m.items():
  assert sha(D/'v31_unknown_builder_upgraded/private'/(book+'.xlsx'))==b['raw_sha256']
  assert sha(P/'canonical'/(book+'.xlsx'))==b['canonical_sanitized_sha256']
  pool=load(P/'cache'/book/'pool.json')
  assert pool['source']==b['canonical_sanitized_sha256']
  for seed in range(731,734):
   z=[i for i in a if i['book']==book and int(i['seed'])==seed]
   assert {i['method'] for i in z}=={'M2+','M3'} and len({i['sequence'] for i in z})==1
   assert all(i['canonical_sha256']==pool['source'] and 0<int(i['draws'])<=8 and [t['target'] for t in json.loads(i['attempts'])]==json.loads(i['sequence'])[:int(i['draws'])] for i in z)
  data=[i for i in e if i['book']==book]
  assert [i['target'] for i in data]==pool['targets']
  for i,r in enumerate(data):
   path=P/'cache'/book/str(i);j=load(path/'result.json')
   assert r['valid_B']==str(j['valid']) and r['joint']==str(j['joint']) and r['canonical_sha256']==pool['source']
   if j['valid']:assert sha(path/'U.xlsx')==j['u_sha256'] and j['score']['valid']
   if j['joint']:assert j['valid'] and j['score']['matched']
   else:assert r['failure_stage'] and r['reason']
   if r['failure_stage']=='rebuild_Astar':assert 'score' in j
  for c in [v for v in curves if v['book']==book]:
   seq=pool['orders'][c['seed']];assert sorted(seq)==list(range(len(data)))
   z=[data[i] for i in seq[:int(c['budget'])]]
   assert len(z)==int(c['candidates']) and all(sum(i[k]=='True' for i in z)==int(c[k]) for k in ['valid_B','joint'])
 assert len(e)==len({(i['book'],i['target']) for i in e})
 c=rows('bcrop_30_scenarios_detail.csv')
 assert len(c)==30 and {(x['book'],x['state'],int(x['scenario'])) for x in c}=={('dev_0'+b,s,n) for b in '124' for s in 'HU' for n in range(5)}
 for i in c:
  assert float(i['max_abs_error'])<=1e-10
  vs=[json.loads(i[v+'_downstream']) for v in ['B','B_crop','Astar']]
  assert all(list(v.values())==list(vs[0].values()) for v in vs)
  assert len({i[v+'_value'] for v in ['B','B_crop','Astar']})==1
 blind=rows('anonymous_blind_manual_audit_v321.csv');key=load(P/'blind_key.json')
 assert len(blind)==len(key)==16 and {i['audit_id'] for i in blind}==set(key)
 for x in blind:
  assert x['status']=='pending' and all(not x[k] for k in ['decision','reviewer','review_date','proposed_formula','location','reason','ambiguity'])
  assert sha(x['workbook'])==key[x['audit_id']]['sha'] and sha(x['prompt'])==key[x['audit_id']]['prompt']
  assert not re.search('dev_0|standard_tier|H_exception|Astar|arm|target',str(x))
 pattern=rb'(?i)(?:gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{30,}|sk-[a-z0-9_-]{28,}|-----BEGIN [^\n]*PRIVATE KEY|authorization: bearer |/(?:home|media)/[^/]+/)'
 for f in O.rglob('*'):
  if not f.is_file() or P in f.parents or f.suffix=='.py':continue
  if f.suffix=='.xlsx':
   with zipfile.ZipFile(f) as z:assert all(not re.search(pattern,z.read(n)) for n in z.namelist())
  else:assert not re.search(pattern,f.read_bytes()),f
 assert load('builder_summary.json')['model_calls']==0
 for f in O.glob('*.py'):
  if f.name=='test_trackC_v321.py':continue
  assert not re.search(r'(?i)openai|anthropic|deepseek|chat\.completions|subprocess\.',f.read_text()),f
  if f.name!='registry.py':assert 'requests.' not in f.read_text()
 dump('selftest.json',dict(passed=True,sealed_hashed=222,changed=0,local_reps=61,merged_ids=60,files=70,ablation=len(a),enumerated=len(e),budget_rows=len(curves),crop_rows=30,blind_pending=16,model_calls=0,credential_hits=0))
if __name__=='__main__':test();print('PASS')
