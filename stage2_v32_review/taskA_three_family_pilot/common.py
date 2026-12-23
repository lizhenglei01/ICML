from pathlib import Path
import sys,json,csv,shutil,re
A=Path(__file__).resolve().parent
sys.path.insert(0,str(A/'runner'))
from engine import *
F=A.parents[1]/'v31_3_frozen_dev24/frozen_dev24'
G=A.parents[1]/'v31_3_taskG_traditional_baselines/eval_frozen_dev24'
R='d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269'
def get(p):return json.loads(Path(p).read_bytes())
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False))
def table(p,rows):
 with open(p,'w') as f:
  w=csv.DictWriter(f,rows[0]);w.writeheader()
  for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in r.items()})
def sha(p):return digest(p.read_bytes())
