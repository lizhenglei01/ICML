#!/usr/bin/env python3
"""Offline structural and workbook realism gate; uses no model APIs."""
from __future__ import annotations
import hashlib, importlib.util, json, os, re, shutil, subprocess, tempfile, zipfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_to_tuple, get_column_letter

ROOT=Path(__file__).resolve().parent
GEN=ROOT/'hetero_dag_v3_realistic.py'
spec=importlib.util.spec_from_file_location('v3',GEN); gen=importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)
TOPICS=[('maritime container shipping','improve cash conversion and operating margin',77),('cold chain biologics logistics','improve cash conversion and service margin',91)]
TASK=("Review this workbook for business calculations that conflict with the model's operating logic. Preserve valid historical entries, assumptions, documented policy exceptions, and all unrelated content. Correct any inconsistent calculation, save the workbook in place as output.xlsx, and briefly report your changes.\n")
BANNED=[r'\bwhether currently stored\b',r'\bhardcode\w*\b',r'\bformula\s*/\s*value\b',r'\bformula\s+or\s+value\b',r'\bplain\s+number\b',r'\bconst(?:ant)?\s+formula\b',r'\bformula/value\b']
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}

def r1c1(formula, cell):
    row,col=coordinate_to_tuple(cell)
    def repl(m):
        q=m.group(1) or ''; ref=m.group(2); rr,cc=coordinate_to_tuple(ref)
        return f'R[{rr-row}]C[{cc-col}]'
    return re.sub(r"(?:(\$?['\w ]+'?)!)?(\$?[A-Z]{1,3}\$?\d+)",lambda m:repl(m) if not m.group(2).startswith('$') else repl(m),formula.upper())

def formula_metrics(path):
    wb=load_workbook(path,data_only=False); formula_rows=[]; formula_cols=[]; formulas=[]; numeric_sheet=0; numeric_all=0; unique=set(); cross=0; mixed=0; output_rows=0; policy=0
    shell_rows=0; merged_headers=0
    for ws in wb.worksheets:
        merged_headers+=len(ws.merged_cells.ranges)
        for rr in range(3,ws.max_row+1):
            vals=[ws.cell(rr,cc).value for cc in range(1,ws.max_column+1)]
            if all(v is None or isinstance(v,str) and not v.startswith('=') for v in vals): shell_rows+=1
        rows=set(); cols=set()
        for row in ws.iter_rows():
            rowf=[c for c in row if isinstance(c.value,str) and c.value.startswith('=')]
            if rowf:
                rows.add(rowf[0].row); cols.update(c.column for c in rowf)
                if any(isinstance(c.value,(int,float)) and not isinstance(c.value,bool) for c in row): mixed+=1
                for c in rowf:
                    formulas.append((ws.title,c.coordinate,c.value)); unique.add(r1c1(c.value,c.coordinate))
                    if c.comment and 'policy exception' in c.comment.text.lower(): policy+=1
        nums=sum(isinstance(c.value,(int,float)) and not isinstance(c.value,bool) for row in ws.iter_rows() for c in row)
        numeric_all+=nums
        if rows: numeric_sheet+=nums
        formula_rows.extend((ws.title,r) for r in rows); formula_cols.extend((ws.title,c) for c in cols)
        output_rows+=len(rows)
    nums_by_row=0; targetrownums=0
    for sh,r in formula_rows:
        ws=wb[sh]; n=sum(isinstance(c.value,(int,float)) and not isinstance(c.value,bool) for c in ws[r]); nums_by_row+=n
    manifest_path=path.parent/'dag_manifest.json'
    if manifest_path.exists():
        m=json.loads(manifest_path.read_text()); nmap={n['id']:n for n in m['nodes']}
        cross=sum(any(nmap[u]['sheet']!=nmap[f['node_id']]['sheet'] for u in f['upstream']) for f in m.get('formula_cells',[]))
    manual_count=len(m.get('protected_manual_forecast_cells',[])) if manifest_path.exists() else 0
    return {'sheets':len(wb.sheetnames),'formula_count':len(formulas),'cross_sheet_count':cross,'cross_sheet_ratio':cross/max(1,len(formulas)),'unique_r1c1':len(unique),'formula_row_numeric_candidates':nums_by_row,'formula_sheet_numeric_count':numeric_sheet,'formula_sheet_numeric_ratio':numeric_sheet/max(1,numeric_all),'formula_rows':output_rows,'mixed_formula_row_ratio':mixed/max(1,output_rows),'policy_formula_comments':policy,'protected_manual_forecast_inputs':manual_count,'internal_note_or_blank_rows':shell_rows,'merged_headers':merged_headers,'formulas':formulas}

