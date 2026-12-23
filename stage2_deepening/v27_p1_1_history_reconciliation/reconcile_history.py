#!/usr/bin/env python3
"""Offline evidence reconciliation; all counts derive from input files."""
import argparse, json
from pathlib import Path

def load(p):
 try: return json.loads(p.read_text(encoding="utf-8"))
 except Exception: return None

def walk_records(x):
 if isinstance(x,dict):
  yield x
  for v in x.values(): yield from walk_records(v)
 elif isinstance(x,list):
  for v in x: yield from walk_records(v)

def truthy_pass(x):
 for k in ("strict_pass","passed","pass","success"):
  if k in x and isinstance(x[k],bool): return x[k]
 return None

def reconcile(root, stage_root=None):
 root=Path(root); stage_root=Path(stage_root) if stage_root else Path("/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening")
 slot_root=stage_root/"v25_6ind_evidence_2x2"
 files=sorted(f for f in slot_root.iterdir() if f.is_dir() for f in [f/"result.json"] if f.is_file()) if slot_root.is_dir() else []
 groups={}; industries={}
 arms=("centralized_cell","dispersed_cell","dispersed_comment","centralized_comment")
 for f in files:
  data=load(f)
  if not isinstance(data,dict): continue
  arm=next((x for x in arms if x in f.parent.name),None)
  industry=f.parent.name
  value=truthy_pass(data)
  if arm and value is not None:
   groups.setdefault(arm,[]).append(value); industries.setdefault(industry,{}).setdefault(arm,[]).append(value)
 def counts(d): return {a:{"observed":bool(d.get(a)),"n":len(d[a]) if d.get(a) else None,"strict_pass":sum(d[a]) if d.get(a) else None} for a in arms}
 new_industries={name:counts(byarm) for name,byarm in sorted(industries.items())}
 dev_names=("maritime_container_shipping","cold_chain_biologics_logistics")
 dev={}; found=[]
 for base in (stage_root,root):
  for name in dev_names:
   # Exact industry directory and arm children only; never recurse across batches/models.
   candidates=[base/name] if (base/name).is_dir() else []
   for d in candidates:
    rows=[]
    for sub in sorted(d.iterdir()):
     if sub.is_dir() and any(a in sub.name for a in arms):
      rf=sub/"result.json"
      if rf.is_file(): rows.append((rf,load(rf)))
    if rows: found.append((name,str(d),rows))
 for name in dev_names:
  matches=[x for x in found if x[0]==name]
  byarm={}
  for _,_,rows in matches:
   for f,data in rows:
    arm=next((x for x in arms if x in f.parent.name),None); val=truthy_pass(data) if isinstance(data,dict) else None
    if arm and val is not None: byarm.setdefault(arm,[]).append(val)
  dev[name]={"status":"recomputed_from_exact_directory" if byarm else "dev_2ind_unobserved","arms":counts(byarm),"source_directories":[m[1] for m in matches],"result_files":sum(len(m[2]) for m in matches)}
 old={"status":"scanned_v25_6ind_exact_slots","source_directory":str(slot_root),"result_files_found":len(files),"new_six_industries":new_industries,"arm_totals":counts(groups),"dev_two_industries":dev,"note":"Only first-level slot result.json files under v25_6ind_evidence_2x2 are counted for the six new industries. Development industries are searched separately in exact named directories and never merged."}
 ann=[]
 for base in (root,):
  for f in base.rglob("notes.json"):
   if "audit39" in f.as_posix().lower(): ann.append(str(f))
 vmat=[]
 for f in root.rglob("*.json"):
  if f.name.lower() in ("ablation.json","cases.json","matrix.json","results.json") and any(s in f.as_posix().lower() for s in ("audit34","audit35","v33")): vmat.append(str(f))
 return {"old96":old,"audit39":{"status":"source_annotation_files_found" if ann else "missing_source_annotations","annotation_files":ann,"manual_posthoc_review":"distinct from algorithmic screening pass rate","algorithmic_screening_pass_rate":None},"v33_audit34_audit35":{"status":"raw_matrix_files_found" if vmat else "unobserved","candidate_files":vmat,"coverage_count":None,"graph_count":None,"note":"Only raw case-level matrix can support recalculation; summary claims are not used."}}

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--root",default="/mnt/docker_disk/tmp/data/ICM2027"); ap.add_argument("--stage-root",default="/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening"); ap.add_argument("--output",default="history_reconciliation.json"); ap.add_argument("--old96-output",default="old96_reconciled.json"); a=ap.parse_args(); result=reconcile(a.root,a.stage_root); Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n"); Path(a.old96_output).write_text(json.dumps(result["old96"],ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__": main()
