from pathlib import Path
import tempfile, subprocess, math, zipfile, json
from openpyxl import load_workbook
from cfbench.v31_confirmatory_6x3 import score,normalize_range_formula
from safe_dispatch import EXPECTED,PLAN

def cells(w):
 return {(s.title,c.coordinate):(type(c.value).__name__+json.dumps(vars(c.value),sort_keys=True) if hasattr(c.value,"ref") else c.value) for s in w for c in s._cells.values() if c.value is not None}

import threading
limit=threading.Semaphore(3)
def grade(task,output):
 with limit:return _grade(task,output)
def _grade(task,output):
 slot=EXPECTED[task]; sub=output/'model.xlsx';gold=Path(slot['gold']);case=Path(slot['public']).parent
 if not sub.is_file() or sub.is_symlink() or not zipfile.is_zipfile(sub):
  return dict(passed=False,primary_code='PATH' if not sub.is_file() else 'PACKAGE',fixed=False,collateral=None)
 healthy=slot['condition']=='H'
 code=None if healthy else score(Path(slot['gold']).parents[2]/slot['base'],sub)
 target=None if healthy else tuple(slot['target'].rsplit('!',1));driver=PLAN['precedent_probes'][slot['family']]
 g=load_workbook(gold);u=load_workbook(sub)
 gc,uc=cells(g),cells(u)
 diff=[]
 for key in sorted(gc.keys()|uc.keys()):
  a,b=gc.get(key),uc.get(key)
  if a==b:continue
  eq=all(isinstance(t,str) and t.startswith('=') for t in (a,b)) and normalize_range_formula(a)==normalize_range_formula(b)
  diff.append(dict(cell='!'.join(key),gold=str(a),actual=str(b),target=key==target,equivalent=eq))
 collateral=any(not d['target'] and not d['equivalent'] for d in diff)
 if healthy:
  if g.sheetnames!=u.sheetnames:collateral=True
  return dict(passed=not collateral,raw='H_FALSE_POSITIVE' if diff else 'PASS',primary_code='H_FALSE_POSITIVE' if collateral else 'PASS',fixed=None,collateral=collateral,raw_collateral=bool(diff),diff=diff)
 with tempfile.TemporaryDirectory(dir='/dev/shm') as td:
  t=Path(td); out=t/'out';out.mkdir()
  for label,w in [('g',g),('u',u)]:
   w.save(t/(label+'0.xlsx'))
   if driver[0] in w.sheetnames:
    cell=w[driver[0]][driver[1]]
    if isinstance(cell.value,str) and cell.value.startswith('='):cell.value='=('+cell.value[1:]+')*1.01'
    elif isinstance(cell.value,(int,float)):cell.value*=1.01
   w.save(t/(label+'1.xlsx'))
  res=subprocess.run(['/usr/bin/libreoffice','-env:UserInstallation='+(t/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(out),*map(str,t.glob('*.xlsx'))],timeout=240,capture_output=True)
  res.check_returncode()
  vals={}
  for key in ('g0','g1','u0','u1'):
   w=load_workbook(out/(key+'.xlsx'),read_only=True,data_only=True)
   vals[key]=w[target[0]][target[1]].value if target[0] in w.sheetnames else None
   w.close()
  def same(x,y):return all(type(i) in (int,float) for i in (x,y)) and math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-10)
  if not all(type(vals[k]) in (int,float) for k in ('g0','g1')) or same(vals['g0'],vals['g1']):raise RuntimeError(('gold unresponsive',vals))
  dynamic=all(same(vals['g'+j],vals['u'+j]) for j in '01') and str(uc.get(target)).startswith('=')
 matches=gc[target]==uc.get(target)
 if matches and not collateral and not dynamic:raise RuntimeError(('inconsistent LO response',vals))
 return dict(passed=code=='PASS' and dynamic and not collateral,raw=code,primary_code=code if code!='PASS' else 'S2_COLLATERAL' if collateral else 'PASS' if dynamic else 'DEPENDENCY',fixed=dynamic,collateral=collateral,raw_collateral=any(not d['target'] for d in diff),matches_gold_formula=matches,driver=driver,values=vals,diff=diff,actual=str(uc.get(target)),expected=str(gc[target]))
