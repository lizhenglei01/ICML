from common import *
from collections import Counter
a=get('blind_results.json');p=get('pilot180.json');rows=list(csv.DictReader(open('metrics.csv')))
src=get('../../v32_wave1/taskA_three_family_pilot/unified_slots.json')
for i,j in zip(p['records'],src,strict=True):
 assert (i['slot'],i['system'])==(j['slot'],j['system'])
 i.update(old_reason=j['failure'] or j['grader_failure'],probe_status='evaluated' if i['static'] else 'static_gate_failed' if i['output_sha'] else 'no_submission')
table('pilot180.csv',[{k:v for k,v in i.items() if k!='evidence'} for i in p['records']])
save('pilot180.json',p)
residual=[{k:v for k,v in i.items() if k!='evidence'} for i in a['records'] if i['method']=='V3.2.1' and i['label']=='FAIL' and i['verdict']=='PASS']
if residual:table('residual.csv',residual)
s=['# Track B · V3.2.1 冻结盲测','',
'原生 LibreOffice 7.3.7.2，离线，所有转换均使用共享排他锁。模型调用与凭据扫描均为 0。开发重放由 verify_F.py 适配，逐项核对 52 个旧评分器判决。旧 4 点漏放 15/24，事后 6 点漏放 0/24，均额外漏放 GPT 的 4/4。新版两个预算在开发集均为 0/28 漏放、0/24 误拒。开发集只用于回归。','',
'## 冻结顺序','']
for f in ['probe_selector_v321.py','frozen_probe_policy.json','build_holdout_96.py','frozen_holdout96_manifest.json','blind_results.json']:
 s.append(f'- `{f}`  `{sha(f)}`')
s.extend(['','策略先冻结，独立构建脚本只共用 LO 运算和文件工具。96 个独立工作簿按 8 族 × 3 结构 × 2 配置配对生成。结构为销售乘积、单位成本比率和扣费净额，分别接不同下游。所有错件基准匹配且首个见证偏离，正控在配对的两个见证均匹配。LO 在独立行平移公式批算，逐件校验原文件、输入、公式与下游。标签只用于评分后统计。同一作者顺序隔离，配对与复用机制使样本相关，结果只描述本挑战集。','','## 结果','','主判据为 K=4，K=6 为次判据。基准另计，绝对容差 1e-10。FAR 和 FRR 的分母各 48，停审分母 96。计时为每法每档整批原生转换，排除排队，timings.csv 同时记录含等待的墙钟时间。','','|K|方法|漏放|误拒|停审|LO 秒|','|---|---|---|---|---|---|'])
for r,t in zip([r for r in rows if r['family']=='ALL'],a['times'],strict=True):
 s.append(f"|{r['k']}|{r['method']}|{r['FA']} ({float(r['FAR']):.1%})|{r['FR']} ({float(r['FRR']):.1%})|{r['reviews']}|{t['seconds']:.2f}|")
s.extend(['','ValueOnly 检查目标基准，StaticStrict 加查公式与原表结构。R_CF 取两轴 ±1，百分比改为 ±1 个百分点，K=6 延用历史追加点并按域调整。Dual_CF 的候选独有引用为空，计划与 R_CF 相同，无法据此评价额外依赖检测。新版只使用有序两叶输入和域，采用固定种子、单轴缩放、联合扩张、跨零或域内映射及非对称扰动。三种动态方法均核查目标及下游。','','### 各族漏放数（每格分母 6）','','|族|R4|Dual4|新版4|R6|Dual6|新版6|','|---|---|---|---|---|---|---|'])
for f in sorted({r['family'] for r in rows}-{'ALL'}):
 s.append('|'+f+'|'+'|'.join(r['FA'] for r in rows if r['family']==f and r['method'] not in ['StaticStrict','ValueOnly'])+'|')
s.extend(['','逐次输入、预期与实际响应、变化标记见 blind_results.json，分族 FAR、FRR 和停审率见 metrics.csv，逐件原因与有效响应次数见 verdicts.csv。未命中清单见 residual.csv。K=4 漏放 28 个，K=6 的非对称联合变化和中段百分比点额外检出异向联动、利率区间各 6 个。两轴同时反号仍保持乘积为正，异号退款漏放 6 个。固定尺度未落入相对基准增加 3 到 7 的开区间，返利漏放 6 个。整数变化未覆盖全部模 7 余数，整包规则漏放 4 个。预算增加也没有穷尽输入域，不能据通过推断公式等价。未对留出结果补点。','','## 180 份只读先导','','使用 unified_slots.json 的容差版 StaticStrict 与旧 R_CF 判决，沿用静态门禁。通过门禁后从旧图的两个输入地址读取原值，因无另附公开域，按一般实数处理。候选与原输入回填参考公式分别重算，文本精确比较，数值容差同上。pilot180.csv 中 v321_verdict 对应 K=4。','','|组|总数|无交件|实际重算|旧通过|新版4通过|新版6通过|4点改判|6点改判|','|---|---|---|---|---|---|---|---|---|'])
for group in ['live','G']:
 g=[i for i in p['records'] if i['group']==group]
 s.append('|'+group+'|'+'|'.join(map(str,[len(g),sum(not i['output_sha'] for i in g),sum(i['static'] for i in g),*[sum(i[k]=='PASS' for i in g) for k in ['old_verdict','v321_verdict','v321_k6']],*[sum(i[k]!=i['old_verdict'] for i in g) for k in ['v321_verdict','v321_k6']]]))+'|')
s.extend(['','先导对照只能检验判决稳定性，无法单独估计真实错误率。完整证据见 pilot180.json。运行 `python -B test_trackB_v321.py` 可离线复核哈希、时序、见证与预算。零调用检查基于执行路径及本地源码静态审计。'])
Path('trackB_v321_report.md').write_text('\n'.join(s)+'\n')
