#!/usr/bin/env python3
"""Evidence-preserving offline inventory/replay for the 192 coverage slots."""
import sys, json, csv, hashlib, subprocess, tempfile, shutil, os, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, '/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v27_p0_preflight_and_comparator_fix')
from strict_comparator import strict_compare, normalize_formula
from openpyxl import load_workbook
ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening')
OUT=ROOT/'v27_p0_raw_replay_192'; INDEX=ROOT/'v26_3_p0_coverage_fix/slot_cf_coverage_192_v2.json'
BATCHES={('v26_unified_regrade','gpt-6-luna'):'v25_6ind_evidence_2x2',('v26_unified_regrade','deepseek-reasoner'):'v25_p0_deepseek_48',('v26_unified_regrade','gpt-6.3-astra'):'v25_p0_astra_24',('v25_p0_v4_confirm72','gpt-6-luna'):'v25_p0_v4_confirm72'}
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''): h.update(b)
 return h.hexdigest()
def loadj(p):
 try:return json.loads(Path(p).read_text())
 except:return None
def classify_kind(run_id, metadata_kind):
 if metadata_kind not in ('bad','healthy'): raise ValueError(f'unsupported metadata kind for {run_id}: {metadata_kind!r}')
 return metadata_kind
def main():
 if '--reclassify-only' in sys.argv:
  reclassify_only(); return
 idx=loadj(INDEX); rows=[]
 for r in idx['records']:
  batch=r['batch']; src=Path(r.get('source_result') or ''); result=loadj(src) if src.is_file() else None
  # Resolve only under the specified batch and only by exact id/run directory.
  d=ROOT/BATCHES.get((batch,r.get('model')),'__missing__'); run=r['run_id']; dirs=[src.parent] if src.is_file() and src.parent.name.startswith(run) else [p for p in [d/run,d/(run+'_Ours'),d/(run+'_Baseline'),d/(run+'_Baselineplus')] if p.is_dir()]
  directory=dirs[0] if len(dirs)==1 else None
  session=directory/'session.jsonl' if directory and (directory/'session.jsonl').is_file() else None
  xlsx=[]
  if directory:
   # Explicit task metadata filenames only; output candidate is accepted when exact work/output.xlsx.
   for rel in ('work/output.xlsx',):
    q=directory/rel
    if q.is_file(): xlsx.append(str(q.resolve()))
  # Assets file is parsed by exact topic/condition/kind; v4 arms map via run_id stem.
  input_path=None; assets=loadj((ROOT/'v25_6ind_evidence_2x2/assets.json') if batch=='v25_p0_v4_confirm72' else (d/'assets.json'))
  condition=r.get('arm'); topic=r.get('industry') or (result or {}).get('topic'); kind=r.get('kind') or (result or {}).get('kind')
  if batch=='v25_p0_v4_confirm72':
   condition=next((c for c in ('centralized_comment','centralized_cell','dispersed_comment','dispersed_cell') if '_'+c+'_' in run),None)
  if isinstance(assets,list):
   matches=[a for a in assets if a.get('topic')==topic and a.get('condition')==condition and a.get('kind')==kind]
   paths=list(dict.fromkeys(str(Path(a['file']).resolve()) for a in matches if a.get('file') and Path(a['file']).is_file()))
   if len(paths)==1: input_path=paths[0]
  # Submission must be unique among exact conventional outputs, never arbitrary directory discovery.
  subs=list(dict.fromkeys(xlsx)); submission=subs[0] if len(subs)==1 else None
  target=(result or {}).get('target') or ''
  ts,tc=(target.rsplit('!',1) if '!' in target else ('',''))
  status='unobserved'; reason=[]
  if directory is None: reason.append('run directory missing or ambiguous')
  if input_path is None: reason.append('input_xlsx not uniquely disclosed by exact assets match')
  if submission is None: reason.append('submission_xlsx not uniquely found among explicit output names')
  if session is None: reason.append('session.jsonl missing')
  row={**{k:r.get(k) for k in ('batch','model','arm','run_id')},'input_xlsx':input_path,'submission_xlsx':submission,'session_jsonl':str(session) if session else None,'binding_status':'unique' if input_path and submission and session else ('ambiguous' if len(dirs)>1 or len(subs)>1 else 'unobserved'),'binding_reason':'; '.join(reason),'target':target,'strict':None,'sha256':{},'lo_exit_code':None,'baseline_value':None,'perturbed_value':None,'formula_error_count':None,'formula_check':None,'category':'technical_missing'}
  row['kind']=r.get('kind'); row['result_kind']=(result or {}).get('kind')
  if row['result_kind'] is not None and row['kind']!=row['result_kind']:
   raise ValueError(f"kind mismatch for {run}: index={row['kind']!r}, result.json={row['result_kind']!r}")
  if input_path and submission:
   try:
    # protected cells are sourced from the matched task metadata entries.
    prot=[]
    if isinstance(assets,list):
     for a in assets:
      if a.get('topic')==topic and a.get('condition')==condition and a.get('kind')==kind: prot=a.get('entries',[]); row['protected_cells']=prot; row['asset_target']=a.get('target'); row['driver_cell']=(result or {}).get('upstream_xml',{}).get('driver'); break
    comp=strict_compare(Path(input_path),Path(submission),ts,tc,prot,ledger_sheets=('Approval_Ledger',))
    row['strict']=comp; row['category']='replayed'
    row['sha256']={'input':sha(input_path),'submission':sha(submission)}
    wb=load_workbook(submission,data_only=False,read_only=False)
    v=wb[ts][tc].value if ts in wb.sheetnames and tc else None
    row['formula_check']={'target_formula':v,'normalized':normalize_formula(v),'matches_gold':normalize_formula(v)==normalize_formula((result or {}).get('gold_formula'))}
    row['formula_error_count']=sum(1 for ws in wb.worksheets for line in ws.iter_rows() for c in line if c.data_type=='e')
    wb.close()
   except Exception as e: row['binding_reason']+='; replay error: '+repr(e)
  rows.append(row)
 # Every unique submission is recalculated twice by LO with fresh isolated profiles.
 def recalc(path, sh, cell):
  with tempfile.TemporaryDirectory(prefix='v27lo_') as td:
   prof=Path(td)/'profile'; out=Path(td)/'out'; out.mkdir(); cmd=['libreoffice',f'-env:UserInstallation=file://{prof}','--headless','--convert-to','xlsx','--outdir',str(out),str(path)]
   cp=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180); dest=out/Path(path).name
   if not dest.exists(): return cp.returncode, None, None
   wb=load_workbook(dest,data_only=True); value=wb[sh][cell].value if sh in wb.sheetnames else None
   errors=sum(1 for ws in wb.worksheets for line in ws.iter_rows() for c in line if c.data_type=='e' or (isinstance(c.value,str) and re.fullmatch(r'#(?:NULL!|DIV/0!|VALUE!|REF!|NAME\?|NUM!|N/A|SPILL!|CALC!)',c.value)) or (isinstance(c.value,str) and re.fullmatch(r'Err:\s*\d+',c.value)))
   wb.close(); return cp.returncode,value,errors
 def work(row):
  if row.get('binding_status')!='unique' or not row.get('submission_xlsx'): return
  sub=Path(row['submission_xlsx']); target=row.get('target',''); sh,cell=target.rsplit('!',1) if '!' in target else ('','')
  try: rc,base,errors=recalc(sub,sh,cell)
  except Exception as e: rc,base,errors=1,None,None; row['lo_base_error']=repr(e)
  row['lo_base_exit_code']=int(rc); row['baseline_value']=base; row['formula_error_count']=errors
  drv=row.get('driver_cell'); pert=None; prc=None
  if drv and '!' in drv:
   dsh,dcell=drv.rsplit('!',1)
   with tempfile.TemporaryDirectory(prefix='v27pert_') as td:
    tmp=Path(td)/sub.name; shutil.copy2(sub,tmp); wb=load_workbook(tmp); wb[dsh][dcell]=1000000; wb.save(tmp); wb.close(); row['perturbed_sha256']=sha(tmp)
    try: prc,pert,_=recalc(tmp,sh,cell)
    except Exception as e: prc,pert=1,None; row['lo_pert_error']=repr(e)
  row['lo_pert_exit_code']=int(prc) if prc is not None else None; row['perturbed_value']=pert
  row['propagated']=pert is not None and base is not None and pert!=base and not str(pert).startswith('#')
 with ThreadPoolExecutor(max_workers=8) as ex:
  fs=[ex.submit(work,row) for row in rows]
  for f in as_completed(fs): f.result()
 (OUT/'raw_replay_192.json').write_text(json.dumps({'slots':rows,'slot_count':len(rows),'observed_replay_count':sum(x['strict'] is not None for x in rows)},ensure_ascii=False,indent=2,default=str))
 fields=sorted(set().union(*(x.keys() for x in rows)))
 with open(OUT/'raw_replay_192.csv','w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows([{k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in x.items()} for x in rows])

KEY=('batch','model','arm','run_id')
def key(row):
 k=tuple(row.get(f) for f in KEY)
 if not all(k): raise ValueError(f'missing key field {k}')
 return k
def index_unique(rows):
 ix={}
 for r in rows:
  k=key(r)
  if k in ix: raise ValueError(f'duplicate {k}')
  ix[k]=r
 return ix

def reclassify_only():
 """Recompute strict classifications from saved bindings without any LO calls."""
 p=OUT/'raw_replay_192.json'; data=loadj(p); rows=data['slots']
 metadata=index_unique(loadj(INDEX)['records']); bound=index_unique(rows)
 if len(bound)!=192 or bound.keys()!=metadata.keys(): raise ValueError(f'coverage mismatch {bound.keys() ^ metadata.keys()}')
 for row in rows:
  meta=metadata[key(row)]
  if row['sha256']!={'input':sha(row['input_xlsx']),'submission':sha(row['submission_xlsx'])}: raise ValueError(key(row))
  row['kind']=meta.get('kind')
  result=loadj(meta.get('source_result')) if meta.get('source_result') else None
  row['result_kind']=(result or {}).get('kind')
  if row['result_kind'] is not None and row['result_kind']!=row['kind']:
   raise ValueError(f"kind mismatch for {row.get('run_id')}: index={row['kind']!r}, result.json={row['result_kind']!r}")
  if row.get('binding_status')!='unique' or not row.get('input_xlsx') or not row.get('submission_xlsx'): continue
  sh,cell=row['target'].rsplit('!',1)
  comp=strict_compare(Path(row['input_xlsx']),Path(row['submission_xlsx']),sh,cell,row.get('protected_cells',[]),ledger_sheets=('Approval_Ledger',))
  counts={k:0 for k in ('legal_exception','approval_ledger','comment_change','sheet_state_change','other')}
  for change in comp['changes']:
   cat=change['category']; counts[cat if cat in counts else 'other']+=1
  wb0=load_workbook(row['input_xlsx'],data_only=False); wb1=load_workbook(row['submission_xlsx'],data_only=False)
  original=wb0[sh][cell].value; submitted=wb1[sh][cell].value; wb0.close();wb1.close()
  gold=normalize_formula(submitted)==normalize_formula(result['gold_formula'])
  row['formula_check']['matches_gold']=gold
  unchanged=normalize_formula(original)==normalize_formula(submitted)
  bad=classify_kind(row['run_id'],row.get('kind'))=='bad'; propagated=row.get('propagated') is True
  no_errors=row.get('formula_error_count')==0
  target_ok=(gold and propagated) if bad else (gold and unchanged)
  comp['raw_passed']=comp['passed']; comp['passed']=bool(comp['passed'] and target_ok and no_errors)
  row['strict_compare_passed_raw']=comp['raw_passed']; row['strict']=comp; row['strict_category_counts']=counts
  row.setdefault('formula_check',{})['unchanged_from_input']=unchanged; row['formula_check']['target_legal']=gold
  row['overall_strict_pass']=comp['passed']
  row['strict_gate']={'raw_non_target_changes_zero':comp['raw_passed'],'target_formula_matches_gold':gold,'target_unchanged_from_input':unchanged,'lo_propagated':propagated if bad else None,'formula_error_count_zero':no_errors,'is_bad':bad}
 data['strict_pass_definition']='zero strict_compare changes, including legal_exception, and formula_error_count==0; bad requires target_formula matches gold and LO propagated; healthy requires target formula matches gold and remains unchanged from input'
 data['strict_reclassification_only']=True
 p.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str))
 fields=sorted(set().union(*(r.keys() for r in rows)))
 with open(OUT/'raw_replay_192.csv','w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
  w.writerows([{k:json.dumps(v,ensure_ascii=False,default=str) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows])

 from replay_report import report
 report()

if __name__=='__main__': main()
