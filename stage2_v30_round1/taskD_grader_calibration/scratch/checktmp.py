from calc import *
import json,glob
b=glob.glob('../v28_bl*/')[0]
with office() as d:
 for r in json.load(open(b+'private_manifest.json'))['records']:
  if r['cohort']=='core4_16slots' and r['carrier']=='cell' and r['status']=='PEND_NO':
   with book(d,b+'gold_references/'+r['blind_id'],r['sheet']) as (doc,c):
    print(r['company'],c(r['target']).Formula,val(c(r['target'])),[val(c(a)) for a,v in r['drivers']],flush=True)
