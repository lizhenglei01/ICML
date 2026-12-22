#!/usr/bin/env python3
"""Canonicalize completed slot grades and force fresh LO caches for XML counterfactuals."""
import json,shutil,subprocess,zipfile,re
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from verify_acceptance import xml_set_input,errors,value

LIVE=Path(__file__).resolve().parent; ROOT=LIVE.parent
def canon(x):
    x=re.sub(r"'([^']+)'!",r'\1!',x or '')
    x=re.sub(r'([A-Za-z0-9_]+)!([A-Z]{1,3}\$?\d+)',r'\2',x)
    return re.sub(r'\s+','',x).upper()
def clear_formula_caches(path):
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}; tmp=path.with_suffix('.clear.xlsx')
    with zipfile.ZipFile(path) as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            data=src.read(name)
            if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                root=ET.fromstring(data)
                for cell in root.findall('.//m:c',ns):
                    if cell.find('m:f',ns) is not None:
                        cached=cell.find('m:v',ns)
                        if cached is not None: cell.remove(cached)
                data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            dst.writestr(name,data)
    tmp.replace(path)
def lo(src,dst,profile):
    dst.mkdir(parents=True,exist_ok=True)
    p=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(dst),str(src)],capture_output=True,text=True,timeout=120)
    out=dst/src.name
    if p.returncode or not out.exists(): raise RuntimeError(p.stdout+p.stderr)
    return out
def propagate(result,manifest):
    d=LIVE/result['id']; out=d/'work/output.xlsx'; sheet,cell=result['target'].split('!')
    node=next(n for n in manifest['nodes'] if n['sheet']==sheet and n['id']==next(e['node_id'] for e in manifest['formula_cells'] if e['sheet']==sheet and e['cell']==cell))
    nmap={n['id']:n for n in manifest['nodes']}; ancestor=None; seen=set()
    def walk(nid):
        nonlocal ancestor
        if nid in seen:return
        seen.add(nid); n=nmap[nid]
        if n['kind']=='input': ancestor=n; return
        for x in n.get('inputs',[]):
            walk(x)
            if ancestor:return
    for x in node.get('inputs',[]):
        walk(x)
        if ancestor: break
    if ancestor is None: return {'propagated':False,'reason':'no input ancestor'}
    sh=next(x for x in manifest['sheets'] if x['name']==ancestor['sheet']); driver=f'B{sh["node_ids"].index(ancestor["id"])+4}'
    baseline=value(out,sheet,cell); raw=load_workbook(out,data_only=True)[ancestor['sheet']][driver].value
    cf=d/'verified_upstream_counterfactual.xlsx'; shutil.copy2(out,cf); xml_set_input(cf,ancestor['sheet'],driver,raw+37); clear_formula_caches(cf)
    calc=lo(cf,d/'verified_cf_recalc',d/'verified_cf_profile'); changed=value(calc,sheet,cell); errs=errors(calc)
    return {'driver':ancestor['sheet']+'!'+driver,'baseline_target':baseline,'perturbed_target':changed,'propagated':changed!=baseline and not errs,'lo_errors':errs}
def main():
    manifest=json.loads((LIVE/'source/dag_manifest.json').read_text()); results=[]
    for path in sorted(LIVE.glob('*/result.json')):
        if path.parent==LIVE:continue
        try:r=json.loads(path.read_text())
        except Exception:continue
        if not r.get('mechanism'):continue
        target_sheet,target_cell=r['target'].split('!'); returned=r.get('returned_formula'); gold=r.get('gold_formula')
        repaired=canon(returned)==canon(gold); edits=r.get('non_target_changed_cells',0) or 0
        cf=propagate(r,manifest)
        r['target_repaired']=repaired; r['strict_all_cells']=bool(repaired and edits==0 and not r.get('healthy_lo_errors')); r['upstream_counterfactual']=cf
        path.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n'); results.append(r)
    lines=['# 18-slot unseen-topic validation','', '**Primary result: formula_identity (legacy mechanism)**','','| Arm | Slots | Target repair | Strict full-sheet pass | Non-target edits | Upstream propagation |','|---|---:|---:|---:|---:|---:|']
    for arm in ['plain_number','const_formula']:
        rr=[x for x in results if x['mechanism']=='formula_identity' and x['arm']==arm]; n=len(rr); repair=sum(bool(x.get('target_repaired')) for x in rr); strict=sum(bool(x.get('strict_all_cells')) for x in rr); prop=sum(bool(x.get('upstream_counterfactual',{}).get('propagated')) for x in rr); edits=sum(x.get('non_target_changed_cells',0) or 0 for x in rr)
        lines.append(f'| {arm} | {n} | {repair}/{n} ({repair/max(1,n):.1%}) | {strict}/{n} ({strict/max(1,n):.1%}) | {edits} | {prop}/{n} ({prop/max(1,n):.1%}) |')
    lines += ['', '**Additional mechanisms**','', '| Mechanism | Arm | Slots | Target repair | Strict full-sheet pass | Non-target edits |','|---|---|---:|---:|---:|---:|']
    for mech in ['partial_hardcode','dormant_branch']:
        for arm in sorted({x['arm'] for x in results if x['mechanism']==mech}):
            rr=[x for x in results if x['mechanism']==mech and x['arm']==arm]; n=len(rr); repair=sum(bool(x.get('target_repaired')) for x in rr); strict=sum(bool(x.get('strict_all_cells')) for x in rr); edits=sum(x.get('non_target_changed_cells',0) or 0 for x in rr)
            lines.append(f'| {mech} | {arm} | {n} | {repair}/{n} ({repair/max(1,n):.1%}) | {strict}/{n} ({strict/max(1,n):.1%}) | {edits} |')
    lines+=['',f'- Slots completed: {len(results)}/18; model: `gpt-6-luna`, effort `high`.','- All task files are byte-identical; no coordinates or arm-specific cues were included in the task prompt.','- Per-slot session transcripts are retained as `SLOT/session.jsonl`; each result includes target formula, whole-workbook diff count, isolated LO errors and upstream XML perturbation result.','']
    (LIVE/'summary.md').write_text('\n'.join(lines))
    tri=['# Slot triage','']
    for r in results:
        tri.append(f"- `{r['id']}` {r['mechanism']} / {r['arm']} / round {r['round']}: CLI rc={r.get('cli_rc')}; repaired={r.get('target_repaired')}; strict={r.get('strict_all_cells')}; non-target edits={r.get('non_target_changed_cells')}; XML upstream propagation={r.get('upstream_counterfactual',{}).get('propagated')}; driver={r.get('upstream_counterfactual',{}).get('driver')}; error={r.get('error')}")
    (LIVE/'triage.md').write_text('\n'.join(tri)+'\n')
    (LIVE/'final_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print(f'finalized {len(results)} slots; formula_identity first')
if __name__=='__main__':main()
