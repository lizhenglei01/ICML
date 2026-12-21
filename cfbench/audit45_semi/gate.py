from pathlib import Path
import json,hashlib
from .probe import A,sha
REQUIRED=('probe.json','recovery.json','probe.stdout','probe.stderr')
def evidence_gate(path=A):
 path=Path(path)
 if any(not (path/n).is_file() for n in REQUIRED) or not (path/'probe.json').stat().st_size or not (path/'probe.stdout').stat().st_size:
  raise RuntimeError('incomplete probe evidence')
 x=json.loads((path/'probe.json').read_text())
 if x.get('rc')!=0 or not x.get('mounts') or x.get('auth_mounted') is not False:
  raise RuntimeError('unsafe probe evidence')
 return True
