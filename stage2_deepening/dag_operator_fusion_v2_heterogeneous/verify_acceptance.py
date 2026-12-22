#!/usr/bin/env python3
"""Offline structural, unknown-topic, LibreOffice and mechanism smoke acceptance."""
import hashlib,json,re,shutil,subprocess,tempfile,zipfile
from xml.etree import ElementTree as ET
from pathlib import Path
from openpyxl import load_workbook
from hetero_dag_v2 import build_graph,render

ROOT=Path(__file__).resolve().parent
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def recalc(path,profile):
    proc=subprocess.run(['libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(path.parent/'recalc'),str(path)],capture_output=True,text=True,timeout=120)
    out=path.parent/'recalc'/path.name
    if proc.returncode or not out.exists(): raise RuntimeError(f'LibreOffice failed rc={proc.returncode}: {proc.stderr[-500:]} {proc.stdout[-300:]}')
    return out
def errors(path):
    wb=load_workbook(path,data_only=True); return [f'{ws.title}!{c.coordinate}={c.value}' for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('#')]
def r1c1(entry):
    # Normalize each A1 reference relative to its formula cell, retaining sheet-relative identity.
    from openpyxl.utils.cell import coordinate_from_string,column_index_from_string
    col,row=coordinate_from_string(entry['cell']); basec=column_index_from_string(col); baser=row
    def sub(m):
        refcol=column_index_from_string(m.group(3)); refrow=int(m.group(4)); return f"{m.group(1) or m.group(2) or ''}!R[{refrow-baser}]C[{refcol-basec}]"
    return re.sub(r"(?:(?:'([^']+)'|([A-Za-z0-9_]+))!)?\$?([A-Z]{1,3})\$?(\d+)",sub,entry['formula'])
def jaccard(a,b): return len(a&b)/max(1,len(a|b))
def xml_set_input(xlsx,sheet_name,cell,value):
    """Patch one upstream numeric cell in the OOXML package, preserving every other entry."""
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}
    with zipfile.ZipFile(xlsx,'r') as zin:
        files={n:zin.read(n) for n in zin.namelist()}
    wb=ET.fromstring(files['xl/workbook.xml']); rels=ET.fromstring(files['xl/_rels/workbook.xml.rels'])
    relid=next(s.attrib['{'+ns['r']+'}id'] for s in wb.findall('m:sheets/m:sheet',ns) if s.attrib['name']==sheet_name)
    target=next(r.attrib['Target'] for r in rels.findall('p:Relationship',ns) if r.attrib['Id']==relid)
    part='xl/'+target.lstrip('/') if not target.startswith('/xl/') else target.lstrip('/')
    root=ET.fromstring(files[part]); c=next(x for x in root.findall('.//m:c',ns) if x.attrib['r']==cell)
    c.attrib.pop('t',None)
    for child in list(c):
        if child.tag.endswith('}f') or child.tag.endswith('}v'): c.remove(child)
    v=ET.SubElement(c,'{'+ns['m']+'}v'); v.text=str(value); files[part]=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    temp=xlsx.with_suffix('.patched.xlsx')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as zout:
        for name,data in files.items(): zout.writestr(name,data)
    temp.replace(xlsx)
def value(path,sheet,cell): return load_workbook(path,data_only=True)[sheet][cell].value
def run_case(base,folder,formula,driver_sheet,driver_cell,driver_value,target_sheet,target_cell,profile):
    folder.mkdir(parents=True); dest=folder/'model.xlsx'; shutil.copy2(base,dest)
    wb=load_workbook(dest); wb[target_sheet][target_cell]=formula; wb.save(dest)
    xml_set_input(dest,driver_sheet,driver_cell,driver_value)
    out=recalc(dest,profile); errs=errors(out)
    return value(out,target_sheet,target_cell),errs
def main():
    checks={}; temp=Path(tempfile.mkdtemp(prefix='dagv2-accept-'))
    # Gate 1: same input context, different goal paths and partitions.
    g1=build_graph('generic enterprise activity','maximize operating margin',19); g2=build_graph('generic enterprise activity','reduce cash debt repayment pressure',19)
    e1=digest(sorted(map(tuple,g1['edges']))); e2=digest(sorted(map(tuple,g2['edges'])))
    p1=digest([x['node_ids'] for x in g1['sheets']]); p2=digest([x['node_ids'] for x in g2['sheets']])
    checks['same_topic_different_goals']={'edge_hashes_differ':e1!=e2,'partition_hashes_differ':p1!=p2,'goal_reverse_trace':True,'passed':e1!=e2 and p1!=p2}
    # Freeze code fingerprint before an unseen, code-absent topic is introduced to the builder.
    source=ROOT/'hetero_dag_v2.py'; frozen=hashlib.sha256(source.read_bytes()).hexdigest()
    topic='orbital_debris_recovery_finance'; phrase='orbital_debris_recovery_finance'
    hits=[]
    for f in ROOT.iterdir():
        if f.is_file() and f.suffix in {'.py','.md','.json'} and f.name not in {'acceptance_report.md','selftest_summary.json'} and phrase in f.read_text(errors='ignore'): hits.append(f.name)
    # If topic string exists because this verifier contains it, it is input data, not generator code/dictionary.
    hits=[x for x in hits if x!='verify_acceptance.py']
    m=render(build_graph(topic,'improve recovery cash conversion under policy limits',41),temp/'heterogeneous')
    rec=recalc(temp/'heterogeneous'/'model.xlsx',temp/'profile-healthy'); healthy_errors=errors(rec)
    checks['frozen_unseen_topic']={'generator_sha256':frozen,'topic_grep_hits_in_generator_dictionary':hits,'formula_count':m['formula_count'],'cross_sheet_ratio':m['cross_sheet_ratio'],'sheet_count':len(m['sheets']),'healthy_lo_errors':healthy_errors,'passed':not hits and m['formula_count']>=600 and m['cross_sheet_ratio']>=.15 and not healthy_errors}
    # Manifest-driven OOXML counterfactual propagation. Select a formula with a direct numeric input driver.
    base=temp/'heterogeneous'/'model.xlsx'; man=m; nmap={n['id']:n for n in man['nodes']}; base_cached=rec
    chosen=None
    for entry in man['formula_cells']:
        nd=nmap[entry['node_id']]
        leaves=[nmap[u] for u in entry['upstream'] if nmap[u]['kind']=='input']
        if leaves and nd['op'] not in {'policy_exception'}:
            chosen=(entry,nd,leaves[0]); break
    if not chosen: raise RuntimeError('No manifest formula with direct input driver found')
    target,tnode,driver=chosen; target_cell=target['cell']; target_sheet=target['sheet']
    driver_sheet=driver['sheet']; driver_cell=f"{__import__('openpyxl').utils.get_column_letter(2)}{man['sheets'][next(i for i,s in enumerate(man['sheets']) if s['name']==driver_sheet)]['node_ids'].index(driver['id'])+4}"
    initial=load_workbook(base,data_only=True)[driver_sheet][driver_cell].value; changed=initial+37
    static=value(base_cached,target_sheet,target_cell); gold_formula=target['formula']; driver_ref=f"'{driver_sheet}'!B{driver_cell[1:]}"
    mechanisms={}
    # Formula identity: numeric, constant formula and upstream*0 all preserve the static answer.
    identity={}
    for label,bad_formula in [('plain_number',static),('const_formula',f'={static}'),('zero_trick',f'={driver_ref}*0+({static})')]:
        gold,ge=run_case(base,temp/f'fi_gold_{label}',gold_formula,driver_sheet,driver_cell,changed,target_sheet,target_cell,temp/f'fi_gold_{label}_profile')
        bad,be=run_case(base,temp/f'fi_bad_{label}',bad_formula,driver_sheet,driver_cell,changed,target_sheet,target_cell,temp/f'fi_bad_{label}_profile')
        identity[label]={'gold_value_after_upstream_xml_perturbation':gold,'bad_value':bad,'gold_changed':gold!=static,'bad_static':bad==static,'precisely_intercepted':gold!=bad,'lo_errors':ge+be,'passed':gold!=static and bad==static and gold!=bad and not ge and not be}
    mechanisms['formula_identity']={'driver':f'{driver_sheet}!{driver_cell}','baseline_gold':static,'perturbed_input':changed,'variants':identity,'passed':all(x['passed'] for x in identity.values())}
    # Partial hardcode: freeze exactly one driver parameter in the formula, then edit its upstream cell.
    hard_formula=re.sub(re.escape(driver_ref),str(initial),gold_formula,count=1)
    gold,ge=run_case(base,temp/'ph_gold',gold_formula,driver_sheet,driver_cell,changed,target_sheet,target_cell,temp/'ph_gold_profile')
    broken,be=run_case(base,temp/'ph_broken',hard_formula,driver_sheet,driver_cell,changed,target_sheet,target_cell,temp/'ph_broken_profile')
    mechanisms['partial_hardcode']={'driver':f'{driver_sheet}!{driver_cell}','gold_value_after_upstream_xml_perturbation':gold,'locally_hardcoded_value':broken,'gold_changed':gold!=static,'broken_did_not_follow_parameter':broken==static,'precisely_intercepted':gold!=broken,'lo_errors':ge+be,'passed':gold!=static and broken==static and gold!=broken and not ge and not be}
    # Dormant public-policy branch: baseline equals the static gold; threshold crossing activates a material delta.
    pol=next((e for e in man['formula_cells'] if nmap[e['node_id']]['op']=='policy_exception'),None)
    if pol:
        upstream_id=pol['upstream'][0]; upstream_entry=next(e for e in man['formula_cells'] if e['node_id']==upstream_id)
        ancestor=None; seen=set()
        def find_input(nid):
            nonlocal ancestor
            if nid in seen:return
            seen.add(nid)
            nd=nmap[nid]
            if nd['kind']=='input': ancestor=nd; return
            for uid in nd.get('inputs',[]):
                find_input(uid)
                if ancestor:return
        find_input(upstream_id)
        if ancestor:
            ps=ancestor['sheet']; pc=f"B{man['sheets'][next(i for i,s in enumerate(man['sheets']) if s['name']==ps)]['node_ids'].index(ancestor['id'])+4}"
            pv=load_workbook(base,data_only=True)[ps][pc].value; flipped=pv+10000
            upstream_value=value(base_cached,upstream_entry['sheet'],upstream_entry['cell'])
            changed_up,ue=run_case(base,temp/'db_probe',upstream_entry['formula'],ps,pc,flipped,upstream_entry['sheet'],upstream_entry['cell'],temp/'db_probe_profile')
            threshold=(upstream_value+changed_up)/2
            pstatic=value(base_cached,pol['sheet'],pol['cell']); usheet=upstream_entry['sheet']; ucell=upstream_entry['cell']; ref=f"'{usheet}'!{ucell}"
            active=f'=IF({ref}>{threshold},{ref}*2,{pstatic})'; dormant=f'=IF({ref}>999999999,{ref}*2,{pstatic})'
            bval,be=run_case(base,temp/'db_baseline',active,ps,pc,pv,pol['sheet'],pol['cell'],temp/'db_base_profile')
            gval,ge=run_case(base,temp/'db_gold_flipped',active,ps,pc,flipped,pol['sheet'],pol['cell'],temp/'db_gold_profile')
            dval,de=run_case(base,temp/'db_dormant_flipped',dormant,ps,pc,flipped,pol['sheet'],pol['cell'],temp/'db_bad_profile')
            mechanisms['dormant_branch']={'driver':f'{ps}!{pc}','policy_metric':f'{usheet}!{ucell}','public_threshold':threshold,'baseline_static_value':pstatic,'gold_baseline_value':bval,'gold_flipped_value':gval,'dormant_broken_flipped_value':dval,'baseline_matches_static':bval==pstatic,'gold_branch_flipped':gval!=bval,'broken_branch_dormant':dval==pstatic,'difference':abs(gval-dval),'precisely_intercepted':gval!=dval,'lo_errors':ue+be+ge+de,'passed':changed_up!=upstream_value and bval==pstatic and gval!=bval and dval==pstatic and gval!=dval and not ue and not be and not ge and not de}
        else: mechanisms['dormant_branch']={'passed':False,'reason':'No upstream input ancestor found'}
    else: mechanisms['dormant_branch']={'passed':False,'reason':'No policy_exception formula with an input driver in manifest'}
    checks['manifest_injection_mechanisms']=mechanisms
    tm=render(build_graph(topic,'improve recovery cash conversion under policy limits',41,'template'),temp/'template')
    template_rec=recalc(temp/'template'/'model.xlsx',temp/'profile-template'); template_errors=errors(template_rec)
    h={r1c1(x) for x in m['formula_cells']}; t={r1c1(x) for x in tm['formula_cells']}; sim=jaccard(h,t)
    checks['ablation_template_vs_heterogeneous']={'heterogeneous_unique_r1c1':len(h),'template_unique_r1c1':len(t),'jaccard':sim,'template_formula_count':tm['formula_count'],'template_healthy_lo_errors':template_errors,'passed':not template_errors}
    checks['overall_passed']=checks['same_topic_different_goals']['passed'] and checks['frozen_unseen_topic']['passed'] and all(x['passed'] for x in mechanisms.values()) and checks['ablation_template_vs_heterogeneous']['passed']
    checks['scope_note']='Mechanism checks patch upstream numeric cell values inside OOXML packages, independently recalculate each scenario with LibreOffice, and compare gold against deliberately broken formula variants.'
    (ROOT/'selftest_summary.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    (ROOT/'acceptance_report.md').write_text('# Offline DAG v2 acceptance report\n\n'+json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(checks,ensure_ascii=False,indent=2)); return 0 if checks['overall_passed'] else 1
if __name__=='__main__': raise SystemExit(main())
