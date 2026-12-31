"""Offline validation. No generation, Calc, network, or writes."""
import os,sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('Assertions required')
def guard(event,args):
 if event.startswith(('subprocess.','socket.','os.exec','os.spawn','os.posix_spawn')) or event in ('os.system','os.kill','os.killpg','os.remove','os.rename','os.mkdir','os.rmdir','os.link','os.symlink','os.chmod','os.truncate','os.utime'):
  raise RuntimeError(event)
 if event=='open' and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
  raise RuntimeError('Write attempted')
sys.addaudithook(guard)
import re,datetime,hashlib,json,zipfile,html,collections
from pathlib import Path
from urllib.parse import unquote
D=Path(__file__).resolve().parent
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def read(p):return json.loads(p.read_bytes())
def residual():
 hits=[]
 for p in Path('/proc').glob('[0-9]*/cmdline'):
  try:argv=p.read_bytes().split(b'\0')
  except (OSError,PermissionError):continue
  if argv[0].split(b'/')[-1] in (b'soffice.bin',b'soffice',b'libreoffice',b'oosplash') or (b'--pipe' in argv and any(b'auto_stealth' in v for v in argv)) or any(v.endswith(b'/start.py') and D.name.encode() in v for v in argv):
   hits.append(p.parent.name)
 return hits
def pcscan(p):
 def inspect(raw):
  txt=raw.decode('utf-8','ignore').lower().replace(chr(92),'/')
  tests=[Path.home().name.lower(),'/'+ 'home'+'/', '/'+ 'media'+'/', 'file:'+3*'/']
  for t in [txt,html.unescape(unquote(txt))]:
   assert not any(v in t for v in tests),p.name
   assert not re.search(r'[a-z]:/+users(?:/|\b)|(?:^|[\s"\x27=])/(?:mnt|tmp|users|root|var|volumes|opt|srv)/',t),p.name
   assert not re.search(r'[\w.!+%\-]{1,128}@[\w.\-]+\.[a-z]{2,}',t),p.name
   assert not re.search(r'(?:gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{20,}|(?:bearer\s+|(?:api[_-]?key|access[_-]?token|password|secret)\s*["\x27]?\s*[=:]\s*["\x27]?)[a-z0-9_./+-]{12,}',t),p.name
 inspect(p.name.encode())
 if p.suffix.lower()=='.xlsx':
  with zipfile.ZipFile(p) as z:
   for i in z.infolist():
    inspect(i.filename.encode())
    inspect(z.read(i))
 else:
  inspect(p.read_bytes())
  if p.suffix=='.json':inspect(json.dumps(read(p),ensure_ascii=False).encode())
def time_ns(s):
 dt=datetime.datetime.fromisoformat(s)
 assert dt.utcoffset()==datetime.timedelta()
 return int(dt.timestamp())*10**9+dt.microsecond*1000
def blind(t):
 pre=read(D/'precommit.json');run=read(D/'finish.json');launch=read(D/'launch.json')
 assert sha(D/'precommit.json')==launch['precommit_sha256']==run['precommit_sha256']=='a3abc309c9f3571127c5015a1315d6fb03ac30c5daf2cde3c3ff9d8c6570683b'
 assert sha(D/'finish.json')=='51673df661d89806ab1d49092d33ca0db5387de7ae50947912cb832597639aad'
 assert sha(D/'start.py')==pre['script_sha256'] and sha(t.P/'TASK.md')==pre['prompt_sha256']
 assert pre['engine_sha256']==sha(t.E)=='aafabdc72e26b618e4cc67337dd93f87d328a69c59dd21bb13fecdd65ed1d89d'
 assert pre['holdout_lock_sha256']==sha(t.L)=='8cd93e73c1167df20581fd2338b5d9c7a4dedd26a5abde0efacabe7751d0a55c'
 assert pre['rules']==t.rules and pre['inputs']==t.inputs() and '7.3.7.2' in pre['libreoffice']
 assert pre['new_calls']==run['new_calls']==launch['new_calls']==0 and launch['start']==run['start']
 freeze=time_ns(pre['freeze_utc']);start=time_ns(run['start']);finish=time_ns(run['finish'])
 assert freeze<=start<=finish and (D/'precommit.json').stat().st_mtime_ns<=start
 pool={x['id']:x['sha256'] for x in pre['inputs']}
 assert len(pool)==len(run['runs'])==46 and set(pool)==set(x['id'] for x in run['runs'])
 assert {p.name for p in (D/'blind').iterdir()}==set(pool.values())
 emitted=[]
 for x in run['runs']:
  h=pool[x['id']];p=D/'blind'/h/'diagnostics.json';d=read(p)
  assert d['sha256']==h and sha(p)==x['diag_sha256'] and d['status']==x['status'] and d['new_calls']==0
  assert start<=time_ns(x['start'])<=x['mtime_ns']==p.stat().st_mtime_ns<=time_ns(x['finish'])<=finish
  assert d['layout_tier']==t.a.layout(d['sheets'],d['formulas'])
  assert d['reasons']==collections.Counter(r['status'] for r in d['blocks'])
  assert d['passed']==sum('gates' in r for r in d['blocks'])
  packages=[r['package'] for r in d['blocks'] if r.get('package')]
  assert len(packages)==d['solved']==sum(r['status']=='success' for r in d['blocks'])
  assert {q.name for q in p.parent.iterdir()}=={'diagnostics.json',*packages}
  emitted.extend((h,b) for b in packages)
 # This sealed cohort really is empty. A missing or injected package must fail.
 assert not emitted and len(list((D/'blind').rglob('diagnostics.json')))==46
 tables,docs=t.outputs()
 for k,v in tables.items():assert (D/k).read_bytes()==t.csv_bytes(v)
 for k,v in docs.items():assert read(D/k)==v
 assert len(docs['replay.json']['packages'])==len(docs['qualified_packages.json']['review'])==len(emitted)
 total=tables['blind46_domain_summary.csv'][-1]
 assert [total[k] for k in ('books','applicable','candidate_blocks','gated_blocks','automatic_packages','qualified_books')]==[46,27,40,7,0,0]
