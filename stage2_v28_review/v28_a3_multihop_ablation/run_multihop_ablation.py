from multihop_selectors import select
from openpyxl import load_workbook
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
import json,tempfile,subprocess,math
D=Path(__file__).resolve().parent
SEEDS=[11,23,37,51,67]
def evaluate(jobs):
 with tempfile.TemporaryDirectory() as t:
  root=Path(t);out=root/'out';out.mkdir();paths=[]
  for i,j in enumerate(jobs):
   a=j['case'];w=load_workbook(D/a['file']);inp=w['Inputs']
   if j.get('zero'):w['Summary']['B2']='=0'
   if j.get('probe'):
    p=j['probe'];inp[p['cell']]=p['to']
   j['expected']=inp[a['x']].value-inp[a['y']].value
   path=root/f'{i}.xlsx';w.save(path);paths.append(path)
  subprocess.run(['libreoffice','-env:UserInstallation='+(root/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',out,*paths],check=True,stdout=subprocess.DEVNULL,timeout=180)
  for j,p in zip(jobs,paths):
   v=load_workbook(out/p.name,data_only=True)['Summary']['B2'].value
   assert type(v) in (int,float) and math.isfinite(v)
   j.update(observed=v,mismatch=abs(v-j['expected'])>1e-6)
 return jobs
def main():
 version=subprocess.check_output(['libreoffice','--version'],text=True).strip()
 assert '7.3.7.2' in version
 suite=json.loads((D/'suite.json').read_text())
 base=evaluate([dict(case=a) for a in suite])
 assert len(base)==12 and all(j['observed']==j['expected'] for j in base)
 jobs=[]
 for a in suite:
  w=load_workbook(D/a['file'])
  for k in [2,3]:
   for m in range(4):
    for seed in SEEDS if m<2 else [None]:
     for p in select(w,'Summary!B2',k,m>=2,m%2,seed):
      jobs.append(dict(case=a,k=k,method=m,seed=seed,probe=p))
 assert len(jobs)==720
 with ThreadPoolExecutor(4) as ex:
  results=sum(ex.map(evaluate,[jobs[i:i+60] for i in range(0,len(jobs),60)]),[])
 data=dict(version=version,baseline=base,results=results)
 (D/'multihop_ablation_results.json').write_text(json.dumps(data,indent=2))
 from report import report
 report(data)
if __name__=='__main__':main()
