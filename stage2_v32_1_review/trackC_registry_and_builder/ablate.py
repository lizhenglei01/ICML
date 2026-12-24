from base import *
import sweep as e
sys.path.insert(0,str(D/'v31_3_taskH_builder_ablation'))
import shared_control as sc
import random,tempfile,copy
class Engine(e.CachedEngine):
 def __init__(self):
  super().__init__();self.log=[]
 def run(self,bs,fresh=False):
  self.log.extend(map(e.sha,bs))
  if fresh:return [super(Engine,self).run([b],True)[0] for b in bs]
  return super().run(bs)
sc.Engine=Engine
results=[]
cache={}
for book,hsh in e.EXPECTED.items():
 raw=(e.DEV/(book+'.xlsx')).read_bytes()
 assert e.sha(raw)==hsh
 h=e.patch(raw,{},True);eng=Engine()
 v,v2=eng.run([raw,raw],True);assert v==v2
 base=eng.run([h])[0]
 drift={k:1 for k in base.keys()|v.keys() if base.get(k)!=v.get(k)}
 w=e.read(raw)
 g,a,pool,rej=e.static(w,h,base,drift)
 eligible={m['target']:m for m in pool}
 for seed in (731,732,733):
  stats={}
  seq=sc.static(g,base,set(drift),random.Random(seed),stats)[:8]
  assert seq and not any("unsupported operand" in v for v in stats["static_rejections"])
  for method in ['M2+','M3']:
   folder=P/'ablation'/f'{book}_{seed}_{method}'
   folder.mkdir(parents=True,exist_ok=True)
   r=dict(book=book,seed=seed,method=method,canonical_sha256=hsh,sequence=[m['target'] for m in seq],budget=8,attempts=[],**stats)
   for original in seq:
    k=original['target'];att=dict(target=k,operator=original['operator']);r['attempts'].append(att)
    if k not in original['scope'][1:-1]:att['reject']='endpoint';continue
    if (book,method,k,original['fault']) in cache:
     old=cache[book,method,k,original['fault']]
     r.update({x:old[x] for x in ('files','score','shared','folder') if x in old},reused=True)
     break
    if method=='M2+':
     u=e.patch(h,{k:original['fault']})
     files=dict(H=h,U=u,K=u,C=e.patch(h,{k:None}))
    else:
     if k not in eligible:att['reject']='M3 static filter';continue
     m=copy.deepcopy(eligible[k])
     try:states,star=e.generate(m,g,h,base,eng,a)
     except ValueError as ex:att['reject']=str(ex);continue
     files={prefix+t:z[0] for prefix,s in [('',states),('A',star)] for t,z in s.items()}
    r['files']={t:e.sha(b) for t,b in files.items()}
    for t,b in files.items():(folder/(t+'.xlsx')).write_bytes(b)
    break
   if 'score' not in r:
    r['folder']=folder.name
    if method=='M2+':r['shared']=sc.control(folder,r)
    r['score']=e.judge.score(folder)
    if r.get('files'):cache[book,method,k,original['fault']]=r
   results.append(r);dump('private/ablation.json',results)
   print(book,seed,method,r['score']['valid'],r['score']['joint'],r['score'].get('error'),flush=True)
