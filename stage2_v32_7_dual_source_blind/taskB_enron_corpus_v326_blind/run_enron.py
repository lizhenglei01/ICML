import sys,time,os,subprocess,json,hashlib
from pathlib import Path
A=Path('../../v32_6_remediation/trackA_error_contract_and_cli').resolve()
P=Path('private_enron_raw').resolve()
sys.path.insert(0,str(A))
import run_m2plus_v326 as m
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def pins():
 return {Path(n).name:sha(n) for h,n in (l.split() for l in (P/'before').read_text().splitlines())}
def run():
 assert all(sha(n)==h for h,n in (l.split() for l in (P/'before').read_text().splitlines()))
 assert sha('enron_selection_protocol.json')==(P/'protocol.sha').read_text().split()[0]
 M=read('enron_frozen_manifest.json')
 audit=read(P/'audit.json')
 assert [v['rank'] for v in M.values()]==[i for i,_,_,s in audit if s=='eligible'][:15]
 lock=dict(before=pins(),protocol=sha('enron_selection_protocol.json'),manifest=sha('enron_frozen_manifest.json'),audit=sha(P/'audit.json'),locked_ns=time.time_ns())
 with open(P/'freeze.json','x') as f:json.dump(lock,f)
 m.san.SRC=P;m.san.clean=lambda s:s
 ext={}
 for k,v in M.items():
  stem=audit[v['rank']-1][1]
  assert sha(P/(stem+'.xlsx'))==v['raw_sha256']
  try:h=hashlib.sha256(m.san.sanitize(stem)).hexdigest()
  except Exception as e:print(k,type(e).__name__,flush=True);h=None
  ext[k]=dict(approved=True,path=stem+'.xlsx',raw_sha256=v['raw_sha256'],canonical_sha256=h,redactions={})
 mf=P/'input.json';m.dump(mf,ext)
 for step in [1,2]:
  folder=P/str(step);(folder/'tmp').mkdir(parents=True)
  out=folder/('external_'+sha(mf))
  for k in M:
   t=time.time_ns()
   cmd=['bwrap','--unshare-net','--ro-bind','/','/','--dev','/dev','--proc','/proc','--bind',str(folder),str(A/'private_diag'),'--tmpfs','/tmp','--bind',m.PARAM['lock'],m.PARAM['lock'],'--setenv','V326_OFFLINE','yes','--setenv','HOME',str(A/'private_diag'),'--setenv','TMPDIR',str(A/'private_diag/tmp'),'--setenv','XDG_RUNTIME_DIR','/tmp','--setenv','GSETTINGS_BACKEND','memory','--chdir',str(A),'python3','-B','run_m2plus_v326.py','--manifest',str(mf),'--step',str(step),'--family',k]
   subprocess.run(cmd,check=True)
   r=read(out/(k+'.json'))
   with open(P/'times','a') as f:print(step,k,t,time.time_ns(),sha(out/(k+'.json')),file=f)
 m.dump(P/'after.json',pins());assert pins()==lock['before']
if __name__=='__main__':run()
