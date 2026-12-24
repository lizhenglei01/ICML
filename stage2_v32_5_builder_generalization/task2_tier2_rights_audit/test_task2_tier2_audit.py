from metadata import *
import re
def load(n):return json.loads((D/n).read_text())
data=load('tier2_17_deep_audit.json')
checks=load('checks.json')
q=load('next_batch_application_queue.json')
before=load('before.json')
assert snapshot()==before and len(before)==len(baseline)==222
assert len(data)==17 and {z['candidate_id'] for z in data}==set(rows)==set(checks)
assert len({z['merged_family_id'] for z in data})==17
assert list(csv.DictReader((D/'tier2_17_deep_audit.csv').open(encoding='utf-8-sig')))==[{k:str(v) for k,v in z.items()} for z in data]
for z in data:
 i=z['candidate_id'];x=ev[i];c=checks[i]
 for k in ['repo','merged_family_id','pinned_commit','sealed_sha256','repo_license_spdx']:assert z[k]==rows[i][k]
 assert z['sealed_sha256']==x['sha256'] and x['commit']==z['pinned_commit']
 assert z['license_excerpt'] in x['license'] and z['readme_excerpt'] in x['readme']
 assert c['license_match'] and c['readme_match'] and c['tree'][-1]==200
 n=size(i)
 assert z['xlsx_size_bytes']==n and (z['size_class']=='substantial')==(n>=100000)
 assert len(c['workbooks'])==z['tree_xlsx_count'] and [z['size_matched_path'],n] in c['workbooks']
 assert z['external_model_input']==z['public_release']=='hold'
 if z['recommended_next_batch_rank']=='Batch-2A':assert n>=80000 and z['pii_privacy_risk']=='low'
assert q['actual_unsealing_count']==q['model_calls']==0
assert q['external_model_input']==q['public_release']=='hold'
assert q['queue']==sorted([z for z in data if z['application_order']],key=lambda z:z['application_order'])
assert 8<=len(q['queue'])<=12 and all(z['recommended_next_batch_rank']!='Hold' for z in q['queue'])
assert {z['candidate_id'] for z in q['queue']}|set(q['hold']+q['reserve'])==set(rows)
assert (D/'task2_tier2_rights_audit_report.md').stat().st_size>500
for f in D.iterdir():
 if f.is_file():
  s=f.read_text(encoding='utf-8-sig')
  assert not re.search(r'(?i)(gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,}|AKIA[0-9A-Z]{16}|sk-[a-z0-9_-]{24,}|Bearer\s+[a-z0-9._-]{12,}|/(?:home|media|mnt|tmp|Users|root)/|[A-Z]:\\Users\\)',s),f.name
print('PASS 17/17 registry matches, 222 unchanged metadata, 0 opens declared, 0 model calls declared, 0 leak matches')
