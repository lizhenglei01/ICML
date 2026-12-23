import csv,json,hashlib,zipfile,collections,sys
from pathlib import Path
base=Path(__file__).resolve().parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else base
def read(p):return list(map(json.loads,p.open()))
history=read(base/'historical_exclusions.jsonl')
old={a['sha256'] for a in history if a.get('sha256')}
blocked=set((base/'historical_companies.txt').read_text().lower().splitlines())
reg=read(out/'source_registry.jsonl')
rej=read(out/'rejected_candidates.jsonl')
raw=out/'sealed_raw_workbooks'
assert len(reg)==len(list(raw.iterdir()))
for key in ['company_or_org','sha256','layout_digest','template_cluster_hint','source_id','url']:
 assert len(set(r[key] for r in reg))==len(reg)
assert list(csv.DictReader((out/'source_registry.csv').open()))==[{k:str(v) for k,v in r.items()} for r in reg]
styles=collections.defaultdict(list)
def inspect(p,label):
 with zipfile.ZipFile(p) as z:
  if 'xl/styles.xml' in z.namelist():styles[hashlib.sha256(z.read('xl/styles.xml')).hexdigest()].append(label)
for a in history:
 if not a.get('manifest') and 'raw_verified' in a['source']:inspect(base.parent/a['source'],a['source'])
for r in reg:
 p=raw/r['filename']
 assert r['sha256'] not in old and r['company_or_org'].lower() not in blocked
 assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'] and not p.stat().st_mode&0o222
 assert r['byte_size']==p.stat().st_size and r['http_status']==200 and r['openable_openpyxl'] and r['formula_cell_count']>=10 and not r['has_vba_or_extlink']
 inspect(p,r['source_id'])
print('style matches', [v for v in styles.values() if len(v)>1 and any(s.startswith('src_') for s in v)])
s=json.loads((base/'candidate_sources.json').read_text())
assert sum(len(a['paths']) or 1 for a in s)==len(reg)+len(rej)
print(len(s),len(reg),len(rej),len(old),sum(a['byte_size'] for a in reg),min(a['formula_cell_count'] for a in reg),max(a['formula_cell_count'] for a in reg))
print(collections.Counter(a['exclude_reason'] for a in rej),collections.Counter(a['license_or_terms'] for a in reg))
print(collections.Counter(a['http_status'] for a in rej))
