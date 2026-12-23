from common import *
import concurrent.futures
from v31_preflight import parser
from v31_runner import run
assert get('pilot314_preflight_final.json')['passed'] and get('offline.json')['resume']['skipped']==24
assert get('static.json')['roster']==R
def execute(provider):
 smoke=get(provider+'_smoke.json')
 if not smoke['passed']:return
 a=parser().parse_args(['--run-id',provider,'--dataset',str(F),'--provider',provider,'--model',smoke['model'],'--confirm-live','--workers',str(dict(codex=5,deepseek=4,gemini=0)[provider]),'--pilot-roster-sha256',R,'--timeout','900'])
 print(provider,run(a),flush=True)
with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(execute,['codex','deepseek']))
