import tempfile,json,zipfile,shutil,unittest
from pathlib import Path
from openpyxl import Workbook,load_workbook
from semantic_score import grade
class C(unittest.TestCase):
 def test_six(self):
  with tempfile.TemporaryDirectory() as td:
   d=Path(td);b=d/'base.xlsx';w=Workbook();w.active['B2']='=1+1';w.save(b)
   def dec(name,a):
    p=d/(name+'.json');p.write_text(json.dumps({'action':a,'first_cell':None if a=='preserve' else 'Sheet!B2','evidence':[]}));return p
   def copy(name):p=d/(name+'.xlsx');shutil.copyfile(b,p);return p
   cases=[]
   good=copy('good');cases.append((good,dec('preserve','preserve'),True))
   rep=d/'repack.xlsx'
   with zipfile.ZipFile(b) as zi,zipfile.ZipFile(rep,'w',compression=zipfile.ZIP_STORED) as zo:
    for n in zi.namelist():zo.writestr(n,zi.read(n))
   cases.append((rep,dec('repackpreserve','preserve'),True))
   target=copy('target');wb=load_workbook(target);wb.active['B2']='=2+2';wb.save(target);cases.append((target,dec('targetpreserve','preserve'),False))
   cases.append((good,dec('repairunchanged','repair'),False))
   cases.append((target,dec('repairchanged','repair'),False))
   other=copy('other');wb=load_workbook(other);wb.active['C3']='x';wb.save(other);cases.append((other,dec('otherpreserve','preserve'),False))
   for i,(book,decision,want) in enumerate(cases):self.assertEqual(grade(b,book,decision,'Sheet!B2')[0],want,f'case {i+1}')
 def test_six_public_packages(self):
  root=Path(__file__).parent/'public'
  self.assertEqual(len(list(root.glob('case_*'))),6)
  for case in sorted(root.glob('case_*')):
   base=case/'workbook.xlsx';self.assertTrue(base.is_file());self.assertTrue((case/'prompt.txt').is_file())
   with tempfile.TemporaryDirectory() as td:
    d=Path(td);good=d/'good.xlsx';shutil.copyfile(base,good)
    dec=d/'decision.json';dec.write_text(json.dumps({'action':'preserve','first_cell':None,'evidence':[]}))
    self.assertTrue(grade(base,good,dec,'Sheet!A1')[0])
    rep=d/'repacked.xlsx'
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(rep,'w',compression=zipfile.ZIP_STORED) as zo:
     for n in zi.namelist():zo.writestr(n,zi.read(n))
    self.assertTrue(grade(base,rep,dec,'Sheet!A1')[0])
    wb=load_workbook(good);wb.active['XFD1']='synthetic';wb.save(good)
    self.assertFalse(grade(base,good,dec,'Sheet!A1')[0])
if __name__=='__main__':unittest.main()
