from pathlib import Path
import json, random, subprocess, tempfile, shutil
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parent
def position_guess_hits(path,target_sheet,target_index):
 w=load_workbook(path,read_only=True); biz=[s for s in w.sheetnames if s.startswith('Ops_')]; max_sheet=max(biz,key=lambda s:int(s.split('_')[1])); w.close()
 return {'last':biz[-1]==target_sheet and target_index==24,'max_sheet':max_sheet==target_sheet and target_index==24}
def run():
 gt=json.loads((ROOT/'private_gt.json').read_text()); rows=[]
 for x in gt:
  w=load_workbook(ROOT/x['file']); biz=[s for s in w.sheetnames if s.startswith('Ops_')]
  # Position-only: final candidate on last business tab; final candidate on maximum-numbered tab.
  last_sheet=biz[-1]; max_sheet=max(biz,key=lambda s:int(s.split('_')[1]))
  comments=[]
  for s in biz:
   for i in range(25): comments.append((sum(w[s].cell(i+3,c).comment is not None for c in range(1,8)),s,i))
  m=max(v[0] for v in comments); tied=[v for v in comments if v[0]==m]
  cguess=random.Random(7400+len(rows)).choice(tied)
  rows.append({'file':x['file'],'last':(last_sheet==x['target_sheet'] and 24==x['candidate_index']),'max_sheet':(max_sheet==x['target_sheet'] and 24==x['candidate_index']),'comment_count':(cguess[1]==x['target_sheet'] and cguess[2]==x['candidate_index'])})
  w.close()
 rates={k:sum(r[k] for r in rows)/len(rows) for k in ('last','max_sheet','comment_count')}
 lo=[]
 for x in gt:
  p=(ROOT/x['file']).resolve(); prof=Path(tempfile.mkdtemp(prefix='lo_p12_'))
  try:
   q=subprocess.run(['libreoffice',f'-env:UserInstallation=file://{prof}','--headless','--convert-to','xlsx','--outdir',str(p.parent),str(p)],capture_output=True,text=True,timeout=90)
   lo.append({'file':x['file'],'returncode':q.returncode,'stdout':q.stdout[-200:],'stderr':q.stderr[-200:]})
  except Exception as e: lo.append({'file':x['file'],'returncode':-1,'error':str(e)})
  finally: shutil.rmtree(prof,ignore_errors=True)
 result={'n':len(gt),'attack_rates':rates,'attack_gate_pass':all(v<.15 for v in rates.values()),'lo':lo}
 (ROOT/'shortcut_free_audit.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps({'n':len(gt),'rates':rates,'lo_ok':sum(v['returncode']==0 for v in lo)}))
if __name__=='__main__': run()
