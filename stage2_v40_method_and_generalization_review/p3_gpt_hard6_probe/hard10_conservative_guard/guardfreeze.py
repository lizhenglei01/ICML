from guardcommon import *
import re
from concurrent.futures import ProcessPoolExecutor
guard=(D/'conservative_guard_prompt.txt').read_bytes()
def scan(a,b):
 s=guard.decode().lower()
 assert not re.search(r'[0-9=!$#]|gpt|golden|benchmark',s)
 for v in (a,b):
  w=openpyxl.load_workbook(io.BytesIO(v),read_only=True)
  for n in w.sheetnames:
   assert not re.search(r'(?<!\w)'+re.escape(n.strip().lower())+r'(?!\w)',s),n
  w.close()
def prompt(r):return r['instruction'].encode()+b'\n\n'+guard
def check(job):
 i,(r,a,b)=job
 scan(a,b)
 g=grade(r,a,b,b)
 print(i,g['correct'],g['targets'],g['regression'],flush=True)
 assert g['official_pass']
 return i,dict(input_sha256=sha(a),gold_sha256=sha(b),prompt_sha256=sha(prompt(r)),guard_sha256=sha(guard),gold_correct=g['correct'],targets=g['targets'],gold_regression=g['regression'])
if __name__=='__main__':
 assert not (D/'ledger.jsonl').exists()
 v=subprocess.check_output(['libreoffice','--version'],text=True).strip()
 assert '7.3.7.2' in v and set(data())==set(IDS)
 with ProcessPoolExecutor(3) as p: slots=dict(p.map(check,data().items()))
 save('freeze.json',dict(lo=v,model_calls=0,slots=slots,grader=sha((C/'eval.py').read_bytes())))
