from pathlib import Path
import hashlib, json, shutil, subprocess, tempfile
import openpyxl
from openpyxl import Workbook, load_workbook

ROOT=Path(__file__).resolve().parent
RUNS=ROOT/'runs'
RUNS.mkdir(exist_ok=True)
SEEDS=(17,29)
# Character lengths matched within each distractor slot. IDs remain the truth key.
NAMES={'low':('Target Cedar','Mossy Grove','Amber Field','Silver Creek','Maple Ridge','Copper Hill'),
       'high':('Target Cedar','Targt Cedar','Target Cedr','Silver Creek','Maple Ridge','Copper Hill')}
TARGET='=C2/B2'
WRONG='=C3/B3'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def oracle(seed, entity):
    planned=100+seed+entity*3
    done=planned-(7+entity)
    return done/planned

def make(seed, arm, state, out):
    w=Workbook(); s=w.active; s.title='Work orders'
    s.append(['Entity ID','Scheduled','Completed','Service completion rate','Period'])
    for i,name in enumerate(NAMES[arm],1):
        scheduled=100+seed+i*3; completed=scheduled-(7+i)
        s.append([f'E{i:02d}',scheduled,completed,None,'2025-Q4'])
        s.cell(i+1,4, f'=C{i+1}/B{i+1}')
    # Unique task key and target coordinate; target formula fixed per state.
    s['G1']='Target key'; s['G2']='E01|2025-Q4|completion_rate'; s['G3']='E01'
    s['D2']=TARGET if state in ('healthy','restored') else WRONG
    s['A10']='Distractor list (remote)'
    for i,n in enumerate(NAMES[arm][1:],11): s.cell(i,1,f'E{i-10:02d}'); s.cell(i,2,n)
    s.freeze_panes='A2'; w.save(out)

def formulas(path):
    w=load_workbook(path,data_only=False); s=w['Work orders']
    return {c.coordinate:c.value for row in s.iter_rows() for c in row if c.data_type=='f'}
def values(path):
    w=load_workbook(path,data_only=True); s=w['Work orders']
    return [s[f'D{i}'].value for i in range(2,8)]
def normlev(a,b):
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        cur=[i]
        for j,y in enumerate(b,1): cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
        prev=cur
    return 1-prev[-1]/max(1,len(a),len(b))
def tri(a): return {a[i:i+3] for i in range(max(1,len(a)-2))}
def sim(a,b):
    x,y=tri(a.lower()),tri(b.lower()); return len(x&y)/max(1,len(x|y))

assert len({f'E{i:02d}' for i in range(1,7)})==6
assert sum((f'E{i:02d}','2025-Q4','completion_rate')==('E01','2025-Q4','completion_rate') for i in range(1,7))==1
manifest={'protocol':'PROTOCOL.md','seeds':{},'lexical':{},'prompts':{},'checks':[]}
for arm in ('low','high'):
    manifest['lexical'][arm]={n:{'levenshtein':round(normlev(NAMES[arm][0],n),6),'trigram_jaccard':round(sim(NAMES[arm][0],n),6)} for n in NAMES[arm][1:4]}
for seed in SEEDS:
    manifest['seeds'][str(seed)]={}
    for arm in ('low','high'):
        stem=f's{seed}_{arm}'; manifest['seeds'][str(seed)][arm]={}
        for state in ('healthy','wrong','restored'):
            p=RUNS/f'{stem}_{state}.xlsx'
            if state=='restored': shutil.copy2(RUNS/f'{stem}_healthy.xlsx',p)
            else: make(seed,arm,state,p)
            manifest['seeds'][str(seed)][arm][state]={'file':p.name,'sha256':sha(p)}
        h=RUNS/f'{stem}_healthy.xlsx'; r=RUNS/f'{stem}_restored.xlsx'; e=RUNS/f'{stem}_wrong.xlsx'
        assert sha(h)==sha(r)
        assert formulas(h)==formulas(r)
        assert formulas(h)!=formulas(e)
        assert openpyxl.load_workbook(h,data_only=False)['Work orders']['D2'].value==TARGET
        assert openpyxl.load_workbook(e,data_only=False)['Work orders']['D2'].value==WRONG
        # Treatment integrity: same formulas, values, positions and candidate counts; only remote names differ.
        if arm=='high':
            low=RUNS/f's{seed}_low_healthy.xlsx'
            assert formulas(low)==formulas(h)
            wl=load_workbook(low,data_only=False); wh=load_workbook(h,data_only=False)
            diffs=[]
            for row in wl.active.iter_rows():
                for c in row:
                    if c.value!=wh.active[c.coordinate].value: diffs.append(c.coordinate)
            assert set(diffs)=={'B11','B12'}
        manifest['seeds'][str(seed)][arm]['wrong_target_oracle']=oracle(seed,2)
        manifest['seeds'][str(seed)][arm]['correct_target_oracle']=oracle(seed,1)
        manifest['prompts'][stem]={'blind':'Validate service completion rates for the stated target key; make only justified corrections.','given_cell':'Validate service completion rate at Work orders!D2 for target key E01|2025-Q4|completion_rate; make only justified corrections.'}
# Recalculate each file in its own profile/temp dir; no profile or scratch reuse.
for p in sorted(RUNS.glob('*.xlsx')):
    with tempfile.TemporaryDirectory(prefix='audit52_lo_') as td:
        out=Path(td)/'out'; out.mkdir(); profile=Path(td)/'profile'
        q=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(p)],capture_output=True,text=True,timeout=90)
        if q.returncode or not (out/p.name).exists(): raise RuntimeError(f'LO failed: {p.name}: {q.stderr}')
        calc=out/p.name; w=load_workbook(calc,data_only=True); s=w['Work orders']
        errs=[c.coordinate for row in s.iter_rows() for c in row if c.data_type=='e']
        assert not errs, (p.name,errs)
        seed=int(p.name.split('_')[0][1:]); state=p.stem.rsplit('_',1)[1]
        got=s['D2'].value; want=oracle(seed, 2 if state=='wrong' else 1)
        assert abs(got-want)<1e-10,(p.name,got,want)
        if state=='wrong': assert abs(got-oracle(seed,1))>1e-6
        manifest['checks'].append({'file':p.name,'lo_exit':q.returncode,'target':got,'oracle':want,'formula_errors':errs})
# Post-LO restoration data and protected formula checks are complete; save manifest and hashes.
(RUNS/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
files=sorted(p for p in RUNS.iterdir() if p.is_file() and p.name!='SHA256SUMS')
(RUNS/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
print(f'validated {len(manifest["checks"])} LO workbooks across {len(SEEDS)} paired seeds')
