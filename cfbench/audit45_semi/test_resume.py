from .probe import *
from .gate import evidence_gate
from cfbench.audit44_semi.runner import ROOT
import json,sqlite3,pytest,shutil
def test_probe():
 x=json.loads((A/'probe.json').read_text())
 assert x['rc']==0 and x['input']==x['output']
 assert not any('private' in p or 'gold' in p or 'auth' in p for p in x['mounts'])
 assert '/work/input' in x['mounts'] and '/work/TASK.md' in x['mounts'] and '/work/output' in x['mounts']
 assert not (ROOT/'private/sentinel.txt').exists()
def test_missing_evidence_fails_closed(tmp_path):
 for f in ('probe.json','recovery.json','probe.stdout','probe.stderr'):shutil.copyfile(A/f,tmp_path/f)
 assert evidence_gate(tmp_path)
 (tmp_path/'probe.stderr').unlink()
 with pytest.raises(RuntimeError):evidence_gate(tmp_path)
def test_unknown_and_completed():
 d=sqlite3.connect(A/'resume/ledger.db')
 assert d.execute("select state from jobs where id=1").fetchone()==('unknown',)
 assert d.execute("select state,thread from jobs where id=2").fetchone()==('done','fixture-delivered-unique')
 assert d.execute("select count(*) from jobs where thread='fixture-delivered-unique'").fetchone()==(1,)
 d.close()
 x=json.loads((A/'recovery.json').read_text())
 assert x['unknown'].startswith('quarantined')
 assert x['completed'].startswith('duplicate')
def test_no_fake_claim_as_real():
 assert json.loads((A/'probe.json').read_text())['rc']==0
 assert 'model' not in json.loads((A/'probe.json').read_text())
