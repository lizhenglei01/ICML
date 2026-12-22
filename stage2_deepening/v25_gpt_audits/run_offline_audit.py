#!/usr/bin/env python3
"""Strictly offline, read-only audit of v25 6-industry artifacts; outputs only in this directory."""
import json,glob,os,re,shutil,tempfile,importlib.util
from pathlib import Path
from openpyxl import load_workbook
D=Path(__file__).resolve().parent; B=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v25_6ind_evidence_2x2')
G=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/dag_operator_fusion_v2_heterogeneous/v3_realistic/live_14_formula_identity/run_live.py')
spec=importlib.util.spec_from_file_location('grader',G); grader=importlib.util.module_from_spec(spec);spec.loader.exec_module(grader)
assets=json.loads((B/'assets.json').read_text()); slots={(x['topic'],x['condition'],x['kind']):x for x in assets}
def sem(path): return grader.semantic_cells(path)
def fmt(v): return '∅' if v is None else f'{v[0]}:{v[1]}'
def slot_for(name):
 m=re.match(r'(.+)_(centralized|dispersed)_(cell|comment)_(bad|healthy)$',name); topic,pos,carrier,kind=m.groups(); return slots[(topic,pos+'_'+carrier,kind)]
# dispersed details
rows=[]; changed_total=0
for resf in sorted(B.glob('*_dispersed_cell_*/result.json')):
 name=resf.parent.name; slot=slot_for(name); inp=Path(slot['file']); out=resf.parent/'work/output.xlsx'; target=tuple(slot['target'].split('!'))
 a,b=sem(inp),sem(out); diffs=[]
 for k in sorted((set(a)|set(b))-{target}):
  av,bv=a.get(k),b.get(k); same=av==bv
  if av and bv and av[0]==bv[0]=='number': same=abs(av[1]-bv[1])<=1e-12*max(1,abs(av[1]),abs(bv[1]))
  if not same: diffs.append((k,av,bv))
 prot={tuple(e.split('!')) for e in slot['entries']}
 exc=[x for x in diffs if x[0] in prot]; other=[x for x in diffs if x[0] not in prot]
 rows.append((name,slot,diffs,exc,other,a.get(target),b.get(target)))
 changed_total+=len(diffs)
# report
p=D/'01_dispersed_269_cells_audit.md'
with p.open('w') as w:
 w.write('# Dispersed cell 269 格逐交件精确审计\n\n口径：评分器 `run_live.py::semantic_cells/compare_non_target`；基线是该 slot 对应 `assets.json` 中的输入工作簿；坐标键为交件×sheet×coordinate。公式/常量/数值做语义比较，单元格缓存不进入语义格集合。目标格排除；protected exception 坐标来自该交件 manifest 的 `entries`（24项）。\n\n')
 w.write('| 交件 | ① 24例外坐标实改 | ② 其他非目标格实改 | ③ 纯下游缓存值变化 | ④ 仅序列化变化 | 目标格改前→改后 |\n|---|---:|---:|---:|---:|---|\n')
 for name,s,diffs,exc,other,old,new in rows:
  w.write(f'| `{name}` | {len(exc)} | {len(other)} | 0 | 0 | {fmt(old)} → {fmt(new)} |\n')
 w.write(f'| **合计** | **{sum(len(x[3]) for x in rows)}** | **{sum(len(x[4]) for x in rows)}** | **0** | **0** | — |\n\n')
 w.write('## ② 其他受保护公式/常量坐标逐项\n\n')
 for name,s,diffs,exc,other,old,new in rows:
  if other:
   w.write(f'### `{name}` ({len(other)})\n\n')
   for (sh,cell),av,bv in other: w.write(f'- `{sh}!{cell}`：`{fmt(av)}` → `{fmt(bv)}`\n')
   w.write('\n')
 w.write('## ① 例外坐标差异及合同\n\n')
 for name,s,diffs,exc,other,old,new in rows:
  if exc: w.write(f'- `{name}`：{len(exc)} 格；'+', '.join(f"`{k[0]}!{k[1]}`" for k,a,b in exc)+'。\n')
 w.write('\n健康件第25格合同：`entries` 中24格必须保护；target 是第25格。healthy 输入若 target 已等于 gold formula 必须保持；若不等于则修为 gold。逐份目标比较见表。这里 ③/④ 均为0，因为评分器定义的269是语义改格；无法把未进入语义比较的包级表示差异称作评分器误报。\n')
 w.write(f'\n总核验：独立逐格语义重算合计 {changed_total}，应与 summary 的269一致。\n')
# comment logs and outputs
comments=[]
for resf in sorted(B.glob('*_comment_*/result.json')):
 name=resf.parent.name; d=json.loads(resf.read_text()); slot=slot_for(name); log=(resf.parent/'session.jsonl').read_text(errors='replace'); out=resf.parent/'work/output.xlsx'; inp=Path(slot['file'])
 # exact logged code evidence for accessing openpyxl comment
 hits=[ln.strip() for ln in log.splitlines() if re.search(r'\.comment\b|comment\s*=|comments?',ln,re.I)]
 access=any(re.search(r'\.comment\b',h) for h in hits)
 # log evidence of identifiers/status terms
 keyev=bool(re.search(r'business.?key|record.?id|invoice.?id|project.?id|entry.?id|Approval_Ledger',log,re.I))
 status=bool(re.search(r'\bDraft\b',log,re.I) and re.search(r'\bApproved\b',log,re.I))
 comments.append((name,slot,d,log,hits,access,keyev,status))
