from pathlib import Path
import json
from cfbench.v31_confirmatory_6x3 import fixed_address, normalize_range_formula

def rows(name):
    obj=json.loads((Path(__file__).parent/'reports'/(name+'.json')).read_text())
    assert all(len(r)==len(obj['columns']) for r in obj['rows'])
    return obj['rows']

def test_quotes():
    assert fixed_address("='Demo'!$Z$91")==fixed_address("=Demo!Z91")
    assert normalize_range_formula("=SUM(Z91:Z91)")==normalize_range_formula("=SUM(Z91)")
    assert fixed_address('="Z91"')!='=Z91'

def test_paired():
    v=rows("v31")
    for name,n in [("luna",7),("astra",16)]:
        assert sum(int(r[4].split('/')[0]) for r in v if name in r[0])==n
    c=rows("pilot_v32_loc_decomp_fill7")
    assert [r[4].split('/')[0] for r in c if r[0]=='luna' and r[2]=='全部']==['7','12','17']
    assert len(rows("v32stats"))==3

def test_budget():
    a=rows("ablation")
    assert len({tuple(r[:3]) for r in a})==len(a)==30
    assert [r[3] for r in a if r[1:3]==['coverage','5']]==['75.00/84','38.00/47']

def test_public_reports():
    for n in ['legacy','systems','pilot_v32_loc_decomp','stages']:
        assert rows(n)
