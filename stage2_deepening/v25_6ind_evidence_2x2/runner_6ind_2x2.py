from pathlib import Path
import json,random,sqlite3,subprocess,shutil,threading,time,concurrent.futures,hashlib,os
from grade_6ind_2x2 import grade
LIVE=Path(__file__).resolve().parent; SRC=LIVE.parent/'v24_6_new_industries';CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex');AUTH=Path('/home/lzl/.codex/auth.json');CONFIG=Path('/home/lzl/.codex/config.toml'); EXPECTED='594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c'; LOCK=threading.Lock()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prep():
 gen=LIVE.parent/'dag_operator_fusion_v2_heterogeneous'/'v3_realistic'/'hetero_dag_v3_realistic.py'
 if sha(gen)!=EXPECTED:raise RuntimeError('frozen generator SHA mismatch')
 if not CLI.is_file() or not AUTH.is_file() or not CONFIG.is_file():raise RuntimeError('CLI/auth/config missing')
 if (LIVE/'slots.sqlite').exists():raise RuntimeError('existing ledger: refusing duplicate run')
 items=json.load(open(LIVE/'assets.json')); order=[]
 for x in items:
  m=json.load(open(SRC/x['topic']/'dag_manifest.json'));order.append({**x,'id':f"{x['topic']}_{x['condition']}_{x['kind']}",'manifest':m})
 random.SystemRandom().shuffle(order)
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY,state TEXT,started REAL,finished REAL,rc INT,error TEXT)')
 for x in order:db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?)',(x['id'],'pending',None,None,None,None))
 db.commit();db.close();(LIVE/'slot_order.json').write_text(json.dumps(order,indent=2)+'\n');return order
def claim(s):
 db=sqlite3.connect(LIVE/'slots.sqlite',timeout=60,isolation_level=None);db.execute('BEGIN IMMEDIATE');c=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),s['id']));db.commit();db.close();return c.rowcount==1
def invoke(s,sd,work):
 cdir=sd/'cli';cdir.mkdir();shutil.copy2(AUTH,cdir/'auth.json');shutil.copy2(CONFIG,cdir/'config.toml');cd=CLI.parent
 b=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(cdir/'auth.json'),'/session/codex/auth.json','--ro-bind',str(cdir/'config.toml'),'/session/codex/config.toml','--bind',str(work),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
 for k,v in os.environ.items():
  if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'):b+=['--setenv',k,v]
 cmd=b+[str(CLI),'exec','--skip-git-repo-check','--model','gpt-6-luna','-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
 with (sd/'session.jsonl').open('wb') as log:return subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.',stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode
def run(s):
 if not claim(s):return
 sd=LIVE/s['id'];sd.mkdir();work=sd/'work';work.mkdir();shutil.copy2(s['file'],work/'output.xlsx');shutil.copy2(s['task'],work/'TASK.md'); rc=-1;err=None;res={}
 try:
  rc=invoke(s,sd,work)
  if rc==0:res=grade(s,s['manifest'],work/'output.xlsx',sd)
  else:err=f'codex CLI rc={rc}'
 except Exception as e:err=f'{type(e).__name__}: {str(e)[:400]}'
 res={**{k:s[k] for k in ('id','topic','condition','kind','target')},'model':'gpt-6-luna','reasoning_effort':'high','cli_rc':rc,'error':err,**res};(sd/'result.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
 shutil.rmtree(sd/'cli',ignore_errors=True)
 db=sqlite3.connect(LIVE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,err,s['id']));db.commit();db.close();print(s['id'],rc,err,flush=True)
def main():
 slots=prep()
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:list(ex.map(run,slots))
if __name__=='__main__':main()
