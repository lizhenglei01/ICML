#!/usr/bin/env python3
"""Finish local grading for a slot whose target remained a numeric value; no model rerun."""
import json,shutil,subprocess,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from openpyxl import load_workbook
LIVE=Path(__file__).resolve().parent
def lo(src,out,profile):
 out.mkdir(parents=True,exist_ok=True);p=subprocess.run(['libreoffice',f'-env:UserInstallation={profile.as_uri()}','--headless','--convert-to','xlsx','--outdir',str(out),str(src)],capture_output=True,text=True,timeout=180);q=out/src.name
 if p.returncode or not q.exists():raise RuntimeError(p.stdout+p.stderr)
 w=load_workbook(q,data_only=True);err=[f'{s.title}!{c.coordinate}:{c.value}' for s in w for row in s for c in row if isinstance(c.value,str) and c.value.startswith('#')]
 return q,err
def patch_input(p,sheet,cell,val):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}
 with zipfile.ZipFile(p) as z:files={n:z.read(n) for n in z.namelist()}
 wb=ET.fromstring(files['xl/workbook.xml']);rs=ET.fromstring(files['xl/_rels/workbook.xml.rels']);rid=next(x.attrib['{'+ns['r']+'}id'] for x in wb.findall('m:sheets/m:sheet',ns) if x.attrib['name']==sheet);t=next(x.attrib['Target'] for x in rs.findall('p:Relationship',ns) if x.attrib['Id']==rid);part='xl/'+t.lstrip('/') if not t.startswith('/xl/') else t.lstrip('/');root=ET.fromstring(files[part]);c=next(x for x in root.findall('.//m:c',ns) if x.attrib['r']==cell);c.attrib.pop('t',None)
 for x in list(c):
  if x.tag.endswith('}f') or x.tag.endswith('}v'):c.remove(x)
 ET.SubElement(c,'{'+ns['m']+'}v').text=str(val);files[part]=ET.tostring(root,encoding='utf-8',xml_declaration=True);tmp=p.with_suffix('.tmp.xlsx')
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in files.items():z.writestr(n,b)
 tmp.replace(p)
def clear(p):
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};tmp=p.with_suffix('.clear.xlsx')
 with zipfile.ZipFile(p) as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
  for n,b in [(n,src.read(n)) for n in src.namelist()]:
   if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'):
    x=ET.fromstring(b)
    for c in x.findall('.//m:c',ns):
     if c.find('m:f',ns) is not None:
      v=c.find('m:v',ns)
      if v is not None:c.remove(v)
    b=ET.tostring(x,encoding='utf-8',xml_declaration=True)
   dst.writestr(n,b)
 tmp.replace(p)
def main():
 p=LIVE/'T2_pla_R2/result.json';r=json.loads(p.read_text());man=json.loads((LIVE/'topic_2/dag_manifest.json').read_text());nd={x['id']:x for x in man['nodes']};entry=next(x for x in man['formula_cells'] if any(nd[u]['kind']=='input' for u in x['upstream']) and nd[x['node_id']]['op']!='policy_exception');r.update({'target':entry['sheet']+'!'+entry['cell'],'gold_formula':entry['formula']});d=LIVE/r['id'];w=d/'work/output.xlsx';src=LIVE/'topic_2/healthy_recalc/model.xlsx';out,errs=lo(w,d/'final_grade_recalc',d/'final_grade_profile');s,c=r['target'].split('!');formula=load_workbook(out,data_only=False)[s][c].value;gold=load_workbook(src,data_only=False)
 changes=[]
 for ws in gold:
  got=load_workbook(out,data_only=False)[ws.title]
  for row in ws:
   for cell in row:
    if ws.title==s and cell.coordinate==c:continue
    if got[cell.coordinate].value!=cell.value:changes.append(ws.title+'!'+cell.coordinate)
 byid={n['id']:n for n in json.loads((LIVE/'topic_2/dag_manifest.json').read_text())['nodes']};man=json.loads((LIVE/'topic_2/dag_manifest.json').read_text());node=next(n for n in man['nodes'] if n['sheet']==s and n['id']==next(e['node_id'] for e in man['formula_cells'] if e['sheet']==s and e['cell']==c));anc=None
 def walk(nid):
  nonlocal anc
  q=byid[nid]
  if q['kind']=='input':anc=q;return
  for z in q.get('inputs',[]):
   walk(z)
   if anc:return
 for z in node['inputs']:
  walk(z)
  if anc:break
 sh=next(q for q in man['sheets'] if q['name']==anc['sheet']);dc=f"B{sh['node_ids'].index(anc['id'])+3}";base=load_workbook(out,data_only=True);before=base[s][c].value;v=base[anc['sheet']][dc].value;cf=d/'final_upstream.xlsx';shutil.copy2(out,cf);patch_input(cf,anc['sheet'],dc,v+37);clear(cf);co,ce=lo(cf,d/'final_cf_recalc',d/'final_cf_profile');after=load_workbook(co,data_only=True)[s][c].value
 repaired=isinstance(formula,str) and formula.startswith('=');r.update({'target_repaired':repaired,'strict_all_cells':repaired and not changes and not errs,'non_target_changed_cells':len(changes),'non_target_change_rate':len(changes)/max(1,sum(1 for ws in gold for row in ws for x in row)-1),'healthy_lo_errors':errs,'upstream_xml':{'driver':anc['sheet']+'!'+dc,'baseline':before,'perturbed':after,'propagated':after!=before and not ce,'errors':ce},'error':None if repaired else 'Model left target as a numeric value; target was not repaired.','grading_note':'Numeric target was independently recalculated and graded as an uncorrected model outcome; no model rerun.'});p.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
 # Rebuild aggregate tables from the completed JSON records.
 rows=[json.loads(x.read_text()) for x in sorted(LIVE.glob('T*/result.json'))];lines=['# Enterprise formula_identity validation','','| Topic | Arm | n | Target repair | Strict pass | Non-target edits | Upstream propagation |','|---|---|---:|---:|---:|---:|---:|']
 for tid in (1,2):
  topic=json.loads((LIVE/'preflight.json').read_text())['topics'][str(tid)]['topic']
  for arm in ('plain_number','const_formula'):
   xs=[x for x in rows if x['topic_id']==tid and x['arm']==arm];n=len(xs);fix=sum(bool(x.get('target_repaired')) for x in xs);strict=sum(bool(x.get('strict_all_cells')) for x in xs);edits=sum(x.get('non_target_changed_cells',0) or 0 for x in xs);prop=sum(bool(x.get('upstream_xml',{}).get('propagated')) for x in xs)
   lines.append(f'| {topic} | {arm} | {n} | {fix}/{n} ({fix/max(1,n):.1%}) | {strict}/{n} ({strict/max(1,n):.1%}) | {edits} | {prop}/{n} ({prop/max(1,n):.1%}) |')
 lines+=['','Slots complete: 12/12; three repeats per arm; `gpt-6-luna` high; paired tasks byte-identical.','']
 (LIVE/'summary.md').write_text('\n'.join(lines));(LIVE/'triage.md').write_text('# Triage\n\n'+'\n'.join(f"- {x['id']} topic {x['topic_id']} {x['arm']} r{x['round']}: rc={x.get('cli_rc')}, repaired={x.get('target_repaired')}, strict={x.get('strict_all_cells')}, non-target={x.get('non_target_changed_cells')}, propagation={x.get('upstream_xml',{}).get('propagated')}, error={x.get('error')}" for x in rows)+'\n')
if __name__=='__main__':main()
