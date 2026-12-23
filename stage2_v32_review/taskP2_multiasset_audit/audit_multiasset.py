#!/usr/bin/env python3
"""Read-only OOXML and blind-package audit of the v31 prototype."""
from pathlib import Path
import hashlib,json,zipfile
from xml.etree import ElementTree as ET
ROOT=Path('./stage2_deepening/v31_multiasset_appendix_proto'); OUT=Path(__file__).resolve().parent
FILES=('financial_model.xlsx','board_memo.docx','exec_deck.pptx'); SCENARIOS=('scenario_01','scenario_02'); STATES=('C','K','U','H')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def parts(p):
 with zipfile.ZipFile(p) as z: raw={n:z.read(n) for n in z.namelist()}
 roots={}
 for n,b in raw.items():
  if n.endswith(('.xml','.rels')):
   try: roots[n]=ET.fromstring(b)
   except ET.ParseError: pass
 return raw,roots
def local(t): return t.rsplit('}',1)[-1]
def shape(e): return (local(e.tag),tuple(sorted((local(k),v) for k,v in e.attrib.items())),tuple(shape(c) for c in list(e)))
def inspect(p):
 raw,roots=parts(p); vals=[]; meta=[]; comments=[]
 for n,r in roots.items():
  for e in r.iter():
   t=local(e.tag).lower()
   if t=='v' and (e.text or '').strip(): vals.append({'part':n,'value':e.text})
   if t in {'author','lastmodifiedby','creator','company','manager','person'} and (e.text or '').strip(): meta.append({'part':n,'field':t,'value':e.text})
   if 'comment' in n.lower() or t in {'commentlist','threadedcomment'}: comments.append(n)
  if any(x in n.lower() for x in ('comments','persons','authors')): comments.append(n)
 return {'path':str(p.relative_to(ROOT)),'sha256':sha(p),'xml_parts':len(roots),'cached_v_count':len(vals),'cached_v_sample':vals[:10],'metadata':meta,'comment_parts':sorted(set(comments))}
def run():
 packages=[]; pairs=[]; structures=[]; leaks=[]
 for sc in SCENARIOS:
  pub=ROOT/'public'/sc
  for st in STATES:
   for f in FILES: packages.append(inspect(pub/st/f))
  for f in FILES:
   h=[sha(pub/s/f) for s in ('K','U')]; pairs.append({'scenario':sc,'file':f,'K_U_byte_identical':h[0]==h[1],'sha256':h[0]})
  h=[sha(pub/s/'prompt.txt') for s in ('U','H')]; pairs.append({'scenario':sc,'file':'prompt.txt','U_H_byte_identical':h[0]==h[1]})
  for f in FILES:
   _,a=parts(pub/'U'/f); _,b=parts(pub/'H'/f); eq=set(a)==set(b) and all(shape(a[k])==shape(b[k]) for k in a)
   structures.append({'scenario':sc,'file':f,'U_H_xml_structure_equal':eq,'U_parts':len(a),'H_parts':len(b)})
  spec=json.loads((ROOT/'private'/sc/'U/spec.json').read_text())
  for st in STATES:
   text=(pub/st/'prompt.txt').read_text(errors='ignore')
   for needle in (str(spec.get('sheet','')),str(spec.get('cell',''))):
    if needle and needle in text: leaks.append({'scenario':sc,'state':st,'file':'prompt.txt','match':needle,'kind':'private_coordinate_or_sheet'})
 counts={'public_assets':len(packages),'assets_with_cached_v':sum(x['cached_v_count']>0 for x in packages),'assets_with_author_metadata':sum(bool(x['metadata']) for x in packages),'assets_with_comment_parts':sum(bool(x['comment_parts']) for x in packages),'KU_pairs':6,'KU_identical':sum(x.get('K_U_byte_identical',False) for x in pairs),'UH_prompt_pairs':2,'UH_prompts_identical':sum(x.get('U_H_byte_identical',False) for x in pairs),'UH_structure_pairs':len(structures),'UH_structures_equal':sum(x['U_H_xml_structure_equal'] for x in structures),'obvious_public_prompt_leak_hits':len(leaks)}
 result={'source_root':str(ROOT),'method':'read-only ZIP/XML inspection; zero model calls; no LibreOffice invocation','counts':counts,'packages':packages,'byte_pairs':pairs,'uh_structures':structures,'public_leak_hits_detail':leaks,'grader_assessment':{'resave_false_reject':'H compares all three file hashes to reference, so any Word/PPT formatting-only resave is rejected as healthy_false_edit. For C/K/U, text extraction ignores formatting, so formatting-only resave with unchanged text can pass that comparison.','excel_equivalent_formula':'target formula is required and counterfactual values are probed; formula syntax is not compared, so equivalent formulas can pass if probe outputs agree.','cross_file_unsynced':'Word/PPT target numbers and all non-target content are checked; one-file-only edits are rejected as cross_file_*_missed or collateral_damage. Existing tests cover Word and PPT unsynced cases.','xml_caches':'<v> values are enumerated but are not by themselves a leak: spreadsheet cell values and formula caches naturally use <v>. No special judgement absent prompt/spec leakage evidence.'},'limitations':['XML structural comparison ignores text and rendered layout; embedded objects/media contents are not separately semantically examined.','This audit did not execute LibreOffice or regenerate candidate documents.']}
 (OUT/'multiasset_audit_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n'); return result
if __name__=='__main__': print(json.dumps(run()['counts'],ensure_ascii=False))
