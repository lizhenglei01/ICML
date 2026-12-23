"""Scalar A1 subset used by the suite. No label, oracle or filename access."""
import re,random
A1=r"(?:(?:'[^']+'|[A-Za-z_]\w*)!)?\$?[A-Z]{1,3}\$?\d+"
REF=re.compile(r'(?<![\w.])('+A1+r')(?![\w.(])')
BOUND=re.compile(r'(?:(MIN|MAX)\(\s*('+A1+r')\s*,|('+A1+r')\s*([<>]=?))\s*(-?\d+(?:\.\d+)?)')
def refs(f):
 return [x.replace('$','') for x in REF.findall(f)]
def bounds(f):
 return [((a or b).replace('$',''),float(n),-1 if op=='MAX' or cmp.startswith('<') else 1) for op,a,b,cmp,n in BOUND.findall(f)]
def qualify(sh,r):
 return r.replace("'","") if '!' in r else sh+'!'+r
def walk(wb,target):
 seen=set()
 def visit(node):
  if node in seen:return
  seen.add(node)
  sh,c=node.split('!'); f=wb[sh][c].value
  yield sh,c,f
  if isinstance(f,str) and f.startswith('='):
   for r in refs(f):yield from visit(qualify(sh,r))
 return list(visit(target))
def trace(wb,target):
 return [c for sh,c,f in walk(wb,target) if sh=='Inputs' and type(f) in (float,int)]
def select(wb,target,k,graph,boundary,seed=1):
 pool=[c.coordinate for c in wb['Inputs']['B'] if type(c.value) in (float,int)]
 order=trace(wb,target) if graph else random.Random(seed).sample(pool,len(pool))
 hints={}
 if boundary:
  nodes=walk(wb,target) if graph else [(ws.title,c.coordinate,c.value) for ws in wb for row in ws for c in row]
  for sh,c,f in nodes:
   if not isinstance(f,str):continue
   for ref,n,d in bounds(f):
    for x in (trace(wb,qualify(sh,ref)) if graph else pool): hints.setdefault(x,n+d)
  if graph:order.sort(key=lambda x:x not in hints)
 order+= [x for x in pool if x not in order]
 out=[]
 for j,x in enumerate(order[:k]):
  v=wb['Inputs'][x].value; t=hints.get(x,v+(-10 if j%2 else 10))
  if t==v:t+=10
  out.append(dict(cell=x,old=v,to=t))
 assert len(out)==k
 return out
def M3_A3_graph_and_boundary(wb,target,budget_k,seed=1):
 return select(wb,target,budget_k,True,True,seed)
