from common import *
from collections import Counter
for provider in ('codex','deepseek'):
 ms=list(map(get,A.glob('runner/runs/'+provider+'/slots/*/slot_record.json')))
 print(provider,Counter((m['status'],m.get('adapter_error')) for m in ms),[round(time.time()-m['started']) for m in ms if m['status']=='running'])
 print('completed seconds',sorted(round(m['elapsed']) for m in ms if 'elapsed' in m))
