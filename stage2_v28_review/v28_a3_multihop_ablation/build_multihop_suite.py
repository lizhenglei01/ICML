from pathlib import Path
from openpyxl import Workbook
import random,json
ROOT=Path(__file__).resolve().parent
# Each row gives the candidate middle hop and (optionally) a different target.
CASES=[
 ('direct','=B2-C2'),('equiv','=-(C2-B2)'),
 ('local_constant','=B2-50'),('equal_decoy','=B2-Inputs!B17'),
 ('mid_cap','=MIN(B2,220)-C2'),('mid_floor','=B2-MAX(C2,20)'),
 ('second_cap','=B2-MIN(C2,75)'),('high_cap','=MIN(B2,1000000)-C2'),
 ('branch','=IF(C2>250,B2,B2-C2)'),('swapped','=C2-B2+140'),
 ('summary_cap','=B2-C2','=MIN(Calc!D2,72)'),
 ('reordered_floor','=-MAX(C2,45)+B2')]
def build():
 rng=random.Random(28023); items=[]
 for i,(name,mid,*target) in enumerate(CASES):
  w=Workbook();inp=w.active;inp.title='Inputs'
  x,y=rng.sample([j for j in range(2,20) if j!=17],2)
  for j in range(2,20):inp[f'B{j}']=rng.randint(10,160)
  inp[f'B{x}']=120;inp[f'B{y}']=inp['B17']=50
  c=w.create_sheet('Calc');s=w.create_sheet('Summary')
  c['B2']=f'=Inputs!B{x}';c['C2']=f'=Inputs!B{y}';c['D2']=mid
  s['B2']=target[0] if target else '=Calc!D2'
  path=ROOT/'workbooks'/f'{i+1:02d}_{name}.xlsx';path.parent.mkdir(exist_ok=True);w.save(path)
  items.append(dict(id=name,file=str(path.relative_to(ROOT)),x=f'B{x}',y=f'B{y}',valid=i<2,mid=mid,target=s['B2'].value))
 (ROOT/'suite.json').write_text(json.dumps(items,indent=2))
 (ROOT/'suite_manifest.md').write_text('# Inputs!x − Inputs!y → Summary!B2\n\n18 numeric cells, 16 distractors. Oracle coordinates are hidden from selectors.\n\n'+'\n'.join(f"- {a['id']} ({a['x']} − {a['y']}) Calc!D2 {a['mid']} → {a['target']}" for a in items))
if __name__=='__main__':build()
