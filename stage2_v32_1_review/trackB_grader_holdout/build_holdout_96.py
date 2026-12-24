from common import Path,Workbook,batch,save,sha,time
import random
dest=Path('frozen_holdout96_manifest.json')
assert not dest.exists() and Path('frozen_probe_policy.json').exists()
folder=Path('holdout_96');folder.mkdir(exist_ok=True)
items=[];jobs=[]
def design(f,a,b):
 if f==0:return 'fractional_lots',['real','positive'],'TRUNC(A2,1)-A2',[[a+.37,b],[a-.04,b]]
 if f==1:return 'fee_tick',['positive','real'],'ROUNDUP(B2*4,0)/4-B2',[[a,b+.11],[a,b-.31]]
 if f==2:return 'opposed_rebalance',['positive','positive'],f'IF((A2-{a})*(B2-{b})<0,2,0)',[[a+3,b-2],[a-2,b+3]]
 if f==3:return 'rebate_window',['positive','positive'],f'IF(AND(B2>{b+3},B2<{b+7}),-3,0)',[[a,b+5],[a,b+8]]
 if f==4:return 'pack_residue',['count','count'],f'IF(MOD(A2-{a},7)=3,4,0)',[[a+3,b],[a+4,b]]
 if f==5:return 'rate_band',['positive','percent'],'IF(AND(B2>=0.45,B2<=0.65),A2*0.02,0)',[[a,.53],[a,.7]]
 if f==6:return 'refund_sign',['real','real'],'IF(A2*B2<0,ABS(B2),0)',[[-a,b],[a,-b]]
 if f==7:return 'rate_precision',['percent','count'],'(TRUNC(A2,2)-A2)*B2',[[.127,b],[.781,b]]
structures=[('gross_sales','A2*B2','B2*A2','=C2*0.87'),('unit_cost','A2/(B2+100)','A2/(100+B2)','=C2*12'),('net_cash','A2-B2*1.08','-B2*1.08+A2','=C2/4')]
for f in range(8):
 for j,(name,gold,control,child) in enumerate(structures):
  for t in range(2):
   a,b=[(13+f+j,71+3*f+j),(127+f+j,9+f+j)][t]
   if f==5:b=[.16,.76][t]+.02*j
   if f==7:a=[.13,.87][t]+.01*j;a=round(a,2)
   family,domains,err,wit=design(f,a,b)
   for label,formula in [('FAIL',f'({gold})+({err})'),('PASS',control)]:
    items.append(dict(family=family,structure=name,config=t,base=[a,b],domains=domains,formula='='+formula,gold='='+gold,child=child,label=label,witness=wit))
random.Random(896234).shuffle(items)
for n,i in enumerate(items):
 i['id']=f'h{n:03}';p=folder/(i['id']+'.xlsx');w=Workbook();s=w.active;s.title='Fin'
 s.append(['driver','factor','target','child']);s.append([*i['base'],i['formula'],i['child']]);w.save(p)
 i.update(file=str(p),sha256=sha(p))
 jobs.extend((i,q) for q in [i['base']]+i['witness'])
meta,rows=batch(jobs)
for n,i in enumerate(items):
 e=rows[3*n:3*n+3];assert all(z['valid'] for z in e) and e[0]['match'] and all(z['match'] for z in e[1:])==(i['label']=='PASS'),(i,e)
 assert e[1]['match']==(i['label']=='PASS')
 i['verification']=e
save(dest,dict(time_ns=time.time_ns(),policy_hash=sha('frozen_probe_policy.json'),builder_hash=sha(__file__),meta=meta,items=items))
