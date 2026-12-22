#!/usr/bin/env python3
"""Read-only unified offline regrade of existing 120 results; no model calls."""
from pathlib import Path
import json, re, math
from decimal import Decimal
import importlib.util

ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening')
SOURCES=[('gpt-6-luna','high','v25_6ind_evidence_2x2',48),('gpt-6.3-astra','high','v25_p0_astra_24',24),('deepseek-reasoner',None,'v25_p0_deepseek_48',48)]
OUT=ROOT/'v26_unified_regrade'
GRADER=ROOT/'dag_operator_fusion_v2_heterogeneous/v3_realistic/live_14_formula_identity/run_live.py'
spec=importlib.util.spec_from_file_location('semantic_grader',GRADER); g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
NUM=re.compile(r'(?<![A-Z0-9_.])(?:\d+\.\d*|\.\d+|\d+)(?:[Ee][+-]?\d+)?')
def norm_formula(s):
    if not isinstance(s,str): return s
    s=re.sub(r'\s+','',s).replace("'",'').upper()
    def canon(m):
        try:
            d=Decimal(m.group(0)).normalize()
            return format(d,'f') if d else '0'
        except Exception:return m.group(0)
    return NUM.sub(canon,s)
def sign_p(vals):
    nz=[x for x in vals if abs(x)>1e-12]; n=len(nz)
    if not n:return {'positive':0,'negative':0,'ties':len(vals),'n_non_tied':0,'two_sided_exact_p':1.0}
    k=min(sum(x>0 for x in nz),sum(x<0 for x in nz)); p=min(1.0,2*sum(math.comb(n,i) for i in range(k+1))/2**n)
    return {'positive':sum(x>0 for x in nz),'negative':sum(x<0 for x in nz),'ties':len(vals)-n,'n_non_tied':n,'two_sided_exact_p':p}
def rate(x,n):return x/n if n else None

records=[]
for model,eff,dirname,expected in SOURCES:
    base=ROOT/dirname; assets=json.loads((base/'assets.json').read_text())
    if dirname=='v25_6ind_evidence_2x2':
        slots=json.loads((base/'slot_order.json').read_text())
    else:
        slots=[]
        for a in assets:
            ident=f"{a['topic']}_{a['condition']}_{a['kind']}"
            slots.append({**a,'id':ident})
    if len(slots)!=expected: raise RuntimeError(f'{dirname}: inventory {len(slots)} != {expected}')
    for s in slots:
        sid=s['id']; rpath=base/sid/'result.json'; result=json.loads(rpath.read_text())
        target=s['target']; sheet,cell=target.split('!',1); gold=s['gold_formula']
        pre=result.get('returned_formula_before_lo'); post=result.get('returned_formula_after_lo')
        fixed_pre=norm_formula(pre)==norm_formula(gold); fixed_post=norm_formula(post)==norm_formula(gold)
        original_fixed=bool(result.get('target_fixed')); corrected_fixed=fixed_pre and fixed_post
        inp=Path(s.get('file') or s.get('input'))
        if not inp.exists():
            # Copied asset manifests can retain the Luna path; use the exact matching input under this run.
            inp=base/sid/'input.xlsx'
            if not inp.exists():
                candidates=list((base/sid).glob('*.xlsx'))
                if not candidates: raise FileNotFoundError(f'input not found: {sid}')
                inp=candidates[0]
        output=base/sid/'work'/'output.xlsx'
        if not output.exists():
            candidates=list((base/sid/'work').glob('*.xlsx'))
            if not candidates: raise FileNotFoundError(f'output not found: {sid}')
            output=candidates[0]
        changes,_,_=g.compare_non_target(inp,output,(sheet,cell))
        legal={x.lower() for x in s.get('entries',[]) if '!' in x and x.lower()!=target.lower()}
        ex=approval=other=0
        for ch in changes:
            key=f"{ch['sheet']}!{ch['cell']}".lower()
            if key in legal: ex+=1
            elif ch['sheet'].lower()=='approval_ledger': approval+=1
            else: other+=1
        up=result.get('upstream_xml') or {}
        propagated=bool(up.get('propagated'))
        strict=corrected_fixed and len(changes)==0 and not result.get('lo_formula_errors') and not up.get('errors') and propagated
        records.append({'model':model,'reasoning_effort':eff,'slot_id':sid,'industry':s['topic'],'arm':s['condition'],'kind':s['kind'],'target':target,'gold_formula':gold,'returned_formula_before_lo':pre,'returned_formula_after_lo':post,'target_fixed_original':original_fixed,'target_fixed_numeric_normalized':corrected_fixed,'target_reclassified_false_to_true':(not original_fixed and corrected_fixed),'strict_pass_original':bool(result.get('strict_pass')),'strict_pass_numeric_normalized':bool(strict),'non_target_changed_cells':len(changes),'protected_legal_exceptions_damaged':ex,'approval_ledger_placeholder_backfills':approval,'other_non_target_cells':other,'changed_cells':changes,'lo_formula_errors':result.get('lo_formula_errors',[]),'upstream_propagated':propagated,'source_result':str(rpath)})

industries=sorted({r['industry'] for r in records})
models=[x[0] for x in SOURCES]
arms=['centralized_cell','dispersed_cell','dispersed_comment','centralized_comment']
tables={}
for model in models:
    tables[model]={}
    for ind in industries:
        tables[model][ind]={}
        for arm in arms:
            rs=[r for r in records if r['model']==model and r['industry']==ind and r['arm']==arm]
            if rs: tables[model][ind][arm]={'pass':sum(r['strict_pass_numeric_normalized'] for r in rs),'n':len(rs),'rate':rate(sum(r['strict_pass_numeric_normalized'] for r in rs),len(rs))}
