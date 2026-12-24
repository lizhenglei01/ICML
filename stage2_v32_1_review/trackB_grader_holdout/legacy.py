from probe_selector_v321 import legal
def legacy(base,domains,k,extra=()):
 # Dual prepends candidate-only leaves. Two-leaf suite has none.
 assert not extra
 a,b=base
 rows=[]
 for j,x in enumerate(base):
  for sign in [-1,1]:
   v=x+sign
   if domains[j]=='percent':v=x+.01*sign
   if not legal(v,domains[j]):v=x/2 if domains[j]=='positive' else x+2
   q=list(base);q[j]=v;rows.append(q)
 for pair in [(-a-.25,rows[3][1]),(4*a,b)]:
  q=list(pair)
  if domains[0] in ('integer','count'):q[0]=round(q[0])
  if not legal(q[0],domains[0]):q[0]=(.95 if pair[1]==b else .05) if domains[0]=='percent' else max(1,round(a/2)) if domains[0]=='count' else a/2
  rows.append(q)
 assert all(legal(v,d) for q in rows for v,d in zip(q,domains)) and len(set(map(tuple,rows+[list(base)])))==7
 return rows[:k]
