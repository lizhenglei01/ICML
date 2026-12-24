from pathlib import Path
import sys,json,hashlib,csv,random
O=Path.cwd();D=O.parents[1];T=D/'v32_1_remediation/trackC_registry_and_builder'
sys.path.insert(0,str(T))
import sweep as e,check_xml as xml
sys.path.insert(0,str(D/'v31_3_taskH_builder_ablation'))
import shared_control as sc
P=O/'private';f=P/'ablation/dev_03_731_M2+'
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);e.save_json(p,x)
h,u=[(f/(a+'.xlsx')).read_bytes() for a in 'HU']
g=e.Graph(e.read(h));eng=e.CachedEngine()
base=eng.run([h])[0]
stats={};seq=sc.static(g,base,set(),random.Random(731),stats)
save(P/'ordered.json',seq)
r=next(v for v in seq[:8] if v['target'] in v['scope'][1:-1])
k=r['target'];m=sc.metadata(g,k,r['operator'],r['fault']);m['formula']=e.cell(g.w,k).value
ref=eng.run([e.patch(h,p) for p in m['probes']]+[u,e.patch(u,m['probes'][0]),e.patch(h,{k:None})])
refs=[base]+ref[:4];states=e.build(h,m,refs,eng)
_,(a,star)=e.rebuild(g,m,refs,eng)
rows=[];pairs=[]
for src,key,files in [('B',m,states),('Astar',a,star)]:
 key.update(family='dev_03',source=src,files={})
 assert files['U'][0]==files['K'][0] and files['U'][1]==files['H'][1] and files['K'][1]==files['U'][1]+('\nInspect this location: '+key['target']+'.').encode()
 U,H=[files[t][0] for t in 'UH']
 assert xml.signatures(U)==xml.signatures(H) and xml.guess(U)!=key['target'] and xml.guess(H)==None
 for arm,(b,t) in files.items():
  folder=O/'public'/e.sha(('dev03'+src+arm).encode())[:20];folder.mkdir(exist_ok=True,parents=True)
  (folder/'input.xlsx').write_bytes(b);(folder/'prompt.txt').write_bytes(t)
  key['files'][arm]=dict(folder=str(folder.relative_to(O)),input_hash=e.sha(b),prompt_hash=e.sha(t))
 kp=P/'keys'/src/'key.json';save(kp,key)
 for arm,v in key['files'].items():
  for provider in ['codex','deepseek','gemini']:
   rows.append(dict(system=provider,family='dev_03',source=src,arm=arm,seed=731,input_sha=v['input_hash'],prompt_sha=v['prompt_hash'],key_sha=e.sha(kp.read_bytes()),slot=e.sha((provider+v['folder']).encode())[:20],frozen_version='M2+_c74c58c_731'))
jobs=[e.patch(s[t][0],q) if q else s[t][0] for s,z in [(states,m),(star,a)] for t in 'HU' for q in [{}]+z['probes']]
data,_=e.batch({str(i):b for i,b in enumerate(jobs)})
drivers=list(dict.fromkeys(k for q in m['probes'] for k in q));assert len(drivers)==2
assert m['probes']==[{x:base[x]+j} for x in drivers for j in [-1,1]]
assert m['downstream'] and [a['mapping'][x] for x in m['downstream']]==a['downstream']
for i in range(10):
 keys=drivers+[k]+m['downstream'];vals=[data[str(i)][x] for x in keys];other=[data[str(i+10)][a['inputs'][x] if x in drivers else a['mapping'][x]] for x in keys]
 assert all(e.close(x,y) for x,y in zip(vals,other))
 assert vals[:2]==[(base|([{}]+m['probes'])[i%5])[x] for x in drivers]
 pairs.append(dict(arm='HU'[i//5],scenario=i%5,B=vals,Astar=other))
assert any(not e.close(pairs[i]['B'][2],pairs[i+5]['B'][2]) for i in range(5))
save(P/'paired.json',pairs)
save(O/'roster.json',rows)
save(O/'dev03_frozen_roster.json',dict(roster_sha256=e.sha((O/'roster.json').read_bytes()),slots=len(rows),xml_leaks=0,H_alarms=0,paired=len(pairs)))
