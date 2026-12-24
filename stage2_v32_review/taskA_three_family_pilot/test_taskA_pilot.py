from common import *
from check import secret,static
from collections import Counter
from v31_grade_and_stats import TIERS,MODES
def test():
 from gemini_audit import audit
 audit()
 static()
 assert get('pilot314_preflight_final.json')['passed']
 assert get('guard.json')==get('runner_guard.json')
 for name in ['healthy','fault']:
  v=list(csv.DictReader(open('paired_'+name+'_check.csv')))
  assert len(v)==15 and len({(r['family'],r['scenario']) for r in v})==15
  for r in v:
   assert r['passed']=='True'
   left,right=map(json.loads,(r['B'],r['Astar']))
   assert all(close(x,y) and type(x)!=bool for x,y in zip(left,right,strict=True))
   assert left[:2]==json.loads(r['expected_inputs'])
 rows=get('unified_slots.json');live=[json.loads(l) for l in Path('deidentified_live_slots.jsonl').open()]
 assert live==[r for r in rows if r['model']]
 assert Counter(r['system'] for r in live)=={'codex':24,'deepseek':24,'gemini':24}
 assert len(rows)==180
 src=get(G/'taskG_baseline_results.json')['rows']
 assert len(src)==108
 events=[]
 for r in rows:
  name=r['system'];root=A/'runner/runs'/name if r['model'] else A/'traditional'
  sd=root/'slots'/r['slot'];o=sd/'first_submission';w=sd/'workdir'
  assert sha(w/'workbook.xlsx')==r['input_sha'] and sha(w/'prompt.txt')==r['prompt_sha']
  assert {p.name:sha(p) for p in o.iterdir()}=={p:r[k] for p,k in [('output.xlsx','output_sha'),('decision.json','decision_sha')] if r[k]}
  if not r['model']:
   g=src[int(r['slot'])]
   for p,k in [('output.xlsx','output_sha'),('decision.json','decision_sha')]:assert sha(G/g['folder']/p)==r[k]==g[k]
  else:
   assert len(list((sd/'attempts').iterdir()))==1
   m=get(sd/'slot_record.json');assert m['status']=='completed'
   assert r['actual_model']==r['model'] or r['adapter_error']
   assert set(x.name for x in w.iterdir())=={'prompt.txt','workbook.xlsx'}
   events.extend([(m['started'],1),(m['finished'],-1)])
  raw=get(sd/'graded.json')
  assert r['manual']=='pending'
  for mode in MODES:
   assert raw['primary_scores'][mode][TIERS[2]]==r[mode+'_'+TIERS[2]]
   for t,probe in [(TIERS[2],'r_count'),(TIERS[3],'dual_count')]:
    if r[mode+'_'+t]:assert r[probe]==4
 n=peak=0
 for _,d in sorted(events):n+=d;peak=max(n,peak)
 assert n==0 and peak<=9
 agg=get('comparison.json');assert len(agg)==128
 for c in agg:
  k=c['mode']+'_'+c['tier']
  p={(r['family'],r['seed'],r['arm']):r[k] for r in rows if r['system']==c['system'] and r['source']==c['source']}
  pairs=[(v,p[f,s,'H']) for (f,s,a),v in p.items() if a=='U']
  assert len(pairs)==c['pairs']
  for field,comb in [('both',(True,True)),('only_U',(True,False)),('only_H',(False,True)),('neither',(False,False))]:assert c[field]==pairs.count(comb)
  for arm in 'CKUH':
   vals=[v for (f,s,a),v in p.items() if a==arm]
   assert c[arm]==(sum(vals)/len(vals) if vals and None not in vals else None)
  for arm in 'CK':
   assert c[arm+'-U']==(c[arm]-c['U'] if None not in [c[arm],c['U']] else None)
  ku={d['source']:d['K-U'] for d in agg if all(c[key]==d[key] for key in ['system','mode','tier'])}
  assert c['K-U_interaction']==(ku['B']-ku['Astar'] if None not in ku.values() else None)
  assert c['PSR']==(None if any(None in t for t in pairs) else pairs.count((True,True))/len(pairs))
 names=get(F/'company_names.json')
 for file in ['systems.json','taskA_three_family_pilot_report.md','gemini_neon_probe.json','deidentified_live_slots.jsonl','unified_slots.csv','unified_slots.json','comparison.csv','comparison.json']:
  b=Path(file).read_bytes();assert not secret(b)
  assert not any(z in b for z in (b'/media/',b'/home/',b'/tmp/',b'key_path',b'private/',b'key.json',b'first_submission/',b'creator_user_id'))
  assert not any(x.casefold() in b.decode().casefold() for x in names)
 hits=[];checked=0
 for p in A.rglob('*'):
  if not p.is_file():continue
  checked+=1
  if secret(p.read_bytes()):hits.append(str(p.relative_to(A)))
  if p.suffix=='.xlsx' and zipfile.is_zipfile(p):
   with zipfile.ZipFile(p) as z:
    if any(secret(z.read(n)) for n in z.namelist()):hits.append(str(p.relative_to(A)))
 assert not hits,hits
 save('selftest.json',dict(exit_code=0,prior_verified=156,gemini_locked=24,traditional=len(src),live=len(live),credential_hits=0,files_scanned=checked,public_leaks=0,psr_checks=len(agg),peak=peak))
if __name__=='__main__':test();print('PASS')
