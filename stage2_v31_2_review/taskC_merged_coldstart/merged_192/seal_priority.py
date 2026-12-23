from pathlib import Path
import csv,re,json,hashlib,urllib.request,urllib.error,concurrent.futures,time
D=Path(__file__).resolve().parent
GROUPS=D.parents[2]/'ICML_V3_第三方32组跨池核对.csv'
OUT=D/'sealed_gpt_22groups'
MAN=D/'sealed_gpt_22groups_manifest.json'
SUM=D/'sealed_gpt_22groups_SHA256SUMS'
IDS={'C'+v for v in '014 018 020 030 032 033 035 038 040 042 064 045 046 053 054 055 057 058 059 061 063 065 066 068 069 070 071'.split()}
def reconcile(c,x,f):
    assert __debug__
    idx={a['id']:a for a in c}
    sums={line.split()[1].split('.')[0]:line.split()[0] for line in f['SHA256.txt'].decode().splitlines()}
    with GROUPS.open(encoding='utf-8-sig',newline='') as src:
        data=list(csv.reader(src))[1:]
    items={}
    for group,action,ids,names,links,equals,hist,licenses,urls,hashes,status in data:
        keys=ids.split(' | ')
        assert set(keys)=={a['id'] for a in c if a['intake_cluster']==group and not a['review_flags']}
        assert hist==' | '.join(a['id'] for a in c if a['intake_cluster']==group and 'history_' in a['review_flags'])
        assert links==' | '.join(sorted({e['gemini'] for e in x if e['ours'] in keys}))
        assert equals==' | '.join(e['ours']+'='+e['gemini'] for e in x if e['ours'] in keys and 'SHA256' in e['match'])
        assert names==' | '.join(idx[i]['company'] for i in keys)
        for col,field in [(licenses,'license_signal'),(urls,'rights_url'),(hashes,'sha256')]:
            assert col==' | '.join(i+' '+idx[i][field] for i in keys),(group,field)
        for i in keys:
            a=idx[i]
            assert i not in items and sums[i]==a['sha256']
            assert re.fullmatch('[a-f0-9]{40}',a['version']) and re.fullmatch('https://raw[.]githubusercontent[.]com/[^/]+/[^/]+/'+a['version']+'/.+',a['download'])
            items[i]=dict(group=group,action=action,linked=links,history=hist)
    assert len(data)==len({v['group'] for v in items.values()})==32 and len(items)==46
    assert {i for i,v in items.items() if v['action']=='优先核权'}==IDS
    assert {i for i,v in items.items() if v['action']=='同组历史风险暂缓'}=={'C016'}
    assert [sum(row[1]==k for row in data) for k in ('优先核权','合并核对','同组历史风险暂缓')]==[22,9,1]
    return items
def digest(path):
    with path.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def fetch(a):
    i=a['id']
    path=OUT/(i+'.xlsx')
    r=dict(id=i,url=a['download'],commit=a['version'],expected=a['sha256'],group=a['intake_cluster'],http=None,status='failed')
    if path.exists() and MAN.exists():
        for old in json.loads(MAN.read_text()):
            if old['id']==i and old['expected']==r['expected'] and old['url']==r['url']:
                r['http']=old['http']
    if not path.exists():
        for attempt in range(3):
            try:
                with urllib.request.urlopen(r['url'],timeout=35) as response:
                    r['http']=response.status
                    data=response.read(int(a['bytes'])+1)
                r['actual']=hashlib.sha256(data).hexdigest()
                if r['actual']!=r['expected']:return dict(r,status='hash_mismatch')
                with path.open('xb') as dest:dest.write(data)
                r.pop('error',None)
                break
            except OSError as e:
                r.update(http=getattr(e,'code',None),error=str(e))
                if attempt==2:return r
                time.sleep(2)
    r['actual']=digest(path)
    if r['actual']!=r['expected']:return dict(r,status='hash_mismatch')
    path.chmod(0o444)
    if path.stat().st_mode & 0o222:path.chmod(0o555)
    r['requested_mode']='0o444'
    r['mode']=oct(path.stat().st_mode & 0o777)
    r['status']='sealed' if r['mode'] in ('0o444','0o555') else 'mode_error'
    print(i,r['status'],flush=True)
    return r
if __name__=='__main__':
    from merge_coldstart_registries import inputs
    g,h,t,p,c,x,r,s,f=inputs()
    reconcile(c,x,f)
    OUT.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        results=list(pool.map(fetch,[a for a in c if a['id'] in IDS]))
    MAN.write_text(json.dumps(results,indent=2)+'\n')
    SUM.write_text(''.join(v['actual']+'  sealed_gpt_22groups/'+v['id']+'.xlsx\n' for v in results if v['status']=='sealed'))
    print([v for v in results if v['status']!='sealed'][:1])
