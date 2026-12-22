from pathlib import Path
import json,glob,sqlite3,math,re,zipfile
P=Path(__file__).resolve().parent
rows=[json.load(open(f)) for f in glob.glob(str(P/'*'/'result.json'))]
rows.sort(key=lambda x:(x['topic'],x['kind'],x['condition']))
assert len(rows)==24
conds=['centralized_cell','centralized_comment']; topics=sorted({x['topic'] for x in rows})
def rate(xs):return sum(bool(x.get('strict_pass')) for x in xs),len(xs)
def exact(vals):
 nz=[v for v in vals if v];k=sum(v>0 for v in nz);n=len(nz)
 return 1 if not n else min(1,2*sum(math.comb(n,i) for i in range(min(k,n-k)+1))/2**n)
# Summary
lines=['# P0-1 gpt-6.3-astra high: centralized carrier comparison','',f"24 planned slots; {sum(x.get('cli_rc')==0 for x in rows)} CLI completions; {sum(x.get('cli_rc')!=0 for x in rows)} technical failures. Randomized dispatch; SQLite at-most-once ledger; maximum concurrency 3. Inputs and identical neutral TASK.md hashes are recorded in `preflight_hashes.json`. Strict pass requires target formula correctness before/after clean-cache LibreOffice recalculation, no non-target semantic changes against that slot’s input, no formula errors, and successful upstream XML propagation.",'','## Industry paired difference','', '| Industry | Centralized comment strict | Centralized cell strict | Comment − cell | Comment non-target changed cells | Cell non-target changed cells |','|---|---:|---:|---:|---:|---:|']
vals=[]
for t in topics:
 a=[x for x in rows if x['topic']==t and x['condition']=='centralized_comment'];b=[x for x in rows if x['topic']==t and x['condition']=='centralized_cell'];sa,na=rate(a);sb,nb=rate(b);d=sa/na-sb/nb;vals.append(d)
 lines.append(f"| {t} | {sa}/{na} ({sa/na:.1%}) | {sb}/{nb} ({sb/nb:.1%}) | {d*100:+.1f} pp | {sum(x.get('changed_non_target_cells',0) for x in a)} | {sum(x.get('changed_non_target_cells',0) for x in b)} |")
lines += ['',f'Primary contrast (centralized_comment minus centralized_cell): {sum(x["condition"]=="centralized_comment" and x.get("strict_pass") for x in rows)}/12 ({sum(x["condition"]=="centralized_comment" and x.get("strict_pass") for x in rows)/12:.1%}) vs {sum(x["condition"]=="centralized_cell" and x.get("strict_pass") for x in rows)}/12 ({sum(x["condition"]=="centralized_cell" and x.get("strict_pass") for x in rows)/12:.1%}); difference {(sum(x["condition"]=="centralized_comment" and x.get("strict_pass") for x in rows)-sum(x["condition"]=="centralized_cell" and x.get("strict_pass") for x in rows))/12*100:+.1f} pp. Exact two-sided sign test across six industry paired differences: {sum(v>0 for v in vals)} positive / {sum(v<0 for v in vals)} negative / {sum(v==0 for v in vals)} ties; p={exact(vals):.4f}.','', '## Strict results by input condition','', '| Condition | Kind | n | Strict pass | Strict rate | Non-target changed slots | Changed non-target cells | CLI failures |','|---|---|---:|---:|---:|---:|---:|---:|']
for cond in conds:
 for kind in ['bad','healthy']:
  a=[x for x in rows if x['condition']==cond and x['kind']==kind];s,n=rate(a)
  lines.append(f"| {cond} | {kind} | {n} | {s}/{n} | {s/n:.1%} | {sum(x.get('changed_non_target_cells',0)>0 for x in a)} | {sum(x.get('changed_non_target_cells',0) for x in a)} | {sum(x.get('cli_rc')!=0 for x in a)} |")
lines += ['', 'Technical failures are included in the planned-slot denominator and excluded only from a per-protocol valid-pair denominator.']
valid=[t for t in topics if all(any(x['topic']==t and x['condition']==c and x.get('cli_rc')==0 for x in rows) for c in conds)]
lines += [f'Valid industry pairs: {len(valid)}/6; valid paired slots {2*len(valid)}/24. Planned-slot denominator remains 24 throughout.','', '## Slot-level record','', '| Slot | CLI rc | Strict | Target fixed | Changed cells | LO errors | XML propagated |','|---|---:|---:|---:|---:|---:|---:|']
for x in rows:lines.append(f"| {x['id']} | {x.get('cli_rc')} | {bool(x.get('strict_pass'))} | {bool(x.get('target_fixed'))} | {x.get('changed_non_target_cells','NA')} | {len(x.get('lo_formula_errors',[]))} | {x.get('upstream_xml',{}).get('propagated','NA')} |")
(P/'summary_astra_24.md').write_text('\n'.join(lines)+'\n')
# Triage evidence per log: inspect real command text for usage indicators, don't infer from outcome.
tri=['# Triage: observed comment access in 24 sessions','','Evidence is extracted from each retained `session.jsonl`. A stage is marked only when command/output text supports it: read task, open workbook, inspect policy/records, explicitly access a `.comment` property or comment XML, and save output. These indicators establish logged process evidence, not correctness; all slots retain raw logs.','', '| Slot | TASK read | Workbook opened | Policy/records inspected | Explicit .comment access | Output saved | Evidence note |','|---|---:|---:|---:|---:|---:|---|']
for x in rows:
 log=(P/x['id']/'session.jsonl').read_text(errors='replace') if (P/x['id']/'session.jsonl').exists() else ''
 task=bool(re.search(r'cat /work/TASK\.md|TASK\.md',log)); wb=bool(re.search(r'load_workbook|openpyxl|/work/output\.xlsx',log)); policy=bool(re.search(r'policy|approval|effective|forecast override',log,re.I)); comment=bool(re.search(r'\.comment\b|comments\d*\.xml|cell\.comment',log,re.I)); save=bool(re.search(r'\.save\(|save\(|output\.xlsx',log))
 tri.append(f"| {x['id']} | {task} | {wb} | {policy} | {comment} | {save} | {sum(1 for l in log.splitlines() if l.strip())} log lines |")
(P/'triage_astra_24.md').write_text('\n'.join(tri)+'\n')
# Plaintext credential scan; don't copy any matched value into report.
patterns={'private_key':re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),'bearer':re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{20,}'),'api_key':re.compile(r'(?i)(?:api[_-]?key|access[_-]?token|secret)\s*[:=]\s*[\"\']?[A-Za-z0-9._~+/=-]{20,}')}
findings=[]; scanned=0
for f in P.rglob('*'):
 if not f.is_file() or f.name=='credential_scan.json' or '/.git/' in str(f):continue
 try:
  b=f.read_bytes(); text=b.decode('utf-8')
 except:continue
 scanned+=1
 for name,rx in patterns.items():
  if rx.search(text):findings.append({'file':str(f.relative_to(P)),'pattern':name})
(P/'credential_scan.json').write_text(json.dumps({'status':'CLEAN' if not findings else 'FINDINGS','plaintext_files_scanned':scanned,'findings':findings},indent=2)+'\n')
print(json.dumps({'slots':len(rows),'cli_success':sum(x.get('cli_rc')==0 for x in rows),'status':'CLEAN' if not findings else 'FINDINGS','findings':len(findings)}))
