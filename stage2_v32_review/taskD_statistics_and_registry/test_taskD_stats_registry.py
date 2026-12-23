import sys,json,subprocess,hashlib,pathlib,re
from v32_unified_stats import summarize
P=pathlib.Path(__file__).parent
r=json.loads((P/'pilot313_stats.json').read_text())
assert sum(r['by_source'][s]['counts'][a] for s in r['by_source'] for a in 'CKUH')==18
assert r['descriptive_only'] and r['by_source']['B']['PSR']==1/3 and r['by_source']['A*']['PSR']==2/3
assert r['by_source']['B']['PSR_counts']['both_pass']+r['by_source']['A*']['PSR_counts']['both_pass']==3
for f in P.iterdir():
 if f.is_file() and f.suffix in ('.json','.csv','.md','.py'):
  assert not re.search(r'(?i)(sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})',f.read_text(errors='ignore')),f
subprocess.run([sys.executable,str(P/'simulate_power_cost.py')],check=True,stdout=subprocess.DEVNULL)
subprocess.run([sys.executable,str(P/'diagnose_dev02_drift.py')],check=True,stdout=subprocess.DEVNULL)
d=json.loads((P/'dev02_drift_evidence.json').read_text());assert d['raw_builder']['static_candidates']==37 and d['raw_builder']['selected']=='Model!H93';assert d['sanitized_builder']['static_candidates']==56 and d['sanitized_builder']['selected']=='Model!G89';assert len(d['sanitized_only_candidates'])==19 and len(d['raw_only_candidates'])==0
with open(P/'coldstart_license_tiers.csv',encoding='utf-8-sig') as f: license_rows=list(__import__('csv').DictReader(f))
assert len(license_rows)==61 and all(x['tier'] in {'A','B','C','D'} for x in license_rows)
ls=json.loads((P/'coldstart_license_summary.json').read_text());assert ls['rate_limited_pending_count']==10 and ls['explicit_data_coverage_count']==0
b=json.loads((P/'sealed_hashes_before.json').read_text());a={f:hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest() for f in b};assert len(b)==222 and a==b
print('OK: PSR, exact dev02 drift, 61 rights rows, simulations, secret scan, 222 sealed hashes unchanged')
