"""Offline scorer: source packages are inspected, only target formulas are projected into trusted baselines."""
from pathlib import Path
import sys,json,hashlib,zipfile,tempfile,subprocess,math,os
from xml.etree import ElementTree as ET
from defusedxml import ElementTree as DET
import openpyxl
from openpyxl.formula.tokenizer import Tokenizer

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def stop(msg): raise ValueError(msg)
def inspect_zip(p):
    with zipfile.ZipFile(p) as z:
        ns=z.namelist()
        if len(ns)>32 or len(ns)!=len(set(ns)) or z.comment: stop('package-structure')
        if sum(x.file_size for x in z.infolist())>6<<20: stop('expanded-size')
        for n in ns:
            if n.startswith('/') or '..' in Path(n).parts: stop('zip-path')
            if n.endswith('.rels'):
                rels=DET.fromstring(z.read(n))
                if any(x.get('TargetMode')=='External' for x in rels): stop('external-link')
            if n.endswith('.xml'): DET.fromstring(z.read(n))

def safe_formula(expr):
    if not isinstance(expr,str) or not expr.startswith('=') or len(expr)>512: stop('no-formula')
    refs=set()
    for t in Tokenizer(expr).items:
        v=t.value.upper()
        if t.type=='OPERAND' and t.subtype=='RANGE': refs.add(v.replace('$',''))
        elif t.type=='OPERAND' and t.subtype=='NUMBER': pass
        elif t.type=='FUNC' and t.subtype=='OPEN':
            if v not in ('SUM(','SUMIF(','PRODUCT(','ROUND(','AVERAGE(','ABS(','IFERROR('): stop('unknown-function-review')
        elif t.type=='WHITE-SPACE' or v in ('(',')','+','-','*','/',',','%'): pass
        else: stop('unknown-token-review')
    return refs

def cell_values(path,sh,cells):
    w=openpyxl.load_workbook(path,data_only=True)
    return {x:w[sh][x].value for x in cells}
def apply_edits(w,edits):
    for e in edits:
        c=w[e['sheet']][e['cell']]
        if not isinstance(c.value,(int,float)): stop('scenario-nonnumeric-input')
        c.value+=e['delta']
def same(a,b):
    if isinstance(a,(float,int)) and isinstance(b,(float,int)): return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-10)
    return a==b

