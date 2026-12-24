import sys,os,re,json,csv,collections
from pathlib import Path
def guard(event,args):
 if event=='open' and re.search(r'\.(xlsx?|xlsm|xlsb|ods)$',str(args[0]),re.I): raise AssertionError('workbook access')
 if event in ('socket.connect','subprocess.Popen'):raise AssertionError('offline only')
sys.addaudithook(guard)
from base import a,b,old,size
def load(name):return json.loads(Path(name+'.json').read_text())
data=load('remaining38_rights_audit')
q=load('batch3_application_queue')
rows=data['rows']; m=data['summary']
families={r['merged_family_id'] for r in a}
ids={r['merged_family_id'] for r in rows}
assert len(a)==70 and len(families)==60 and len(old)==len(b)==22 and len(ids)==len(rows)==38
assert not ids&old and ids|old==families and set(m['previous'])==old
assert m==q['summary'] and m['workbooks_opened']==m['model_calls']==0
members=[x for r in rows for x in [r]+r['other_members']]
source={r['file_id']:r for r in a if r['merged_family_id'] in ids}
assert len(members)==len(source)==43 and set(source)=={x['candidate_id'] for x in members}
for x in members:
 r=source[x['candidate_id']]
 assert all(r[k]==x[k] for k in ('commit','filename','merged_family_id','merged_rep'))
 assert x['repo']=='repo_'+x['candidate_id']
 assert x['bytes']==size(r)>0 and x['ge_80KB']==(x['bytes']>=80000)
 assert x['external_model_input']==x['public_release']=='hold' and x['internal_processing']=='sealed_pending'
 assert (x['spdx']=='MIT')==(x['license_http']==200 and x['candidate_id']!='src_030')
 assert x['tier']!='Batch-3A' and (x['tier']=='Batch-3B')==(x['spdx']=='MIT' and x['bytes']<80000)
for r in rows:
 assert source[r['candidate_id']]['is_representative']=='1'
 assert all(x['merged_family_id']==r['merged_family_id'] for x in r['other_members'])
assert sum(x['ge_80KB'] for x in rows)==m['ge_threshold']==15
assert collections.Counter(x['tier'] for x in rows)==m['tiers']
assert collections.Counter(x['spdx'] for x in rows)==m['spdx_counts']=={'MIT':3,'NOASSERTION':35}
assert q['Batch-3A']==[] and [x['merged_family_id'] for x in q['Batch-3B']]==['F063','F061','F062']
assert set(q['excluded'])=={x['merged_family_id'] for x in rows if x['tier']!='Batch-3B'}
for x in q['Batch-3B']:
 r=next(y for y in rows if y['merged_family_id']==x['merged_family_id'])
 assert all(v==r[k] for k,v in x.items() if k!='rank')
with open('remaining38_rights_audit.csv',encoding='utf-8-sig') as f:
 for r,x in zip(rows,csv.DictReader(f),strict=True):
  assert json.loads(x.pop('other_members'))==r['other_members']
  assert x=={k:str(v) for k,v in r.items() if k!='other_members'}
report=Path('task2_remaining38_audit_report.md').read_text()
assert all('|'+i+'|' in report for i in ids)
for p in Path('.').iterdir():
 if p.suffix in ('.csv','.json','.md'):
  assert not re.search(r'/(home|media|root|mnt|tmp|Users)/|[A-Z]:\\|file://|localhost|127\.0\.0\.1|github_pat_|gh[pousr]_|sk-[A-Za-z0-9_-]{16,}|bearer\s|authorization:|https?://[^/\s]+@|(?:token|password|api_key)=',p.read_text(),re.I),p
print('PASS 22 + 38 = 60 | 43 files | opened 0 | model calls 0 | leak scan 0')
