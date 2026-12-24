from pipeline import *
from collections import Counter
c=get(O/'canonical.json')
r=get(P/'ablation.json')[0]
full=(O/'combined96_stats.json').is_file()
partial=(O/'partial_dev03_stats.json').is_file()
lines=['# dev_03 端到端验证与历史先导溯源','',
'本轮按种子 731 在 dev_03 上冻结一个配对目标。单族每种布局每个条件只有一题，差值只描述本次交件。旧三族保留原先导标签，合并视图仅作描述。','',
'## 构题与离线验收','',
f"- 原始工作簿 SHA-256 为 `{c['raw_sha256']}`，规范化后为 `{c['canonical_sanitized_sha256']}`。",
f"- 构题器与裁判按 c74c58c 核验，私有规范化器按该版本清单核验。M2+ 的 8 项有序抽样中前两项因端点规则被拒，第三项获选。B/U 哈希 `{r['files']['U']}` 与 ablation_fixed.csv 一致。",
"- 既有全枚举台账含 40 个静态候选，21 个配对通过，19 个在 A* 重建时失败。funnel.json 保留逐项状态。这组数量与本轮抽样的三次尝试分开记录。",
"- 两种布局均满足 K/U 工作簿逐字节一致、K 题面只增加一行坐标、U/H 题面相同。XML 定位泄露及 H 报警均为 0。U 和 H 在基线和两上游各 ±1 下的十组跨布局重算一致，独立裁判核验共同下游、唯一性和见证。",
f"- 外部发题名册 SHA-256 为 `{lock['roster_sha256']}`。24 槽离线交件覆盖正确、原样、错式、误改和缺件，三种评分均符合预期。main24n.py 对各列独立乱序复算一致。",
'','## 读表方法','',
'数值为分子合计／可评价数。差值分子为族内差之和，布局差为 B 的 K−U 减 A* 的 K−U。U 定位根据有效决策中的首个位置判定，交件要求两个文件齐全。PSR 要求同族同布局的 U 和 H 同时通过。旧主列为 StaticStrict + R_CF，容差 1e−10。新版主列为 K=4，次列为 K=6。缺件按失败计，基础设施故障排除并保留标记。','']
if full:
 datasets=[stats.read(O/(name+'.jsonl')) for name in ['deidentified_dev03_24_slots','legacy72','combined96']]
 assert all(x[old]==x['K4']==x['K6'] for x in datasets[-1])
 assert [sum(x[old] for x in d) for d in datasets]==[22,62,84]
 lines[4:4]=['## 主要结果','','三套评分逐槽一致。新冻结 22/24 通过，旧先导 62/72 通过，合并描述为 84/96。新冻结的三个系统在 B 上 C−U 均为 0，K−U 布局差也均为 0，六份 U 均定位正确并交齐。两次失败都在 B 的 H 条件，OpenAI 误改健康表，DeepSeek 达到轮次上限后缺件。两种布局合计 PSR 分别为 OpenAI 1/2、DeepSeek 1/2 和 Gemini 2/2。','','24 槽各执行一次，23 槽交齐，未补交或换题。三家实际型号均与指定型号一致。OpenAI 采用 medium 档，Gemini 使用 agy 和受限 D-Bus 代理。Gemini 未返回 API 请求数。','']
views=[]
if full:views.append(('deidentified_dev03_24_slots','dev_03 · M2+ 新冻结 · 24 槽'))
elif partial:views.append(('partial_dev03','dev_03 · 仅 DeepSeek 已完成，其他 16 槽待发'))
else:lines+=['新冻结名册尚未全部执行，暂不生成 96 槽视图。','']
views.append(('legacy72','dev_01、dev_02、dev_04 · d1f0f58e 旧先导 · 72 槽'))
if full:views.append(('combined96','四族合并描述 · 旧先导 72 槽与新冻结 24 槽'))
summary=[]
def ratio(x):return str(x['sum'])+'/'+str(x['evaluable']) if x['evaluable'] else '—'
for name,title in views:
 data=get(O/(name+'_stats.json'))
 lines+=['## '+title,'','|系统|评分|B C−U|B K−U|A* K−U|布局差|U 定位 B、A*|U 交件 B、A*|H 通过 B、A*|PSR 双布局|总通过|总交件|','|---|---|---|---|---|---|---|---|---|---|---|---|']
 for s in models:
  if name=='partial_dev03' and s!='deepseek':continue
  for score,label in [(old,'旧主列'),('K4','K=4'),('K6','K=6')]:
   d=data[score]['systems'][s];b,a=[d['versions'][t] for t in ['B','Astar']]
   metrics=dict(B_C_minus_U=b['C_minus_U'],B_K_minus_U=b['K_minus_U'],Astar_K_minus_U=a['K_minus_U'],layout=d['KminusU_layout_interaction'])
   for k in ['localized','delivered']:
    for src in ['B','Astar']:metrics[k+'_'+src]=data[k]['systems'][s]['versions'][src]['U']
   metrics.update(H_B=b['H'],H_Astar=a['H'],PSR=d['paired_safe'],passed=d['total'],delivered=data['delivered']['systems'][s]['total'])
   row=dict(view=name,system=s,score=score)
   for k,v in metrics.items():
    for f in ['sum','evaluable','total','estimate']:row[k+'_'+f]=v[f]
   summary.append(row)
   z=list(map(ratio,metrics.values()))
   lines+=['|'+'|'.join([s,label]+z[:4]+['、'.join(z[i:i+2]) for i in [4,6,8]]+z[10:])+'|']
 lines.append('')
 if name=='legacy72':
  lines+=['72 条工作簿均与枚举缓存匹配，题面均与重建结果匹配，答案键均按旧冻结清单验真。枚举未单独序列化新答案键。dev_01 的 B/U 对应 M2+ 种子 732，dev_04 对应 731，dev_02 在已检查的 M2+ 种子中无匹配。逐槽证据见 legacy72_provenance_table.csv 和同名 JSON。','']
 if name in ['partial_dev03','deidentified_dev03_24_slots']:
  rows=stats.read(O/('deepseek8.jsonl' if name=='partial_dev03' else name+'.jsonl'))
  lines+=['每槽一次，限时 900 秒，每系统最多 3 路并发。DeepSeek 直连。适配器达到轮次上限时，按已锁定文件评分，未交件计失败。','']
  def counts(values):
   return '、'.join(f'{tag} × {n}' for tag,n in sorted(Counter(values).items())) or '无'
  for s,m in models.items():
   x=[v for v in rows if v['system']==s]
   if x:lines+=[f"- {m} 共 {len(x)} 槽，双文件齐全 {sum(v['delivered'] for v in x)} 槽。评分或交件失败 {counts(v['failure'] for v in x if v['failure'])}，适配器记录 {counts(v['adapter_error'] for v in x if v['adapter_error'])}。"]
  lines+=['','首交文件缺失时相应哈希为空。OpenAI 按独立响应 ID 计数，DeepSeek 按客户端请求计数，Gemini 仅记录实际返回的请求数。未返回时留空，轮次不折算为请求数。原始会话、答案键与评分证据仅保留在 private 内。','']
table(O/'main24n_summary.csv',summary)
(O/'p0_1_dev03_e2e_report.md').write_text('\n'.join(lines)+'\n')
