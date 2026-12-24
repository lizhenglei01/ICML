from pathlib import Path
import sys,random,json,csv,shutil,hashlib,tempfile,concurrent.futures,time,os,re,zipfile
O=Path(__file__).resolve().parent;D=O.parents[1];A=D/'v32_wave1/taskA_three_family_pilot';T=D/'v32_1_remediation/trackC_registry_and_builder';B=D/'v32_1_remediation/trackB_grader_holdout';F=D/'v31_3_frozen_dev24/frozen_dev24';P=O/'private'
sys.path[:0]=[str(A/'runner'),str(A),str(B),str(Path(__file__).resolve().parent)]
import main24n as stats,v31_runner as runner,engine as E
from v31_preflight import scan
from v31_grade_and_stats import grade
from probe_selector_v321 import select
from batch import warm
from common import get,save,table,sha
from types import SimpleNamespace
models=dict(codex='gpt-6-luna',deepseek='deepseek-v4-pro',gemini='gemini-4-neon-medium')
roster=get(O/'roster.json');lock=get(O/'dev03_frozen_roster.json')
assert sha(O/'roster.json')==lock['roster_sha256'] and sha(Path(stats.__file__))=='a36024d987ffe43a6a10565f2aa5929cdb9ca46d421f7494811943b73854dc3b'
stats.check_manifest(roster)
old=stats.DEFAULT_SCORE
def jsonl(p,x):p.write_text(''.join(json.dumps(v,ensure_ascii=False,allow_nan=False)+'\n' for v in x))
def checks():
 for f,d in get(O/'versions.json')['files'].items():
  assert sha(D/f)==d['sha256'] and (d['paths'] or d['sha256'] in get(O/'canonical.json').values())
 r=get(P/'ablation.json')[0];assert r['score']['joint']
 for src in ['Astar','B']:
  m=get(P/'keys'/src/'key.json')
  for a,z in m['files'].items():
   d=O/z['folder'];assert sha(d/'input.xlsx')==(r['files'][a] if src=='B' else r['shared']['files']['A'+a])==z['input_hash']
   assert sha(d/'prompt.txt')==z['prompt_hash']
   with tempfile.TemporaryDirectory() as td:
    w=Path(td);shutil.copy(d/'input.xlsx',w/'workbook.xlsx');shutil.copy(d/'prompt.txt',w/'prompt.txt')
    scan(w,get(F/'company_names.json'))
    with zipfile.ZipFile(w/'workbook.xlsx') as zz:
     for fn in zz.namelist():clean(zz.read(fn))
    clean((w/'prompt.txt').read_bytes())
def clean(b):
 if not (F/"company_names.json").is_file(): raise RuntimeError("Private issuer list required")
 assert not re.search(rb'(?i)sk-[a-zA-Z0-9_-]{24,}|AIza[\w-]{30,}|ya29\.[\w.-]{20,}|Bearer\s+[\w.-]{18,}|-----BEGIN (?:RSA )?PRIVATE KEY-----|/(?:home|media|tmp)/',b)
def prep(root,x):
 kp=P/'keys'/x['source']/'key.json';assert sha(kp)==x['key_sha']
 m=get(kp);z=m['files'][x['arm']];w=root/'slots'/x['slot']/'workdir';w.mkdir(parents=True)
 for f,t,h in [('input.xlsx','workbook.xlsx','input_sha'),('prompt.txt','prompt.txt','prompt_sha')]:
  shutil.copyfile(O/z['folder']/f,w/t);assert sha(w/t)==x[h]
 scan(w,get(F/'company_names.json'))
 return dict(slot_id=x['slot'],family=x['family'],source=x['source'],arm=x['arm'],key_path=str(kp.relative_to(O)),key_hash=sha(kp),provider=x['system'],model=models[x['system']],effort='medium',input_hash=x['input_sha'],prompt_hash=x['prompt_sha'],seed=731)
def mock():
 for i,x in enumerate(roster):
  root=P/'offline'/x['system'];r=prep(root,x);sd=root/'slots'/x['slot'];out=sd/'first_submission';out.mkdir()
  profile=('gold','noop','wrong_formula','collateral_damage','missing')[i%5] if i%3 else 'gold'
  if profile!='missing':
   w=sd/'workdir';m=get(r['key_path']);runner.mock(w,m,x['arm'],profile)
   if profile=='wrong_formula':(w/'output.xlsx').write_bytes(E.patch((w/'workbook.xlsx').read_bytes(),{m['target']:'=123456'}))
   for f in ['decision.json','output.xlsx']:(w/f).rename(out/f)
  save(sd/'slot_record.json',dict(r,status='completed',profile=profile,first_submission={p.name:sha(p) for p in out.iterdir()}))
def report(name,manifest,rows):
 result={}
 for score in [old,'K4','K6','localized','delivered']:
  raw=stats.summary(manifest,rows,score)
  a,b=manifest.copy(),rows.copy();random.Random(32).shuffle(a);random.Random(731).shuffle(b)
  assert raw==stats.summary(a,b,score)
  result[score]=raw
 save(O/(name+'_stats.json'),result)
