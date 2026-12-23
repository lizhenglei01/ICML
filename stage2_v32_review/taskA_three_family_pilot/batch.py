from common import *
import fcntl
def warm(e,jobs):
 todo={digest(b):b for b in jobs if digest(b) not in e.cache}
 for i in range(0,len(todo),20):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);names=list(todo)[i:i+20]
   for h in names:(p/(h+'.xlsx')).write_bytes(todo[h])
   with open('/tmp/icml_v32_lo.lock','a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    result=subprocess.run(['libreoffice','-env:UserInstallation='+(p/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(p/'out')]+[str(p/(h+'.xlsx')) for h in names],capture_output=True,timeout=180)
   for h in names:
    target=p/'out'/(h+'.xlsx')
    if not target.exists():continue
    w=load_workbook(target,data_only=True)
    if any(c.data_type=='e' or isinstance(c.value,str) and re.fullmatch(r'Err:\s*\d+',c.value) for c in cells(w)):continue
    e.cache[h]={key(c):c.value for c in cells(w)}
    e.log.append(dict(sha=h,exit=result.returncode,errors=0,batch=len(names)))
   print('cached',len(e.cache),flush=True)
