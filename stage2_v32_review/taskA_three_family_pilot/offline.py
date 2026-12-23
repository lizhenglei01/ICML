from common import *
import test_v31_runner_offline as t
from v31_runner import run
from v31_preflight import parser
t.test_boolean_numbers();t.test_author_tamper();t.test_probe_budget()
assert t.transport()=='passed'
with tempfile.TemporaryDirectory() as tmp:
 import v31_preflight as pf
 pf.ROOT=Path(tmp)
 a=parser().parse_args(['--run-id','dry','--dataset',str(F),'--workers','3'])
 x=run(a);y=run(a);assert x['executed']==y['skipped']==24 and not x['errors']
save('offline.json',dict(mock=x,resume=y,transport=True,author=True,truncated=True,boolean=True,interruption=get('guard.json')['tests']['interrupted_resume']))
