from pathlib import Path
import json, random, sqlite3, subprocess, shutil, time, concurrent.futures, hashlib, os, sys
BASE=Path(__file__).resolve().parent
ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v24_evidence_2x2')
FROZEN=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v25_tool_v4_frozen/modules')
CLI=Path('/home/lzl/.codex/packages/standalone/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex')
AUTH=Path('/home/lzl/.codex/auth.json'); CONFIG=Path('/home/lzl/.codex/config.toml')
EXPECTED='8e67e3c4b5753191b130c66ac81fbe4930f8ce3e8ce34b2a5b417c5a1f7e8433'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prep():
 if sha(FROZEN/'audit_tool_v4_frozen.py')!=EXPECTED: raise RuntimeError('frozen v4 hash mismatch')
 if not all(p.is_file() for p in (CLI,AUTH,CONFIG)): raise RuntimeError('CLI/auth/config unavailable')
 if (BASE/'slots.sqlite').exists(): raise RuntimeError('ledger exists; refusing duplicate run')
 assets=json.loads((ROOT/'assets.json').read_text()); allowed=[]
 for a in assets:
  if a['topic'] in ('maritime_container_shipping','cold_chain_biologics_logistics') and a['condition'] in ('dispersed_cell','centralized_comment'):
   allowed.append(a)
 if len(allowed)!=8: raise RuntimeError(f'expected 8 inputs, got {len(allowed)}')
 slots=[]
 for a in allowed:
  for arm in ('Baseline','Baseline+','Ours'):
   slots.append({**a,'arm':arm,'id':f"{a['topic']}_{a['condition']}_{a['kind']}_{arm.replace('+','plus')}",'target':a['target'],'gold_formula':a['gold_formula']})
 random.SystemRandom().shuffle(slots)
 db=sqlite3.connect(BASE/'slots.sqlite');db.execute('CREATE TABLE slots(id TEXT PRIMARY KEY,state TEXT,started REAL,finished REAL,rc INT,error TEXT)')
 for s in slots: db.execute('INSERT INTO slots VALUES(?,?,?,?,?,?)',(s['id'],'pending',None,None,None,None))
 db.commit();db.close();(BASE/'slot_order.json').write_text(json.dumps(slots,indent=2)+'\n');return slots
def claim(s):
 db=sqlite3.connect(BASE/'slots.sqlite',timeout=60,isolation_level=None);db.execute('BEGIN IMMEDIATE');c=db.execute("UPDATE slots SET state='claimed',started=? WHERE id=? AND state='pending'",(time.time(),s['id']));db.commit();db.close();return c.rowcount==1
def invoke(s,sd,work):
 cdir=sd/'cli';cdir.mkdir();shutil.copy2(AUTH,cdir/'auth.json');shutil.copy2(CONFIG,cdir/'config.toml');cd=CLI.parent
 b=['/usr/bin/bwrap','--die-with-parent','--new-session','--clearenv','--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--ro-bind','/etc','/etc','--proc','/proc','--dev','/dev','--dir','/home','--dir','/home/lzl','--ro-bind','/home/lzl/anaconda3','/home/lzl/anaconda3','--dir','/home/lzl/.codex','--dir','/home/lzl/.codex/packages','--dir','/home/lzl/.codex/packages/standalone','--ro-bind',str(cd),str(cd),'--dir','/session','--dir','/session/codex','--ro-bind',str(cdir/'auth.json'),'/session/codex/auth.json','--ro-bind',str(cdir/'config.toml'),'/session/codex/config.toml','--bind',str(work),'/work','--chdir','/work','--setenv','HOME','/session','--setenv','CODEX_HOME','/session/codex','--setenv','PATH','/home/lzl/anaconda3/bin:/usr/bin:/bin']
 for k,v in os.environ.items():
  if k.lower() in ('http_proxy','https_proxy','all_proxy','no_proxy'): b+=['--setenv',k,v]
 cmd=b+[str(CLI),'exec','--skip-git-repo-check','--model','gpt-6-luna','-c','model_reasoning_effort="high"','--sandbox','danger-full-access','--cd','/work','--json','-']
 with (sd/'session.jsonl').open('wb') as log:return subprocess.run(cmd,input=b'Read TASK.md and edit only /work/output.xlsx.\n',stdout=log,stderr=subprocess.STDOUT,timeout=900).returncode
def run(s):
 if not claim(s):return
 sd=BASE/s['id'];sd.mkdir();work=sd/'work';work.mkdir();shutil.copy2(s['file'],work/'output.xlsx');shutil.copy2(BASE/'TASK.md',work/'TASK.md')
 # Public evidence is generated only from the slot's copied input, with no labels/manifests mounted.
 if s['arm'] in ('Baseline+','Ours'):
  subprocess.run([sys.executable,str(FROZEN/'extract_evidence_only.py'),str(work/'output.xlsx'),'-o',str(work/'PUBLIC_EVIDENCE.json')],check=True,stdout=subprocess.DEVNULL)
 if s['arm']=='Ours':
  subprocess.run([sys.executable,str(FROZEN/'audit_tool_v4_frozen.py'),str(work/'output.xlsx'),'-o',str(work/'V4_REVIEW.json')],check=True,stdout=subprocess.DEVNULL)
 started=time.time();rc=-1;err=None
 try: rc=invoke(s,sd,work)
 except Exception as e: err=type(e).__name__+': '+str(e)[:400]
 result={'id':s['id'],'topic':s['topic'],'condition':s['condition'],'kind':s['kind'],'arm':s['arm'],'model':'gpt-6-luna','reasoning_effort':'high','cli_rc':rc,'elapsed_seconds':round(time.time()-started,2),'error':err}
 (sd/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');shutil.rmtree(sd/'cli',ignore_errors=True)
 db=sqlite3.connect(BASE/'slots.sqlite');db.execute('UPDATE slots SET state=?,finished=?,rc=?,error=? WHERE id=?',('done' if rc==0 else 'error',time.time(),rc,err,s['id']));db.commit();db.close();print(s['id'],rc,err,flush=True)
def main():
 slots=prep()
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:list(ex.map(run,slots))
if __name__=='__main__':main()
