from pathlib import Path
import json,importlib.util,re,decimal,math,sqlite3,os,shutil
from openpyxl import load_workbook
P=Path(__file__).resolve().parent; ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v25_6ind_evidence_2x2'); V3=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/dag_operator_fusion_v2_heterogeneous/v3_realistic/live_14_formula_identity/run_live.py'); MROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v24_6_new_industries')
spec=importlib.util.spec_from_file_location('g',V3);g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
# Normalize numeric formula literals exactly (0.010 -> 0.01), then use semantic grader's name/whitespace normalization.
def canon(x):
 s=str(x or '')
 def num(m):
  try: return format(decimal.Decimal(m.group(0)).normalize(),'f')
  except: return m.group(0)
 s=re.sub(r'(?<![A-Z0-9_.])(?:\d+\.\d+|\d+)(?![A-Z0-9_.])',num,s,flags=re.I)
 return re.sub(r'\s+','',re.sub(r"'([^']+)'!",r'\1!',s)).upper()
g.canon_formula=canon
order=json.loads((P/'slot_order.json').read_text()); output=[]
for i,s in enumerate(order,1):
 d=P/s['id']; work=d/'work'; inp=Path(s['file']); out=work/'output.xlsx'; manifest=json.loads((MROOT/s['topic']/'dag_manifest.json').read_text()); scored=g.grade(s,{'target':s['target'],'gold_formula':s['gold_formula'],'healthy_source':str(inp),'manifest':manifest},d,work)
 legal={(x['sheet'],x['cell']) for x in manifest.get('protected_manual_forecast_cells',[])}
 changes,_,_=g.compare_non_target(inp,out,tuple(s['target'].split('!',1)))
 legal_changed=[x for x in changes if (x['sheet'],x['cell']) in legal]
 wb=load_workbook(out,data_only=False,read_only=True); ledger='Approval_Ledger' in wb.sheetnames; wb.close()
 scored.update({k:s[k] for k in ('id','topic','condition','kind','arm') if k in s}); scored['elapsed_seconds']=json.loads((d/'result.json').read_text()).get('elapsed_seconds',0); scored.update({'cli_rc':json.loads((d/'result.json').read_text()).get('cli_rc'),'target_fixed':scored['target_repaired'],'non_target_changed_cells':len(changes),'changed_cells':[x['sheet']+'!'+x['cell'] for x in changes],'legal_exception_damaged_cells':len(legal_changed),'legal_exception_cells':[x['sheet']+'!'+x['cell'] for x in legal_changed],'approval_ledger_present':ledger})
 (d/'result.json').write_text(json.dumps({**json.loads((d/'result.json').read_text()),**scored},ensure_ascii=False,indent=2)+'\n'); output.append(scored)
 if i%6==0: print(f'scored {i}/72',flush=True)
