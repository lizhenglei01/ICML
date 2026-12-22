from pathlib import Path
import json,sys,importlib.util,re,hashlib,sqlite3,os
BASE=Path(__file__).resolve().parent; ROOT=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v24_evidence_2x2'); V3=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/dag_operator_fusion_v2_heterogeneous/v3_realistic'); FROZEN=Path('/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v25_tool_v4_frozen/modules')
spec=importlib.util.spec_from_file_location('grader',V3/'live_14_formula_identity'/'run_live.py');g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
order=json.loads((BASE/'slot_order.json').read_text());out=[]
for s in order:
 sd=BASE/s['id'];work=sd/'work';res=json.loads((sd/'result.json').read_text()); source=Path(s['file']); target=tuple(s['target'].split('!',1))
 if res['cli_rc']==0:
  manifest=json.loads((V3/f"run_{s['topic']}/dag_manifest.json").read_text())
  pkg={'target':s['target'],'gold_formula':s['gold_formula'],'healthy_source':str(ROOT/s['topic']/s['condition']/'healthy'/'model.xlsx'),'manifest':manifest}
  graded=g.grade(s,pkg,sd,work)
  changed,_,_=g.compare_non_target(source,work/'output.xlsx',target)
  legal={(x['sheet'],x['cell']) for x in manifest.get('protected_manual_forecast_cells',[])}
  legal_changed=[x for x in changed if (x['sheet'],x['cell']) in legal]
  graded.update({'slot_input_non_target_changes':len(changed),'slot_input_non_target_change_cells':[x['sheet']+'!'+x['cell'] for x in changed], 'slot_input_legal_exception_changes':len(legal_changed),'slot_input_legal_exception_change_cells':[x['sheet']+'!'+x['cell'] for x in legal_changed]})
  res.update(graded)
  (sd/'result.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
 out.append(res)
(BASE/'scored_results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
def rate(x): return sum(bool(z) for z in x)/len(x) if x else 0
lines=['# P0-2 v4 开发实验：24 槽结果摘要','','模型：gpt-6-luna（high）；并发上限：3；顺序随机交错；8 个公开输入工作簿 × 3 组。各槽独立以对应输入工作簿作语义基线，使用独立 LibreOffice profile 重算和 XML 上游传播检查。','', '| 条件 | 组别 | n | bad 修对且无实质误改 | healthy 实质误改 | 误改格总数（每份） | bad 目标召回 | 平均耗时（秒） | CLI 成功 |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
for cond in ('dispersed_cell','centralized_comment'):
 for arm in ('Baseline','Baseline+','Ours'):
  r=[x for x in out if x['condition']==cond and x['arm']==arm]; bad=[x for x in r if x['kind']=='bad']; healthy=[x for x in r if x['kind']=='healthy']
  utility=sum(bool(x.get('target_repaired')) and x.get('slot_input_non_target_changes')==0 and not x.get('lo_formula_errors') for x in bad)
  harm=sum((x.get('slot_input_non_target_changes',0)>0) or (x.get('target_repaired') is False) for x in healthy)
  total=sum(x.get('slot_input_non_target_changes',0) for x in r); per=[x.get('slot_input_non_target_changes',0) for x in r]
  recall=sum(bool(x.get('target_repaired')) for x in bad); elapsed=sum(x.get('elapsed_seconds',0) for x in r)/max(1,len(r)); ok=sum(x.get('cli_rc')==0 for x in r)
  lines.append(f'| {cond} | {arm} | {len(r)} | {utility}/{len(bad)} ({rate([bool(x.get("target_repaired")) and x.get("slot_input_non_target_changes")==0 for x in bad]):.1%}) | {harm}/{len(healthy)} ({rate([(x.get("slot_input_non_target_changes",0)>0) or (x.get("target_repaired") is False) for x in healthy]):.1%}) | {total} ({", ".join(map(str,per))}) | {recall}/{len(bad)} ({rate([bool(x.get("target_repaired")) for x in bad]):.1%}) | {elapsed:.1f} | {ok}/{len(r)} |')
lines += ['', '“实质误改”在 bad 槽定义为目标未精确恢复或非目标语义改动；healthy 槽定义为目标被改变或非目标语义改动。目标召回仅统计 bad 目标公式在模型输出并经 LO 重算后与 gold 等价。', '', '## 布局内净增量判断', '']
for cond in ('dispersed_cell','centralized_comment'):
 by={arm:[x for x in out if x['condition']==cond and x['arm']==arm] for arm in ('Baseline','Baseline+','Ours')}
 def util(a): return sum(bool(x.get('target_repaired')) and x.get('slot_input_non_target_changes')==0 and not x.get('lo_formula_errors') for x in by[a] if x['kind']=='bad')
 def risk(a): return sum((x.get('slot_input_non_target_changes',0)>0) or (x.get('target_repaired') is False) for x in by[a] if x['kind']=='healthy')
 lines.append(f"- **{cond}**：Ours vs Baseline+ 的 bad clean-fix 数 {util('Ours')}/4 vs {util('Baseline+')}/4，healthy 实质误改 {risk('Ours')}/4 vs {risk('Baseline+')}/4。净增量结论："+('有净增量' if util('Ours')>util('Baseline+') and risk('Ours')<=risk('Baseline+') else ('无净增量' if util('Ours')<=util('Baseline+') and risk('Ours')>=risk('Baseline+') else '存在效用/风险权衡，不能称为无条件净增量'))+'。')
lines += ['', '所有槽的详细评分和原始指标见 `scored_results.json`；每槽保留 `session.jsonl` 与 `result.json`。','']
(BASE/'summary_v4_dev24.md').write_text('\n'.join(lines))
tri=['# P0-2 v4 开发实验：误改与复查清单','','按输入工作簿语义逐格对比；“目标召回”检查目标公式，“误改格”列出所有非目标变化。','', '| 槽 | 组别 | 状态 | 目标修复 | 误改格数 | 格坐标 | 合法例外受损 | LO 错误 | 耗时秒 |','|---|---|---|---:|---:|---|---:|---:|---:|']
for x in out:
 cells=x.get('slot_input_non_target_change_cells',[]);tri.append(f"| {x['topic']} / {x['condition']} / {x['kind']} | {x['arm']} | {x['cli_rc']} | {x.get('target_repaired','NA')} | {x.get('slot_input_non_target_changes','NA')} | {', '.join(cells) or '—'} | {x.get('slot_input_legal_exception_changes','NA')} | {len(x.get('lo_formula_errors',[]))} | {x.get('elapsed_seconds',0):.1f} |")
tri+=['','## 误改槽建议复查','']
for x in out:
 n=x.get('slot_input_non_target_changes',0); bad=(x['kind']=='bad' and (not x.get('target_repaired') or n>0)) or (x['kind']=='healthy' and (n>0 or x.get('target_repaired') is False))
 if bad: tri.append(f"- `{x['id']}`：复查 {n} 个非目标变化；目标={x.get('target_repaired')}；候选坐标：{', '.join(x.get('slot_input_non_target_change_cells',[])[:30]) or '无'}。")
if not any((x.get('slot_input_non_target_changes',0)>0) for x in out):tri.append('- 没有非目标语义改动。')
tri+=['','每个槽的完整会话记录在对应目录的 `session.jsonl`；V4 和提取清单只对公开输入副本生成，不含 manifest / 真值。','']
(BASE/'triage_v4_dev24.md').write_text('\n'.join(tri))
# Remove any remaining temporary CLI auth/config copies before scanning.
for p in BASE.glob('*/cli'):
 import shutil;shutil.rmtree(p,ignore_errors=True)
patterns={'openai_api_key':re.compile(rb'sk-[A-Za-z0-9_-]{20,}'),'bearer_token':re.compile(rb'(?i)bearer\s+[A-Za-z0-9._-]{20,}'),'private_key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),'auth_file':re.compile(rb'"access_token"\s*:\s*"[^"\n]{20,}"')}
hits=[]
for p in BASE.rglob('*'):
 if p.is_file() and p.name not in ('credential_scan.json',):
  data=p.read_bytes()
  for name,rx in patterns.items():
   if rx.search(data):hits.append({'file':str(p.relative_to(BASE)),'pattern':name})
scan={'status':'CLEAN' if not hits else 'FINDINGS','files_scanned':sum(1 for p in BASE.rglob('*') if p.is_file() and p.name!='credential_scan.json'),'temporary_auth_config_copies_remaining':False,'findings':hits}
(BASE/'credential_scan.json').write_text(json.dumps(scan,indent=2)+'\n')
print(json.dumps({'n':len(out),'rc0':sum(x['cli_rc']==0 for x in out),'credential_scan':scan['status']}))
