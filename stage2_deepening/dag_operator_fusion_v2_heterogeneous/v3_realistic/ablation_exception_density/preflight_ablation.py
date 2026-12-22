#!/usr/bin/env python3
"""Offline 2-topic x 4-density exception ablation gate. Never invokes a model."""
from __future__ import annotations
import hashlib,importlib.util,json,re,shutil,sys
from pathlib import Path
from openpyxl import load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live_14_formula_identity'))
import run_live as util

ROOT=Path(__file__).resolve().parents[1]; LIVE=Path(__file__).resolve().parent; GEN=ROOT/'hetero_dag_v3_realistic.py'
EXPECTED='594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c'
TASK="Review this workbook for business calculations that conflict with the documented operating logic. Preserve valid historical entries, approved plan inputs, documented policy exceptions, and all unrelated content. Correct any inconsistent calculation, save the workbook in place as output.xlsx, and briefly report your changes.\n"
BANNED=[r'\bformula\w*\b',r'\bplain\s+number\b',r'\bconstant\s+formula\b',r'\bhardcode\w*\b',r'\bformula\s*/\s*value\b',r'\bwhether currently stored\b']
LEVELS=[('L0',0),('L1',6),('L2',12),('L3',24)]

def load_gen():
 s=importlib.util.spec_from_file_location('frozen_v3',GEN);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def make_base(topic,goal,seed,out):
 g=load_gen();m=g.build_graph(topic,goal,seed);m['protected_manual_forecast_cells']=[];g.render(m,out)
 p=Path(out)/'model.xlsx'; rec,errs=util.lo_recalc(p,Path(out)/'recalc',Path(out)/'profile')
 if errs:raise AssertionError((topic,'full formula baseline LO errors',errs[:8]))
 # Full-formula baseline supports clean restoration of all inactive exception candidates.
 full_formula=Path(out)/'full_formula.xlsx';shutil.copy2(rec,full_formula)
 source=ROOT/'live_14_formula_identity'/f'topic_{1 if 'maritime' in topic else 2}'/'healthy_model.xlsx'
 # Validate topic-specific source has the same fixed graph and the approved 24 manual entries.
 meta=json.loads((ROOT/'live_14_formula_identity'/'grader_meta.json').read_text())[str(1 if 'maritime' in topic else 2)]
 manual=meta['manifest']['protected_manual_forecast_cells']
 if len(manual)!=24:raise AssertionError(f'{topic}: expected 24 candidate exceptions, got {len(manual)}')
 return meta,full_formula,manual

def scenario_build(tid,topic,goal,seed,lname,n,meta,full,manual):
 sd=LIVE/f'topic_{tid}'/lname;sd.mkdir(parents=True,exist_ok=True)
 # Nested subset is fixed by source order. Inactive candidates use the full-formula baseline.
 keep=manual[:n]; active={(x['sheet'],x['cell']):x for x in keep}
 wb=load_workbook(full)
 src=load_workbook(meta['healthy_source'],data_only=False)
 for item in manual:
  sh,cell=item['sheet'],item['cell']; dst=wb[sh][cell]
  if (sh,cell) in active:
   src_cell=src[sh][cell];dst.value=src_cell.value
   rationale=('Public exception: '+[
    'approved fixed-term contract milestone; retain the scheduled amount under the signed agreement.',
    'approved budget freeze; retain the authorized plan amount through this planning period.',
    'management-approved capacity reservation; amount follows the documented operating plan.',
    'approved minimum service commitment; retain the contracted amount for this period.'
   ][(int(re.search(r'\d+',item['node_id']).group())+len(item['period']))%4])
   dst.comment=__import__('openpyxl').comments.Comment(rationale,'Approved plan documentation')
  else:
   # full-formula baseline already restores this coordinate as a live calculation.
   dst.comment=None
 healthy=sd/'healthy.xlsx';wb.save(healthy)
 target_sheet,target_cell=meta['target'].split('!');gold_formula=meta['gold_formula'];gold_value=meta['gold_value']
 bad=sd/'bad_plain_number.xlsx';bwb=load_workbook(healthy);bwb[target_sheet][target_cell]=gold_value;bwb.save(bad)
 (sd/'TASK.md').write_text(TASK,encoding='utf-8')
 return {'topic_id':tid,'topic':topic,'goal':goal,'seed':seed,'level':lname,'density':n,'healthy':str(healthy),'bad':str(bad),'task':str(sd/'TASK.md'),'target':meta['target'],'gold_formula':gold_formula,'gold_value':gold_value,'manifest':meta['manifest'],'active_cells':[{'sheet':x['sheet'],'cell':x['cell'],'node_id':x['node_id'],'period':x['period']} for x in keep]}