def history(t):
 a=t.a
 upstream=read(t.P/'replay.json')
 assert upstream['libreoffice']==read(D/'precommit.json')['libreoffice']
 prior={t.ident(x):x for x in upstream['packages'] if x['stage']=='full/v10'}
 xs=[x for x in read(t.P/'qualified_packages.json')['review'] if x['version']=='v10']
 assert len(prior)==len(xs)==34
 proc=set();seen=set()
 for x in xs:
  k=t.ident(x)
  z=read(t.P/'evidence'/('full_v10_'+k+'.json'))
  assert z==prior[k] and z['original_repair'] and z['v2_symptom_triggered']
  pairs=z['bridge_and_calc_pids']
  assert len(pairs)==2 and all(len(pair)==2 for pair in pairs)
  ids={p for pair in pairs for p in pair}
  assert len(ids)==4 and not proc&ids
  proc.update(ids)
  d,r,_,_=t.p225_files(x)
  base=t.P/x['relative_dir']
  assert z['diagnostic']==sha(base.parent/'diagnostics.json')
  assert list(z['probes'])==a.VERS[::-1] and z['probes']==r['probes']
  assert z['replay_hashes']==r['replay_hashes']==[digest(json.dumps(z['probes'],sort_keys=True).encode())]*2
  peaks=[]
  for j,v in enumerate(a.VERS):
   g=base/'private'/v/'gold.xlsx'
   i=(g.parent if j==3 else base/'frozen_inputs'/v)/'input.xlsx'
   assert z['files'][v]==[sha(g),sha(i)]
   for f,h in zip((g,i),z['files'][v]):
    if h not in seen:
     pcscan(f)
     assert not a.privacy(f.read_bytes())
     seen.add(h)
   p=z['probes'][v]
   assert p['wrappers_active'] and p['equivalent'] and p['overfit_matches']==(j!=3)
   assert (p['grid_F']==p['grid_G'])==(j==0) and bool(p['direct'])==bool(p['diff'])==(j>0)
   peaks.append(max(map(abs,p['diff'].values()),default=0))
  assert peaks==x['peak_diff'] and 0==peaks[0]<peaks[1]<peaks[2]<peaks[3]
 assert len(proc)==136
 masks=read(D/'p225_v0_masks.json')
 for k,v in read(D/'p225_array_masks.json').items():
  assert all(v[q]==masks[k][q] for q in ('grid_sha256','input_sha256','gold_sha256'))
  assert set(masks[k]['blank_formula_cells'])<=set(v['blank_formula_cells'])
 result=t.audit()
 assert result==read(D/(t.name+'.json')) and t.audit_csv(result)==(D/(t.name+'.csv')).read_bytes()
 assert result['total']==result['clean_packages']==17 and result['clean_books']==14
def verify():
 root=read(D/'integrity.json')
 assert root['new_calls']==0 and root['privacy_hits']==root['residual_processes']==0
 assert root['freeze_utc']==read(D/'precommit.json')['freeze_utc']
 assert root['engine_sha256']==read(D/'precommit.json')['engine_sha256'] and root['holdout_lock_sha256']==read(D/'precommit.json')['holdout_lock_sha256']
 assert not any(f.is_symlink() for f in D.rglob('*'))
 files={str(p.relative_to(D)):p for p in D.rglob('*') if p.is_file()}
 assert set(files)==set(root['files'])|{'integrity.json'}
 for name,h in root['files'].items():assert sha(files[name])==h,name
 for name,h in root['references'].items():assert sha(D.parent/name)==h,name
 for f in files.values():pcscan(f)
 import tables as t
 blind(t)
 history(t)
 assert not residual()
 print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
if __name__=='__main__':verify()