def main(manifest,truth_path,deliveries,out):
    manifest=Path(manifest).resolve(); truth=json.loads(Path(truth_path).read_text()); cases=json.loads(manifest.read_text()); deliveries=Path(deliveries); out=Path(out)
    if out.exists(): stop('output-exists')
    out.mkdir(parents=True); rows=[]
    for c in cases:
        m=truth.get(c.get('private_ref'))
        r={'id':c['id'],'group':c['group'],'arm':c['arm'],'condition':c['condition'],'target':False,'strict':False,'status':'pending','review':[]}
        rows.append(r)
        if not m or m.get('input_sha256')!=c.get('sha256'):
            r['status']='needs-review-private-map-missing-or-mismatch'; continue
        inp=(manifest.parent/c['input_path']).resolve(); hp=(manifest.parent/c['healthy_path']).resolve()
        try:
            if sha(inp)!=c['sha256']: stop('frozen-input-hash')
            drop=deliveries/c['id']/'output.xlsx'
            if not drop.exists(): r['status']='missing-delivery'; continue
            if drop.is_symlink() or not drop.is_file() or drop.stat().st_nlink!=1 or drop.stat().st_size>1<<20: stop('unsafe-delivery')
            inspect_zip(drop)
            sw=openpyxl.load_workbook(drop,data_only=False); bw=openpyxl.load_workbook(inp,data_only=False)
            if c['target_sheet'] not in sw.sheetnames: stop('missing-target-sheet')
            expr=sw[c['target_sheet']][c['target_cell']].value; r['submitted_formula']=expr
            if not isinstance(expr,str) or not expr.startswith('='):
                r['status']='needs-review-hardcode'; r['review'].append('hardcoded answer: compare across scenarios manually'); continue
            refs=sorted(safe_formula(expr)); r['target_refs']=refs
            hidden=[s.title for s in sw if s.sheet_state!='visible']; diffs=[]
            if sw.sheetnames!=bw.sheetnames: diffs.append('sheet-list')
            else:
              for sn in bw.sheetnames:
                b,s=bw[sn],sw[sn]
                for key in set(b._cells)|set(s._cells):
                    bc=b._cells.get(key); sc=s._cells.get(key)
                    if sn==c['target_sheet'] and bc is not None and bc.coordinate==c['target_cell']: continue
                    if bc is None or sc is None:
                        if (bc is None)!=(sc is None): diffs.append(f'{sn}!cell-presence')
                    elif bc.value!=sc.value or bc.style_id!=sc.style_id: diffs.append(f'{sn}!{bc.coordinate}')
            target_style_changed=False
            if c['target_sheet'] in bw.sheetnames and c['target_sheet'] in sw.sheetnames:
                target_style_changed=bw[c['target_sheet']][c['target_cell']].style_id!=sw[c['target_sheet']][c['target_cell']].style_id
            r['target_style_changed']=target_style_changed
            r['unauthorized_diffs']=sorted(set(diffs)); r['hidden_sheets']=hidden
            source=m['source_cell']; expect_formula=m['target_formula']; scenarios=m['scenarios']; output_cells=m['outputs']
            scen_results=[]; all_target=True; all_outputs=True
            with tempfile.TemporaryDirectory(prefix='audit55_case_') as td:
              for i,sc in enumerate(scenarios):
                base=openpyxl.load_workbook(hp,data_only=False); apply_edits(base,sc.get('edits',[]))
                good=Path(td)/f'good_{i}.xlsx'; candidate=Path(td)/f'candidate_{i}.xlsx'
                base.save(good)
                cw=openpyxl.load_workbook(good,data_only=False); cw[c['target_sheet']][c['target_cell']]=expr; cw.save(candidate)
                lo=Path(td)/f'lo_{i}'; lo.mkdir(); profile=Path(td)/f'profile_{i}'
                q=subprocess.run([os.environ.get('AUDIT55_LO','libreoffice'),f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(lo),str(good),str(candidate)],capture_output=True,timeout=90)
                (out/f"{c['id']}_scenario{i}.log").write_bytes(q.stdout+q.stderr+str(q.returncode).encode())
                go=lo/good.name; co=lo/candidate.name
                if q.returncode or not go.exists() or not co.exists(): raise RuntimeError('lo-infrastructure-error')
                gv=cell_values(go,c['target_sheet'],output_cells); cv=cell_values(co,c['target_sheet'],output_cells)
                target_ok=same(cv[source],gv[source]); outputs_ok=all(same(cv[x],gv[x]) for x in output_cells)
                all_target &= target_ok; all_outputs &= outputs_ok
                scen_results.append({'scenario':i,'target':cv[source],'healthy_target':gv[source],'target_correct':target_ok,'outputs':cv,'healthy_outputs':gv,'outputs_match':outputs_ok})
            r['scenario_results']=scen_results; r['target']=bool(all_target and all_outputs)
            r['outputs_correct']=bool(all_outputs)
            r['strict']=bool(r['target'] and not r['unauthorized_diffs'] and not hidden and not target_style_changed)
            r['status']='scored'
            if not same(expr,expect_formula): r['formula_differs_from_gold_but_scored_by_scenarios']=True
            if not all_target: r['review'].append('target/source mismatch')
            if not all_outputs: r['review'].append('downstream mismatch')
            if r['unauthorized_diffs']: r['review'].append('protected-cell text/value/style changes')
            if hidden: r['review'].append('hidden sheets present')
            if target_style_changed: r['review'].append('target style changed')
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            r['status']='infrastructure-failure'; r['review'].append(str(e)[:180])
        except RuntimeError as e:
            r['status']='infrastructure-failure' if 'lo-infrastructure-error' in str(e) else 'needs-review'; r['review'].append(str(e)[:180])
        except Exception as e:
            r['status']='needs-review'; r['review'].append(str(e)[:180])
    (out/'grades.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'cases':len(rows),'scored':sum(x['status']=='scored' for x in rows),'out':str(out)}))
if __name__=='__main__': main(*sys.argv[1:])
