from common import *
from v31_preflight import scan
def secret(b):
 return bool(re.search(rb'(?<![a-zA-Z0-9_-])(?:sk-[a-zA-Z0-9_-]{24,}|AIza[\w-]{30,}|ya29\.[\w.-]{20,}|Bearer\s+[\w.-]{18,}|-----BEGIN (?:RSA )?PRIVATE KEY-----)',b,re.I))
def static():
 h=get(F/'freeze_manifest.json');files={str(p.relative_to(F)):sha(p) for p in F.rglob('*') if p.is_file() and p.name!='freeze_manifest.json'}
 assert len(files)==55 and h['hashes']==files
 x=get('xml.json');g=get('gate.json');assert x['roster_sha256']==g['roster_sha256']==h['roster_sha256']==R
 assert len(x['pairs'])==6 and all(t['matched_structure'] and not t['unique_signature_locates_U'] and t['no_H_alarm'] for t in x['pairs'])
 assert get('guard.json')==get('./review_inputs/guard.json')
 for p in F.glob('private/*/*/key.json'):
  m=get(p);f={k:F/v['folder'] for k,v in m['files'].items()}
  assert (f['K']/'input.xlsx').read_bytes()==(f['U']/'input.xlsx').read_bytes()
  t={k:(v/'prompt.txt').read_bytes() for k,v in f.items()}
  assert t['H']==t['U'] and t['K']==t['U']+('\nInspect this location: '+m['target']+'.').encode()
  for d in f.values():
   with tempfile.TemporaryDirectory() as td:
    w=Path(td);shutil.copy(d/'input.xlsx',w/'workbook.xlsx');shutil.copy(d/'prompt.txt',w/'prompt.txt')
    scan(w,get(F/'company_names.json'))
    with zipfile.ZipFile(d/'input.xlsx') as z:assert not any(secret(z.read(n)) for n in z.namelist())
    assert not secret((w/'prompt.txt').read_bytes())
 save('static.json',dict(roster=R,files_verified=55,matched=6,leaks=0,no_H_alarm=6,company_hits=0,secret_hits=0,KU_equal=6,prompts=6,guard=get('guard.json')))
def pair():
 rows={'H':[],'U':[]};bias={}
 for f in ['dev_01','dev_02','dev_04']:
  b,a=[get(F/'private'/f/s/'key.json') for s in ('B','Astar')]
  drivers=list(dict.fromkeys(next(iter(q)) for q in b['probes']))
  keys=[b['target'],*b['downstream']];dest=[a['mapping'][k] for k in keys]
  assert dest==[a['target'],*a['downstream']] and len(set(dest))==len(dest)
  ds=[a['inputs'][k] for k in drivers]
  assert len(set(ds))==len(drivers)==2 and len(b['probes'])==len(a['probes'])==4
  assert [{a['inputs'][k]:v for k,v in q.items()} for q in b['probes']]==a['probes']
  data={(s,arm):get(f+s+arm+'.json') for s in ('B','Astar') for arm in 'HU'}
  assert all(len(v)==5 for v in data.values())
  base={k:b['leaves'][k] for k in drivers}
  assert b['probes']==[{k:base[k]+d} for k in drivers for d in (-1,1)]
  bias[f]=[]
  for j,q in enumerate([{}]+b['probes']):
   expected=list((base|q).values())
   for arm in 'HU':
    r,u=data['B',arm][j],data['Astar',arm][j]
    l=[r.get(k) for k in drivers+keys];v=[u.get(k) for k in ds+dest]
    ref=expected+[b['reference'][j][k] for k in keys]
    ok=len(r)==len(u)==len(l) and l[:2]==v[:2]==expected
    for i,(x,y,t) in enumerate(zip(l,v,ref,strict=True)):
     ok &= (num(x) and num(y) and close(x,y) if num(t) else type(t)==type(x)==type(y)==str and x==y)
     if arm=='H':ok &= close(x,t)
    rows[arm].append(dict(family=f,scenario=j,intervention=q,expected_inputs=expected,B_keys=drivers+keys,Astar_keys=ds+dest,B=l,Astar=v,exact=l==v,passed=ok))
   if all(not close(data[s,'H'][j][k],data[s,'U'][j][k]) for s,k in [('B',keys[0]),('Astar',dest[0])]):bias[f].append(j)
 for arm,name in zip('HU',['healthy','fault']):table('paired_'+name+'_check.csv',rows[arm])
 save('pilot314_preflight_final.json',dict(**get('static.json'),shared_fault_scenarios=bias,checks={k:sum(x['passed'] for x in v) for k,v in rows.items()},passed=all(bias.values()) and all(len(v)==15 and all(x['passed'] for x in v) for v in rows.values())))
if __name__=='__main__':
 static()
 if 'pair' in sys.argv:pair()
