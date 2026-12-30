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
    r'|\b[A-Z]:[\\/]|file[:]//|[\w.+-]+@[\w.-]+\.\w+'
    r'|ctx[_]|orca[_]session[_]id|dispatch[_]id|task_[0-9a-f]{12}'
    r'|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
    r'|(?:api[_-]?key|password|secret|access[_-]?token)\s*[:=]|bearer\s+\S+'
    r'|(?:sk-|gh[pousr]_|github_pat_|AKIA)[a-z0-9_-]{12,}|BEGIN [A-Z ]*PRIVATE KEY'
    r"|\bl[z]l\b", re.I)
actual = {}
hits = []
for p in sorted(root.rglob('*')):
    name = p.relative_to(root).as_posix()
    require(not p.is_symlink(), name)
    if p.is_dir():
        continue
    require(p.is_file() and p.stat().st_size < 1000000, name)
    require(p.suffix.lower() != ".xlsx", name)
    require(name == manifest or p.suffix in {'.csv', '.py', '.md', '.json', '.txt'}, name)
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
require(len(actual) == 36, 'inventory')
require((root / manifest).read_text() == ''.join(
    f'{actual[n]}  {n}\n' for n in sorted(actual)), 'manifest')


p = root / 'p175_pure_branch_strip_nondebt'
q = root / 'p176_pure_branch_strip_live'
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


m, e = read(p / 'manifest.json'), read(p / 'evidence.json')
tasks = set(m['tasks'])
require(m['gate'] == e['gate'] == 'STRICT_NATIVE_STEALTH_V4', 'gate')
require(m['new_calls'] == e['new_calls'] == e['privacy_hits'] == e['residual_processes'] == 0, 'baseline')
require(len(tasks) == 5 and tasks == set(e['tasks']), 'freeze')
report = (p / 'p175_report.md').read_text()
for task, facts in e['tasks'].items():
    require(facts['pure_branch_strip'] == 1 and facts['sibling_boundary_templates'] ==
            facts['cross_sheet_scenario_twins'] == 0, task)
    require(f'|{task}|1|0|0|0|0|0|0|PASS|' in report, task)
    for v in e['reverse_order']:
        folder = 'private' if v == m['private'] else 'frozen_inputs'
        require(f'{folder}/{task}/{v}/input.xlsx' in m['sha256'], task)

scores = read(q / 'scores.json')
with (q / 'p176_slots.csv').open(encoding='utf-8', newline='') as f:
    rows = list(csv.DictReader(f))
require(len(rows) == len(scores) == len(list(q.glob('records/*/record.json'))) == 15, 'slots')
matrix = {}
for row, s in zip(rows, scores):
    slot = s['slot']
    require(row.keys() == s.keys(), slot)
    for k, value in s.items():
        parsed = json.loads(row[k]) if isinstance(value, (list, dict)) else row[k]
        require(parsed == (value if isinstance(value, (list, dict)) else str(value)), slot + '/' + k)
    rec = read(q / 'records' / slot / 'record.json')
    for k in ('model','task','version','status','attempts','elapsed_s','source_unchanged'):
        require(rec[k] == s[k], slot + '/' + k)
    task, v = s['task'], s['version']
    vendor = {'gpt-6.3-astra':'Astra', 'gemini-4-neon-high':'Gemini'}[s['model']]
    require(slot == f'{vendor}_{task}_{v}' and v in m['public'], slot)
    require(rec['input_sha'] == m['sha256'][f'frozen_inputs/{task}/{v}/input.xlsx'], slot)
    require(rec['attempts'] == 1 and rec['status'] == 'submitted' and rec['source_unchanged'], slot)
    env = s['env']
    require(set(env) == set(e['reverse_order']), slot)
    target = s['dynamic'] and all(z['target']['count'] == 0 for z in env.values())
    whole = target and s['structure_ok'] and s['input_clean'] and not s['outside_edits'] and all(
        z['whole']['count'] == 0 for z in env.values())
    require((int(target), int(whole)) == (s['target_4env_pass'], s['whole_book_ok']), slot)
    matrix[task,vendor,v] = f'{int(target)}/{int(whole)}'

report = (q / 'p176_report.md').read_text()
overview = (root / 'README_v22.md').read_text()
require(len(matrix) == 15 and '|合计|全部|15|15|12|7|4|' in report and '未重试' in report, 'summary')
for task in tasks:
    cells = [matrix.get((task, vendor, v), '—') for vendor in ('Astra','Gemini') for v in m['public']]
    require('|' + task + '|' + '|'.join(cells) + '|' in report, task)
for vendor, expected in [('Astra',[9,9,5,3]), ('Gemini',[6,3,2,1])]:
    group = [s for s in scores if s['slot'].startswith(vendor)]
    totals = [len(group)] + [sum(s[k] for s in group) for k in ('input_clean','target_4env_pass','whole_book_ok')]
    n, clean, targets, books = totals
    require(totals == expected and f'|{vendor}|{n}|{n}|{clean}|{targets}|{books}|' in overview, vendor)

# Inspect visible experiment jobs only. No historical code is imported.
jobs = {b'run_p176_live.py', b'build_p175.py', b'score_p176.py', b'lo_grid176.py'}
proc = Path(os.sep) / 'proc'
require(proc.is_dir(), 'process visibility')
for entry in proc.glob('[0-9]*'):
    try:
        args = (entry / 'cmdline').read_bytes().split(b'\0')
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
    for arg in args:
        require(os.path.basename(arg) not in jobs and not (
            b'UserInstallation' in arg and re.search(rb'p17[56]-lo-', arg)), 'residual job ' + entry.name)
print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