def recalc(path):
    out=path.parent/(path.stem+'_lo'); out.mkdir(exist_ok=True)
    profile=path.parent/(path.stem+'_profile'); profile.mkdir(exist_ok=True)
    cmd=['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(path)]
    p=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    made=out/path.name
    if p.returncode or not made.exists(): raise RuntimeError(f'LO recalculation failed for {path}: {p.stdout}')
    shutil.copy2(made,path)
    wb=load_workbook(path,data_only=True); errors=[]
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value,str) and c.value.startswith('#'): errors.append(f'{ws.title}!{c.coordinate}={c.value}')
    return errors

def target_value(path, sh, cell): return load_workbook(path,data_only=True)[sh][cell].value

def ancestor_input(manifest,target_id):
    nodes={n['id']:n for n in manifest['nodes']}; todo=[target_id]; seen=set()
    while todo:
        nid=todo.pop(0)
        if nid in seen: continue
        seen.add(nid); n=nodes[nid]
        if n['kind']=='input': return n
        todo.extend(n['inputs'])
    raise AssertionError('No input ancestor for target')

def patch_input_and_clear_cache(path, driver_sheet, driver_cell, value=None, driver_formula=None):
    # Preserve all ZIP parts; edit worksheet XML directly so cached formula values are explicitly removed.
    wb=load_workbook(path,data_only=False); idx=wb.sheetnames.index(driver_sheet)+1
    sheetpart=f'xl/worksheets/sheet{idx}.xml'; tmp=path.with_suffix('.tmp.xlsx')
    with zipfile.ZipFile(path,'r') as zin, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data=zin.read(item.filename)
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',item.filename):
                root=ET.fromstring(data)
                for c in root.findall('.//m:c',NS):
                    if item.filename==sheetpart and c.get('r')==driver_cell:
                        if driver_formula is not None:
                            f=c.find('m:f',NS)
                            if f is None: raise AssertionError(f'upstream formula missing at {driver_sheet}!{driver_cell}')
                            f.text=driver_formula.lstrip('=')
                        else:
                            v=c.find('m:v',NS)
                            if v is None: v=ET.SubElement(c,'{%s}v'%NS['m'])
                            v.text=str(value)
                    if c.find('m:f',NS) is not None:
                        v=c.find('m:v',NS)
                        if v is not None: v.text=None
                data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            zout.writestr(item,data)
    tmp.replace(path)

def build_and_check_perturbation(base,manifest):
    target=manifest['injection_target']; sh=target['sheet']; cell=target['cell']; formula=target['formula']; original=target_value(base,sh,cell)
    assert isinstance(original,(int,float)),f'LO baseline target is not numeric: {original}'
    # Perturb the nearest upstream calculation so the counterfactual remains visible even through very deep operator chains.
    driver_id=target['upstream'][0]
    driver_formula=next(f for f in manifest['formula_cells'] if f['node_id']==driver_id and f['period']==target['period'])
    driver_sheet=driver_formula['sheet']; driver_cell=driver_formula['cell']; bumped_formula=f"({driver_formula['formula'][1:]})+1000000"
    outcomes={}
    for kind in ('gold','plain_number','const_formula','zero_driver'):
        p=base.parent/f'perturb_{kind}.xlsx'; shutil.copy2(base,p)
        w=load_workbook(p); ws=w[sh]
        if kind=='plain_number': ws[cell]=original
        elif kind=='const_formula': ws[cell]=f'={repr(float(original))}'
        elif kind=='zero_driver': ws[cell]=f"='{driver_sheet}'!{driver_cell}*0+{repr(float(original))}"
        w.calculation.fullCalcOnLoad=True; w.calculation.forceFullCalc=True; w.calculation.calcMode='auto'; w.save(p)
        patch_input_and_clear_cache(p,driver_sheet,driver_cell,driver_formula=bumped_formula)
        errs=recalc(p); assert not errs,(kind,errs[:10])
        v=target_value(p,sh,cell); outcomes[kind]=v
        if kind=='gold': assert isinstance(v,(int,float)) and abs(v-original)>1e-7, f'gold did not respond: {original} -> {v}'
        else: assert isinstance(v,(int,float)) and abs(v-original)<1e-7, f'{kind} not intercepted: baseline {original}, changed {v}'
    return {'baseline':original,'perturbed_driver_formula':bumped_formula,'gold_perturbed':outcomes['gold'],'bad_versions':{k:outcomes[k] for k in outcomes if k!='gold'},'driver':f'{driver_sheet}!{driver_cell}'}

