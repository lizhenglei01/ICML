from cfbench.audit44_semi.runner import *
from .probe import D,A,sha
import sqlite3,json

def state_machine():
 root=A/'resume';shutil.rmtree(root,ignore_errors=True);init(root);db=connect(root)
 s=claim(db,free=2**30+100)
 db.execute("update jobs set state='unknown' where id=?",(s['id'],));db.execute("update gate set status='stopped'");db.commit()
 s2=plan()[1];q=root/'2';q.mkdir()
 for n in ('input','output','session'):(q/n).mkdir()
 shutil.copyfile(ROOT/'inputs/double.xlsx',q/'input/model.xlsx');(q/'TASK.md').write_text('fixture')
 thread='fixture-delivered-unique';(q/'session/thread').write_text(thread)
 (q/'output/model.xlsx').write_bytes((ROOT/'inputs/double.xlsx').read_bytes())
 rec=dict(thread=thread,rc=0,segment='first',sha=sha(q/'output/model.xlsx'),score=dict(code='TARGET'))
 (q/'binding.json').write_text(json.dumps(dict(slot=s2,input=sha(q/'input/model.xlsx'),prompt=sha(q/'TASK.md'),thread=thread)))
 db.execute("update jobs set state='done',thread=?,result=? where id=2",(thread,json.dumps(rec)));db.commit()
 assert db.execute("select state from jobs where id=2").fetchone()==('done',)
 for resume in (True,False):
  try:claim(db,resume,2**30+100)
  except RuntimeError:pass
  else:raise AssertionError('unknown/stopped slot re-dispatched')
 assert db.execute("select count(*) from jobs where thread=?",(thread,)).fetchone()==(1,)
 assert sha(q/'output/model.xlsx')==rec['sha']
 db.close()
 (A/'recovery.json').write_text(json.dumps(dict(unknown='quarantined, no thread, no resend',delivered='preserved in slot 2',completed='duplicate reservation refused',official='locked'),indent=2))
if __name__=='__main__':state_machine()
