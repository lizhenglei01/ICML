from pathlib import Path
import csv,json,collections,hashlib
D=Path(__file__).resolve().parent
def path(s):return next(D.parent.glob('p'+s[:3]+'*'+s[3:]))
def read(s):return list(csv.DictReader(path(s).open(encoding='utf-8-sig')))
def write(name,data):
 with (D/name).open('w',newline='') as f:
  w=csv.DictWriter(f,list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def ids(data,col=None,val='1'):return {x['sha256'] for x in data if not col or x[col]==val}
p=read('237/books.csv');s=read('241/split.csv');b=read('243/ledger.csv');i=read('241/v11_4*/unified_dev_inventory.csv')
dev=ids(s,'split','dev');blind=ids(b)
assert len(p)==3303 and len(dev)==2814 and len(blind)==424 and dev.isdisjoint(blind) and dev|blind==ids(s)
assert not {x['family_key'] for x in s if x['sha256'] in dev}&{x['family_key'] for x in b}
o=ids(p,'ordinary_strict_historical','yes');r=ids(read('238/ledger.csv'),'ordinary_accepted');h=ids(p,'difficulty_strict_v10','yes')
v=ids(i,'v10');a=ids(i,'v11_4');u=ids(b,'ordinary_pass');t=ids(b,'hard_pass')
print([len(z) for z in (o,r,h,v,a,u,t)],len((o|r)-dev),len(o&r))
assert h<=v and v|a==ids(i)<=dev and t<=u and len(a|t)==93 and len(ids(i)|t)==110
groups=dict(development=dev,ordinary_history=o,ordinary_posthoc=r,ordinary_union=o|r,hard_history=h,v10=v,v114=a,merged=v|a,blind=blind,stable=ids(b,'stable'),ordinary=u,hard=t)
rows=[]
for src in ['EUSES','Enron','GitHub','SB2V','WTM','ALL']:
 z={x['sha256'] for x in s if src in (x['source'],'ALL')}
 rows.append(dict(source=src,**{k:len(z&g) for k,g in groups.items()}))
print(rows);write('coverage.csv',rows)
write('inventory.csv',[dict(book=hashlib.sha256(('archive29'+x['sha256']).encode()).hexdigest()[:16],source=x['source'],**{k:int(x['sha256'] in g) for k,g in groups.items()}) for x in s])
for n in [2,3,4,5]:
 l=read(f'240/v11_{n}*/ledger.csv');print(n,collections.Counter((x.get('cohort'),x['status' if n<4 else f'v11.{n}_status']) for x in l))
print('239',collections.Counter((x['pool'],x['role']) for x in read('239/slots.csv')))
for n,m in [(2,431),(3,517),(4,129),(5,459)]:
 l=read(f'242/unified_v{n}/'+('validation' if n<4 else 'live_pack_9x2')+'/tests.csv' if n<5 else '240/v11_5*/tests.csv')
 assert len(l)==m and all(x.get('ok',x.get('match')) in ('1','True') for x in l)
l=read('243/tests.csv');q=[x for x in l if x['sha256'] in u]
assert len(q)==4514 and all(x['ok']=='1' for x in q) and sum(x['ok']=='0' for x in l)==21
j=read('242/dynamic_grader/replay.csv')
assert [len(j),sum(x['result']=='pass' for x in j),sum(x['dynamic']=='pass' for x in j)]==[355,233,277]
assert all(x['dynamic']=='pass' for x in j if x['result']=='pass')
for name in ('budget','rates','arrays'):
 l=read('242/dynamic_grader/'+name+'.csv')
 if name=='arrays':assert [sum(int(x[k]) for x in l) for k in list(l[0])[1:]]==[324,0,7];l=[dict(index=n,**{k:v for k,v in x.items() if k!='id'}) for n,x in enumerate(l)]
 write(name+'.csv',l)
live=[]
for f in sorted(path('242/unified_v4/live_exam_redacted_v2').glob('*.json')):
 x=json.loads(f.read_text());assert x['exit_code']==0
 live.append({k:x[k] for k in ('case','arm','backend','dynamic','reason')})
assert len(set((x['case'],x['arm'],x['backend']) for x in live))==len(live)==18
print(collections.Counter((x['backend'],x['dynamic'],x['reason']) for x in live))
write('slots.csv',live)
reports=['237','238','239','240','241','241/v11_4*','242','242/dynamic_grader','243']+[f'240/v11_{n}_*' for n in (2,3,4,5)]+[f'242/unified_v{n}' for n in (2,3,4)]
files=[path(k+'/report.md') for k in reports]+[path('242/unified_v4/live_exam_report_v2.md'),path('216/p216_report.md'),path('219/p219_report.md'),path('226/p226_report.md')]
write('references.csv',[dict(report=str(f.relative_to(D.parent)),digest=hashlib.sha256(f.read_bytes()).hexdigest()) for f in files])
assert len(r-dev)==1 and not (o&r) and o<=dev and len(h)==14
l=read('226/ablation_40_slots.csv')
assert len(l)==40 and all(x['v4.1_output']==x['v4.2_output'] for x in l)
g=[dict(gate=v,**{k:sum(int(x[v+'_'+k]) for x in l if x['version'].startswith('V' if k in ('target','whole','outside') else 'H')) for k in ['target','whole','outside','zero','functional','false_cells']}) for v in ['OFF','v3','v4.1','v4.2']]
print(g);write('gates.csv',g)
for name,file in [('blind','243/table1.csv'),('regression','243/test_summary.csv'),('repair','240/v11_5*/summary.csv'),('shortlist','241/v11_4*/by_source.csv')]:write(name+'.csv',read(file))
