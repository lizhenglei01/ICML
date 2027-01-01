from pathlib import Path
import openpyxl,json
B=next(Path('..').glob('p242_*/unified_v4'))
def values(p):
 return {s.title+'!'+c.coordinate:str(c.value) for s in openpyxl.load_workbook(p) for c in s._cells.values() if c.value!=None}
for t in ['9b908','5abb3']:
 for a in ['U0','U1','U2']:
  p=Path(t)/'isolated'/a
  old=B/'live_pack_9x2'/p
  new=Path('pack')/p
  assert (old/'TASK.md').read_bytes()==(new/'TASK.md').read_bytes()
  x,y=[values(r/'input.xlsx') for r in [old,new]]
  print(t,a,{k:(x.get(k),y.get(k)) for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)})
