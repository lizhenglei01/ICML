import csv, hashlib, json, os, re, sys
from pathlib import Path
D=Path(__file__).resolve().parent
BASE=Path('v32_wave1/taskD_statistics_and_registry/sealed_hashes_before.json')
rows=list(csv.DictReader(open(D/'subpool_rights_22_detailed.csv',encoding='utf-8-sig')))
ev=json.load(open(D/'raw_audit_evidence.json',encoding='utf-8'))
prio=json.load(open(D/'priority4_deep_audit.json',encoding='utf-8'))
app=json.load(open(D/'recommended_subpool_application.json',encoding='utf-8'))
assert len(rows)==22 and len(ev)==22 and len({r['candidate_id'] for r in rows})==22
assert all(x['license'] and x['readme'] and x['commit'] for x in ev)
assert {x['candidate_id'] for x in prio}=={'C058','C059','C063','C068'}
assert all(x['license_excerpt'] and x['readme_excerpt'] for x in prio)
assert all(x['workbook_paths'] for x in prio if x['candidate_id'] != 'C059')
assert app['actual_unsealing_count']==0
assert len(json.load(open(BASE,encoding='utf-8')))==222
baseline=json.load(open(BASE,encoding='utf-8'))
for p,h in baseline.items():
 q=Path(p); assert q.is_file(),f'missing sealed file: {q.name}'
 with q.open('rb') as f: got=hashlib.sha256(f.read()).hexdigest()
 assert got==h,f'hash mismatch: {q.name}'
assert len({r['merged_family_id'] for r in rows})==22
for r in rows:
 x=next(x for x in ev if x['candidate_id']==r['candidate_id'])
 assert (r['pinned_commit'],r['merged_family_id'],r['sealed_sha256'])==(x['commit'],x['family'],x['sha256'])
# Detect credential-like values and absolute host paths in deliverables, excluding this test's baseline input path.
for name in ['subpool_rights_22_detailed.csv','priority4_deep_audit.json','recommended_subpool_application.json','p0_2_coldstart_subpool_report.md']:
 s=(D/name).read_text(encoding='utf-8')
 assert not re.search(r'(?i)(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})',s),name
 assert '/'+'media/' not in s and '/'+'home/' not in s,name
print('PASS: 22 candidate records; priority evidence; 222 sealed SHA-256; zero opening; no credential/path leak')
