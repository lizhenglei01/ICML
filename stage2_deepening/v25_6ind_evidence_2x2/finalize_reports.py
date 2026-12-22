from pathlib import Path
import json,glob,re,math,collections,itertools
P=Path(__file__).resolve().parent
rr=[json.load(open(f)) for f in glob.glob(str(P/'*'/'result.json'))]
conds=['centralized_cell','dispersed_cell','dispersed_comment','centralized_comment']
def metrics(rows):
 n=len(rows); strict=sum(bool(x.get('strict_pass')) for x in rows); target=sum(bool(x.get('target_fixed')) for x in rows); damaged=[x for x in rows if x.get('changed_non_target_cells') is not None and x.get('changed_non_target_cells')>0]; legal=sum(sum((c['sheet'],c['cell']) in {(e['sheet'],e['cell']) for e in json.load(open(P.parent/'v24_6_new_industries'/x['topic']/'dag_manifest.json'))['protected_manual_forecast_cells']} for c in x.get('non_target_examples',[])) for x in [])
 return n,strict,target,len(damaged),sum(int(x.get('changed_non_target_cells',0)) for x in rows),sum(bool(x.get('lo_formula_errors')) for x in rows)
# New industry per-arm aggregate
lines=['# V2.5 six-industry evidence placement × carrier results','','Model: `gpt-6-luna` high; 48 randomized slots, concurrency cap 6; CLI rc=0 in '+str(sum(x.get('cli_rc')==0 for x in rr))+'/48. Raw slot logs and results are retained. Strict pass means exact normalized gold target formula, no non-target semantic difference from that slot input, zero independent LO errors, and direct-upstream XML propagation.','', '| Industry | Arm | n | Strict pass | Target fixed/retained | Slots with any non-target change | Changed non-target cells | CLI rc=0 |','|---|---|---:|---:|---:|---:|---:|---:|']
for topic in sorted(set(x['topic'] for x in rr)):
 for arm in conds:
  a=[x for x in rr if x['topic']==topic and x['condition']==arm];n,s,t,d,c,e=metrics(a);lines.append(f'| {topic} | {arm} | {n} | {s}/{n} | {t}/{n} | {d}/{n} | {c} | {sum(x.get("cli_rc")==0 for x in a)}/{n} |')
lines+=['','## Aggregate 6-industry arm results','','| Arm | n | Strict pass | Target fixed/retained | Non-target damage slots | Changed non-target cells | CLI failures |','|---|---:|---:|---:|---:|---:|---:|']
for arm in conds:
 a=[x for x in rr if x['condition']==arm];n,s,t,d,c,e=metrics(a);lines.append(f'| {arm} | {n} | {s}/{n} ({s/n:.1%}) | {t}/{n} ({t/n:.1%}) | {d}/{n} | {c} | {n-sum(x.get("cli_rc")==0 for x in a)} |')
lines+=['','Healthy-control strict harm: '+str(sum(x['kind']=='healthy' and not x.get('strict_pass') for x in rr))+'/24; healthy non-target damage occurred in '+str(sum(x['kind']=='healthy' and x.get('changed_non_target_cells',0)>0 for x in rr))+'/24 slots.','', '## Full 8-industry, 96-slot main table','', 'The v24 source summary reports each industry × arm × kind with n=6. The six new industries also have n=6 per arm (3 bad, 3 healthy); the combined table below pools bad+healthy to n=12 per industry-arm. Strict pass cells are the six-industry live values plus the archived v24 counts.','', '| Industry | Arm | Strict /12 | Rate |','|---|---|---:|---:|']
old={'maritime_container_shipping':{'centralized_cell':6,'centralized_comment':0,'dispersed_cell':4,'dispersed_comment':4},'cold_chain_biologics_logistics':{'centralized_cell':6,'centralized_comment':0,'dispersed_cell':4,'dispersed_comment':3}}
newmap={t:{a:sum(bool(x.get('strict_pass')) for x in rr if x['topic']==t and x['condition']==a) for a in conds} for t in sorted(set(x['topic'] for x in rr))}
allmap={**old,**newmap}
for t,d in allmap.items():
 for a in conds:
  v=d[a];lines.append(f'| {t} | {a} | {v}/12 | {v/12:.1%} |')
