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
require(len(actual) == 57, 'inventory')
require((root / manifest).read_text() == ''.join(
    f'{actual[n]}  {n}\n' for n in sorted(actual)), 'manifest')

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

a,b,c,d = [next(root.glob(f'p{i}_*')) for i in range(178,182)]
for runner in (b/'run_p179_live.py', c/'run_deepseek_3level.py'):
    first = ast.parse(runner.read_text()).body[0]
    require(isinstance(first, ast.Raise) and first.exc.func.id == 'SystemExit', runner.name)
m = read(a/'manifest.json')
require(set(m['beacons']) == {'V01','B4_020','B5_027'}, 'beacons')
for k,v in m['beacons'].items():
    require((v['changed_cells'], v['formula_edits'], v['numeric_edits']) == (1,0,0), k)
require('B7_018' in (a/'p178_report.md').read_text(), 'negative control')
scores = read(b/'scores.json')
with (b/'p179_slots.csv').open(newline='') as f:
    rows = list(csv.DictReader(f))
table = {r['slot']:r for r in rows}
require(len(scores)==len(rows)==len(table)==len(list(b.glob('records/*/record.json')))==20,'slots')
matrix = {}
limited = set()
for s in scores:
    key = s['slot']
    r = read(b/'records'/key/'record.json')
    for field in ['task','version','model','attempts','status']:
        require(r[field]==s[field] and str(s[field])==table[key][field], key)
    for field in ['target_4env_pass','whole_book_ok','outside_edits']:
        require(table[key][field] == ('' if s[field] is None else str(s[field])),key)
    require(r['attempts']==1,key)
    if key.startswith('Gemini_'):
        require(r['status']=='rate_limited' and not r.get('output_sha'),key)
        limited.add((s['task'],s['version']))
    else:
        require(r['status']=='submitted' and r['output_sha'],key)
        matrix[s['task'],s['version']] = (s['target_4env_pass'],s['whole_book_ok'],s['outside_edits'])
v0,v1,v2='V0_Hidden','V1_Math','V2_Symptom'
require(limited=={(k,v) for k in ['E16','E17'] for v in (v0,v1,v2)},'limited')
for k,count in [('V01',2),('B4_020',0),('B5_027',120)]:
    require(matrix[k,'V0_Beacon']==(1,int(count==0),count),k)
for k in ['B4_017','E14','B10_008','E16','E17','E19']:
    require(matrix[k,v0][0]==int(k[0]=='B' or k=='E14'),k)
for k,count in [('E16',2),('E17',0)]:
    require(matrix[k,v1][0]==0 and matrix[k,v2]==(1,int(count==0),count),k)
require(matrix['E19',v2][0]==0,'E19')
e=read(c/'evidence.json')
require(e['replicas']==2 and len(e['probes'])==9,'H0')
for k, probes in e['probes'].items():
    require({n:(p['h0_zero_edit_pass'],p['h0_functional_4env_pass']) for n,p in probes.items()}
            ==dict(original=(1,1),equivalent=(0,1),G=(0,0),numeric=(0,0)),k)
require(len(e['dry_run'])==12 and all(x['attempts']==x['new_calls']==0 for x in e['dry_run']),'preflight')
results=read(d/'p181_results.json')
for obj in [m,read(a/'evidence.json'),read(c/'manifest.json'),e,results]:
    require(obj['new_calls']==0,'offline')
r,h=results['regression'],results['holdout']
require(r['workbooks']==r['recall']['found']==6 and len(r['packages'])==3 and
        {p['id'] for p in r['packages']}=={'B4_020','B10_008','B5_027'},'replay')
inputs=read(d/'holdout_25_manifest.json')['inputs']
require(len(inputs)==h['workbooks']==25 and all(x['path']=='inputs/'+x['sha256'] for x in inputs),'inputs')
require([(x['id'],x['sha256']) for x in inputs]==[(x['id'],x['sha256']) for x in h['cases']],'holdout')
require(sum(x['passed'] for x in h['cases'])==h['passed']==8 and
        sum(x['passed']>0 for x in h['cases'])==h['passed_workbooks']==5 and
        not h['packages'] and h['solved']==0,'blind test')
jobs = {b'run_p179_live.py', b'run_deepseek_3level.py', b'score_p179.py', b'score_h0.py',
        b'build_p178.py', b'build_p180.py', b'run_p181_eval.py', b'lo_grid179.py', b'auto_stealth_3l.py', b'lo_grid.py'}
proc = Path(os.sep) / 'proc'
require(proc.is_dir(), 'process visibility')
for entry in proc.glob('[0-9]*'):
    try:
        args = (entry / 'cmdline').read_bytes().split(b'\0')
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
    for arg in args:
        require(os.path.basename(arg) not in jobs and not (
            b'UserInstallation' in arg and re.search(rb'(?:p17[89]|p18[01]|stealth)-lo-', arg)), 'residual job ' + entry.name)
print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
