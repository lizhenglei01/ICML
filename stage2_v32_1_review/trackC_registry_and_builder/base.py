import json,hashlib,csv,sys
from pathlib import Path
O=Path(__file__).resolve().parent
D=O.parents[1]
L=next(D.glob('v32_wave1/taskD*'))
P=O/'private'
def dump(f,x): (O/f).write_text(json.dumps(x,indent=2,ensure_ascii=False))
def load(f):return json.loads(Path(f).read_text())
def rows(f):return list(csv.DictReader(open(f,encoding='utf-8-sig')))
def write(f,x):
 with open(O/f,'w') as a:
  c=csv.DictWriter(a,x[0]);c.writeheader();c.writerows(x)
def sha(f):
 with open(f,'rb') as a:return hashlib.file_digest(a,'sha256').hexdigest()
def check(tag):
 ref=load(L/'sealed_hashes_before.json')
 print(len(ref))
 actual={k:sha(k) for k in ref}
 dump('private/'+tag+'.json',actual)
 assert len(ref)==222 and actual==ref
if __name__=='__main__':check('before')
