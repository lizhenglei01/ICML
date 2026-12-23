from common import *
from v31_grade_and_stats import grade
def traditional():
 g=get(G/'taskG_baseline_results.json')
 assert g['roster_sha256']==R and len(g['rows'])==108
 root=A/'traditional'
 records=[]
 for i,x in enumerate(g['rows']):
  kp=F/'private'/x['family']/x['source']/'key.json'
  f=get(kp)['files'][x['arm']]
  assert (x['input_sha'],x['prompt_sha'])==(f['input_hash'],f['prompt_hash'])
  sd=root/'slots'/str(i);out=sd/'first_submission';w=sd/'workdir'
  for d in (out,w):d.mkdir(parents=True,exist_ok=True)
  for name,k in [('output.xlsx','output_sha'),('decision.json','decision_sha')]:
   src=G/x['folder']/name
   assert sha(src)==x[k]
   shutil.copyfile(src,out/name);assert sha(out/name)==x[k]
  for name,dest in [('input.xlsx','workbook.xlsx'),('prompt.txt','prompt.txt')]:shutil.copyfile(F/f['folder']/name,w/dest)
  records.append(dict(slot_id=str(i),key_path=str(kp),key_hash=sha(kp),input_hash=f['input_hash'],prompt_hash=f['prompt_hash'],arm=x['arm'],family=x['family'],source=x['source'],status='completed',provider=x['solver'],seed=x['seed'],old=x['grade'],first_submission={p.name:sha(p) for p in out.iterdir()}))
 save('G_import.json',records);return root,records
if __name__=='__main__':
 e=Engine()
 for arg in sys.argv[1:]:
  if arg=='G':root,records=traditional()
  else:
   root=A/'runner/runs'/arg
   records=[get(p) for p in sorted(root.glob('slots/*/slot_record.json'))]
  if len(records)==24 and all((root/"slots"/r["slot_id"]/"graded.json").exists() for r in records):continue
  from batch import warm
  jobs=[]
  for r in records:
   sd=root/'slots'/r['slot_id']
   out=sd/'first_submission/output.xlsx'
   if not out.exists():continue
   b=out.read_bytes()
   try:read(b)
   except Exception:continue
   jobs.append(b)
   m=get(r['key_path'])
   if cell(read(b),m['target']).data_type=='f':
    try:jobs.extend([patch(b,q) for q in m['probes']])
    except Exception:pass
  warm(e,jobs)
  for r in records:
   p=root/'slots'/r['slot_id']/'graded.json'

   g=grade(root,r,e);save(p,g);print(r['slot_id'],g['primary_status'],g.get('primary_error'),g.get('dual_error'),flush=True)
  save(arg+'_lo.json',e.log)