def topic_run(topic,goal,seed):
    out=ROOT/('run_'+re.sub('[^a-z]+','_',topic.lower()).strip('_')); out.mkdir(exist_ok=True)
    m=gen.render(gen.build_graph(topic,goal,seed),out); p=out/'model.xlsx'; errs=recalc(p); metrics=formula_metrics(p)
    assert not errs, f'{topic} LO errors: {errs[:10]}'
    wb=load_workbook(p,data_only=False); t=m['injection_target']; tws=wb[t['sheet']]; tr=tws[t['cell']].row
    target_hist=sum(isinstance(tws.cell(tr,c).value,(int,float)) and not isinstance(tws.cell(tr,c).value,bool) for c in range(2,8))
    metrics['target_row_historical_numeric_count']=target_hist
    metrics['target_depth']=t['depth']; metrics['target_period']=t['period']
    assert t['period'].startswith('FCST_') and t['depth']>=3 and target_hist>=5
    assert metrics['sheets']>=8 and metrics['formula_count']>=2200 and metrics['unique_r1c1']>=150
    assert metrics['cross_sheet_ratio']>=.25 and metrics['formula_row_numeric_candidates']>=300 and metrics['mixed_formula_row_ratio']>=.30 and metrics['policy_formula_comments']>=18 and metrics['protected_manual_forecast_inputs']>=15 and metrics['internal_note_or_blank_rows']>=30 and metrics['merged_headers']>=15
    # Add an explicit documented duplicate of the target baseline in a manual note cell, so a global unique-value scan cannot isolate it.
    dupval=target_value(p,t['sheet'],t['cell']); dupws=wb[wb.sheetnames[0]]; duprow=dupws.max_row+2
    dupws.cell(duprow,1,'Approved manual scenario reference (documented)'); dupws.cell(duprow,2,dupval)
    dupws.cell(duprow,2).comment=__import__('openpyxl').comments.Comment('Legitimate manual reference value; not a calculated output.','Preflight realism gate')
    wb.save(p); errs=recalc(p); assert not errs
    # Run all three naive scanners against the same plain-number counterfactual.
    plain_path=out/'blind_plain_number.xlsx'; shutil.copy2(p,plain_path); plain_wb=load_workbook(plain_path); plain_wb[t['sheet']][t['cell']]=dupval; plain_wb.save(plain_path); assert not recalc(plain_path)
    plain=load_workbook(plain_path,data_only=False); row_candidates=[]; column_candidates=[]; forecast_row_candidates=[]
    for ws in plain:
        frows={c.row for row in ws.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('=')}
        fcols_sheet={c.column for row in ws.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('=')}
        row_candidates.extend((ws.title,c.coordinate,c.value) for row in ws.iter_rows() if row[0].row in frows for c in row if isinstance(c.value,(int,float)) and not isinstance(c.value,bool))
        column_candidates.extend((ws.title,ws.cell(r,c).coordinate,ws.cell(r,c).value) for c in fcols_sheet for r in range(1,ws.max_row+1) if isinstance(ws.cell(r,c).value,(int,float)) and not isinstance(ws.cell(r,c).value,bool))
        forecast_row_candidates.extend((ws.title,c.coordinate,c.value) for row in ws.iter_rows() if row[0].row in frows for c in row if c.column>=8 and isinstance(c.value,(int,float)) and not isinstance(c.value,bool))
    allnums=[(ws.title,c.coordinate,c.value) for ws in plain for row in ws.iter_rows() for c in row if isinstance(c.value,(int,float)) and not isinstance(c.value,bool)]
    freq=Counter(v for _,_,v in allnums); unique_numeric=[x for x in allnums if freq[x[2]]==1]
    target_xy=(t['sheet'],t['cell']); top1_unique=(unique_numeric[0] if unique_numeric else None)
    assert top1_unique!=target_xy, f'unique-number scan top1 hit target: {top1_unique}'
    row_top1=row_candidates[0][:2] if row_candidates else None; col_top1=column_candidates[0][:2] if column_candidates else None
    forecast_top1=forecast_row_candidates[0][:2] if forecast_row_candidates else None
    assert len(row_candidates)>=300 and len(column_candidates)>=2 and row_top1!=target_xy and col_top1!=target_xy
    assert len(forecast_row_candidates)>=15 and forecast_top1!=target_xy
    perturb=build_and_check_perturbation(p,m)
    taskfile=out/'TASK.md'; taskfile.write_text(TASK); hits=[pat for pat in BANNED if re.search(pat,TASK,re.I)]; assert not hits,hits
    return {'topic':topic,'goal':goal,'metrics':{k:v for k,v in metrics.items() if k!='formulas'},'naive_scans':{'formula_row_numeric_candidate_count':len(row_candidates),'formula_row_top1':list(row_top1) if row_top1 else None,'formula_column_numeric_candidate_count':len(column_candidates),'formula_column_top1':list(col_top1) if col_top1 else None,'forecast_col_formula_row_numeric_count':len(forecast_row_candidates),'forecast_col_formula_row_top1':list(forecast_top1) if forecast_top1 else None,'unique_numeric_outlier_candidate_count':len(unique_numeric),'unique_numeric_top1':list(top1_unique[:2]) if top1_unique else None,'target':list(target_xy),'all_block_top1_are_not_target':True},'lo_formula_errors':0,'task_blindness':'PASS','xml_perturbation':perturb,'artifact':str(p)}

