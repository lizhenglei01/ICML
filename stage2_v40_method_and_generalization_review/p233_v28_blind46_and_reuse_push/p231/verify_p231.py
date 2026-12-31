"""Read-only verification of the sealed inventory and its internal counts."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import csv
import json
import re

root = Path(__file__).resolve().parent
def read(name):
    return (root / name).read_bytes()

def rows(name):
    with (root / (name + '.csv')).open(encoding='utf8', newline='') as stream:
        return list(csv.DictReader(stream))

def digest(data):
    return sha256(data).hexdigest()

if not __debug__:
    raise SystemExit('Assertions required')
manifest = json.loads(read('integrity.json'))
seal = manifest.pop('seal')
assert seal == digest(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())
assert set(manifest['files']) | {'integrity.json'} == {p.name for p in root.iterdir()}
pattern = re.compile(rb'[\w.+-]+@[\w.-]+\.[a-z]{2,}|/(?:home|media)/|file:\x2f{3}|[a-z]:[\\/]+users|(?:api[_-]?key|password|access_token|secret|bearer)\s*[:= ]\s*[\w-]{8,}|sk-[a-z0-9_-]{24,}', re.I)
for path in root.iterdir():
    assert path.is_file() and not path.is_symlink()
    data = read(path.name)
    assert not pattern.search(data) and bytes((108,122,108)) not in data.lower(), path.name
    if path.name != 'integrity.json':
        assert digest(data) == manifest['files'][path.name], path.name

summary = json.loads(read('inventory_summary.json'))
assert summary['new_calls'] == manifest['new_calls'] == 0
index = rows('source_index')
evidence = rows('calc_evidence')
assert len(index) == 7119 and len(evidence) == 1178
key = lambda r: tuple(r[k] for k in ('source','id','sha256','signature','license'))
assert Counter(map(key,evidence)) == Counter(key(r) for r in index if r['tested']=='1')
for col in ('sha256','signature'):
    assert len({r[col] for r in evidence}) == len(evidence)
types = ('SUM','REF','ARITH','COND')
for row in evidence:
    assert row['calc'] in ('numeric','no_numeric','errors')
    probes = [row[k] for k in types if row[k]]
    assert all(re.fullmatch(r'(?:\d+\|){3}[a-f0-9]{64}', p) for p in probes)
    assert int(row['usable']) == (bool(probes) and row['additional_flag']=='0' and row['calc']=='numeric')
base = rows('five_source_base_inventory')
assert len(base) == len(summary['base']) == 5
seen = set()
for line, b in zip(base, summary['base']):
    assert line == {k:str(v) for k,v in b.items()}
    ix = [r for r in index if r['source']==b['source']]
    signatures = {r['signature'] for r in ix if r['signature']}
    assert len(ix)==b['positions'] and len({r['sha256'] for r in ix})==b['unique_sha']
    assert len(signatures)==b['signatures'] and len(signatures-seen)==b['independent']
    assert sum(not r['signature'] for r in ix)==b['no_formula_positions']
    tested = [r for r in evidence if r['source']==b['source']]
    assert len(tested)==b['calc_tested'] and all(r['signature'] in signatures-seen for r in tested)
    seen.update(signatures)
    clean = [r for r in tested if r['additional_flag']=='0']
    assert sum(r['calc']=='numeric' for r in clean)==b['numeric']
    for prefix in ('','raw_'):
        group = [r for r in clean if not prefix or r['absPath']=='0']
        assert len(group)==b['raw_static' if prefix else 'static_clean_after_strip']
        assert sum(r['calc']!='errors' for r in group)==b[prefix+'zero_error']
        good = [r for r in group if r['usable']=='1']
        assert len(good)==b['raw_usable' if prefix else 'usable_after_strip']
        for k in types:
            assert sum(bool(r[k]) for r in good)==b[prefix+k]
        if not prefix:
            assert sum(r['license'] in ('MIT','Apache-2.0','BSD-3-Clause') for r in good)==b['explicit_license']
tier = rows('stealth_tier2_inventory')
assert len(tier)==27
for pool,label in [('main','main'),('ablation','mixed'),('legacy','early')]:
    group = [r for r in tier if r['pool']==pool]
    assert len(group)==summary[label]['packages']
    assert len({r['book_sha'] for r in group})==summary[label]['books']
main = [r for r in tier if r['pool']=='main']
assert len({(r['book_sha'],r['block']) for r in main})==17
for r in main:
    assert r['freeze']=='P225' and r['blank']=='P230_pass' and re.fullmatch('[a-f0-9]{64}',r['dual'])
    for col,n in [('input_sha',3),('task_sha',3),('gold_sha',4)]:
        hashes = r[col].split('|')
        assert len(hashes)==n and all(re.fullmatch('[a-f0-9]{64}', h) for h in hashes)
for col,tag in [('tier','Tier_0'),('tier','Tier_1'),('V0','default'),('V0','counterfactual')]:
    assert sum(r[col].startswith(tag) for r in main)==summary['main'][tag]
ledger = rows('historical_reuse_and_budget')
assert all(int(r['planned'])==int(r['valid'])+int(r['missing']) and r['base_credit']=='0' for r in ledger)
credits = Counter(r['model'] for r in ledger if r['view']=='live' and r['tier2_credit']=='1')
assert credits==summary['credits']=={'Astra':3,'Gemini':2}
budget = [r for r in ledger if r['view']=='budget']
assert len(budget)==len(summary['budgets'])==8
for row,b in zip(budget,summary['budgets']):
    assert b['base']==50*b['base_states'] and b['advanced']==3*b['packages']-credits[b['model']]
    assert b['base']+b['advanced']==b['total']==int(row['new_slots'])==int(row['missing'])
for path in Path('/proc').glob('[0-9]*/comm'):
    try:
        name = path.read_text().strip()
        assert name not in ('soffice.bin','oosplash')
        if name.startswith('python') and (path.parent/'cwd').resolve()==root:
            args = (path.parent/'cmdline').read_bytes().split(b'\0')
            assert not any(a.split(b'/')[-1] in (b'calc.py',b'probe.py') for a in args)
    except (OSError,UnicodeError):
        continue
print('ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0')
