from pathlib import Path
import json,glob,collections
P=Path(__file__).resolve().parent
rows=[json.load(open(f)) for f in glob.glob(str(P/'*'/'result.json'))]
inds=sorted({x['topic'] for x in rows}); arms=['centralized_cell','dispersed_cell','dispersed_comment','centralized_comment']
def rate(i,a):
 r=[x for x in rows if x['topic']==i and x['condition']==a and x.get('cli_rc')==0]
 return (sum(bool(x.get('strict_pass')) for x in r)/len(r) if r else None)
def fmt(x):return 'NA' if x is None else f'{x*100:.1f}%'
completed=sum(x.get('cli_rc')==0 for x in rows); assigned=len(rows)
lines=['# DeepSeek 48 槽复现实验摘要','','模型：`deepseek-reasoner`；预定 48 槽，随机顺序，并发上限 4。','',f'派发分母：{assigned}/48 有 result.json；有效评分分母：{completed}/48（agent 返回成功且评分完成）。','', '## 预注册主对比：centralized_comment − centralized_cell','','| 行业 | centralized_comment | centralized_cell | 差值（百分点） |','|---|---:|---:|---:|']
vals=[]
for i in inds:
 c=rate(i,'centralized_comment'); b=rate(i,'centralized_cell'); d=(c-b) if c is not None and b is not None else None
 if d is not None:vals.append(d)
 lines.append(f'| {i} | {fmt(c)} | {fmt(b)} | {"NA" if d is None else f"{d*100:+.1f}"} |')
lines+=['',f'主对比行业平均差值（有效配对 {len(vals)}/{len(inds)}）：{("NA" if not vals else f"{sum(vals)/len(vals)*100:+.1f} pp")}。','','## 四臂结果与效应量','','| Arm | 有效槽 | strict pass |','|---|---:|---:|']
for a in arms:
 rr=[x for x in rows if x['condition']==a and x.get('cli_rc')==0];lines.append(f'| {a} | {len(rr)}/12 | {sum(bool(x.get("strict_pass")) for x in rr)}/{len(rr)} ({fmt(sum(bool(x.get("strict_pass")) for x in rr)/len(rr) if rr else None)}) |')
means={a:(sum(rate(i,a) for i in inds if rate(i,a) is not None)/sum(rate(i,a) is not None for i in inds) if any(rate(i,a) is not None for i in inds) else None) for a in arms}
car= ((means['centralized_comment']+means['dispersed_comment'])-(means['centralized_cell']+means['dispersed_cell']))/2 if all(means[a] is not None for a in arms) else None
pos=((means['dispersed_cell']+means['dispersed_comment'])-(means['centralized_cell']+means['centralized_comment']))/2 if all(means[a] is not None for a in arms) else None
inter=(means['dispersed_comment']-means['dispersed_cell']-means['centralized_comment']+means['centralized_cell']) if all(means[a] is not None for a in arms) else None
lines += ['',f'等权行业四臂平均载体效应（comment − cell）：{"NA" if car is None else f"{car*100:+.1f} pp"}。',f'普通单元格位置效应（dispersed − centralized）：{"NA" if pos is None else f"{pos*100:+.1f} pp"}。',f'交互效应（差中差）：{"NA" if inter is None else f"{inter*100:+.1f} pp"}。','','## bad / healthy 误改格数','','| Kind | 有效槽 | 误改槽 | 误改格总数 |','|---|---:|---:|---:|']
for k in ['bad','healthy']:
 rr=[x for x in rows if x['kind']==k and x.get('cli_rc')==0];dam=[x for x in rr if (x.get('changed_non_target_cells') or 0)>0];cnt=sum(x.get('changed_non_target_cells') or 0 for x in rr);lines.append(f'| {k} | {len(rr)}/24 | {len(dam)}/{len(rr)} | {cnt} |')
lines += ['', '## 每槽状态', '', '| Industry | Arm | Kind | 运行成功 | Strict | 误改格 |', '|---|---|---|---:|---:|---:|']
for i in inds:
 for a in arms:
  for k in ['bad','healthy']:
   x=next((x for x in rows if (x['topic'],x['condition'],x['kind'])==(i,a,k)),None)
   if x:lines.append(f"| {i} | {a} | {k} | {x.get('cli_rc')} | {x.get('strict_pass','NA')} | {x.get('changed_non_target_cells','NA')} |")
(P/'summary_deepseek_48.md').write_text('\n'.join(lines)+'\n')
tri=['# DeepSeek 48 槽分诊记录','','结果仅基于已派发槽；原始模型会话保存在各槽 `session.jsonl`，评分保存在 `result.json`。','','| Slot | rc | Error | Strict | Changed non-target cells |','|---|---:|---|---:|---:|']
for x in sorted(rows,key=lambda x:(x['topic'],x['condition'],x['kind'])):tri.append(f"| {x['id']} | {x.get('cli_rc')} | {x.get('error') or ''} | {x.get('strict_pass','NA')} | {x.get('changed_non_target_cells','NA')} |")
(P/'triage_deepseek_48.md').write_text('\n'.join(tri)+'\n')
