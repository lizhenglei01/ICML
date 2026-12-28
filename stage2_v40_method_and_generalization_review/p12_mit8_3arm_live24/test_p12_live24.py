"""Sanitized static snapshot. Local resources and identifiers replaced."""
"""Offline, read-only audit. No solver, network, subprocess or spreadsheet engine."""
import csv,hashlib,json,random,re,sys
from pathlib import Path
D=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('Run without -O')
def read(n):return json.loads((D/n).read_bytes())
def digest(n):return hashlib.sha256((D/n).read_bytes()).hexdigest()
def files():
 return sorted(str(p.relative_to(D)) for p in D.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name not in {'SHA256SUMS','accept_root.log','accept_tmp.log'})
def check():
 m=read('run_manifest.json')
 assert [m[x] for x in 'seed model model_reasoning_effort max_workers timeout_seconds retries gemini_calls deepseek_calls model_identity public_release'.split()]==[20261229,'gpt-6.3-astra','high',9,900,0,0,0,'unverified','hold']
 for n,v in m['frozen'].items():
  if (D/n).exists(): assert digest(n)==v
  else: assert n in ['recalc.py','ENABLED_ACCESS.txt','DISABLED_ACCESS.txt','original_instruction.txt']
 t=read('grader_selftest.json'); assert set(t)==set('B10_005 B9_024 B4_028 B7_016 E08 E09 G010 G020'.split())
 src=read('source_audit.json');assert len(src)==8 and {x['family'] for x in src}==set(t)
 assert all(len({x[k] for x in src})==8 for k in ['owner_sha256','formula_signature','sha256'])
 assert all((x['license'],x['history'],x['status'])==('MIT','new','clean') for x in src)
 arms=['L1_T_enabled','L2_TAB_disabled','L3_TAB_enabled']
 rng=random.Random(m['seed']);order=[];hashes={}
 for i,a in sorted(t.items()):
  plans=[[i,j] for j in arms];rng.shuffle(plans);order.extend(plans)
  assert {k:v['state'] for k,v in a.items()}==dict(gold='repaired',T='unchanged',TAB='unchanged',hardcode='hardcoded_or_value',partial_miss_last='failed_edited',equiv='repaired',label_only_edit='unchanged')
  assert all(v['repaired']==(k in ['gold','equiv'])==all(v['scenarios']) for k,v in a.items())
  assert a['hardcode']['scenarios']==[True,False,False] and a['label_only_edit']['label_changed']
  d=read(f'REDACTED/{i}/meta.json');h=d['heuristics'];lag=d['block']['lag'];z=d['observed']
  assert d['family']==i and d['witness'] and d['overt'] and d['disjoint'] and not d['drift'] and d['new_numeric_literals_added']==0
  assert h['H1_hits']==h['H2_hits']==h['H3_tp']==0 and 0<lag<len(z) and not any(z[:lag]) and all(z[lag:])
  assert d['hashes']==[digest(f'REDACTED/{i}/{k}.workbook') for k in ['gold','T','overt_only','TAB']]
  for j in arms:hashes[i,j]=d['hashes'][1 if j==arms[0] else 3]
 assert order==m['order']
 s=read('sandbox_probe_summary.json');assert s['passed']==len(s['rows'])==24 and s['residual_processes']==s['new_calls']==0
 assert {(p['family'],p['arm']) for p in s['rows']}==set(hashes)
 for p in s['rows']:
  assert p['pass'] and not p['normal_cached'] and p['input_sha256']==hashes[p['family'],p['arm']]
  if p['arm']==arms[1]:assert p['events']==['denied'] and p['blocked'] and p['exit_code'] and not p['generated']
  else:assert p['events']==['started','ok'] and p['generated'] and not p['exit_code'] and p['checks_ok'] and not p['formula_mismatches'] and p['original_normal']==p['original_cached'] and not p['unmatched']
 return hashes
def csvcheck(n,rows):
 with (D/n).open(encoding='utf-8-sig',newline='') as f:assert list(csv.DictReader(f))==[{k:'' if v is None else str(v) for k,v in row.items()} for row in rows]
def live(hashes):
 rows=read('live24_results.json');assert len(rows)==24 and {(r['family'],r['arm']) for r in rows}==set(hashes)
 csvcheck('live24_results.csv',rows);tl=[];events=[];pids=set()
 for r in rows:
  i,j=r['family'],r['arm'];k=i+'_'+j
  def record(which):return read(f'records/{k}.{which}.json')
  a=record('start');b=record('receipt');assert a.items()<=b.items()
  assert b['task_id']==k and b['attempts']==1 and b['model']=='gpt-6.3-astra' and b['effort']=='high' and b['input_sha256']==hashes[i,j]
  pids.add(b['pid']);events.extend([(a['start'],1),(a['start']+b['seconds'],-1)])
  seq=record('timeline');tl+=seq;assert len(seq)==b['command_steps']
  assert all(e['step']==u and e['task_id']==k and re.fullmatch('[0-9a-f]{64}',e['command_sha256']) for u,e in enumerate(seq,1))
  assert b['recalc_calls_ok']==b['tool_events'].count('ok') and b['recalc_calls_denied']==b['tool_events'].count('denied')
  if j=='L2_TAB_disabled':assert not b['recalc_calls_ok']
  out=D/'submissions'/(k+'.workbook')
  if out.exists():
   assert record('lock').items()<=b.items() and b['first_submission_locked'] and b['first_sha256']==digest(out) and not out.stat().st_mode&0o222
   g=record('grade');assert g['state'] in ['repaired','unchanged','failed_edited','hardcoded_or_value','missing_or_error']
   assert g['repaired']==(g['state']=='repaired') and (not g['repaired'] or all(g['scenarios']))
  else:
   assert r['state']=='missing_or_error' and not r['repaired'] and not b.get('first_sha256');g={}
  for n,v in {**g,**b}.items():
   if n in r:assert r[n]==v
 csvcheck('command_timeline.csv',tl)
 active=peak=0
 for _,delta in sorted(events):active+=delta;peak=max(peak,active)
 assert peak==9 and active==0
 for p in Path('PROCESS_TABLE').glob('[0-9]*/cmdline'):
  try:c=p.read_bytes()
  except OSError:continue
  assert not (int(p.parent.name) in pids and b'bwrap' in c or b'RUNTIME_ID' in c and b'--ro-bind\0' in c or b'recalc.py\0input.workbook\0probe_out.workbook' in c),p
 assert not list(D.glob('lo-*')) and not list(D.rglob('probe_out.workbook'))
def privacy():
 pattern=re.compile('REDACTED_LOCAL_PATTERN')
 for n in files():
  if Path(n).suffix in {'.log','.json','.md','.csv','.jsonl'}:assert not pattern.search((D/n).read_text()),n
if __name__=='__main__':
 assert (D/'SHA256SUMS').read_text().splitlines()==[digest(n)+'  '+n for n in files()]
 live(check());privacy()
 print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
