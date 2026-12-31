"""Read-only Linux archive verification. Uses only the standard library."""
import ast, csv, hashlib, html, json, os, re
from pathlib import Path
from urllib.parse import unquote

root = Path(__file__).resolve().parent
lock_hash = '8cd93e73c1167df20581fd2338b5d9c7a4dedd26a5abde0efacabe7751d0a55c'
manifest = 'manifest_v28.json'
privacy = re.compile(
    r'/(?:home|media|mnt|Users|tmp|root|Volumes|var|opt|srv|usr|data|run)(?:/|\b)|file:/{2}|'
    r'\b[a-z]:[\\/]+(?:users|documents|windows|data)|l[z]l|[\w.+%-]{1,128}@[\w.-]+\.[a-z]{2,}|'
    r'gh[pousr]_[\w-]{12,}|github[_]pat_[\w-]{10,}|sk[-][a-z0-9_-]{12,}|'
    r'AKIA[A-Z0-9]{16}|AIza[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|'
    r'bearer\s+[\w.-]{10,}|(?:api[_-]?key|(?:access[_-]?)?token|password|secret)["\x27 ]*[:=]\s*["\x27]?[\w.-]{8,}|'
    r'sess[i]on[_-]?id|dispat[c]h[_-]?id|(?:ctx|task|msg)_[a-f0-9]{8,}|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}', re.I)

def check(ok, label):
    if not ok:
        raise SystemExit('FAIL ' + label)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def read(name):
    return json.loads((root / name).read_bytes())

def rows(name):
    with (root / name).open(encoding='utf8', newline='') as stream:
        return list(csv.DictReader(stream, strict=True))

def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode()

def audit():
    actual = {}
    for path in root.rglob('*'):
        name = path.relative_to(root).as_posix()
        check(not path.is_symlink() and not privacy.search(name), 'path')
        if path.is_dir():
            continue
        check(path.is_file() and path.suffix in {'.csv','.md','.py','.json'}, 'file type')
        b = path.read_bytes()
        s = b.decode('utf8')
        check('\0' not in s and not b.startswith(b'PK\x03\x04'), name)
        for t in (s, html.unescape(unquote(s)).replace(chr(92), '/')):
            check(not privacy.search(t), 'privacy '+name)
        if path.suffix == '.py':
            ast.parse(s)
        if path.suffix == '.json':
            obj = json.loads(s)
            if isinstance(obj, dict):
                check(obj.get('new_calls',0)==0, name)
        actual[name] = {'bytes':len(b), 'sha256':digest(b)}
    m = read(manifest)
    check(encode(m)==(root/manifest).read_bytes(), 'manifest encoding')
    m['files'][manifest]['sha256'] = '0'*64
    m['files'][manifest]['sha256'] = digest(encode(m))
    actual[manifest]['sha256'] = m['files'][manifest]['sha256']
    check(len(actual)==83 and m['files']==actual and encode(m)==(root/manifest).read_bytes(), 'manifest')
    for study in ('p230','p231'):
        seal = read(study+'/integrity.json')
        check(seal['files']=={k.split('/',1)[1]:v['sha256'] for k,v in actual.items()
                              if k.startswith(study+'/') and k!=study+'/integrity.json'}, study)
    check(lock_hash==m['holdout_lock_sha256']==read('p230/precommit.json')['holdout_lock_sha256']
          ==read('p230/integrity.json')['holdout_lock_sha256'], 'lock evidence')
    sibling = root.parent/'p217_multidomain_corpus_wave2'
    if sibling.exists() or root.parent.name=='v40_icml5_upgrade':
        lock = sibling/'holdout_lock.json'
        check(not sibling.is_symlink() and not lock.is_symlink() and digest(lock.read_bytes())==lock_hash, 'live lock')
    blind = rows('p230/blind46_ledger.csv')
    check(len(blind)==len({r['sha256'] for r in blind})==46 and sum(int(r['applicable']) for r in blind)==27,'blind')
    for r in blind:
        check(r['automatic']==r['qualified']=='0' and
              actual['p230/blind/'+r['sha256']+'/diagnostics.json']['sha256']==r['diagnostics_sha256'],'diagnostics')
    audit_rows = rows('p230/p225_17_blank_row_leak_audit.csv')
    check(len(audit_rows)==17 and len({r['id'] for r in audit_rows})==14 and
          all(r['blank_row_formula_leak']=='0' for r in audit_rows),'blank audit')
    base = rows('p231/five_source_base_inventory.csv')
    check(len(base)==5 and [sum(int(r[k]) for r in base) for k in ('raw_usable','usable_after_strip')]==[255,989],'inventory')
    for key, val in read('p232/reuse_summary.json')['budgets'].items():
        check(val['Astra']+val['Gemini']==val['total'], key)
    proc = Path('/proc')
    check((proc/'self/cmdline').is_file(),'process visibility')
    for p in proc.glob('[0-9]*'):
        if int(p.name)==os.getpid():
            continue
        try:
            args = (p/'cmdline').read_bytes().split(b'\0')
            cwd = str((p/'cwd').resolve(strict=True))
        except OSError:
            continue
        exe = os.fsdecode(os.path.basename(args[0]))
        check(exe not in ('soffice','soffice.bin','libreoffice','oosplash'), 'Calc '+p.name)
        if re.match('python|agy|gemini|codex|pypy',exe):
            check(not any(re.search(r'(^|/)p23[0-3](?:_[^/ ]*)?(?:/|$)',s) for s in
                          [cwd]+[os.fsdecode(a) for a in args if b'\n' not in a]), 'worker '+p.name)
    print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')

if __name__=='__main__':
    audit()
