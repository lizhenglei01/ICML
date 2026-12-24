"""Two ordered numeric dependency leaves. No candidate or reference values."""
import random,math
SEED=3212027
DOMAINS={'real':'finite signed real','positive':'finite >0','integer':'signed integer','count':'integer >=1','percent':'[0,1]'}
def legal(v,d):
 return math.isfinite(v) and {'real':True,'positive':v>0,'integer':int(v)==v,'count':int(v)==v and v>=1,'percent':0<=v<=1}[d]
def select(base,domains,k):
 if len(base)!=2 or len(domains)!=2 or k not in (4,6) or not all(legal(x,d) for x,d in zip(base,domains)):raise ValueError('unsupported dependency/domain')
 rng=random.Random(SEED)
 # low marginal, joint expansion, signed reversal, opposite extremes
 rows=[]
 for tags in ['L_','_L','HH','NN','UH','HU']:
  q=[]
  for x,d,t in zip(base,domains,tags):
   if t=='_':q.append(x);continue
   for _ in range(100):
    z=rng.random();s=max(1,abs(x))
    v={'L':(.21+.2*z)*s,'H':(3.3+1.5*z)*s,'N':-(.65+.75*z)*s,'U':(.025+.1*z)*s}[t]
    if d=='percent':v={'L':.2+.2*z,'H':.8+.2*z,'N':.01+.1*z,'U':.5+.2*z}[t]
    if d in ('positive','count') and t=='N':v=s*(.5+.35*z)
    if d in ('integer','count'):
     v=round(v)
     if d=='count':v=max(1,v)
     if v==x:v+=1 if v>=0 else -1
    if v!=x and legal(v,d):break
   else:raise ValueError('no valid change')
   q.append(v)
  while q in rows:
   j=next((j for j,d in enumerate(domains) if d in ('integer','count')),None)
   if j is None:raise ValueError('duplicate')
   q[j]+=1
   if q[j]==base[j]:q[j]+=1
  rows.append(q)
 return rows[:k]
