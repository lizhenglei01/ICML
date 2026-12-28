from pathlib import Path
import sys,os,subprocess,tempfile,json,shutil
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parent/'p0_external_sb2v_transfer')]
import run_sb2v_live as base
def sandbox(w,allow):
 a=base.adapter.C.sandbox(w)
 i=a.index(str(w/'workbook.workbook'))-1
 del a[i:i+6]
 i=a.index('--tmpfs',a.index('ROOT_packages/et_xmlfile'))
 if allow: del a[i:i+2]
 else: a+=['--tmpfs','ROOT_lib/libreoffice']
 for p in ['ROOT_var_lib/libreoffice','ROOT_etc/fonts','ROOT_etc/libreoffice','ROOT_etc/ld.so.cache']:
  a+=['--ro-bind',p,p]
 i=a.index('ROOT_etc/passwd')
 a[i:i+2]=[str(D/'passwd'),'ROOT_etc/passwd']
 return a+['--setenv','HOME','ROOT_home_worker','--setenv','TMPDIR','ROOT_tmp']
def probe(arm,allow):
 import audit_inputs,openpyxl
 with tempfile.TemporaryDirectory() as t:
  w=Path(t)
  shutil.copy(D/'private'/('arm_'+arm+'.workbook'),w/'input.workbook')
  cmd="""set -e
python3 -c 'import openpyxl;openpyxl.load_workbook("input.workbook").save("rw.workbook");openpyxl.load_workbook("rw.workbook")'
"""
  cmd+=("""mkdir ROOT_tmp/lo_out
libreoffice --headless --norestore -env:UserInstallation=URI_ROOT_tmp/lo_prof --convert-to xlsx ROOT_work/input.workbook --outdir ROOT_tmp/lo_out
cp ROOT_tmp/lo_out/input.workbook result.workbook""" if allow else """if libreoffice --version || soffice --version; then exit 42; fi""")
  subprocess.run(sandbox(w,allow)+['ROOT_bin/bash','-c',cmd],env=dict(PATH='ROOT_tmp:ROOT_usr_bin:ROOT_bin',LANG='C.UTF-8'),check=True,timeout=60)
  r=dict(openpyxl_rw=True,allow_lo=allow,exit_code=0)
  if allow:
   p=w/'result.workbook'
   s=openpyxl.load_workbook(p,data_only=True)['Balance Sheet']
   r.update(counts=audit_inputs.audit(p)[0],checks=[s[c+'61'].value for c in 'JKLMN'])
   from grader_p10 import sheets,N,E,zipfile
   def coords(path):
    with zipfile.ZipFile(path) as z:
     return {(sh,c.get("r")):c.findtext(N+"v") for fn,sh in sheets(z) for c in E.fromstring(z.read(fn)).iter(N+"c") if (f:=c.find(N+"f")) is not None and f.get("t")!="dataTable"}
   x,y=coords(w/'input.workbook'),coords(p)
   extra=y.keys()-x.keys()
   r.update(original_cached=sum(y.get(k) not in (None,"") for k in x),expanded=sorted(map("!".join,extra)))
   assert r['original_cached']==len(x)==2080 and len(extra)==50 and not any(x.values())
   assert (r['checks']==['Yes']*5 if arm=='T' else all(isinstance(v,(float,int)) and abs(v)>0 for v in r['checks']))
   print(r['checks'],r['original_cached'])
  else:r.update(both_unavailable=True)
  return r
if __name__=='__main__':
 for a in ['TAB','T']:
  for b in [False,True]:print(probe(a,b))
