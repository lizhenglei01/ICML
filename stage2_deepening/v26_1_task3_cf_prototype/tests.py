import json
from pathlib import Path
ROOT=Path(__file__).parent
p=json.loads((ROOT/'results/probe_results.json').read_text())
assert len(p)==8
assert all(x['lo_exit']==0 for x in p)
assert all(x['observed_total']==140 for x in p if x['status']=='Approved')
assert all(x['observed_total']==140 and x['expected_total']==150 for x in p if x['status']=='Draft' and x['probe']=='income_plus_10')
assert all(x['observed_total']==140 and x['expected_total']==135 for x in p if x['status']=='Draft' and x['probe']=='cost_plus_5')
a=json.loads((ROOT/'results/ablation_results.json').read_text())
assert len(a)==8
assert all(x['d_graph_selected']==x['c_equal_budget_no_graph'] for x in a)
print('PASS: 8 LO probes; expected Draft failures reproduced; 8 candidate scenarios; no graph-only detection.')
