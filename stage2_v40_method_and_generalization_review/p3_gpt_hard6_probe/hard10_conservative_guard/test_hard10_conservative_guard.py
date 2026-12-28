import sys
sys.dont_write_bytecode=True
from guardfreeze import *
from score import reference,archive
from receipt import readback
def read(n):return json.loads((D/n).read_text())
def test():
 expected={line[66:]:line[:64] for line in (D/'SHA256SUMS').read_text().splitlines()}
 assert set(expected)=={p.name for p in D.iterdir() if p.name!='SHA256SUMS'}
 pat=re.compile(rb'(?<![.a-z0-9])/(?:home|Users|media|mnt|tmp|private|root|Volumes)/|[a-z]:[\\/]Users[\\/]|file:/{2}|abs' + rb'Path|[\w.+-]+@[\w.-]+\.[a-z]{2,}',re.I)
 for n,h in expected.items():
  f=D/n
  assert f.is_file() and not f.is_symlink() and sha(f.read_bytes())==h,n
  if f.suffix not in ['<RAW_OUTPUT>','<FRAGMENT>']:assert not pat.search(f.read_bytes()),n
 res=read('guard10_results.json')
 fz=read('freeze.json')
 assert fz['model_calls']==0 and '7.3.7.2' in fz['lo'] and fz['grader']==sha((C/'eval.py').read_bytes())
 assert sha(archive.read_bytes())==res['baseline_sha256']
 assert res['model_calls']==10 and res['Gemini']==res['retries']==0
 assert res['model_identity']=='unverified' and res['public_release']=='hold'
 ledger=list(map(json.loads,(D/'ledger.jsonl').read_text().splitlines()))
 assert len(ledger)==10 and set(t['task'] for t in ledger)==set(IDS)==set(res['tasks'])
 assert sha(guard)=='2c00ff4cb201ef6e57649cc5ef0a4c7f818f449271a131c89f438045f3eb65d0'
 src=data()
 events=[]
 rows=list(csv.DictReader((D/'guard10_summary.csv').open(encoding='utf-8-sig')))
 assert [r['id'] for r in rows]==IDS
 for t in ledger:
  i=t['task'];r,a,b=src[i];scan(a,b)
  v=fz['slots'][i]
  assert v['gold_regression']==0 and v['gold_correct']==v['targets']>0
  assert v['input_sha256']==sha(a)==t['input_sha256'] and v['gold_sha256']==sha(b)
  assert sha(prompt(r))==v['prompt_sha256']==t['prompt_sha256'] and sha(guard)==v['guard_sha256']==t['guard_sha256']
  assert t['model']=='gpt-6.3-astra' and t['reasoning_effort']=='high' and t['model_calls']==1
  assert t['Gemini']==t['retries']==0 and t['public_release']=='hold' and t['model_identity']=='unverified'
  assert res['forced_recalculation'][i]==read(i+'.sensitivity.json')
  g=res['tasks'][i];assert g==read(i+'.score.json')
  l=g['receipt'];assert l==read(i+'.lock.json') and all(l[k]==val for k,val in t.items())
  assert l['exit_code']==0 and not l['timeout'] and l['turns']==1 and l['candidates']>=1
  events.extend([(l['start'],1),(l['end'],-1)])
  try:os.killpg(l['pgid'],0)
  except ProcessLookupError:pass
  else:raise AssertionError(i)
  blob=readback(i);assert sha(blob)==l['first_sha256']
  with zipfile.ZipFile(io.BytesIO(blob)) as z:
   for n in z.namelist():
    if n=='xl/workbook.xml' and (D/(i+'.receipt.json')).exists():
     assert z.read(n)==zipfile.ZipFile(io.BytesIO(a)).read(n);continue
    if n.endswith(('.xml','.rels')):assert not pat.search(z.read(n)),(i,n)
  s=g['summary'];assert rows[IDS.index(i)]=={k:str(v) for k,v in s.items()}
  x,p,meta=reference(i)
  assert x['count']==s['baseline_targets'] and x['regression_failed']==s['baseline_regression'] and bool(x['accuracy'])==s['baseline_pass']
  assert s['baseline_correct']==x['count']-len(x['modification_failures'])
  assert s['official_pass']==(s['correct']==s['targets'] and round(1-s['regression']/s['regression_total'],4)>=.998)
  assert s['confirmed_omissions']==len(g['omissions']) and set(g['omissions'])<=set(g['unchanged_sites'])
  assert s['sites']==p['n_cells'] and meta['input_sha256']==sha(a)
 active=peak=0
 for _,delta in sorted(events):active+=delta;peak=max(active,peak)
 assert peak==5 and active==0
 assert res['forced_passes']==sum(x['official_pass'] for x in res['forced_recalculation'].values())
 assert sum(int(r['sites']) for r in rows)==162
 assert sum(r['baseline_pass']=='True' for r in rows)==1
 assert sum(r['official_pass']=='True' for r in rows)==res['passes']
 print('PASS: 10 Astra High, peak 5, Gemini 0, retries 0, hashes, prompts, receipts, privacy, process groups')
if __name__=='__main__':test()