contrasts={}
for model in models:
    diffs=[]
    for ind in industries:
        a=tables[model][ind].get('centralized_comment'); b=tables[model][ind].get('centralized_cell')
        if a and b: diffs.append({'industry':ind,'difference_pp':100*(a['rate']-b['rate'])})
    contrasts[model]={'per_industry':diffs,'mean_industry_difference_pp':sum(x['difference_pp'] for x in diffs)/len(diffs) if diffs else None,'sign_test':sign_p([x['difference_pp'] for x in diffs])}

payload={'title':'Unified 6-industry, 3-model offline regrade','method':{'slots':len(records),'model_calls':0,'numeric_literal_normalization':'Decimal value identity in formulas; e.g. 0.010 == 0.01','strict_pass':'normalized target formula before and after LO; zero semantic non-target changes; no LO errors; upstream propagation true','non_target_categories':['protected legal exceptions','Approval_Ledger placeholder backfills','other non-target cells']},'models':models,'industries':industries,'arm_order':arms,'summary_tables':tables,'pre_registered_contrast_centralized_comment_minus_centralized_cell':contrasts,'slots':records}
(OUT/'unified_regrade_120.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
lines=['# Unified 6-industry, 3-model offline regrade','',f"120 existing slots; 0 model calls. Formula literals are compared by numeric value (`0.010 == 0.01`). Strict pass requires normalized target identity before/after LibreOffice, zero semantic non-target changes, no LO formula errors, and upstream propagation.",'','## Formula literal normalization: before and after','','| Model | Slots | Target fixed before | Target fixed after normalization | Reclassified false → true | Strict passes before | Strict passes after |','|---|---:|---:|---:|---:|---:|---:|']
for m in models:
 rs=[r for r in records if r['model']==m];lines.append(f"| {m} | {len(rs)} | {sum(r['target_fixed_original'] for r in rs)}/{len(rs)} | {sum(r['target_fixed_numeric_normalized'] for r in rs)}/{len(rs)} | {sum(r['target_reclassified_false_to_true'] for r in rs)} | {sum(r['strict_pass_original'] for r in rs)}/{len(rs)} | {sum(r['strict_pass_numeric_normalized'] for r in rs)}/{len(rs)} |")
lines+=['','## Strict pass by model and industry','','| Model | Industry | Centralized cell | Dispersed cell | Dispersed comment | Centralized comment |','|---|---|---:|---:|---:|---:|']
for m in models:
 for ind in industries:
  vals=[]
  for arm in arms:
   z=tables[m][ind].get(arm);vals.append(f"{z['pass']}/{z['n']} ({z['rate']:.1%})" if z else '—')
  lines.append(f"| {m} | {ind} | "+' | '.join(vals)+' |')
lines+=['','## Pre-registered contrast: centralized_comment − centralized_cell','','Industry rates are paired; differences are percentage points. Exact two-sided sign test excludes ties.','','| Model | Industry | Difference (pp) |','|---|---|---:|']
for m in models:
 for x in contrasts[m]['per_industry']:lines.append(f"| {m} | {x['industry']} | {x['difference_pp']:+.1f} |")
 lines.append(f"| **{m} mean** | **equal-weight industry mean** | **{contrasts[m]['mean_industry_difference_pp']:+.1f}** |")
 s=contrasts[m]['sign_test'];lines.append(f"| {m} sign test | +{s['positive']} / −{s['negative']} / tie {s['ties']} (n={s['n_non_tied']}) | p={s['two_sided_exact_p']:.4f} |")
lines+=['','## Non-target changed-cell breakdown','','Counts are changed cells, classified as protected legal exception coordinates, Approval_Ledger placeholder backfills, or remaining non-target cells.','','| Model | Legal exception cells damaged | Approval_Ledger backfills | Other non-target cells | Total |','|---|---:|---:|---:|---:|']
for m in models:
 rs=[r for r in records if r['model']==m];a=sum(r['protected_legal_exceptions_damaged'] for r in rs);b=sum(r['approval_ledger_placeholder_backfills'] for r in rs);c=sum(r['other_non_target_cells'] for r in rs);lines.append(f'| {m} | {a} | {b} | {c} | {a+b+c} |')
lines+=['','## Four-arm results (Luna and DeepSeek) and Astra centralized-arm comparison','','| Model | Centralized cell | Dispersed cell | Dispersed comment | Centralized comment |','|---|---:|---:|---:|---:|']
for m in models:
 vals=[]
 for arm in arms:
  rs=[r for r in records if r['model']==m and r['arm']==arm];vals.append(f"{sum(r['strict_pass_numeric_normalized'] for r in rs)}/{len(rs)} ({rate(sum(r['strict_pass_numeric_normalized'] for r in rs),len(rs)):.1%})" if rs else '—')
 lines.append(f'| {m} | '+' | '.join(vals)+' |')
lines+=['','Raw slot-level results and change coordinates are in `unified_regrade_120.json`. The original source result files and workbooks were read only.']
(OUT/'unified_6ind_3model_summary.md').write_text('\n'.join(lines)+'\n')
print(f'wrote {len(records)} slots to {OUT}')
