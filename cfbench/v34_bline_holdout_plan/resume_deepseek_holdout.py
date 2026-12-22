#!/usr/bin/env python3
"""Resume only non-ok DeepSeek slots in the original holdout directory."""
import concurrent.futures, hashlib, importlib.util, json, os, random, shutil, signal, sqlite3, subprocess, sys, threading, time
from pathlib import Path

PLAN=Path(__file__).resolve().parent; ROOT=PLAN.parents[1]; OUT=PLAN/'live_holdout_deepseek_v1'
ARCH=ROOT/'artifacts_research_archive/phase3_mechanism_local/data_v33'; AGENT=ROOT/'cfbench/v34_bline_crossmodel_probe/v6_deepseek/agent.py'
MODEL='deepseek-reasoner'; MAX_WORKERS=6; STOP=threading.Event(); sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('v33_holdout_bench',ROOT/'cfbench/v33_holdout_bench.py');grader=importlib.util.module_from_spec(spec);spec.loader.exec_module(grader)

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def claim(slot,attempt):
 db=sqlite3.connect(OUT/'ledger.sqlite',timeout=30,isolation_level=None);db.execute('BEGIN IMMEDIATE')
 row=db.execute('select state from slots where slot_id=?',(slot['slot_id'],)).fetchone()
 if not row or row[0] not in ('pending','interrupted_breaker','error','timeout','budget_exhausted'):
  db.execute('ROLLBACK');db.close();return False
 cur=db.execute('update slots set state=?,started=?,finished=NULL,rc=NULL,detail=? where slot_id=? and state=?',(f'claimed_attempt_{attempt}',time.time(),f'attempt_{attempt}',slot['slot_id'],row[0]))
 if cur.rowcount!=1:db.execute('ROLLBACK');db.close();return False
 db.execute('COMMIT');db.close();return True

def finish(slot,state,rc,detail,attempt):
 db=sqlite3.connect(OUT/'ledger.sqlite');db.execute('update slots set state=?,finished=?,rc=?,detail=? where slot_id=?',(state,time.time(),rc,str(detail)[:500],slot['slot_id']));db.commit();db.close()

def offline_preflight():
 work=OUT/'resume_preflight_work';(work/'.tmp').mkdir(parents=True,exist_ok=True)
 b=['/usr/bin/bwrap','--die-with-parent','--new-session','--unshare-pid','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/bin','/bin','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--bind',str(work),'/work','--symlink','/work/.tmp','/tmp','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin','--chdir','/work']
 code="import pathlib,openpyxl,shutil; assert not pathlib.Path('/home/lzl/.config/deepseek/env').exists(); assert not pathlib.Path('"+str(ARCH)+"').exists(); assert not pathlib.Path('/mnt/docker_disk/tmp/data/ICM2027').exists(); assert shutil.which('soffice') or shutil.which('libreoffice'); print('resume_isolation_ok')"
 p=subprocess.run(b+['/home/lzl/anaconda3/bin/python','-c',code],capture_output=True,text=True,timeout=1)
 if p.returncode or p.stdout.strip()!='resume_isolation_ok':raise RuntimeError('one-second resume isolation preflight failed')
 check=subprocess.run(['/home/lzl/anaconda3/bin/python3','-c',"import importlib.util; p='"+str(AGENT)+"'; s=importlib.util.spec_from_file_location('deepseek_agent',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);assert len(m.key_from_private_file())>0;print('credential_parse_ok')"],capture_output=True,text=True,timeout=1,env={'PATH':'/usr/bin:/bin'})
 if check.returncode or check.stdout.strip()!='credential_parse_ok':raise RuntimeError('one-second credential parser check failed')
 secrets=[]
 for line in Path('/home/lzl/.config/deepseek/env').read_text().splitlines():
  if '=' not in line or line.lstrip().startswith('#'):continue
  k,v=line.split('=',1);k=k.strip()
  if k.startswith('export '):k=k[7:].strip()
  if k in ('DEEPSEEK_API_KEY','DEEPSEEK_KEY'):secrets.append(v.strip().strip('"\''))
 if any(k and k.encode() in p.read_bytes() for k in secrets for p in (AGENT,Path(__file__))):raise RuntimeError('source secret scan failed')

