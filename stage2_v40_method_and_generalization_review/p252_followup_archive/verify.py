from pathlib import Path
import csv
from collections import Counter

def read(name):
    with (Path(__file__).parent / (name + '.csv')).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))

a,b,r,t=map(read,['p249/ledger','p250/ledger','p250/realism_audit','p250/top12'])
for rows,n in [(a,106),(b,156),(r,66),(t,9)]:
    assert len(rows)==len({x['book'] for x in rows})==n
assert all(x['new_calls']=='0' for x in a+b)
for rows,versions,counts in [(a,['v11.5','v11.6'],[17,18]),(b,['v11.4','v11.5'],[53,50])]:
    assert [sum(x[v+'_status']=='PASS' for x in rows) for v in versions]==counts
assert [sum(x[v+'_pure']=='1' for x in a) for v in ['v11.5','v11.6']]==[3,10]
assert sum(x['operator']!='stale' for x in r)==13
assert {x['book'] for x in t if x['score_5']=='5'}=={x['book'] for x in r if x['eligible']=='1'}
old=read('../p248_overnight_master_archive/slots')
new=read('p251/slots')
for rows,totals,shared in [(old,[3,3,3],[3,2,2]),(new,[3,5,5],[3,4,4])]:
    assert len(rows)==len({(x['case'],x['arm'],x['backend']) for x in rows})==18
    assert Counter((x['arm'],x['backend']) for x in rows)=={(u,m):3 for u in ['U0','U1','U2'] for m in ['codex','agy']}
    for cases,expected in [(None,totals),({'5abb3','9b908'},shared)]:
        assert [sum(x['arm']==u and x['dynamic']=='pass' and (cases is None or x['case'] in cases) for x in rows) for u in ['U0','U1','U2']]==expected
print('PASS P249-P251')
