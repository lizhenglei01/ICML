from audit import *
def result(base,h):return f.read(base/'full'/(h+'.json'))
def ratio(a,b):return f'{a}/{b}（{a/b:.2%}）' if b else '—'
def evaluate():
 rows=[];tests=[];partials=[];cells=[];union={};summary=[]
 for h,x in short.items():
  a,b=result(old,h),result(D,h)
  assert a['sha']==b['sha']==h and a['new_calls']==b['new_calls']==0
  row=dict(sha256=h,source=x['source'],business=x['business'],new_calls=0,reason=(b.get('exception','').splitlines() or [b['status']])[-1],partial_candidates=len(b.get('partial',[])),trials=js(b.get('trials',{})),seconds=b['seconds'])
  for ver,z in [('v11.4',a),('v11.5',b)]:
   m=stats(z);row.update({ver+'_'+k:v for k,v in m.items()})
   if m['status']=='PASS':
    for k,form in z['result']['bad'].items():
     ev=dict(sha256=h,version=ver,target=k,fault=form,neutral=int(gd.syntax_leak(form)),redundant=int(redundant(form)))
     for tier,c in zip(['U0','U1','U2','private'],z['checks']):ev[tier+'_gold'],ev[tier+'_bad']=c['targets'][k]
     cells.append(ev)
  rows.append(row)
  if b['status']=='PASS':union[h]=b
 assert sum(r['v11.4_status']=='PASS' for r in rows)==53
 write('ledger',rows);write('cells',cells)
 for source in ['ALL']+sorted(set(x['source'] for x in rows)):
  sample=[x for x in rows if source in ('ALL',x['source'])]
  for ver in ['v11.4','v11.5']:
   pp=[stats(result(old if ver=='v11.4' else D,x['sha256'])) for x in sample if x[ver+'_status']=='PASS']
   multi=[x for x in pp if x['targets']>1];ops=Counter(x['operator'] for x in pp)
   summary.append(dict(source=source,version=ver,passed=ratio(len(pp),len(sample)),neutral_free=ratio(sum(x['syntax_clean'] for x in pp),len(pp)),strict_clean=ratio(sum(x['strict_clean'] for x in pp),len(pp)),multi_full=ratio(sum(x['full'] for x in multi),len(multi)),U1=ratio(sum(x['U1'] for x in pp),sum(x['targets'] for x in pp)),U2=ratio(sum(x['U2'] for x in pp),sum(x['targets'] for x in pp)),algebra=len(pp)-ops['stale'],types=len(set(ops)-{'stale'}),ops=js(ops)))
 write('summary',summary)
 new=set(union)
 for h in previous:
  z=result(E,h)
  if h in union:assert z['result']['bad']==union[h]['result']['bad'] and z['result']['vectors']==union[h]['result']['vectors']
  else:union[h]=z
 reviews=[]
 for h,z in union.items():
  base=D if h in new else E
  b=f.read(base/'basis'/(h+'.json'));assert b['stable'] and len(set(b['hashes']))==1 and len(set(z['pids']))>=2
  checks=z['checks'];assert len(checks)==4 and checks[0]['gold']==checks[0]['fault'] and all(c['gold']!=c['fault'] for c in checks[1:])
  assert 0<checks[1]['relative']<.3<=checks[2]['relative'] and checks[2]['abs']>checks[1]['abs']
  for i,c in enumerate(checks[:3]):
   assert set(c['tests'])==set('repair equivalent literal constant_formula wrong current_only extra input_edit unchanged'.split())
   for k,actual in c['tests'].items():
    expect='PASS' if k in ['repair','equivalent'] else 'FAIL'
    assert actual==expect
    tests.append(dict(sha256=h,evidence='shortlist' if h in new else 'P247',tier='U'+str(i),case=k,expected=expect,actual=actual,match=1))
  if len(z['result']['bad'])>1:
   p=f.read(D/'partial'/(h+'.json')) if h in new else [x for x in f.rows(E/'partial_tests.csv') if x['sha256']==h]
   assert len(p)==6;partials.extend(p)
  r=f.read(D/'reviews'/(h+'.json'));assert r['full'] and r['syntax_clean'] and json.loads(r['fault'])==z['result']['bad'];r['partial_accept']=sum(t['actual']=='PASS' for t in p) if len(z['result']['bad'])>1 else 0
  if r['partial_accept']:
   r['score_5']-=int('shortcut' not in r['failed']);r['eligible']=0;r['failed']=(r['failed']+'|partial_repair').strip('|')
  r['business_label']=short.get(h,{}).get('business') or r['meaning']
  reviews.append(r)
 write('tests',tests);write('partial_tests',partials);write('realism_audit',reviews)
 print(len(new),len(union),len(tests),len(partials),summary[:2],Counter(r['v11.5_status'] for r in rows))
 return rows,summary,reviews,partials
if __name__=='__main__':
 collect();evaluate()
