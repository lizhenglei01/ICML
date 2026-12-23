"""Synthetic static smoke test. No real files or providers."""
from pathlib import Path
from openpyxl import Workbook
import sys,tempfile,subprocess,json,hashlib,io,itertools
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(v):
    w=Workbook();w.active.title='S';w.active.append([1,2,v]);b=io.BytesIO();w.save(b);return b.getvalue()
def put(p,o):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o))
with tempfile.TemporaryDirectory(dir=Path.cwd()) as td:
    root=Path(td);put(root/'company_names.json',['Synthetic Corporation'])
    files={'C':pack(None),'K':pack(3),'H':pack('=A1+B1')};files['U']=files['K']
    prompt='Check all years.'
    for fid,ver in itertools.product(['dev_01','dev_02','dev_04'],['B','Astar']):
        m=dict(family=fid,source=ver,target='S!C1',formula='=A1+B1',probes=[{'S!A1':0},{'S!A1':2},{'S!B1':1},{'S!B1':3}],reference=[{'S!C1':v} for v in [3,2,4,2,4]],downstream=[],allowed={k:['S!C1'] if k!='H' else [] for k in 'CKUH'},files={})
        for k,b in files.items():
            folder='public/'+fid+'/'+ver+'/'+k;fp=root/folder;fp.mkdir(parents=True)
            t={'C':'Fill S!C1.','K':prompt+'\nInspect this location: S!C1.'}.get(k,prompt).encode()
            (fp/'input.xlsx').write_bytes(b);(fp/'prompt.txt').write_bytes(t)
            m['files'][k]=dict(folder=folder,input_hash=sha(b),prompt_hash=sha(t))
        kp=root/'private'/fid/ver/'key.json';put(kp,m)
    def run(msg=None):
        c=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('gate24.py')),sys.argv[1],str(root)],capture_output=True,text=True)
        if msg is None:
            assert c.returncode==0 and json.loads(c.stdout)['slots']==24,c.stderr
        else: assert c.returncode and msg in c.stderr,c.stderr
        print('PASS',msg or 'complete 24-slot synthetic package')
    run()
    put(kp,dict(m,probes=m['probes']+[{'S!B1':8}],reference=m['reference']+[{'S!C1':9}]))
    run('4 interventions')
    f=m['files']['K'];tp=root/f['folder']/'prompt.txt';t=tp.read_bytes()+b' Extra business hint.';tp.write_bytes(t);f['prompt_hash']=sha(t);put(kp,m)
    run('K must equal U')
    kp.unlink();run('expected exact 3 x 2')
