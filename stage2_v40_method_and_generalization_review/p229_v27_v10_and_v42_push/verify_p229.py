"""Read-only archive audit. No engine imports or workbook access."""
import ast, csv, hashlib, json, os, re, sys
from pathlib import Path

root = Path(__file__).resolve().parent
data = root / 'reports_and_data'
def check(ok, detail):
    if not ok:
        raise SystemExit('FAIL ' + detail)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def rows(name):
    with (data / name).open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()

privacy = re.compile(
    r'[\w.+%-]+@[\w.-]+\.[a-z]{2,}|/(?:home|media|mnt|Users|tmp|root|Volumes)/|file:/{3}|'
    r'[a-z]:[\\/]+users|l[z]l|gh[pousr]_|github[_]pat_|sk[-][a-z0-9_-]{12,}|'
    r'AKIA[A-Z0-9]{16}|AIza[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|'
    r'bearer\s+[a-z0-9._-]{10,}|(?:api[_-]?key|access[_-]?token|password)["\x27 ]*[:=]\s*["\x27]?[\w.-]{8,}', re.I)

def audit():
    manifest = json.loads((root/'integrity.json').read_bytes())
    signature = manifest['self_sha256']
    manifest['self_sha256'] = ''
    check(signature == sha(canonical(manifest)), 'manifest')
    check(manifest['new_calls'] == manifest['holdout_opened'] == 0 and
          manifest['sealed'] == 46 and manifest['lock_sha256'] ==
          '8cd93e73c1167df20581fd2338b5d9c7a4dedd26a5abde0efacabe7751d0a55c', 'scope')
    actual = {}
    for p in root.rglob('*'):
        name = p.relative_to(root).as_posix()
        check(not p.is_symlink() and not privacy.search(name), 'path')
        if p.is_dir():
            check(name in ('engines','reports_and_data'), 'directory')
            continue
        check(p.is_file() and p.suffix in {'.csv','.md','.json','.py'}, 'type')
        b = p.read_bytes()
        s = b.decode('utf8')
        check('\0' not in s and not privacy.search(s), 'privacy '+name)
        if p.suffix == '.py':
            ast.parse(s)
        if p.suffix == '.json':
            obj = json.loads(s)
            check(obj.get('new_calls',0)==0, 'calls')
        if name != 'integrity.json':
            actual[name] = sha(b)
    check(len(actual)==29 and actual==manifest['files'], 'inventory')
    check(actual['engines/auto_stealth_3l_v10.py']=='aafabdc72e26b618e4cc67337dd93f87d328a69c59dd21bb13fecdd65ed1d89d','freeze')
    r = rows('v9_vs_v10_139_summary.csv')
    check(len(r)==len({x['sha256'] for x in r})==139,'pool')
    for v,n,m in [('v9',11,14),('v10',14,17)]:
        vals=[int(x[v+'_primary']) for x in r]
        check((sum(t>0 for t in vals),sum(vals))==(n,m),v)
    r=rows('ablation_40_slots.csv')
    check(len(r)==40 and all(x['v4.1_output']==x['v4.2_output'] for x in r),'paired')
    for v,expected in [('OFF',[794,616,4,19,15,0]),('v4.2',[335,258,9,20,12,850])]:
        check([sum(int(x[v+'_'+k]) for x in r) for k in
               'false_cells outside zero functional target rollback'.split()]==expected,v)
    r=rows('block_ledger.csv')
    check(len(r)==13 and sum(x['status']=='Reject_HardLeak' for x in r)==12
          and all(x['gate_A']!='pass' and x['status'].startswith('Reject') for x in r),'SUM')
    for study,n,t in [('p223',12,9),('p224',9,7)]:
        r=rows(study+'_slots.csv')
        scores=[int(x['target_4env_pass']) for x in r if x['target_4env_pass']]
        check((len(r),len(scores),sum(scores))==(12,n,t),study)
    for p in Path('/proc').glob('[0-9]*'):
        if int(p.name)==os.getpid():
            continue
        try:
            args=(p/'cmdline').read_bytes().split(b'\0')
            cwd=(p/'cwd').resolve(strict=True)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if not args or not re.match(rb'(python|soffice|libreoffice|agy|gemini|codex)',os.path.basename(args[0])):
            continue
        check(not any(re.search(r'(^|/)p22[3-79]_[^/]+/',s+'/') for s in
              [str(cwd)]+[os.fsdecode(a) for a in args if a.startswith(b'/') and b'\n' not in a]),'residual PID '+p.name)
    print('ALL PASS | 30 files | SHA-256 | privacy=0 | workbooks=0 | residuals=0 | new_calls=0')

if __name__=='__main__':
    audit()
