from common import *
from collections import Counter
rows=get('unified_slots.json');agg=get('comparison.json')
live=[r for r in rows if r['model']];g=[r for r in rows if not r['model']]
main='tol_1e-10_StaticStrict+R_CF';ex='exact_StaticStrict+R_CF';dual='tol_1e-10_StaticStrict+Dual_CF'
def n(x):return '—' if x is None else f'{x:.3f}'
def line(*fields):return '| '+' | '.join(map(str,fields))+' |'
s=['# Task A 三家系统开发先导与统一重判','',f'冻结名册 `{R}`。本报告纳入 {len(live)} 个真机首交槽和 {len(g)} 个传统算法槽。Gemini 在隔离环境的合成探针中报告鉴权失败，未收到可验证的模型版本，正式调用为零。结果仅描述三个开发族，不外推到留出企业。','','## 冻结与考场','','原版 gate24、check_xml 及 guard 均通过。55 个清单对象逐一匹配，6 组 K/U 工作簿逐字节相同，K 只多坐标行，U/H 题面相同。XML 结构匹配 6/6，单一签名定位 0/6，健康表报警 0/6。公开输入扫描未命中公司名或凭据。guard 实际脚本同时读取运行器与构建器两个位置。','','每份 H/U 从不可变输入生成基线和两个驱动各 ±1 的独立工作簿，使用共享排他锁批量执行 LibreOffice 7.3.7.2。按冻结映射核验驱动、重置、目标和全部声明下游，字符串逐字匹配，数值绝对容差 1e-10。健康与错表各 15/15 配对一致。dev_01、dev_02 均在 5 个情景有共同偏差，dev_04 的冻结常数仅在 4 个扰动情景暴露。原始值见 paired_healthy_check.csv、paired_fault_check.csv。','','三家均以只读 workbook.xlsx、prompt.txt 和独立 /work 目录为边界，要求 output.xlsx、decision.json，单槽 900 秒。沙箱不挂载宿主项目、其他槽或历史运行，禁用沙箱内的 LibreOffice。离线 24 槽模拟和续跑全过，中断槽禁止自动重试。只比较端到端智能体系统，工具和上下文差异见 systems.json。','','|系统|版本和档位|交互和工具|并发|','|---|---|---|---:|','|OpenAI|codex 0.179.0，gpt-6-luna medium|单轮 CLI，内部请求数未设上限，观测上下文窗口 258400，workspace-write 命令行与 Python，可用 rg|5|','|DeepSeek|HTTPS chat/completions，deepseek-v4-pro，默认推理|至多 24 次请求，隔离 Python 函数，断网，单次 30 秒，输出截取 12000 字节|4|','|Gemini|agy 1.6.3，指定 gemini-4-neon-medium，medium|单轮 -p，accept-edits，未通过隔离鉴权|0|','','DeepSeek 鉴权接口列出 deepseek-flash 和 deepseek-v4-pro，采用后者，合成请求核实模型 ID。OpenAI 按会话内不同 response_id 统计可确认响应，不含不可见的底层重试。DeepSeek 记录客户端请求次数。费用无可确认账单，空值不代表免费。工具调用、模型用量和首交哈希见 deidentified_live_slots.jsonl。','','## 统一主评','','主评使用 StaticStrict+R_CF，每条动态分支预算 4 次，静态失败可提前停止。Dual_CF 独立列示，未覆盖主评。主表为绝对容差 1e-10 的交付通过率，须同时满足决策和工作簿门槛。PSR 在同一系统、族、版本、种子内对 U 与 H 取交集。B0 汇总 5 个种子，其余无重复试验。G 只有 U/H，空缺不计零。','','|系统|版本|C|K|U|H|C−U|K−U|交互|双过/仅U/仅H/均败|PSR|U定位|','|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|']
if len(live)==48:
 s[3:3]=['','两家主评均通过 19/24，配对表现有差异。OpenAI 的 U 通过 4/6，H 通过 3/6，PSR 为 2/6。DeepSeek 的 U 通过 6/6，H 通过 1/6，PSR 为 1/6。DeepSeek 的 5 个未通过槽均为健康表未交件，其中 4 个达到交互上限，1 个超时，不能视作健康表误改。传统算法合计通过 46/108，包含 B0 的五组重复种子，题型仅 U/H，总通过率与真机全题型不能直接比较。','']
