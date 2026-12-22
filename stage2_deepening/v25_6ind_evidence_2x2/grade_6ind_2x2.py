from pathlib import Path
import importlib.util, json, shutil, tempfile
from openpyxl import load_workbook
BASE=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/dag_operator_fusion_v2_heterogeneous/v3_realistic/live_14_formula_identity/run_live.py')
spec=importlib.util.spec_from_file_location('semantic_grader',BASE);g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
def grade(slot, manifest, output, outdir):
 target=tuple(slot['target'].split('!',1)); inp=Path(slot.get('input',slot.get('file'))); out=Path(output); od=Path(outdir);od.mkdir(parents=True,exist_ok=True)
 raw=load_workbook(out,data_only=False)[target[0]][target[1]].value
 fixed=isinstance(raw,str) and raw.startswith('=') and g.canon_formula(raw)==g.canon_formula(slot['gold_formula'])
 changes,base_n,out_n=g.compare_non_target(inp,out,target)
 lo_input=od/'output_for_lo.xlsx';shutil.copy2(out,lo_input);g.clear_formula_cache(lo_input)
 recalc,errs=g.lo_recalc(lo_input,od/'lo_recalc',od/'lo_profile')
 formula=load_workbook(recalc,data_only=False)[target[0]][target[1]].value
 fixed_after=isinstance(formula,str) and g.canon_formula(formula)==g.canon_formula(slot['gold_formula'])
 ent=next(x for x in manifest['formula_cells'] if x['sheet']==target[0] and x['cell']==target[1]); driver_id=ent['upstream'][0]; driver=next(x for x in manifest['formula_cells'] if x['node_id']==driver_id and x['period']==ent['period'])
 cf=od/'upstream_xml_counterfactual.xlsx';shutil.copy2(recalc,cf);g.set_upstream_formula(cf,driver['sheet'],driver['cell'],1000000)
 pert,perr=g.lo_recalc(cf,od/'counterfactual_recalc',od/'counterfactual_profile')
 a=load_workbook(recalc,data_only=True)[target[0]][target[1]].value;b=load_workbook(pert,data_only=True)[target[0]][target[1]].value
 propagated=a!=b and not perr
 return {'target':slot['target'],'gold_formula':slot['gold_formula'],'returned_formula_before_lo':raw,'returned_formula_after_lo':formula,'target_fixed':fixed and fixed_after,'strict_pass':fixed and fixed_after and not changes and not errs and propagated and not perr,'changed_non_target_cells':len(changes),'input_semantic_cells':base_n,'output_semantic_cells':out_n,'non_target_examples':changes[:20],'lo_formula_errors':errs,'upstream_xml':{'driver':f"{driver['sheet']}!{driver['cell']}",'baseline_target':a,'perturbed_target':b,'propagated':propagated,'errors':perr}}
