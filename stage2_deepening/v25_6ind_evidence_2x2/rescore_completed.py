from pathlib import Path
import json,concurrent.futures
from grade_6ind_2x2 import grade
P=Path(__file__).resolve().parent; slots=json.load(open(P/'slot_order.json'))
def one(s):
 f=P/s['id']/'result.json';r=json.load(open(f))
 if r.get('cli_rc')!=0:return
 try:
  scored=grade(s,s['manifest'],P/s['id']/'work'/'output.xlsx',P/s['id']/'score')
  r.update(scored);r['grading_recovered_offline']=True
 except Exception as e:r['grading_error']=type(e).__name__+': '+str(e)[:300]
 f.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:list(ex.map(one,slots))
print('rescored',len(slots))