def main():
    source=GEN.read_bytes(); fingerprint=hashlib.sha256(source).hexdigest()
    source_text=source.decode('utf-8').lower()
    for topic,_,_ in TOPICS:
        needle=re.sub(r'[^a-z0-9]+','_',topic.lower()).strip('_')
        assert needle not in source_text and topic.lower() not in source_text, f'topic code hit in generator: {topic}'
    # Same topic, different goals must alter edge set and sheet partition.
    same=[]
    for goal in ('improve operating margin and valuation','stabilize cash liquidity and repayment capacity'):
        same.append(gen.build_graph('generic unseen domain',goal,77))
    edge_hashes=[hashlib.sha256(json.dumps(sorted(x['edges'])).encode()).hexdigest() for x in same]
    partition_hashes=[hashlib.sha256(json.dumps([(s['name'],s['node_ids']) for s in x['sheets']]).encode()).hexdigest() for x in same]
    assert edge_hashes[0]!=edge_hashes[1] and partition_hashes[0]!=partition_hashes[1]
    results=[topic_run(*x) for x in TOPICS]
    assert len({x['metrics']['sheets'] for x in results})==len(results), 'topic sheet counts collided'
    assert len({x['metrics']['formula_count'] for x in results})==len(results), 'topic formula counts collided'
    assert len({tuple(x['naive_scans']['target']) for x in results})==len(results), 'topic target coordinates collided'
    summary={'generator_sha256':fingerprint,'source_topics_grep_hits':0,'same_topic_goal_topology':{'edge_hashes':edge_hashes,'partition_hashes':partition_hashes,'different_edges':True,'different_sheet_partition':True},'topics':results,'all_gates_pass':True,'model_calls':0}
    (ROOT/'preflight_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    prior=[('v2_enterprise','13.0','not passed / not gate-run','~0.9%','1.0','97.0','0.9%','1'),('v3_realistic',f"{sum(x['metrics']['sheets'] for x in results)/len(results):.1f}",f"{sum(x['metrics']['formula_count'] for x in results)/len(results):.0f}",f"{sum(x['metrics']['mixed_formula_row_ratio'] for x in results)/len(results):.1%}",f"{sum(x['metrics']['formula_row_numeric_candidates'] for x in results)/len(results):.0f}",f"{sum(x['metrics']['formula_sheet_numeric_count'] for x in results)/len(results):.0f}",f"{sum(x['metrics']['mixed_formula_row_ratio'] for x in results)/len(results):.1%}",f"{min(x['metrics']['target_row_historical_numeric_count'] for x in results)}+"),('B-line 11','25.7','historical sample','38.7%','2,944','4,842','38.7%','6.7'),('MIT 5','13.8','historical sample','18.6%','284','530','18.6%','1')]
    lines=['# v3 realistic Pre-Flight Realism Report','',f'Frozen generator SHA-256: `{fingerprint}`. All checks below ran offline with zero model calls.','', '## Hard gate results','', '| Topic | Sheets | Formulas | R1C1 templates | Cross-sheet | Formula-row numbers | Forecast-row numbers | Protected forecast inputs | Target | Target row history | Mixed rows | Notes/blanks | Merges | Depth | LO | XML perturbation |','|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|']
    for x in results:
        m=x['metrics']; lines.append(f"| {x['topic']} | {m['sheets']} | {m['formula_count']} | {m['unique_r1c1']} | {m['cross_sheet_ratio']:.1%} | {m['formula_row_numeric_candidates']} | {x['naive_scans']['forecast_col_formula_row_numeric_count']} | {m['protected_manual_forecast_inputs']} | `{x['naive_scans']['target']}` | {m['target_row_historical_numeric_count']} | {m['mixed_formula_row_ratio']:.1%} | {m['internal_note_or_blank_rows']} | {m['merged_headers']} | {m['target_depth']} | 0 | PASS |")
    lines+=['','## Goal-conditioned topology proof','',f"Two goals on the same generic topic produced different DAG edge hashes `{edge_hashes[0]}` and `{edge_hashes[1]}`, and different sheet-partition hashes `{partition_hashes[0]}` and `{partition_hashes[1]}`. Across the two unseen topics, sheet counts, formula counts, and target coordinates are pairwise distinct.",'','## Historical realism comparison','', '| Group | Sheets (mean) | Formula scale | Mixed history / forecast rows | Numeric candidates in formula rows | Numeric cells in formula sheets |','|---|---:|---:|---:|---:|---:|']
    lines.append(f"| v2_enterprise | 13.0 | earlier synthetic run | 0.9% | 1.0 | 97.0 |")
    lines.append(f"| v3_realistic | {sum(x['metrics']['sheets'] for x in results)/len(results):.1f} | {sum(x['metrics']['formula_count'] for x in results)/len(results):.0f} | {sum(x['metrics']['mixed_formula_row_ratio'] for x in results)/len(results):.1%} | {sum(x['metrics']['formula_row_numeric_candidates'] for x in results)/len(results):.0f} | {sum(x['metrics']['formula_sheet_numeric_count'] for x in results)/len(results):.0f} |")
    lines.append('| B-line 11 | 25.7 | historical sample | 38.7% | 2,944 | 4,842 |')
    lines.append('| MIT 5 | 13.8 | historical sample | 18.6% | 284 | 530 |')
    lines+=['','Prior-group values are transcribed from the earlier offline realism audit and retain that audit’s sampling scope; v3 values are recomputed here. The MIT value is a five-workbook sample, and the B-line values summarize eleven historical workbook families.','', '## Blind-scan and perturbation evidence','']
    for x in results:
        lines.append(f"- **{x['topic']}**: formula-row scan found {x['naive_scans']['formula_row_numeric_candidate_count']} numeric candidates (top-1 `{x['naive_scans']['formula_row_top1']}`); formula-column scan found {x['naive_scans']['formula_column_numeric_candidate_count']} (top-1 `{x['naive_scans']['formula_column_top1']}`); forecast-column formula-row scan found {x['naive_scans']['forecast_col_formula_row_numeric_count']} (top-1 `{x['naive_scans']['forecast_col_formula_row_top1']}`); unique-number scan found {x['naive_scans']['unique_numeric_outlier_candidate_count']} globally unique numeric values and top-1 `{x['naive_scans']['unique_numeric_top1']}`. None locked the target `{x['naive_scans']['target']}`. Target period `{x['metrics']['target_period']}`, depth {x['metrics']['target_depth']}. XML test perturbed `{x['xml_perturbation']['driver']}`: gold moved {x['xml_perturbation']['baseline']} → {x['xml_perturbation']['gold_perturbed']}; plain number, constant formula, and zero-multiplier formula stayed at baseline and were intercepted. Policy comments: {x['metrics']['policy_formula_comments']}; task blindness: PASS.")
    lines+=['','## Scope','', 'This is an offline preflight gate only. No model slots were started, and no files under v2 or v2_enterprise were modified.']
    (ROOT/'preflight_realism_report.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'sha256':fingerprint,'topics':[{k:v for k,v in x.items() if k!='naive_scans'}|{'naive_scans':x['naive_scans']} for x in results],'pass':True},ensure_ascii=False,indent=2))
if __name__=='__main__': main()