def run_slot(slot,attempt):
 sid=slot['slot_id']; arm=slot['arm'];fam=slot['family_id'];dest=OUT/sid;ad=dest/f'attempt_{attempt}';work=ad/'work';ad.mkdir(parents=True,exist_ok=False);work.mkdir()
 if not claim(slot,attempt):return {'slot_id':sid,'status':'not_claimed','failure_class':None}
 source=ARCH/'suite'/fam
 if arm=='healthy':src=source/'gold.xlsx'
 else:src=source/('hardcode' if arm.startswith('hardcode') else 'crossref')/'public/input/model.xlsx'
 shutil.copy2(src,work/'output.xlsx')
 if arm=='healthy':task='Perform a neutral health audit. Preserve the workbook exactly; make no changes unless a non-target issue is found.'
 else:
  task=(source/('hardcode' if arm.startswith('hardcode') else 'crossref')/'public/TASK.md').read_text()
  if arm=='hardcode_cell_hint':
   a=json.loads((source/'audit.json').read_text())['target'];task+='\n\nThe fault is at cell '+str(a[0])+'!'+str(a[1])+'.\n'
 (work/'TASK.md').write_text(task)
 before=sha(work/'output.xlsx');session=ad/'session.jsonl'
 env={'PATH':'/usr/bin:/bin','DEEPSEEK_MODEL':MODEL,'DEEPSEEK_WORK':str(work),'DEEPSEEK_SESSION':str(session)}
 started=time.monotonic();failure_class=None;agent={};rc=-1
 try:
  p=subprocess.Popen(['/home/lzl/anaconda3/bin/python3',str(AGENT)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env,start_new_session=True)
  deadline=started+900
  while p.poll() is None:
   if STOP.is_set():
    os.killpg(p.pid,signal.SIGTERM)
    try:p.wait(timeout=2)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    p.communicate();failure_class='stopped_by_breaker';break
   if time.monotonic()>=deadline:
    os.killpg(p.pid,signal.SIGTERM)
    try:p.wait(timeout=2)
    except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    p.communicate();failure_class='budget_exhausted';break
   time.sleep(.5)
  if failure_class is None:
   stdout,stderr=p.communicate();rc=p.returncode
   try:agent=json.loads(stdout.strip().splitlines()[-1])
   except Exception:agent={'status':'failed','error_type':'InvalidResult','error':'sanitized result missing'}
 except Exception as exc:
  agent={'status':'failed','error_type':type(exc).__name__,'error':str(exc)[:500]};failure_class='bwrap_failure' if isinstance(exc,(FileNotFoundError,PermissionError)) else 'environment_failure'
 elapsed=round(time.monotonic()-started,2)
 if failure_class is None and agent.get('status')=='budget_exhausted':failure_class='budget_exhausted'
 if failure_class is None and agent.get('status')!='ok':
  err=str(agent.get('error','')).lower()
  failure_class='auth_failure' if '401' in err or 'auth' in err else ('api_failure' if 'http_status' in err or 'api' in err else 'agent_failure')
 out=work/'output.xlsx';after=sha(out) if out.exists() else None
 grade=None
 if after:
  audit=json.loads((source/'audit.json').read_text());key=(audit['target'][0],audit['target'][1])
  try:grade=grader.grade(grader.book(source/'gold.xlsx'),grader.book(out),key,'hardcode' if arm.startswith('hardcode') or arm=='healthy' else 'crossref')
  except Exception as exc:grade='unreadable:'+type(exc).__name__
 events=sum(1 for _ in session.open()) if session.exists() else 0
 rounds=0
 if session.exists():
  for line in session.read_text(errors='replace').splitlines():
   try:
    entry=json.loads(line)
    if entry.get('role')=='assistant':rounds+=1
   except Exception:pass
 status='ok' if failure_class is None else ('budget_exhausted' if failure_class=='budget_exhausted' else 'error')
 result={'slot_id':sid,'family_id':fam,'model_id':MODEL,'arm':arm,'round':1,'attempt':attempt,'status':status,'valid':grade in ('PASS','HARDCODE','CROSSREF','PROTECTED'),'failure_class':failure_class,'grade':grade,'score':int(grade=='PASS'),'detected':grade in ('HARDCODE','CROSSREF'),'false_positive':arm=='healthy' and grade!='PASS','zero_change':after==before,'input_sha256':before,'output_sha256':after,'elapsed_seconds':elapsed,'tool_rounds':rounds,'session_events':events,'error_type':agent.get('error_type'),'error':agent.get('error')}
 (ad/'result.json').write_text(json.dumps(result,indent=2)+'\n');(dest/'result.json').write_text(json.dumps(result,indent=2)+'\n')
 state='done' if status=='ok' else status
 finish(slot,state,rc,grade or failure_class or 'ok',attempt)
 return result

def main():
 outslots=json.loads((OUT/'slot_order.json').read_text())['slots']
 before=json.loads((OUT/'frozen_hashes_before.json').read_text())
 live={p:sha(ROOT/p) for p in before}
 if live!=before:raise RuntimeError('frozen input hashes differ before resume')
 offline_preflight()
 db=sqlite3.connect(OUT/'ledger.sqlite');states=dict(db.execute('select slot_id,state from slots'));db.close()
 pending=[]
 for s in outslots:
  st=states[s['slot_id']]
  if st=='done':continue
  if st.startswith('claimed'):raise RuntimeError('claimed slot found; refusing at-most-once ambiguity')
  attempt=2 if st in ('error','timeout','interrupted_breaker','budget_exhausted') else 1
  pending.append((s,attempt))
 if len(pending)!=32:raise RuntimeError(f'expected 32 non-ok slots, found {len(pending)}')
 rng=random.Random(20261222);rng.shuffle(pending)
 rows=[];streak=0;it=iter(pending)
 with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
  futures={ex.submit(run_slot,*next(it)) for _ in range(min(MAX_WORKERS,len(pending)))}
  while futures:
   done,futures=concurrent.futures.wait(futures,return_when=concurrent.futures.FIRST_COMPLETED)
   for f in done:
    r=f.result();rows.append(r)
    if r.get('failure_class') in ('api_failure','auth_failure','bwrap_failure'):
     streak+=1
    elif r.get('status')!='stopped_by_breaker':streak=0
    if streak>=3:
     STOP.set()
     continue
    if not STOP.is_set():
     try:futures.add(ex.submit(run_slot,*next(it)))
     except StopIteration:pass
 (OUT/'resume_results.json').write_text(json.dumps({'rows':rows,'stopped_by_breaker':STOP.is_set()},indent=2)+'\n')
 after={p:sha(ROOT/p) for p in before};(OUT/'frozen_hashes_after.json').write_text(json.dumps(after,indent=2)+'\n')
 if after!=before:raise RuntimeError('frozen input hashes changed during resume')
 print(json.dumps({'attempted':len(rows),'api_env_breaker':STOP.is_set(),'frozen_55_unchanged':True},ensure_ascii=False))

if __name__=='__main__':main()
