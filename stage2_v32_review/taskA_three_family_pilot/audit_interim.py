from check import *
from collections import Counter
hits=[]
for p in A.rglob('*'):
 if p.is_file() and secret(p.read_bytes()):hits.append(str(p.relative_to(A)))
print('credential matches',hits)
rows=get('unified_slots.json')
for t in sorted({r['system'] for r in rows}):
 print(t,Counter((r['r_count'],r['dual_count'],r['dual_status']) for r in rows if r['system']==t))
