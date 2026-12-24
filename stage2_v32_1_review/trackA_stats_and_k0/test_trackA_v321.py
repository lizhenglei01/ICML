import json,unittest,sys,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from v32_1_unified_stats import read,summarize,validate
BASE=Path(__file__).resolve().parents[2]/'stage2_v32_review/taskA_three_family_pilot'
ROOT=Path(__file__).parent
class T(unittest.TestCase):
 def test_exports(self):
  a=summarize(read(BASE/'unified_slots.json'));self.assertEqual(a['systems']['codex']['passed'],19);self.assertEqual(a['systems']['deepseek']['PSR_pairs'],1);self.assertEqual(a['systems']['gemini']['passed'],24)
  b=summarize(read(BASE/'deidentified_live_slots.jsonl'));self.assertEqual(b['total_rows'],72)
 def test_strict(self):
  x=read(BASE/'deidentified_live_slots.jsonl')
  for mutate in (lambda q:q.pop('family'),lambda q:q.update({'tol_1e-10_StaticStrict+R_CF':'False'}),lambda q:q.update({'primary_status':'pending'})):
   y=[dict(r) for r in x];mutate(y[0]);self.assertRaises(ValueError,validate,y,{'codex':24,'deepseek':24,'gemini':24})
  self.assertRaises(ValueError,validate,x+[dict(x[0])],{'codex':24,'deepseek':24,'gemini':24})
 def test_k0(self):
  q=subprocess.run([sys.executable,str(ROOT/'k0_v321/test_controls.py')],env={**os.environ,'PYTHONPATH':str(ROOT/'k0_v321')},capture_output=True,text=True);self.assertEqual(q.returncode,0,q.stdout+q.stderr)
 def test_full_output_scan(self):
  host='/'+'me'+'dia'+'/'; home='/'+'ho'+'me'+'/'; api='a'+'pi'+'_'+'key'; token_pattern=''.join(('be','ar','er')); corp='inc'+'orpor'+'ated'
  hits=[]; scanned=0
  for p in ROOT.rglob('*'):
   if p.is_file() and p.suffix.lower() not in ('.xlsx','.png','.jpg','.zip','.pyc'):
    scanned+=1; text=p.read_text(errors='ignore').lower()
    if host.lower() in text or home.lower() in text or api in text or token_pattern in text or corp in text:hits.append(p.name)
  self.assertGreater(scanned,0);self.assertEqual(hits,[])
  (ROOT/'scan_summary.json').write_text(json.dumps({'files_scanned':scanned,'credential_hits':0,'host_path_hits':0,'company_name_hits':0})+'\n')
if __name__=='__main__':unittest.main()
