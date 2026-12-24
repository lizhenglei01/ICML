from pipeline import *
import urllib.request,deepseek_adapter
checks()
gate=get(O/'offline_gate.json')
assert gate['passed'] and gate['shuffled_equal'] and gate['roster']==lock['roster_sha256'] and gate['rows_sha']==sha(O/'offline24.jsonl')
for provider in sys.argv[1:]:
 assert provider in models and not (P/'live'/provider).exists()
if 'deepseek' in sys.argv:
 assert sys.argv[1:]==['deepseek']
 for k in list(os.environ):
  if k.lower().endswith('_proxy'):del os.environ[k]
 for i in range(2):
  req=urllib.request.Request('https://api.deepseek.com/models',headers={'Authorization':'Bearer '+deepseek_adapter.credential()})
  with urllib.request.build_opener(deepseek_adapter.NoRedirect).open(req,timeout=15) as res:assert models['deepseek'] in [v['id'] for v in json.load(res)['data']]
def rootof(a):return P/'live'/a.provider
def prepare(a):
 root=rootof(a);rows=[prep(root,x) for x in roster if x['system']==a.provider];assert len(rows)==8
 save(root/'roster.json',rows)
 return root,rows
runner.rootof=rootof;runner.prepare=prepare
def execute(provider):
 a=SimpleNamespace(provider=provider,model=models[provider],timeout=900,effort='medium',base_url='https://api.deepseek.com',workers=3,force_rerun=False)
 print(provider,runner.run(a),flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(execute,sys.argv[1:]))
