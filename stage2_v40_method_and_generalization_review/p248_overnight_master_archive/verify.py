import csv,collections
from pathlib import Path
def read(n):
 return list(csv.DictReader(Path(__file__).with_name(n+'.csv').open(encoding='utf-8')))
i=read('inventory')
assert len(i)==len({x['book'] for x in i})==3238
for row in read('coverage'):
 for k,v in list(row.items())[1:]:
  assert int(v)==sum(int(x[k]) for x in i if row['source'] in ('ALL',x['source']))
for x in i:
 assert int(x['development'])+int(x['blind'])==1 and x['hard']<=x['ordinary']<=x['blind']
 assert max(x['v10'],x['v114'])==x['merged']<=x['development']
assert sum(int(x['merged'])+int(x['hard']) for x in i)==110
assert sum(int(x['v114'])+int(x['hard']) for x in i)==93
live=read('slots')
assert len(live)==len({(x['case'],x['arm'],x['backend']) for x in live})==18
assert collections.Counter((x['backend'],x['arm']) for x in live if x['dynamic']=='pass')=={(b,a):n for b,n in [('agy',1),('codex',2)] for a in ['U0','U1','U2']}
assert {x['scenario']:int(x['needed']) for x in read('budget') if x['model']=='both' and x['scenario'] in ('hold4','replace4')}=={'hold4':361,'replace4':393}
assert sum(int(x['correct']) for x in read('regression') if x['issued']=='1')==4514
print('PASS 3238 records, 93 automatic, 110 combined, 18 slots, budgets and regression')
