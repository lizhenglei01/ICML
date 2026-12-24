from base import *
import shutil,secrets
C=next(D.glob('v32_wave1/taskC*'))
out=[]
for book in ['dev_01','dev_02','dev_04']:
 p=C/'private/crop'/book
 assert sha(p/'clean.xlsx')==sha(P/'canonical'/(book+'.xlsx'))
 x=load(p/'comparison.json');b=load(p/'B.json');a=load(p/'Astar.json')
 assert [a['mapping'][t] for t in b['downstream']]==a['downstream']
 for z in 'HU':
  for n in range(5):
   r=dict(book=book,state=z,scenario=n)
   vs=[]
   for v in ['B','B_crop','Astar']:
    m=a if v=='Astar' else b
    probe=({} if not n else m['probes'][n-1])
    values=x['panels'][v][z][n]
    vs.append(values)
    assert len(values)==1+len(m['downstream'])
    r.update({v+'_'+k:t for k,t in dict(input=json.dumps(probe),target=m['target'],value=values[0],downstream=json.dumps(dict(zip(m['downstream'],values[1:]))),**x['stats'][v]).items()})
   r['max_abs_error']=max(abs(i-j) if isinstance(i,(float,int)) else 0 if i==j else float('inf') for u in vs for w in vs for i,j in zip(u,w))
   assert r['max_abs_error']<=1e-10
   out.append(r)
write('bcrop_30_scenarios_detail.csv',out)
for f in ['baseline_records.json','baseline_summary.csv','baseline_summary.json']:shutil.copyfile(C/f,O/f)
dump('difficulty_provenance.json',dict(standard_tier=dict(family='dev_01',discovery='automatic structural search, four-line debt bridge',policy='controlled_synthetic_augmentation',synthetic='eligibility policy and mandate'),H_exception=dict(family='dev_04',discovery='existing period recurrence',policy='controlled_synthetic_augmentation',synthetic='locked rate, adjustment and approval register'),baseline_source='V3.2 taskC, archived public rules. B4_adapted uses the added policy.'))
keyfile=P/'blind_key.json'
key=load(keyfile) if keyfile.exists() else {}
if not key:
 for tier in ['standard_tier','H_exception']:
  for layout in ['B','Astar']:
   x=load(C/'private'/tier/(layout+'.json'))
   for arm,f in x['files'].items():
    key[secrets.token_hex(12)]=dict(tier=tier,layout=layout,arm=arm,**f)
 dump(keyfile.relative_to(O),key)
blind=[]
for code,v in sorted(key.items()):
 folder=O/'anonymous_inputs'/code
 folder.mkdir(exist_ok=True,parents=True)
 for name,k in [('prompt.txt','prompt'),('input.xlsx','sha')]:
  src=C/v['folder']/name
  assert sha(src)==v[k]
  shutil.copyfile(src,folder/name)
 blind.append(dict(audit_id=code,prompt=f'anonymous_inputs/{code}/prompt.txt',workbook=f'anonymous_inputs/{code}/input.xlsx',decision='',location='',proposed_formula='',reason='',ambiguity='',reviewer='',review_date='',status='pending'))
write('anonymous_blind_manual_audit_v321.csv',blind)
