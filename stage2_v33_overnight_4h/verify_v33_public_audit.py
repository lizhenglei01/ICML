"""Run with Python 3 from any directory. No network or private data needed."""
from pathlib import Path
import hashlib,json,re
root=Path(__file__).resolve().parent
def require(ok,label):
    if not ok: raise SystemExit('FAIL '+str(label))
def read(p): return json.loads((root/p).read_bytes())
m=read('v33_master_manifest.json')
expected=set(m['sha256'])|{'v33_master_manifest.json'}
dirs={str(p) for f in expected for p in Path(f).parents}
pattern=re.compile(r'/(?:home|media|mnt|Users|tmp|root|var/tmp|opt)/|[A-Z]:\\|(?:github\.com|githubusercontent\.com|gitlab\.com)[:/]|(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza)[\w-]{15,}|bearer\s+[\w.-]{8,}|(?:api[_-]?key|access[_-]?token|password|secret)\W{1,6}[\w-]{8,}|[\w.+-]+@[\w.-]+\.[a-z]{2,}',re.I)
seen=set()
for p in root.rglob('*'):
    n=str(p.relative_to(root))
    require(not p.is_symlink() and not p.name.lower().startswith(('private','out','__pycache__')),n)
    if p.is_dir():
        require(n in dirs,n)
        continue
    require(n in expected and p.suffix in {'.json','.csv','.tex','.svg','.md','.py'},n)
    b=p.read_bytes()
    require(not pattern.search(b.decode()) and not b.startswith(b'PK\x03\x04'),n)
    if p.suffix=='.json': read(n)
    if n in m['sha256']: require(hashlib.sha256(b).hexdigest()==m['sha256'][n],n)
    seen.add(n)
require(seen==expected,expected-seen)
d=read('q26_paper_tables_figures/paper_ledger.json')
require(d['tables']==m['tables'] and d['check_count']==7630 and d['discrepancies']==0,'ledger')
require(len(d['tables'])==8 and len(d['figures'])==5 and len(m['upstream'])==43,'coverage')
require(m['model_calls']==0 and m['actual_model_status']=='unverified' and m['human_audit_status']=='pending','status')
require([int(i) for i in re.findall(r'^## (\d+)\.',(root/'V3.3_MASTER_REPORT.md').read_text(),re.M)]==list(range(1,11)),'questions')
print('PASS V3.3',len(seen),'files, 0 prohibited hits')
