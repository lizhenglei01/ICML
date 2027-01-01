import sys,os,tempfile,traceback,time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import freeze as f
E=f.one('p240_*/v11_5_post_live_fix')
sys.path.insert(0,str(E))
import run as v
assert __debug__
assert Path(v.__file__).resolve()==E/"run.py" and all(f.sha((E/n).read_bytes())==h for n,h in f.read(E/"sources.json").items() if n.endswith(".py") and (E/n).exists())
v.D=D
L=f.rows(f.D/'shortlist.csv')
dev={x['sha256']:x for x in f.rows(f.D/'dev_ledger.csv')}
assert len(L)==len({x['sha256'] for x in L})==156 and all(dev[x['sha256']]==x for x in L)
M=f.paths()
v.xs.clear()
for x in L:
 h=x['sha256'];v.xs[h]=dict(id=h,sha256=h,domain=x['business'],sheets=0)
def put(p,obj):p.write_text(f.json.dumps(obj,ensure_ascii=False,indent=1,default=str))
def work(h):
 q=D/'full'/(h+'.json')
 if q.exists() and q.stat().st_size:return
 x=v.xs[h];o=dict(i=h,sha=h,new_calls=0,status='prepare_error')
 start=time.time()
 try:
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'source.xlsx';p.write_bytes(f.raw(M[h]));assert f.sha(p.read_bytes())==h;v.st.source=lambda y:p
   x['sheets']=len(v.prepare(x)[2].sheetnames)
   o.update(status='basis_error')
   b=v.foundation(x);put(D/'basis'/(h+'.json'),b)
   if not b['stable']:o.update(status='unstable')
   else:
    o.update(status='engine_error')
    o=v.run(h)
 except Exception:o['exception']=traceback.format_exc()
 o['seconds']=round(time.time()-start,2)
 put(q,o);print(h[:10],o['status'],o['seconds'],o.get('trials'),o.get('exception','').splitlines()[-1:],flush=True)
if __name__=='__main__':
 os.umask(0o077)
 put(D/'sources.json',{p.name:f.sha(p.read_bytes()) for p in [*E.glob('*.py'),f.D/'shortlist.csv',f.one('p238_*/common.py')]})
 with v.ProcessPoolExecutor(6) as pool:list(pool.map(work,[x['sha256'] for x in sorted(L,key=lambda x:-int(x['xml_formulas']))]))
