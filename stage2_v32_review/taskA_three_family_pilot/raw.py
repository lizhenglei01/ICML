from common import *
from batch import warm
e=Engine()
jobs=[]
for kp in sorted(F.glob('private/*/*/key.json')):
 m=get(kp)
 for arm in 'HU':
  b=(F/m['files'][arm]['folder']/'input.xlsx').read_bytes()
  jobs.extend([b]+[patch(b,p) for p in m['probes']])
warm(e,jobs)
save('pair_lo.json',e.log)
for kp in sorted(F.glob('private/*/*/key.json')):
 m=get(kp)
 for arm in 'HU':
  b=(F/m['files'][arm]['folder']/'input.xlsx').read_bytes()
  ks=list(dict.fromkeys([next(iter(p)) for p in m['probes']]))+[m['target']]+m['downstream']
  rows=e.run([b]+[patch(b,p) for p in m['probes']],fresh=False)
  save(m['family']+m['source']+arm+'.json',[{k:r[k] for k in ks} for r in rows])