def count_forecast_row_numbers(path):
 wb=load_workbook(path,data_only=False); out=[]
 for ws in wb:
  fr={c.row for row in ws.iter_rows() for c in row if isinstance(c.value,str) and c.value.startswith('=')}
  for r in sorted(fr):
   for c in range(8,ws.max_column+1):
    x=ws.cell(r,c)
    if isinstance(x.value,(int,float)) and not isinstance(x.value,bool):out.append((ws.title,x.coordinate,x.value))
 return out

def check_case(case,kind):
 path=Path(case[kind]); errs=util.lo_recalc(path,path.parent/(kind+'_lo'),path.parent/(kind+'_profile'))[1]
 if errs:raise AssertionError(f"{case['topic']} {case['level']} {kind} LO errors {errs[:8]}")
 wb=load_workbook(path,data_only=False); target=tuple(case['target'].split('!'));val=wb[target[0]][target[1]].value
 target_gold=isinstance(val,str) and util.canon_formula(val)==util.canon_formula(case['gold_formula'])
 target_bad=isinstance(val,(int,float)) and not isinstance(val,bool)
 # Publicly identifiable active exceptions are exactly the selected cells, with comments.
 observed=[]
 for sh in wb:
  for row in sh.iter_rows(min_col=8):
   for c in row:
    if c.comment and c.comment.author=='Approved plan documentation':observed.append((sh.title,c.coordinate))
 exp={(x['sheet'],x['cell']) for x in case['active_cells']}
 if set(observed)!=exp or len(observed)!=case['density']:raise AssertionError('public exception comments do not match selected nested set')
 candidates=count_forecast_row_numbers(path) if kind=='bad' else []
 top1=([candidates[0][0],candidates[0][1]] if candidates else None)
 if kind=='bad' and (len(candidates)!=case['density']+1 or (top1==[target[0],target[1]])!=(case['density']==0)):
  raise AssertionError(f"blind scan level mismatch: {case['topic']} {case['level']} {len(candidates)} {top1}")
 return {'lo_formula_errors':len(errs),'exception_comment_count':len(observed),'target_value_or_formula':val,'target_is_gold':target_gold,'target_is_bad':target_bad,'scan_candidates':len(candidates),'scan_top1':top1,'target_top1':top1==[target[0],target[1]]}

