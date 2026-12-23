from pathlib import Path
import json, shutil, subprocess, tempfile, random, time
from openpyxl import Workbook, load_workbook
from graph_probe_selector import graph_probe_selector

ROOT=Path(__file__).resolve().parent
LO=shutil.which('libreoffice') or shutil.which('soffice')
FORMULAS={
 'correct':'=B2-C2','equivalent':'=SUM(B2,-C2)','hardcoded':'=100',
 'local_cost_hardcode':'=B2-60','local_income_hardcode':'=160-C2',
 'empty_reference':'=B4-B5','upper_170':'=MIN(B2,170)-C2',
 'upper_220':'=MIN(B2,220)-C2','lower_150':'=MAX(B2,150)-C2',
 'wrong_branch':'=IF(B2>190,190,B2)-C2'}

def make_candidate(path, formula):
    w=Workbook(); s=w.active; s.title='Forecast'; s['A1']='Income'; s['B2']=160; s['C2']=60; s['D2']=formula
    w.save(path); w.close()

def _recalc(book, root, idx):
    out=root/f'out_{idx}'; out.mkdir(exist_ok=True)
    prof=root/f'profile_{idx}'
    cp=subprocess.run([LO,'-env:UserInstallation='+prof.as_uri(),'--headless','--convert-to','xlsx','--outdir',str(out),str(book)],capture_output=True,text=True,timeout=60)
    result=out/book.name; actual=None
    if result.exists():
        w=load_workbook(result,data_only=True,read_only=True); actual=w['Forecast']['D2'].value; w.close()
    return cp.returncode,actual

def evaluate_probe(candidate, probe, root, idx):
    w=load_workbook(candidate); s=w['Forecast']
    probe={'B2':s['B2'].value,'C2':s['C2'].value,**probe}
    for cell,val in probe.items(): s[cell]=val
    p=root/f'probe_{idx}.xlsx'; w.save(p); w.close()
    code,actual=_recalc(p,root,idx)
    expected=probe['B2']-probe['C2']
    return {'probe':probe,'expected':expected,'actual':actual,'lo_exit_code':code,'detected':code!=0 or actual is None or abs(actual-expected)>1e-9}

def run():
    if not LO: raise RuntimeError('LibreOffice is required')
    version=subprocess.run([LO,'--version'],capture_output=True,text=True).stdout.strip()
    if '7.3.7.2' not in version: raise RuntimeError('unexpected LibreOffice: '+version)
    cases={}
    with tempfile.TemporaryDirectory(prefix='a3_ablation_') as td:
        root=Path(td)
        for name,formula in FORMULAS.items():
            candidate=root/f'{name}.xlsx'; make_candidate(candidate,formula); arms={}
            for k in (2,3):
                fixed=[{'B2':170,'C2':60},{'B2':155,'C2':60},{'B2':180,'C2':60}][:k]
                # Five reproducible random designs, each with the same k LO executions.
                randruns=[]
                for seed in range(5):
                    rng=random.Random(seed); probes=[{'B2':rng.randint(140,230),'C2':rng.randint(45,85)} for _ in range(k)]
                    records=[]
                    with tempfile.TemporaryDirectory(prefix='random_',dir=root) as rr:
                        rr=Path(rr)
                        for j,p in enumerate(probes): records.append(evaluate_probe(candidate,p,rr,j))
                    randruns.append({'seed':seed,'detected':any(x['detected'] for x in records),'records':records})
                selected=graph_probe_selector(candidate,'Forecast','D2',['B2','C2'],k)
                a3probes=[p['changes'] for p in selected]
                fixedrec=[]; a3rec=[]
                with tempfile.TemporaryDirectory(prefix='fixed_',dir=root) as fr, tempfile.TemporaryDirectory(prefix='a3_',dir=root) as ar:
                    for j,p in enumerate(fixed): fixedrec.append(evaluate_probe(candidate,p,Path(fr),j))
                    for j,p in enumerate(a3probes): a3rec.append(evaluate_probe(candidate,p,Path(ar),j))
                arms[str(k)]={'fixed_no_graph':{'detected':any(x['detected'] for x in fixedrec),'records':fixedrec},
                  'random_no_graph':{'detection_rate':sum(x['detected'] for x in randruns)/5,'seed_runs':randruns},
                  'A3_graph_boundary':{'selected':selected,'detected':any(x['detected'] for x in a3rec),'records':a3rec}}
            cases[name]={'formula':formula,'arms':arms}
    result={'lo_version':version,'candidate_count':len(cases),'cases':cases}
    (ROOT/'a3_ablation_results.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    lines=['# A3 graph probe selector ablation','',f'LibreOffice: {version}; candidates: {len(cases)}; budgets: k=2,3.','', 'Detection means at least one recalculated target differs from the true income minus cost. Random arm averages five fixed seeds.','', '| Candidate | k | Fixed | Random (5 seeds) | A3 |','|---|---:|---:|---:|---:|']
    for n,c in cases.items():
        for k,a in c['arms'].items(): lines.append(f"| {n} | {k} | {int(a['fixed_no_graph']['detected'])} | {a['random_no_graph']['detection_rate']:.2f} | {int(a['A3_graph_boundary']['detected'])} |")
    (ROOT/'v27_a3_ablation_report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    return result
if __name__=='__main__': run()
