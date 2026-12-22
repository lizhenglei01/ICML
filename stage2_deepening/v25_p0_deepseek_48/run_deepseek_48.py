from pathlib import Path
import json,random,sqlite3,subprocess,shutil,time,concurrent.futures,hashlib,os,sys
from grade_6ind_2x2 import grade
P=Path(__file__).resolve().parent; SRC=P.parent/'v25_6ind_evidence_2x2'; SEED=20261222

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 items=json.load(open(P/'assets.json')); assert len(items)==48
 for x in items:
  assert Path(x['file']).is_file() and Path(x['task']).is_file()
  assert Path(x['file']).read_bytes()==(SRC/x['topic']/x['condition']/x['kind']/'model.xlsx').read_bytes()
  assert Path(x['task']).read_bytes()==(SRC/(x['topic']+'_'+x['condition']+'_'+x['kind'])/'work'/'TASK.md').read_bytes()
 order=list(items);random.Random(SEED).shuffle(order)
 # no same-industry overlap: issue slots in shuffled order through a 4-worker scheduler, selecting only distinct active industries
 for i,x in enumerate(order):x['id']=f"{x['topic']}_{x['condition']}_{x['kind']}";x['order']=i+1
 (P/'randomization.json').write_text(json.dumps({'seed':SEED,'slots':order},indent=2)+'\n')
 if (P/'slots.sqlite').exists():raise RuntimeError('ledger exists; refusing duplicate run')
 db=sqlite3.connect(P/'slots.sqlite');db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY,industry TEXT,arm TEXT,kind TEXT,ord INTEGER,state TEXT,started REAL,finished REAL,rc INTEGER,error TEXT)')
 for x in order:db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?,?,?,?,?)',(x['id'],x['topic'],x['condition'],x['kind'],x['order'],'pending',None,None,None,None))
 db.commit();db.close()
 def run(x):
  db=sqlite3.connect(P/'slots.sqlite',timeout=60,isolation_level=None);db.execute('BEGIN IMMEDIATE');c=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),x['id']));db.commit();db.close()
  if not c.rowcount:return
  sd=P/x['id'];work=sd/'work';work.mkdir(parents=True);shutil.copy2(x['file'],work/'output.xlsx');shutil.copy2(x['task'],work/'TASK.md')
  env={'PATH':'/usr/bin:/bin','DEEPSEEK_MODEL':'deepseek-reasoner','DEEPSEEK_WORK':str(work),'DEEPSEEK_SESSION':str(sd/'session.jsonl')}
  t=time.monotonic();rc=-1;err=None
  try:
   with (sd/'agent.stdout').open('w') as log:rc=subprocess.run(['/home/lzl/anaconda3/bin/python3',str(P/'deepseek_agent.py')],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
   # HTTP 402 is fail-fast inside the runner; preserve outputs and prevent queued slots from being claimed.
   text=(sd/'agent.stdout').read_text(errors='replace')
   if 'http_status=402' in text:
    (P/'HALTED_402').write_text('HTTP 402 encountered; stopped dispatch.\n');err='http_402';raise RuntimeError('halt_402')
   result=json.loads(text.splitlines()[-1])
   if rc==0 and result.get('status')=='ok':res=grade(x,json.load(open(P.parent/'v24_6_new_industries'/x['topic']/'dag_manifest.json')),work/'output.xlsx',sd)
   else:res={'target_fixed':False,'strict_pass':False,'changed_non_target_cells':None};err=result.get('error_type','agent_failed')
  except Exception as e:
   if not err:err=type(e).__name__
   res={'target_fixed':False,'strict_pass':False,'changed_non_target_cells':None}
  row={**{k:x[k] for k in ('id','topic','condition','kind','target')},'model':'deepseek-reasoner','cli_rc':rc,'elapsed_seconds':round(time.monotonic()-t,2),'error':err,**res};(sd/'result.json').write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
  db=sqlite3.connect(P/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,err,x['id']));db.commit();db.close()
  if err=='http_402':raise SystemExit('HTTP 402: safe halt')
 # Executor scheduler loops over permutation while ensuring one slot per industry; all at-most-once claims are in SQLite.
 pending=list(order);active={};done=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  while pending or active:
   if (P/'HALTED_402').exists():break
   industries={x['topic'] for x in active.values()}
   launch=next((x for x in pending if x['topic'] not in industries),None)
   while launch and len(active)<4:
    pending.remove(launch);f=pool.submit(run,launch);active[f]=launch;industries.add(launch['topic']);launch=next((x for x in pending if x['topic'] not in industries),None)
   if not active:break
   f=next(concurrent.futures.as_completed(active));x=active.pop(f);f.result()
 if (P/'HALTED_402').exists():return
if __name__=='__main__':main()