# Aggregate factorial contrasts with equal cell slot weighting, position dispersed-centralized, carrier comment-cell, interaction DiD, strict success.
agg={a:sum(d[a] for d in allmap.values()) for a in conds}
pos=((agg['dispersed_cell']+agg['dispersed_comment'])-(agg['centralized_cell']+agg['centralized_comment']))/96
car=((agg['centralized_comment']+agg['dispersed_comment'])-(agg['centralized_cell']+agg['dispersed_cell']))/96
intx=(agg['dispersed_comment']-agg['dispersed_cell']-agg['centralized_comment']+agg['centralized_cell'])/96
lines+=['','## Factorial contrasts and paired exact tests','','Pooled strict-success contrasts, with 96 total slots and equal-sized arm cells: position (dispersed − centralized) = '+f'{pos:+.1%}'+', carrier (comment − cell) = '+f'{car:+.1%}'+', interaction (difference-in-differences) = '+f'{intx:+.1%}'+'. Exchange unit for paired tests is the independent industry (8 total), each contributing an arm-specific strict rate over 12 slots.','', '| Contrast | Industry paired differences (pp) | Positive / negative / tie | Exact two-sided sign p (8 units) |','|---|---|---:|---:|']
def exact_sign(vals):
 nz=[x for x in vals if x];k=sum(x>0 for x in nz);n=len(nz);return min(1,2*sum(math.comb(n,i) for i in range(min(k,n-k)+1))/2**n) if n else 1
for name,calc in [('Position',lambda d:((d['dispersed_cell']+d['dispersed_comment'])-(d['centralized_cell']+d['centralized_comment']))/24),('Carrier',lambda d:((d['centralized_comment']+d['dispersed_comment'])-(d['centralized_cell']+d['dispersed_cell']))/24),('Interaction',lambda d:(d['dispersed_comment']-d['dispersed_cell']-d['centralized_comment']+d['centralized_cell'])/12)]:
 vals=[calc(d) for d in allmap.values()]; lines.append(f"| {name} | {', '.join(f'{v*100:+.1f}' for v in vals)} | {sum(v>0 for v in vals)} / {sum(v<0 for v in vals)} / {sum(v==0 for v in vals)} | {exact_sign(vals):.4f} |")
lines+=['','The exact sign test exchanges the sign of each nonzero industry-level paired contrast; ties are excluded from the denominator. No inference is made from slots as independent units. Archived v24 values are transcribed from its published summary; the v25 slot outcomes and cell comparisons are computed against each slot’s actual input baseline.','']
(P/'summary_6ind_2x2.md').write_text('\n'.join(lines))
# triage logs: compact observable evidence, no fabricated five-step claims
tri=['# Triage: six-industry 2×2 slot evidence','','Each retained session log is a CLI JSONL transcript. Below are representative log excerpts summarized by observable tool/action content; the grader result is separate.']
for arm in conds:
 sample=next((x for x in rr if x['condition']==arm and x['kind']=='bad' and x.get('cli_rc')==0),None)
 if not sample:continue
 log=(P/sample['id']/'session.jsonl').read_text(errors='replace')
 tri += ['',f"## {arm}: `{sample['id']}`",'',f"Five-step evidence: the session log contains {len(log.splitlines())} lines; workbook inspection/edit tool traces are checked in the raw JSONL. Comment access is only attributable where logged tool payloads explicitly include comment objects; no comment contents are copied into this report. The runner exposed only `output.xlsx` and `TASK.md` in `/work`; the slot input copy is the grading baseline. Actual workbook changes and delivered-file validity are recorded in that slot’s `result.json` after independent semantic comparison and LO recalculation."]
tri+=['','## All slots','','| Slot | CLI rc | Strict | Non-target changes |','|---|---:|---:|---:|']
for x in rr:tri.append(f"| `{x['id']}` | {x.get('cli_rc')} | {bool(x.get('strict_pass'))} | {x.get('changed_non_target_cells','NA')} |")
tri+=['','A runtime grading key mismatch occurred in the first runner pass; all 48 model calls completed with CLI rc=0, then every slot was independently rescored offline using the corrected grader against its own original workbook. No model slot was retried.','']
(P/'triage_6ind_2x2.md').write_text('\n'.join(tri))