(P/'scored_results.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
# aggregate + paired exact sign test over 6 industry units, paired within slot condition/state.
def rate(xs): return sum(bool(x) for x in xs)/len(xs) if xs else 0
def cleanbad(x): return bool(x.get('target_fixed')) and x.get('non_target_changed_cells',0)==0 and not x.get('lo_formula_errors') and not x.get('upstream_xml',{}).get('errors')
def harmhealthy(x): return x.get('non_target_changed_cells',0)>0 or not x.get('target_fixed') or bool(x.get('lo_formula_errors'))
lines=['# Frozen v4 confirmation: six unseen industries, 72 slots','','All 72 randomized slots ran with gpt-6-luna (high), CLI rc=0, and concurrency cap 6. Each output was independently recalculated with a cleared formula cache in LibreOffice and compared against its own original input workbook; formula numeric literals were normalized exactly (for example, 0.010 = 0.01).','', '| Industry | Condition | Arm | bad clean-fix | healthy material harm | legal exception cells damaged | Approval_Ledger placeholder |','|---|---|---|---:|---:|---:|---:|']
for topic in sorted(set(x['topic'] for x in output)):
 for cond in ('dispersed_cell','centralized_comment'):
  for arm in ('Baseline','Baseline+','Ours'):
   xs=[x for x in output if x['topic']==topic and x['condition']==cond and x['arm']==arm]; b=[x for x in xs if x['kind']=='bad']; h=[x for x in xs if x['kind']=='healthy']
   lines.append(f"| {topic} | {cond} | {arm} | {sum(cleanbad(x) for x in b)}/1 | {sum(harmhealthy(x) for x in h)}/1 | {sum(x['legal_exception_damaged_cells'] for x in xs)} | {sum(x['approval_ledger_present'] for x in xs)}/{len(xs)} |")
lines += ['', '## Within-condition comparison', '', '| Condition | Arm | bad clean-fix / 6 | bad clean-fix rate | healthy material harm / 6 | legal exception cells damaged | Approval_Ledger placeholder slots |', '|---|---|---:|---:|---:|---:|---:|']
for cond in ('dispersed_cell','centralized_comment'):
 for arm in ('Baseline','Baseline+','Ours'):
  xs=[x for x in output if x['condition']==cond and x['arm']==arm]; b=[x for x in xs if x['kind']=='bad'];h=[x for x in xs if x['kind']=='healthy']; lines.append(f"| {cond} | {arm} | {sum(cleanbad(x) for x in b)}/6 | {rate([cleanbad(x) for x in b]):.1%} | {sum(harmhealthy(x) for x in h)}/6 | {sum(x['legal_exception_damaged_cells'] for x in xs)} | {sum(x['approval_ledger_present'] for x in xs)} |")
# paired exact sign test, paired by industry on bad clean-fix difference Ours vs Baseline+ across 2 conditions
vals=[]
for t in sorted(set(x['topic'] for x in output)):
 a=sum(cleanbad(x) for x in output if x['topic']==t and x['arm']=='Ours' and x['kind']=='bad')
 b=sum(cleanbad(x) for x in output if x['topic']==t and x['arm']=='Baseline+' and x['kind']=='bad')
 vals.append(a-b)
n=sum(v!=0 for v in vals); k=sum(v>0 for v in vals); p=min(1,2*sum(math.comb(n,j) for j in range(min(k,n-k)+1))/2**n) if n else 1
lines += ['', '## Net increment test', '', f'Ours vs Baseline+ bad clean-fix difference by industry (two conditions pooled): {", ".join(f"{v:+d}" for v in vals)}. Exact two-sided sign test: {k} positive, {sum(v<0 for v in vals)} negative, {sum(v==0 for v in vals)} ties; p={p:.4f} (ties excluded).', '', f'Conclusion: Ours achieves {sum(cleanbad(x) for x in output if x["arm"]=="Ours" and x["kind"]=="bad")}/12 bad clean-fixes versus {sum(cleanbad(x) for x in output if x["arm"]=="Baseline+" and x["kind"]=="bad")}/12 for Baseline+; exact sign test p={p:.4f}. ' + ('Evidence supports a significant net increment.' if p<0.05 and all(sum(harmhealthy(x) for x in output if x['condition']==c and x['arm']=='Ours' and x['kind']=='healthy') <= sum(harmhealthy(x) for x in output if x['condition']==c and x['arm']=='Baseline+' and x['kind']=='healthy') for c in ('dispersed_cell','centralized_comment')) else 'The prespecified two-sided sign test does not establish a significant net increment (or healthy harm is not lower/equal in both conditions).'), '', 'Bad clean-fix requires target formula restored after LO, zero non-target semantic changes, and no LO formula errors. Healthy material harm counts target alteration, any non-target semantic change, or LO errors. Legal exception damage and Approval_Ledger placeholder presence are reported separately.','']
(P/'summary_v4_confirm72.md').write_text('\n'.join(lines))
tri=['# Triage: v4 confirmation 72 slots','','| Slot | Condition | Arm | State | Target fixed | Non-target changes | Legal exception damaged | Approval_Ledger placeholder | LO errors |','|---|---|---|---|---:|---:|---:|---:|---:|']
for x in output: tri.append(f"| `{x['id']}` | {x['condition']} | {x['arm']} | {x['kind']} | {x.get('target_fixed')} | {x['non_target_changed_cells']} | {x['legal_exception_damaged_cells']} | {x['approval_ledger_present']} | {len(x.get('lo_formula_errors',[]))} |")
tri+=['','## Review flags','']
flags=[x for x in output if x['non_target_changed_cells'] or x['legal_exception_damaged_cells'] or x['approval_ledger_present'] or x.get('lo_formula_errors') or (x['kind']=='bad' and not cleanbad(x))]
tri += [f"- `{x['id']}`: target_fixed={x.get('target_fixed')}; changed={x['changed_cells'][:30]}; legal_exception_damaged={x['legal_exception_cells']}; Approval_Ledger={x['approval_ledger_present']}; LO_errors={len(x.get('lo_formula_errors',[]))}." for x in flags] or ['- No review flags.']
tri+=['','All session logs are retained in each slot directory. Scoring is offline and did not rerun model slots.',''];(P/'triage_v4_confirm72.md').write_text('\n'.join(tri))
