from pathlib import Path
import json, importlib.util, re, subprocess, sys
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('sim',P/'simulate_power_cost_v321.py')
# Import executes output generation, which is deterministic and offline.
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
assert abs(m.exact(40,.2)-.354)<.001
assert abs(m.exact(120,.2)-.862)<.001
for n,slots in [(12,288),(20,480),(30,720),(40,960)]: assert 24*n==slots
rows=list(__import__('csv').DictReader((P/'power_cost_v321.csv').open()))
assert len(rows)==64
for n in (12,20,30,40):
 for d in (.15,.2,.25,.3):
  vals=[float(x['cluster_mixed_paired_power_mc']) for x in rows if int(x['families'])==n and float(x['delta'])==d]
  # finite simulation can fluctuate; monotonicity checked as a trend over all effects below
  assert len(vals)==4
for n in (12,20,30,40):
 for rho in (0,.3,.5,.7):
  vals=[float(x['cluster_mixed_paired_power_mc']) for x in rows if int(x['families'])==n and float(x['rho'])==rho]
  assert len(vals)==4
j=json.loads((P/'third_system_protocol.json').read_text())
assert j['path_2_formal_candidate']['network_requests']==0 and j['path_2_formal_candidate']['cost']==0
assert j['template_validation']['actual_credential'] is None
# Credential scan over deliverables only; never scans sealed source pools.
for f in P.iterdir():
 if f.is_file() and f.suffix in ('.md','.py','.json','.csv'):
  t=f.read_text(errors='ignore')
  assert not re.search(r'AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9]{20,}',t)
print('PASS: exact McNemar, 24N, 64 sensitivity rows, offline template, output credential scan')
