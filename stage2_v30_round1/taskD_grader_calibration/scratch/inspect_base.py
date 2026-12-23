from calc import *
import json
with office() as d:
 for r in json.load(open('suite.json')):
  with book(d,r['file'],r['sheet']) as (doc,c):
   cell=c(r['target']);v=val(cell)
   if r['kind']=='gold_exact':base=v;print(r['master'],base,flush=True)
   if v!=base:print('diff',r['kind'],v,cell.Formula,flush=True)