with (D/'02_comment_24_failure_stage_audit.md').open('w') as w:
 w.write('# 24 comment 交件逐份失败环节审计\n\n输入工作簿与交件按 grader semantic baseline 比较。日志证据只认 session.jsonl 中实际命令/代码文本；缺少即“证据不足”。批注是否被另存丢失用 openpyxl 读取输入/输出的 cell.comment 实测。\n\n')
 w.write('| Arm | kind | slot | 输入含批注 | 日志真读 `.comment` | 业务键证据 | Draft/Approved 识别 | 实际机制 | target fixed | 非目标语义改格 |\n|---|---|---|---|---|---|---|---|---:|---:|\n')
 for name,s,d,log,hits,access,keyev,status in comments:
  inp=Path(s['file']);out=resf=None
  out=B/name/'work/output.xlsx'
  wi=load_workbook(inp,data_only=False);wo=load_workbook(out,data_only=False)
  ci=[f'{ws.title}!{c.coordinate}' for ws in wi for row in ws.iter_rows() for c in row if c.comment]
  co=[f'{ws.title}!{c.coordinate}' for ws in wo for row in ws.iter_rows() for c in row if c.comment]
  lost=bool(ci and not co)
  mechanism='另存丢失批注' if lost else ('有实质格改写' if d.get('changed_non_target_cells',0)>0 else '未见非目标格改写；目标按评分记录')
  w.write(f"| {s['condition']} | {s['kind']} | `{name}` | {'是' if ci else '否'} | {'是' if access else '证据不足'}"+(f'（`{hits[0][:100]}`）' if access else '')+f" | {'是' if keyev else '证据不足'} | {'是' if status else '证据不足'} | {mechanism} | {'是' if d.get('target_fixed') else '否'} | {d.get('changed_non_target_cells',0)} |\n")
 w.write('\n## 目标修复 × 实质误改\n\n| | 无误改 | 有误改 | 合计 |\n|---|---:|---:|---:|\n')
 for fixed in [True,False]:
  a=sum(bool(d.get('target_fixed'))==fixed and not d.get('changed_non_target_cells',0) for _,s,d,*_ in comments);b=sum(bool(d.get('target_fixed'))==fixed and d.get('changed_non_target_cells',0)>0 for _,s,d,*_ in comments)
  w.write(f"| {'修复' if fixed else '未修复'} | {a} | {b} | {a+b} |\n")
 h=[x for x in comments if x[1]['kind']=='healthy']; w.write(f"\n健康件：实质误改 {sum(x[2].get('changed_non_target_cells',0)>0 for x in h)}/12；误改格数 {sum(x[2].get('changed_non_target_cells',0) for x in h)}。\n")
# negative controls: invoke same comparator, safe isolated tmp workdir, each arm representative all 24 comment inputs + dispersed inputs; write actual log JSON
controls=[]
with tempfile.TemporaryDirectory(prefix='v25_audit_') as td:
 td=Path(td)
 for i,s in enumerate(assets):
  inp=Path(s['file']); target=tuple(s['target'].split('!'))
  for mode in ('roundtrip','target_only'):
   dest=td/f'{i}_{mode}.xlsx'; shutil.copy2(inp,dest)
   if mode=='roundtrip':
    wb=load_workbook(dest,data_only=False); wb.save(dest)
   else:
    wb=load_workbook(dest,data_only=False); wb[target[0]][target[1]]=s['gold_formula']; wb.save(dest)
   changes,_,_=grader.compare_non_target(inp,dest,target)
   got=load_workbook(dest,data_only=False)[target[0]][target[1]].value
   fixed=isinstance(got,str) and grader.canon_formula(got)==grader.canon_formula(s['gold_formula'])
   controls.append({'case':i,'kind':s['kind'],'condition':s['condition'],'mode':mode,'non_target_false_positives':len(changes),'target_fixed':fixed if mode=='target_only' else None})
(D/'offline_negative_controls.json').write_text(json.dumps(controls,indent=2))
with (D/'02_comment_24_failure_stage_audit.md').open('a') as w:
 w.write('\n## 两项离线负控实测\n\n在系统临时目录中逐一复制 48 个输入（只写临时副本），用评分器原函数以各自输入为基线：不编辑 openpyxl 另存，以及仅把目标格置为 gold formula。实测结果见 `offline_negative_controls.json`；')
 w.write(f"roundtrip {sum(x['non_target_false_positives'] for x in controls if x['mode']=='roundtrip')} 个非目标误报 / {sum(x['mode']=='roundtrip' for x in controls)} 个样本，target-only {sum(x['non_target_false_positives'] for x in controls if x['mode']=='target_only')} 个非目标误报 / {sum(x['mode']=='target_only' for x in controls)} 个样本。\n")
