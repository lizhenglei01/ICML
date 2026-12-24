import json,hashlib,time,subprocess,fcntl,tempfile,math,csv
from pathlib import Path
from openpyxl import Workbook,load_workbook
from openpyxl.formula.translate import Translator
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False))
def get(p):return json.loads(Path(p).read_text())
def table(p,rows):
 with open(p,'w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def convert(files,out,root):
 with open('/tmp/icml_v32_lo.lock','a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  ver=subprocess.check_output(['libreoffice','--version'],text=True).strip()
  assert '7.3.7.2' in ver
  start=time.perf_counter()
  subprocess.run(['libreoffice','-env:UserInstallation='+(root/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(out),*map(str,files)],check=True,stdout=subprocess.PIPE,timeout=240)
  return dict(seconds=time.perf_counter()-start,version=ver)
def equal(a,b):return all(type(x) in (float,int) and math.isfinite(x) for x in (a,b)) and abs(a-b)<=1e-10
def batch(jobs):
 w=Workbook();s=w.active;s.append(['x','y','observed','expected','child','ref_child'])
 for i,(a,b) in jobs:
  n=s.max_row+1
  def move(f):return Translator(f,origin='C2').translate_formula('C'+str(n))
  s.append([a,b,move(i['formula']),move(i['gold']),move(i.get('child','=C2*3')),move(i.get('child','=C2*3').replace('C2','D2'))])
 with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
  r=Path(d);o=r/'out';o.mkdir();p=r/'calc.xlsx';w.save(p);meta=convert([p],o,r)
  rows=list(load_workbook(o/p.name,data_only=True).active.values)[1:]
 assert len(rows)==len(jobs)
 return meta,[dict(input=[a,b],observed=[c,e],expected=[d,f],match=equal(c,d) and equal(e,f),valid=all(equal(v,v) for v in [c,d,e,f])) for a,b,c,d,e,f in rows]
