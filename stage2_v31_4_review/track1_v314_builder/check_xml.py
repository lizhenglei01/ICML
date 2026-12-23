"""Read-only formula serialization control. Scans only the 3 dev families and 2 versions.
Usage: python check_xml.py /path/to/frozen_dev24 [--roster SHA256]
Requires the separate gate24.py for name and prompt checks. No answer provider is imported.
"""
from pathlib import Path
import sys,zipfile,json,io,hashlib,argparse,itertools,posixpath
from collections import Counter
from xml.etree import ElementTree as ET

def digest(b):return hashlib.sha256(b).hexdigest()
def need(ok,reason):
    if not ok:raise ValueError(reason)
def signatures(blob):
    """Do not inspect formula text, business labels or numeric contents."""
    out={}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        rel={x.get('Id'):posixpath.normpath(posixpath.join('xl',x.get('Target'))).lstrip('/') for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'):
            file=rel[next(v for k,v in sheet.attrib.items() if k.endswith('}id'))]
            for c in ET.fromstring(z.read(file)).iterfind('.//{*}c'):
                if c.find('{*}f') is not None:
                    v=c.find('{*}v')
                    out[sheet.get('name')+'!'+c.get('r')]=(c.get('t'),tuple(x.tag.split('}')[-1] for x in c),'absent' if v is None else 'empty' if not v.text else 'nonempty')
    return out
def guess(blob):
    d=signatures(blob)
    counts=Counter(d.values())
    odd=[k for k,s in d.items() if counts[s]==1]
    return odd[0] if len(odd)==1 else None
def audit(base,expected=None):
    grid=list(itertools.product(['dev_01','dev_02','dev_04'],['Astar','B']))
    need({p.relative_to(base).as_posix() for p in (base/'private').glob('*/*/key.json')}=={'private/'+f+'/'+s+'/key.json' for f,s in grid},'dev24 only')
    report=[];roster=[]
    for f,s in grid:
        kp=base/'private'/f/s/'key.json'
        m=json.loads(kp.read_bytes());t=m['target'];files={}
        need((m['family'],m['source'])==(f,s) and set(m['files'])==set('CKUH'),'quartet')
        for a,u in m['files'].items():
            folder=(base/u['folder']).resolve()
            need(folder.is_relative_to((base/'public').resolve()),'public only')
            b=(folder/'input.xlsx').read_bytes();p=(folder/'prompt.txt').read_bytes()
            need((digest(b),digest(p))==(u['input_hash'],u['prompt_hash']),'file drift')
            roster.append([f,s,a,digest(b),digest(p),digest(kp.read_bytes())])
            files[a]=(b,p)
        need(files['K'][0]==files['U'][0] and files['U'][1]==files['H'][1],'pairing')
        need(files['K'][1]==files['U'][1]+('\nInspect this location: '+t+'.').encode(),'K cue')
        u,h=files['U'][0],files['H'][0]
        su,sh=signatures(u),signatures(h)
        # Applies to this design where all three faults are live formula expressions.
        report.append(dict(family=f,source=s,matched_structure=su==sh and t in su,unique_signature_locates_U=guess(u)==t,no_H_alarm=guess(h) is None,
            u_target_has_v=t in su and su[t][-1]!='absent',h_target_has_v=t in sh and sh[t][-1]!='absent'))
    roster_hash=digest(json.dumps(sorted(roster),ensure_ascii=False).encode())
    print(json.dumps(dict(roster_sha256=roster_hash,pairs=report),indent=2))
    if expected:need(roster_hash==expected,'roster changed')
    need(all(r['matched_structure'] for r in report),'formula XML differs across U/H')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('--roster')
    a=ap.parse_args();audit(a.root.resolve(),a.roster)

