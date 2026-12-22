#!/usr/bin/env python3
import hashlib,json,re,shutil,subprocess,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from hetero_dag_v2_enterprise import build_graph,render

ROOT=Path(__file__).resolve().parent
def r1c1(e):
 from openpyxl.utils.cell import coordinate_from_string,column_index_from_string
 col,row=coordinate_from_string(e['cell']); c0=column_index_from_string(col)
 def sub(m):return f"R[{int(m.group(4))-row}]C[{column_index_from_string(m.group(3))-c0}]"
 return re.sub(r"(?:(?:'([^']+)'|([A-Za-z0-9_]+))!)?\$?([A-Z]{1,3})\$?(\d+)",sub,e['formula'])
def set_xml(path,sheet,cell,num):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}
 tmp=path.with_suffix('.patched.xlsx')
 with zipfile.ZipFile(path) as z: files={n:z.read(n) for n in z.namelist()}
 wb=ET.fromstring(files['xl/workbook.xml']);rels=ET.fromstring(files['xl/_rels/workbook.xml.rels']);rid=next(x.attrib['{'+ns['r']+'}id'] for x in wb.findall('m:sheets/m:sheet',ns) if x.attrib['name']==sheet); rel=next(x.attrib['Target'] for x in rels.findall('p:Relationship',ns) if x.attrib['Id']==rid); part=('xl/'+rel.lstrip('/')) if not rel.startswith('/xl/') else rel.lstrip('/');root=ET.fromstring(files[part]);c=next(x for x in root.findall('.//m:c',ns) if x.attrib['r']==cell);c.attrib.pop('t',None)
 for x in list(c):
  if x.tag.endswith('}f') or x.tag.endswith('}v'):c.remove(x)
 ET.SubElement(c,'{'+ns['m']+'}v').text=str(num);files[part]=ET.tostring(root,encoding='utf-8',xml_declaration=True)
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as o:
  for n,b in files.items():o.writestr(n,b)
 tmp.replace(path)
def clear_cache(path):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}; tmp=path.with_suffix('.clear.xlsx')
 with zipfile.ZipFile(path) as z,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as o:
  for n in z.namelist():
   b=z.read(n)
   if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'):
    x=ET.fromstring(b)
    for c in x.findall('.//m:c',ns):
     if c.find('m:f',ns) is not None:
      v=c.find('m:v',ns)
      if v is not None:c.remove(v)
    b=ET.tostring(x,encoding='utf-8',xml_declaration=True)
   o.writestr(n,b)
 tmp.replace(path)
def recalc(path,folder):
 folder.mkdir(parents=True,exist_ok=True); profile=folder.parent/(folder.name+'_profile'); p=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(folder),str(path)],capture_output=True,text=True,timeout=180)
 out=folder/path.name
 if p.returncode or not out.exists():raise RuntimeError(p.stdout+p.stderr)
 w=load_workbook(out,data_only=True); err=[f'{s.title}!{c.coordinate}:{c.value}' for s in w for row in s for c in row if isinstance(c.value,str) and c.value.startswith('#')]
 return out,err
def main():
 gen=ROOT/'hetero_dag_v2_enterprise.py'; frozen=hashlib.sha256(gen.read_bytes()).hexdigest()
 topics=[('maritime container shipping','optimize operating margin and fleet cash conversion'),('cold chain biologics logistics','reduce working capital and improve service margin')]
 report={'frozen_sha256':frozen,'topics':[],'same_topic_goal_changes_topology':{},'passed':True}
 for ix,(topic,goal) in enumerate(topics):
  safe=f'topic_{ix+1}'; base=ROOT/safe; m=render(build_graph(topic,goal,73+ix),base)
  a,b=recalc(base/'model.xlsx',ROOT/f'lo_{safe}'); nodes={n['id']:n for n in m['nodes']}; formula_count=m['formula_count']; templates=len({r1c1(e) for e in m['formula_cells']})
  wb=load_workbook(a); merges=sum(len(s.merged_cells.ranges) for s in wb); comments=sum(1 for s in wb for row in s for c in row if c.comment); blank_notes=sum(max(0,s.max_row-max(3,len(next(x for x in m['sheets'] if x['name']==s.title)['node_ids'])+3)) for s in wb)
  target=next(e for e in m['formula_cells'] if any(nodes[u]['kind']=='input' for u in e['upstream']) and nodes[e['node_id']]['op']!='policy_exception'); driver=next(nodes[u] for u in target['upstream'] if nodes[u]['kind']=='input'); sh=next(s for s in m['sheets'] if s['name']==driver['sheet']); dc=f'B{sh["node_ids"].index(driver["id"])+3}'; orig=load_workbook(a,data_only=True)[driver['sheet']][dc].value; gold=load_workbook(a,data_only=True)[target['sheet']][target['cell']].value; changed=orig+37
  gold_case=ROOT/f'{safe}_gold.xlsx';shutil.copy2(a,gold_case);set_xml(gold_case,driver['sheet'],dc,changed);clear_cache(gold_case);gold_out,gold_err=recalc(gold_case,ROOT/f'{safe}_gold_lo');changed_gold=load_workbook(gold_out,data_only=True)[target['sheet']][target['cell']].value
  variants=[]
  for name,formula in [('plain_number',gold),('const_formula',f'={gold}'),('zero_trick',f"='{driver['sheet']}'!{dc}*0+({gold})")]:
   d=ROOT/f'{safe}_{name}';shutil.copy2(a,d.with_suffix('.xlsx'));case=d.with_suffix('.xlsx');x=load_workbook(case);x[target['sheet']][target['cell']]=formula;x.save(case);set_xml(case,driver['sheet'],dc,changed);clear_cache(case);out,errs=recalc(case,ROOT/f'{safe}_{name}_lo');actual=load_workbook(out,data_only=True)[target['sheet']][target['cell']].value
   variants.append({'arm':name,'gold_static':gold,'gold_after_input_xml_change':changed_gold,'bad_after_input_xml_change':actual,'precisely_intercepted':changed_gold!=gold and actual==gold and not errs and not gold_err,'lo_errors':errs+gold_err})
  passed=(len(m['sheets'])>=8 and formula_count>=2200 and m['cross_sheet_ratio']>=.25 and templates>=150 and len(m['exceptions'])>=15 and merges>=15 and comments>=15 and blank_notes>=30 and not b and all(v['precisely_intercepted'] for v in variants))
  report['topics'].append({'topic':topic,'sheet_count':len(m['sheets']),'formula_count':formula_count,'cross_sheet_ratio':m['cross_sheet_ratio'],'unique_r1c1_templates':templates,'exception_count':len(m['exceptions']),'merge_count':merges,'policy_comments':comments,'blank_note_rows':blank_notes,'healthy_lo_errors':b,'identity_variants':variants,'passed':passed});report['passed'] &= passed
 # Same topic, different target must alter edges and partition.
 g1=build_graph(topics[0][0],'maximize operating margin',73);g2=build_graph(topics[0][0],'reduce debt cash pressure',73)
 report['same_topic_goal_changes_topology']={'edge_sets_differ':g1['edges']!=g2['edges'],'partition_differs':[s['node_ids'] for s in g1['sheets']]!=[s['node_ids'] for s in g2['sheets']]}
 report['passed'] &= report['same_topic_goal_changes_topology']['edge_sets_differ'] and report['same_topic_goal_changes_topology']['partition_differs']
 (ROOT/'selftest_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2));return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
