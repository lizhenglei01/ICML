"""Optional, read-only pilot-specific gate for the proposed V3.1.3 prompt convention.
Usage: python gate24.py STAGE2_V31_2_REVIEW FROZEN_DEVELOPMENT_DATASET [--names ...] [--families dev_01 dev_02 dev_04]
Only point at a deliberately prepared development set. Never pass a cold registry or a holdout.
"""
import argparse,sys,json,hashlib,re,tempfile,math
from pathlib import Path
from itertools import product
def check(ok, reason):
    if not ok: raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('source',type=Path);a.add_argument('dataset',type=Path)
    a.add_argument('--names',type=Path)
    a.add_argument('--families',nargs=3,default=['dev_01','dev_02','dev_04'])
    args=a.parse_args()
    sys.path.insert(0,str(args.source.resolve()/'taskE_unified_runner'))
    from v31_preflight import scan,pairs,read
    from engine import cell
    root=args.dataset.resolve()
    names=load(args.names or root/'company_names.json')
    check(isinstance(names,list) and names and all(isinstance(i,str) and i.strip() for i in names),'empty alias list')
    check(len(set(args.families))==3 and set(args.families)<=set('dev_01 dev_02 dev_03 dev_04'.split()),'three different development families only')
    keys=sorted((root/'private').glob('*/*/key.json'))
    expected=set(product(args.families,['B','Astar']))
    check(len(keys)==6 and {(p.parents[1].name,p.parent.name) for p in keys}==expected,'expected exact 3 x 2 manifest')
    rows=[]
    def num(x):return type(x) in (float,int) and math.isfinite(x)
    for kp in keys:
        m=load(kp);fid=kp.parents[1].name;version=kp.parent.name
        check((m['family'],m['source'])==(fid,version),'key identity mismatch')
        q=m['probes'];truth=m['reference'];t=m['target'];fields={t,*m['downstream']}
        check(len(q)==4 and len(truth)==5,'4 interventions and 5 reference values required before slicing')
        check(all(len(d)==1 and num(next(iter(d.values()))) for d in q) and len({next(iter(d.items()))for d in q})==4,'invalid or duplicate intervention')
        check(all(set(r)==fields and num(r[t]) and all(num(v) or type(v)==str for v in r.values()) for r in truth),'invalid reference')
        check(m['allowed']=={k:[t] if k!='H' else [] for k in 'CKUH'},'edit scope mismatch')
        fs=m['files'];pairs(fs);texts={}
        for arm,f in fs.items():
            base=(root/f['folder']).resolve()
            check(base.is_relative_to(root/'public'),'public location')
            blob=(base/'input.xlsx').read_bytes();prompt=(base/'prompt.txt').read_bytes()
            check(sha(blob)==f['input_hash'] and sha(prompt)==f['prompt_hash'],'bad public hash')
            with tempfile.TemporaryDirectory() as td:
                wd=Path(td);(wd/'workbook.xlsx').write_bytes(blob);(wd/'prompt.txt').write_bytes(prompt)
                scan(wd,names)
            texts[arm]=prompt.decode('utf-8')
            rows.append([fid,version,arm,sha(blob),sha(prompt),sha(kp.read_bytes())])
            if arm=='H':
                w=read(blob)
                check(cell(w,t).value==m['formula'],'H reference mismatch')
                check(all(num(cell(w,x).value) and cell(w,x).value!=v for d in q for x,v in d.items()),'probe value mismatch')
        check(texts['U']==texts['H'],'blind prompts differ')
        check(texts['K']==texts['U']+'\nInspect this location: '+t+'.','K must equal U plus the agreed location line')
        check(not re.search(r'(?<![A-Za-z0-9_])\$?[A-Za-z]{1,3}\$?[1-9]\d*\b',texts['U']) and m['formula'] not in texts['U'],'coordinate or formula in blind prompt')
    check(len(rows)==24,'slot count')
    print(json.dumps(dict(slots=len(rows),families=sorted(args.families),roster_sha256=sha(json.dumps(sorted(rows),ensure_ascii=False).encode()),scope='static only, independent audit and full runner replay still required'),indent=2))
if __name__=='__main__':main()
