from pathlib import Path
import sys,json,hashlib
U=Path(__file__).resolve().parent
sys.path.insert(0,str(next(U.parent.glob('p240_*/v11_5_post_live_fix'))))
from verify_package import source,v,gd
for t in ['9b908','5abb3','28df3']:
 root=U/'pack'/t;priv=root/'private'
 h=json.loads((priv/'engine.json').read_text())['source']
 r=json.loads((v.D/'full'/(h+'.json')).read_text())['result']
 with source(h):
  _,clean,w,boxes,F=v.prepare(v.xs[h])
  pairs=list(gd.books(clean,r))
  with v.Calc(record=[]) as c:
   c.grid(clean,boxes)
   grids=[c.grid(g,boxes) for g,b in pairs]
   for p in sorted((U/'live_slots').glob('*/'+h+'_*/output.xlsx')):
    a=p.parent.name[-2:];b=p.parent.parent.name
    fault=pairs[int(a[-1])][1]
    assert fault==(root/'isolated'/a/'input.xlsx').read_bytes()
    score=gd.grade(p.read_bytes(),gd.snapshot(v.a.book(fault),set(map(gd.pos,r['bad']))),r['bad'],c,grids,r['driver']['key'],r['vectors'],boxes,{})
    print(t,a,b,score,json.loads((p.parent/'record.json').read_text())['dynamic'],flush=True)