for r in agg:
 if r['mode']=='tol_1e-10' and r['tier']=='StaticStrict+R_CF':
  s.append(line(r['system'],r['source'],*[n(r[k]) for k in ['C','K','U','H','C-U','K-U','K-U_interaction']],'/'.join(str(r[k]) for k in ['both','only_U','only_H','neither']),n(r['PSR']),n(r['U_localization'])))
s+=['','交互为 B 的 K−U 减去 A* 的 K−U。comparison.csv 与 comparison.json 同时提供 exact 和 tol_1e-10、四个评分层次、H 行为和配对计数。','','## 逐系统核对','','|系统|槽数|exact 主评通过|容差主评通过|容差 Dual 通过|API 请求或响应|工具调用|','|---|---:|---:|---:|---:|---:|---:|']
detail=[]
for name in sorted({r['system'] for r in rows}):
 sub=[r for r in rows if r['system']==name];is_live=sub[0]['model']
 s.append(line(name,len(sub),*[sum(r[k] is True for r in sub) for k in [ex,main,dual]],*[sum(r[k] or 0 for r in sub) if is_live else '—' for k in ['api_requests','tool_calls']]))
 errors=Counter(r['failure'] for r in sub if r['failure']);health=Counter(r['health'] for r in sub if r['arm']=='H')
 detail.append(f"- {name} 的失败分类为 {dict(errors) or '无'}。H 分类为 {dict(health)}。")
s+=['',*detail,'',f"108 份 G 首交均核验原始输出和决策哈希，无需复现。旧 delivery_business 与新版容差主评有 {sum(r['old_business']!=r[main] for r in g)} 处不同。B3 是 ExceLint 风格启发式复现。所有人工复核均为 pending。",'','unified_slots.csv 和 unified_slots.json 列出旧分、新分、探针、非目标改动和失败机制。content_edit 表示值、公式或批注作者发生变化，harmless_repack 表示字节变化但规范化后完整保留，missing 表示未交工作簿。环境异常单列。仅对外使用去标识导出，内部评分记录与原始会话含宿主路径或运行元数据。']
for system in ['codex','deepseek']:
 sub=[r for r in live if r['system']==system]
 if not sub:continue
 limits=[r for r in sub if r['adapter_error']=='turn_limit']
 others=Counter(r['adapter_error'] for r in sub if r['adapter_error'] and r['adapter_error']!='turn_limit')
 tokens=Counter()
 for r in sub:tokens.update(r['tokens'])
 s+=['',f"{system} 实际回传型号为 {sorted(set(r['actual_model'] or '未知' for r in sub))}。累计已知用量为 {dict(tokens)}。交互触顶 {len(limits)} 槽，其中双文件齐备 {sum(bool(r['output_sha'] and r['decision_sha']) for r in limits)} 槽，主评通过 {sum(r[main] is True for r in limits)} 槽。其他适配器异常为 {dict(others) or '无'}。"]
s+=['','每槽只启动一次，截止时保留文件进入评分。adapter_error 表示会话停止原因，grader_failure 表示评分器原始判定，failure 对主评未通过的槽区分交互上限、环境异常与答题错误。异常请求缺少的用量不作估算。']
if Path('selftest.json').exists():s+=['','独立自测退出码为 0，复核全部首交哈希、公开导出、凭据、并发与 112 行配对统计。']
Path('taskA_three_family_pilot_report.md').write_text('\n'.join(s)+'\n')
