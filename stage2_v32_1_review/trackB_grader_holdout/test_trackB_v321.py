from common import *
from probe_selector_v321 import legal,select
import ast,collections,re
assert __debug__
p='frozen_probe_policy.json';m='frozen_holdout96_manifest.json'
assert sha(p)=='12825247d3df9e116b062619188b36d12c8e86970abd9e8e5143a8c6b69ff9e1'
assert sha(m)=='4e8407c06875930ff398b32baad7f6e0cbfac9f1b1e823e24d478f11d5fbe1db'
a=get(p);b=get(m);r=get('blind_results.json')
assert a['sha256']==sha('probe_selector_v321.py') and sha(p)==b['policy_hash'] and sha(m)==r['manifest']
assert all(sha(f)==h for f,h in a['files'].items())
assert sha('build_holdout_96.py')==b['builder_hash']
assert a['time_ns']<b['time_ns']<min(t['start_ns'] for t in r['times'])
for f in [*Path('.').glob('*.py'),Path('dev_regression/replay.py')]:
 if f.name==Path(__file__).name:continue
 s=f.read_text();tree=ast.parse(s)
 imports={n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}|{v.name for n in ast.walk(tree) if isinstance(n,ast.Import) for v in n.names}
 if f.name in ['build_holdout_96.py','common.py']:assert not imports & {'probe_selector_v321','legacy','score'} and 'probe_selector' not in s
 if f.name=='probe_selector_v321.py':assert imports=={'math','random'}
 assert not imports & {'requests','openai','anthropic','urllib','socket','httpx','dotenv'}
 assert not re.search(r'getenv|os\.environ|\.credentials|\.ssh|api_key|\.netrc|\.env\b|https?://',s,re.I)
 for n in ast.walk(tree):
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and ast.unparse(n.func.value)=='subprocess':
   assert ast.unparse(n.args[0].elts[0]) in ["'libreoffice'",'lo']
dev=get('dev_regression/dev_regression_pre_fix.json')['summary']
assert dev['runner_grades_confirmed']==52 and [dev[k]['false_accepted'] for k in ['primary','extended']]==[15,0] and all(dev[k]['additional_counterexamples_passed']==4 for k in ['primary','extended'])
items={i['id']:i for i in b['items']}
assert len(items)==len(set(i['sha256'] for i in items.values()))==96
assert len(set(i['family'] for i in items.values()))==8
assert len({(i['family'],i['structure'],i['config'],i['label']) for i in items.values()})==96
for i in items.values():
 assert sha(i['file'])==i['sha256'] and i['verification'][0]['match']
 assert all(z['match'] for z in i['verification'][1:])==(i['label']=='PASS')
 assert all(legal(x,d) for q in [i['base']]+i['witness'] for x,d in zip(q,i['domains']))
assert len(r['records'])==len({(z['method'],z['k'],z['id']) for z in r['records']})==960
for z in r['records']:
 i=items[z['id']];e=z['evidence'];k=z['k'];plans=[v['input'] for v in e[1:]]
 assert len(set(tuple(v['input']) for v in e))==len(e)==(1 if z['method'] in ('StaticStrict','ValueOnly') else k+1)
 assert all(legal(x,d) for q in plans for x,d in zip(q,i['domains']))
 assert all(v['valid'] for v in e)
 assert (z['verdict']=='PASS')==all(v['match'] for v in e)
 if z['method']=='V3.2.1':
  for q,t in zip(plans,select(i['base'],i['domains'],k)):
   assert all(math.isclose(x,y,rel_tol=1e-13) for x,y in zip(q,t))
pilot=get('pilot180.json')['records']
assert collections.Counter(z['group'] for z in pilot)=={'live':72,'G':108}
assert all(len(z['evidence'])==(7 if z['static'] else 0) for z in pilot)
print('PASS. Frozen hashes, chronology, isolated imports, witnesses, domains, verdicts and 180 pilot slots verified. Static source checks found 0 credential scans and 0 model calls.')
