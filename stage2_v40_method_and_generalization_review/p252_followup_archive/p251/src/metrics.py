from pathlib import Path
import json, csv
B=next(Path('..').glob('p242_*/unified_v4/live_exam_redacted_v2'))
T=['9b908','5abb3','28df3']
A=['U0','U1','U2']
M=['codex','agy']
def rows(folder):
 return {(x['case'],x['arm'],x['backend']):x for p in folder.glob('*.json') for x in [json.loads(p.read_text())]}
old=rows(B);new=rows(Path('redacted'))
def fmt(x):
 return {'pass':'过','fail':'挂','review':'复核'}.get(x.get('dynamic'),'待跑')
def series(r,t,m):
 return ' / '.join(fmt(r.get((t,a,m),{})) for a in A)
def counts(r,tasks,models):
 return ' → '.join(f"{sum(r[t,a,m]['dynamic']=='pass' for m in models for t in tasks if (t,a,m) in r)}/{sum((t,a,m) in r for m in models for t in tasks)}" for a in A)
if __name__=='__main__':
 for t in T:
  for m in M:
   print(t,m,series(old,t,m),series(new,t,m))
 for r,ts in [(old,['9b908','5abb3','cc558']),(new,T),(old,T[:2]),(new,T[:2])]:
  print([counts(r,ts,ms) for ms in [['codex'],['agy'],M]])
