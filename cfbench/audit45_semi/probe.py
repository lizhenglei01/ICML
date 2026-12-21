"""One-slot no-answer sandbox probe. Never imports production credentials."""
from pathlib import Path
import os,sys,json,hashlib,shutil,subprocess
from cfbench.audit44_semi.runner import ROOT,FIX
D=Path(__file__).resolve().parents[2]/'artifacts_research_archive/phase3_mechanism_local/audit45_resume/probe'; A=Path(__file__).resolve().parents[2]/'artifacts_research_archive/phase3_mechanism_local/audit45_resume'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 A.mkdir(exist_ok=True)
 shutil.rmtree(D,ignore_errors=True);D.mkdir()
 for n in ['input','output','session']:(D/n).mkdir()
 shutil.copyfile(ROOT/'inputs/healthy.xlsx',D/'input/model.xlsx')
 (D/'TASK.md').write_text('Offline mount probe. Do not alter files.\\n')
 sentinel=ROOT/'private/sentinel.txt';sentinel.parent.mkdir(exist_ok=True);sentinel.write_text('PRIVATE-SENTINEL')
 cmd=['bwrap','--die-with-parent','--unshare-all','--clearenv','--ro-bind','/usr/lib','/usr/lib','--ro-bind','/usr/bin/python3.10','/usr/bin/python3.10','--ro-bind','/usr/lib64','/lib64','--symlink','usr/lib','/lib','--proc','/proc','--dev','/dev','--dir','/work','--ro-bind',str(D/'input'),'/work/input','--ro-bind',str(D/'TASK.md'),'/work/TASK.md','--bind',str(D/'output'),'/work/output','--bind',str(D/'session'),'/session','--ro-bind',str(FIX),'/stub.py','--chdir','/work','--setenv','HOME','/session','/usr/bin/python3.10','-I','-B','/stub.py',os.readlink('/proc/self/ns/net')]
 res=subprocess.run(cmd+['run'],input=(D/'TASK.md').read_bytes(),capture_output=True,env={'PATH':'/usr/bin:/bin'},timeout=30)
 (A/'probe.stdout').write_bytes(res.stdout);(A/'probe.stderr').write_bytes(res.stderr)
 assert res.returncode==0,res.stderr[:200]
 events=[json.loads(x) for x in res.stdout.splitlines()]
 assert [x['event'] for x in events]==['started','permissions','completed']
 out=D/'output/model.xlsx'; assert out.exists() and sha(out)==sha(D/'input/model.xlsx')
 (A/'probe.json').write_text(json.dumps(dict(rc=res.returncode,thread=events[0]['thread'],mounts=events[1]['mounts'],input=sha(D/'input/model.xlsx'),output=sha(out),sentinel_sha=sha(sentinel),auth_mounted=False),indent=2))
 sentinel.unlink()
if __name__=='__main__':run()
