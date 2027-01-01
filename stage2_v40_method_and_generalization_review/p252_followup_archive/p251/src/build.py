from pathlib import Path
import sys, json,hashlib
U=Path(__file__).resolve().parent
A=next(U.parent.glob('p240_*/v11_5_post_live_fix'))
B=next(U.parent.glob('p242_*/unified_v4'))
sys.path.insert(0,str(A))
from verify_package import check,source,v,gd
def H(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2))
for t in ['9b908','5abb3','28df3']:
 h=next((A/'isolated').glob(t+'*')).name
 z=json.loads((A/'full'/(h+'.json')).read_text());r=z['result']
 root=U/'pack'/t
 priv=root/'private';priv.mkdir(parents=True,exist_ok=True)
 with source(h):
  _,clean,w,boxes,F=v.prepare(v.xs[h])
  pairs=list(gd.books(clean,r))
 m={'sha':{}}
 for n,(g,b) in enumerate(pairs[:3]):
  a='U'+str(n);src=A/'isolated'/h/a
  assert b==(src/'input.xlsx').read_bytes()
  gd.leak(w,b,{k:F[k] for k in r['bad']})
  d=root/'isolated'/a;d.mkdir(parents=True,exist_ok=True)
  (d/'input.xlsx').write_bytes(b)
  (d/'TASK.md').write_bytes((B/'live_pack_9x2/9b908/isolated/U0/TASK.md').read_bytes())
  (priv/(a+'.xlsx')).write_bytes(g)
  m['sha'][a]=[H(d/f) for f in ['input.xlsx','TASK.md']]
 save(root/'manifest.json',m);save(priv/'engine.json',dict(source=h))
 probes=r['vectors'].copy();probes[1]={}
 save(priv/'plan.json',dict(targets=list(r['bad']),gold='private/U1.xlsx',sha=H(priv/'U1.xlsx'),probes=probes))
 print(t,'leak PASS',flush=True)