def grading(mode,subset=None):
 e=E.Engine();raw=[];jobs=[]
 for x in roster:
  if subset and x['system'] not in subset:continue
  root=P/mode/x['system'];sd=root/'slots'/x['slot'];r=get(sd/'slot_record.json');m=get(r['key_path']);raw.append((x,root,sd,r,m))
  assert r['status']=='completed' and r['input_hash']==x['input_sha'] and r['prompt_hash']==x['prompt_sha'] and r['key_hash']==x['key_sha']
  assert {f.name:sha(f) for f in (sd/'first_submission').iterdir()}==r['first_submission']
  p=sd/'first_submission/output.xlsx'
  if p.exists():
   try:
    b=p.read_bytes();E.read(b);jobs.extend([b]+[E.patch(b,q) for q in m['probes']])
   except Exception:pass
 warm(e,jobs);jobs=[];graded=[]
 for x,root,sd,r,m in raw:
  g=grade(root,r,e,primary_only=True);save(sd/'graded.json',g)
  assert g['primary_status']!='stopped_missing_evidence',g.get('primary_error')
  pairs=[];graded.append((x,sd,g,pairs))
  if not g['scores']['tol_1e-10']['StaticStrict']:continue
  b=(sd/'workdir/workbook.xlsx').read_bytes();o=(sd/'first_submission/output.xlsx').read_bytes()
  leaves=list(dict.fromkeys(t for q in m['probes'] for t in q));w=E.read(b);base=[E.cell(w,k).value for k in leaves]
  for q in [base]+select(base,['real']*2,6):
   edits=dict(zip(leaves,q));bb=[E.patch(v,edits) for v in [o,E.patch(b,{m['target']:m['formula']})]]
   jobs.extend(bb);pairs.append((edits,[E.digest(t) for t in bb],list(m['reference'][0])))
 warm(e,jobs);rows=[]
 for x,sd,g,pairs in graded:
  ev=[]
  for edits,hs,keys in pairs:
   vals=[e.cache[h] for h in hs];assert all(E.close(v[k],t) for v in vals for k,t in edits.items())
   obs,ref=[{k:v[k] for k in keys} for v in vals];assert all(v is not None and not str(v).startswith('#') for v in [*obs.values(),*ref.values()])
   ev.append(dict(edits=edits,observed=obs,reference=ref,match=all(E.close(obs[k],ref[k]) for k in keys)))
  save(sd/'K_evidence.json',ev)
  h=g['first_submission'];row=dict(x,output_sha=h.get('output.xlsx'),decision_sha=h.get('decision.json'),localized=g.get('localization_correct') is True,delivered=len(h)==2,primary_status=g['primary_status'],failure=g['failure_type'],**{old:g['business']},**{'K'+str(k):bool(ev) and all(z['match'] for z in ev[:k+1]) for k in [4,6]})
  if mode=='offline':row['profile']=g['profile']
  else:row.update(telemetry(sd,g))
  if not row['delivered']:
   error=g.get('adapter_error')
   row['adjudication']='timeout_no_delivery' if error in ['TimeoutError','TimeoutExpired','timeout'] else 'infra' if error and error!='turn_limit' else 'no_delivery'
   if error:row['failure']=error
  rows.append(row)
 if subset:
  jsonl(O/'deepseek8.jsonl',rows)
  report('partial_dev03',roster,rows+[dict(x,adjudication='pending') for x in roster if x['system'] not in subset])
  return rows
 name='offline24' if mode=='offline' else 'deidentified_dev03_24_slots'
 jsonl(O/(name+'.jsonl'),rows);report(name,roster,rows)
 if mode=='offline':
  assert len(set(x['profile'] for x in rows))==5
  for x in rows:
   expected=x['profile']=='gold' or (x['profile']=='noop' and x['arm']=='H')
   assert all(x[k]==expected for k in [old,'K4','K6']),x
  save(O/'offline_gate.json',dict(passed=True,shuffled_equal=True,roster=lock['roster_sha256'],rows_sha=sha(O/'offline24.jsonl')))
 return rows
if __name__=='__main__' and sys.argv[1]=='offline':
 checks()
 if not (P/'offline').exists():mock()
 grading('offline')
def telemetry(sd,g):
 actual=g.get('actual_model');calls=g.get('api_requests');seen=set();usage={}
 for t in ([g['usage']] if isinstance(g.get('usage'),dict) else g.get('usage') or []):
  for k,v in t.items():
   if type(v)==int:usage[k]=usage.get(k,0)+v
 if g['provider']=='codex':
  for f in sd.glob('attempts/*/cli_session/sessions/**/*.jsonl'):
   for line in f.open():
    v=json.loads(line);z=v['payload']
    if v['type']=='turn_context':
     actual=z['model'];assert z['effort']=='medium'
    if v['type']=='token_usage_record':
     assert z['model']==g['model'];seen.add(z['response_id'])
  calls=len(seen) or None
 basis={'codex':'distinct_response_ids','deepseek':'client_requests','gemini':'result.num_requests'}[g['provider']] if calls is not None else 'unreported'
 return dict(model=g['model'],actual_model=actual,api_basis=basis,elapsed=g['elapsed'],tool_calls=g.get('tool_calls'),tokens=usage or None,api_requests=calls,adapter_error=g.get('adapter_error'),decision_status=g['decision']['status'],formula_static_ok=g['workbook_scores']['tol_1e-10']['StaticStrict'],non_target_count=len(g.get('non_target_changes',[])),changed_count=len(g.get('changes',[])))
if __name__=='__main__' and sys.argv[1]=='live':
 rows=grading('live')
 merged=get(O/'legacy72_manifest.json')+roster
 save(O/'combined96_manifest.json',merged)
 allrows=stats.read(O/'legacy72.jsonl')+rows
 jsonl(O/'combined96.jsonl',allrows)
 report('combined96',merged,allrows)
