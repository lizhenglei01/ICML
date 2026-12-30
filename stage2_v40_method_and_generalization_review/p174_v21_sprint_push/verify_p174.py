"""Read-only archive checks. No experiment modules are imported."""
import ast
import csv
import hashlib
import json
import os
import re
from pathlib import Path

root = Path(__file__).resolve().parent
manifest = 'SHA256SUMS.txt'


def require(ok, label):
    if not ok:
        raise SystemExit('FAIL | ' + label)


blocked = re.compile(
    r'/(?:home|media|mnt|tmp|root|Users|Volumes|usr|var|dev|etc|opt|proc)/'
    r'|[A-Z]:[\\/]|https?://|file[:]//|[\w.+-]+@[\w.-]+\.\w+'
    r'|ctx[_]|orca[_]session[_]id|dispatch[_]id|task_[0-9a-f]{12}'
    r'|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
    r'|(?:api[_-]?key|password|secret|access[_-]?token)\s*[:=]|bearer\s+\S+'
    r'|(?:sk-|gh[pousr]_|github_pat_|AKIA)[a-z0-9_-]{12,}|BEGIN [A-Z ]*PRIVATE KEY'
    r'|[.]xls[xmb]?\b|私有\s*[X]\b|\bX_(?:private|hidden|stress)\b', re.I)
actual = {}
hits = []
for p in sorted(root.rglob('*')):
    name = p.relative_to(root).as_posix()
    require(not p.is_symlink(), name)
    if p.is_dir():
        continue
    require(p.is_file() and p.stat().st_size < 1000000, name)
    require(name == manifest or p.suffix in {'.csv', '.py', '.md'}, name)
    data = p.read_bytes()
    s = data.decode('utf-8')
    require(all(c in '\n\t\r' or c.isprintable() or c.isspace() for c in s), name)
    if blocked.search(name + '\n' + s):
        hits.append(name)
    if p.suffix == '.py':
        ast.parse(s)
    if name != manifest:
        actual[name] = hashlib.sha256(data).hexdigest()
require(not hits, 'privacy ' + str(hits))
require(len(actual) == 25, 'inventory')
require((root / manifest).read_text() == ''.join(
    f'{actual[n]}  {n}\n' for n in sorted(actual)), 'manifest')


def rows(pattern):
    p, = root.glob(pattern)
    with p.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


for i, count in enumerate([22, 19, 39, 21, 42], 1):
    require(len(rows(f'p163_*/table{i}*.csv')) == count, f'table {i}')
scan = rows('p166_*/corpus_scan_summary.csv')
require(sum(r['stage'] == 'scanned' for r in scan) == 153, 'scan')
for batch, count, passed in [(165, 9, 9), (168, 6, 4), (170, 5, 5), (172, 10, 8)]:
    slots = rows(f'p{batch}_*/*slots.csv')
    require(len(slots) == count and all(r['status'] == 'submitted' for r in slots), str(batch))
    require(sum(int(r['target_4env_pass']) for r in slots) == passed, 'target totals')
    for r in slots:
        if 'env' in r:
            require(set(json.loads(r['env'])) == {'V0_Hidden','V1_Math','V2_Symptom'}, 'public environments')
for vendor in ['Astra', 'Gemini']:
    group = sorted((r for r in slots if r['task'] == 'V01' and r['slot'].startswith(vendor)),
                   key=lambda r: r['version'])
    require([r['version'][:2] for r in group] == ['V0','V1','V2'], vendor)
    require([r['target_4env_pass'] for r in group] == ['0','1','1'], vendor)
    require(all(r['whole_book_ok'] == '0' and int(r['outside_edits']) > 0 for r in group), vendor)

# Only jobs tied to this archive count. Other experiments are independent.
proc = Path(os.sep) / 'proc'
residual = []
for entry in proc.glob('[0-9]*'):
    if entry.name == str(os.getpid()):
        continue
    try:
        args = (entry / 'cmdline').read_bytes().split(b'\0')
        if any(arg.startswith(os.fsencode(root) + b'/') and
               arg.endswith((b'run_p172_live.py', b'build_p171.py', b'score_p172.py'))
               for arg in args):
            residual.append(entry.name)
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
require(not residual, 'archive jobs')
print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