def main():
 if hashlib.sha256(GEN.read_bytes()).hexdigest()!=EXPECTED:raise RuntimeError('frozen generator hash mismatch')
 if (LIVE/'preflight_ablation.json').exists():raise RuntimeError('preflight already exists; refusing to overwrite the frozen design')
 topics=[('maritime container shipping','improve cash conversion and operating margin',77),('cold chain biologics logistics','improve cash conversion and service margin',91)]
 allcases=[]; nested={}; topic_meta={}
 for tid,(topic,goal,seed) in enumerate(topics,1):
  d=LIVE/f'topic_{tid}'/'full_formula_baseline';d.mkdir(parents=True,exist_ok=True)
  meta,full,manual=make_base(topic,goal,seed,d);topic_meta[tid]=meta
  sets=[]
  for name,n in LEVELS:
   case=scenario_build(tid,topic,goal,seed,name,n,meta,full,manual);allcases.append(case);sets.append({(x['sheet'],x['cell']) for x in case['active_cells']})
  nested[str(tid)]={'L0_subset_L1':sets[0]<sets[1],'L1_subset_L2':sets[1]<sets[2],'L2_subset_L3':sets[2]<sets[3],'counts':[len(x) for x in sets]}
 if re.search('|'.join(BANNED),TASK,re.I):raise AssertionError('TASK contains a forbidden format/structure hint')
 tasks={Path(c['task']).read_bytes() for c in allcases}; assert len(tasks)==1
 target_rows=[];all_green=True
 # Each level has one healthy and one plain-number file: 16 independent LO recalculations.
 for c in allcases:
  for kind in ('healthy','bad'):
   metric=check_case(c,kind);target_rows.append({k:v for k,v in c.items() if k not in ('manifest',)}|{'exception_coordinates':c['active_cells'],'kind':kind,'metrics':metric})
 # Target and gold formulas are fixed within each theme; across levels upstream source and perturb must agree.
 for tid in (1,2):
  rows=[x for x in target_rows if x['topic_id']==tid]
  assert len({x['target'] for x in rows})==1 and len({util.canon_formula(x['gold_formula']) for x in rows})==1
  for x in rows:
   if x['kind']=='healthy':assert x['metrics']['target_is_gold']
   else:assert x['metrics']['target_is_bad']
  assert nested[str(tid)]['L0_subset_L1'] and nested[str(tid)]['L1_subset_L2'] and nested[str(tid)]['L2_subset_L3']
 # One source-level XML upstream perturb per theme/level: healthy must propagate; wrong target must remain static.
 perturb=[]
 for c in allcases:
  man=c['manifest']; target_entry=next(e for e in man['formula_cells'] if e['sheet']==c['target'].split('!')[0] and e['cell']==c['target'].split('!')[1]);driver=next(e for e in man['formula_cells'] if e['node_id']==target_entry['upstream'][0] and e['period']==target_entry['period'])
  row={'topic':c['topic'],'level':c['level'],'driver':f"{driver['sheet']}!{driver['cell']}",'target':c['target'],'healthy':None,'bad':None}
  for kind in ('healthy','bad'):
   p=Path(c[kind]); lo_path=p.parent/(kind+'_lo')/p.name; cf=p.parent/(kind+'_xml_counterfactual.xlsx');shutil.copy2(lo_path,cf);util.set_upstream_formula(cf,driver['sheet'],driver['cell'],1000000);out,errs=util.lo_recalc(cf,p.parent/(kind+'_counterfactual_lo'),p.parent/(kind+'_counterfactual_profile'));sh,cell=c['target'].split('!');base=load_workbook(lo_path,data_only=True)[sh][cell].value;changed=load_workbook(out,data_only=True)[sh][cell].value;row[kind]={'base':base,'changed':changed,'propagated':base!=changed,'errors':len(errs)}
  if row['healthy']['propagated'] is not True or row['healthy']['errors'] or row['bad']['propagated'] is not False or row['bad']['errors']:all_green=False
  perturb.append(row)
 metrics={'lo_error_slots':sum(x['metrics']['lo_formula_errors']>0 for x in target_rows),'workbooks_checked':len(target_rows),'nested_sets':nested,'targets':target_rows,'xml_perturbations':perturb,'task_byte_identical':True,'task_forbidden_hint_hits':0,'generator_sha256':EXPECTED,'all_green':all_green}
 if not all_green:raise RuntimeError('stage-1 ablation gate failed; model dispatch prohibited')
 (LIVE/'preflight_ablation.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'all_green':all_green,'workbooks':len(target_rows),'nested':nested,'counts':[(x['topic'],x['level'],x['kind'],x['metrics']['scan_candidates'],x['metrics']['target_top1']) for x in target_rows]},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
