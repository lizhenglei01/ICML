import warnings
warnings.filterwarnings("ignore",category=UserWarning,module="openpyxl.*")
from summarize import *
import re,zipfile
S=read('enron_blind_summary.json');L=S['freeze'];M=read('enron_frozen_manifest.json');audit=read(P/'audit.json');F=read('enron_filtering_funnel.json')
assert S['source_type']=='enron_corporate_archive' and S['independent_company_count']==1
assert pins()==L['before']==S['after']=={Path(n).name:h for h,n in (l.split() for l in (P/'before').read_text().splitlines())}
assert L['protocol']==sha('enron_selection_protocol.json')==(P/'protocol.sha').read_text().split()[0]
assert L['manifest']==sha('enron_frozen_manifest.json') and L['audit']==sha(P/'audit.json')
assert Path('enron_selection_protocol.json').stat().st_mtime_ns<Path('enron_frozen_manifest.json').stat().st_mtime_ns<=L['locked_ns']
assert len(M)==len({x['signature'] for x in M.values()})==len({x['patterns_sha256'] for x in M.values()})==15
assert [x['rank'] for x in M.values()]==[i for i,_,_,r in audit if r=='eligible'][:15]
assert len(audit)==F['attempted']==F['unique_sha256']==len({x[2] for x in audit})
assert Counter(x[3] for x in audit)==F['outcomes'] and sum(x[3]=='eligible' for x in audit[:-64])<15
scope={}
exec(Path('select_enron.py').read_text().split("assert not Path('enron_frozen_manifest.json')")[0],scope)
assert len(scope['X'])==F['size_format_name_pass'] and len(scope['D'])==F['index']
patterns=set()
for i,md,h,r in audit:
 assert scope['X'][i-1]['md5']==md
 b=(P/(md+'.xlsx')).read_bytes()
 result=scope['metrics'](b)
 if isinstance(result,dict):
  sig=result['patterns_sha256']
  assert r==('same_patterns' if sig in patterns else 'eligible')
  patterns.add(sig)
  for v in M.values():
   if v['rank']==i:assert all(v[k]==val for k,val in result.items())
 else:assert r==result
 b=(P/(md+'.xlsx')).read_bytes();assert hashlib.sha256(b).hexdigest()==h and hashlib.md5(b).hexdigest()==md
X=read(P/'input.json');assert list(X)==list(M)
for k,v in M.items():
 assert v['raw_sha256']==v['xlsx_sha256']==X[k]['raw_sha256']==audit[v['rank']-1][2]
 if not X[k]['canonical_sha256']:
  try:m.san.read((P/X[k]['path']).read_bytes())
  except ValueError as err:assert str(err).startswith('unsafe/volatile')
  else:raise AssertionError
lines=[l.split() for l in (P/'times').read_text().splitlines()]
assert [(l[0],l[1]) for l in lines]==[(s,k) for s in '12' for k in M]
for step,k,t,u,h in lines:
 assert L['locked_ns']<int(t)<int(u)
 out=P/step/('external_'+sha(P/'input.json'));cfg=read(out/'_config.json');par=cfg['parameters']
 assert cfg['model_calls']==S['model_calls']==0 and cfg['manifest_hash']==sha(P/'input.json')
 assert par['seed']==731 and par['budget']==8 and par['step']==int(step) and '7.3.7.2' in cfg['versions']['libreoffice']
 p=out/(k+'.json');r=read(p);assert sha(p)==h and r['config_sha256']==sha(out/'_config.json')
 assert len(r.get('attempts',[]))<=8
 assert cfg['dependencies']['judge_v326']==pins()['judge_v326.py']
 assert cfg['dependencies']['run_m2plus_v326.py']==pins()['run_m2plus_v326.py']
 assert [a['target'] for a in r.get('attempts',[])]==r.get('sequence',[])[:len(r.get('attempts',[]))]
 assert bool(r['items'])==(r['status']=='success')
 if 'strict_count' in r:assert r['terminal_fallback']==(step=='2' and not r['strict_count'])
 if r['items']:
  assert len(r['items'])==8 and r['score']['joint'] and r['score']['protected_count']>0
  for layout in ['B','Astar']:
   files={x['state']:(out/'anonymous_inputs'/x['id']/'input.xlsx').read_bytes() for x in r['items'] if x['layout']==layout}
   assert set(files)==set('CKUH') and files['K']==files['U']
   check=m.judge.structural(files,'');assert m.judge.clean(check) and check['unique']
assert S['rows']==collect() and all(x['all_gates'] for x in S['rows'] if x['slots'])
assert len(list(csv.DictReader(open('enron_blind_summary.csv'))))==30
public='\n'.join(p.read_text() for p in Path('.').iterdir() if p.suffix in ('.json','.md','.csv'))
assert not re.search(r'(?i)(/home/|/media/|/tmp/|[A-Z]:\\|[\w.-]+@[\w.-]+\.|bearer\s+|sk-[a-z0-9]{16}|api[_-]?key|password=|127\.0\.0\.1)',public)
for x in read(P/'index'):
 name=x['file'].split('__')[0].lower()
 if '_' in name and len(name)>5:assert name not in public.lower() and name.replace('_',' ') not in public.lower()
assert all(x['file'] not in public for x in read(P/'index'))
print('PASS: pins, chronology, cohort, 30 offline runs, emitted gates, public privacy checks, zero model calls')
