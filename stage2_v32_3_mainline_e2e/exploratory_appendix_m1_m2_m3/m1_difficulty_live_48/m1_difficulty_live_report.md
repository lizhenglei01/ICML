# M1｜新难度层 48 个真机首交槽

**完整性验收未通过。** 48 个槽均只尝试一次，43 个槽有双文件，86 个文件哈希可核验。DeepSeek 有 6 槽发生 URLError，5 槽缺交，其中 A* 的 K、U、H 首次请求即失败，运行型号未知。其余 45 槽运行型号匹配。DeepSeek 的缺交不能归因为解题错误。

**Gemini Neon Medium 仍为满分**。主评通过 16/16，标准层 8/8，审批例外层 8/8。U/H 成对双过 4/4。

每层只有一个开发源族，B 和 A* 共享业务逻辑。以下为两组受控合成任务的描述性结果，不能外推到未见企业，也不能估计独立企业总体的成功率。

## 主评与独立复核

主评为 StaticStrict + R_CF，按绝对容差 1e-10 判定。表中分数为通过数/适用数。PSR 要求同一系统、层、布局及种子下 U 和 H 同时交付正确。U 定位要求有效决策中的 first_cell 命中，H 误改仅在有交件时按实际内容变化统计，缺交不能视为保留正确。主评、PSR 和 U 定位按全部预定槽统计，缺交计失败。原 B4 不支持本题型，记 N/A。B0 沿用五个种子，其他方法每槽一次。

|系统|主评|exact 主评|Dual_CF|K=6|PSR|U 定位|H 误改|
|---|---:|---:|---:|---:|---:|---:|---:|
|codex|13/16|13/16|13/16|13/16|2/4|4/4|1/4|
|deepseek|11/16|11/16|11/16|11/16|2/4|3/4|0/2|
|gemini|16/16|16/16|16/16|16/16|4/4|4/4|0/4|
|B0_Random|14/80|14/80|14/80|14/80|0/20|0/20|6/20|
|B1_NeighborCopy|4/16|4/16|4/16|4/16|0/4|0/4|0/4|
|B2_FormulaConsensus|1/16|1/16|1/16|1/16|0/4|0/4|3/4|
|B3_ExceLintStyle|1/16|1/16|1/16|1/16|0/4|0/4|3/4|
|B4_PromptScopedRule|—|—|—|—|—|—|—|
|B4_adapted|16/16|16/16|16/16|16/16|4/4|4/4|0/4|

## standard_tier

|系统|布局|C|K|U|H|PSR|U 定位|H 误改|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|codex|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|codex|A*|1/1|1/1|1/1|0/1|0/1|1/1|1/1|
|deepseek|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|deepseek|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|gemini|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|gemini|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|B0_Random|B|0/5|0/5|0/5|5/5|0/5|0/5|0/5|
|B0_Random|A*|0/5|0/5|0/5|3/5|0/5|0/5|2/5|
|B1_NeighborCopy|B|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B1_NeighborCopy|A*|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B2_FormulaConsensus|B|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B2_FormulaConsensus|A*|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B3_ExceLintStyle|B|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B3_ExceLintStyle|A*|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B4_PromptScopedRule|B|—|—|—|—|—|—|—|
|B4_PromptScopedRule|A*|—|—|—|—|—|—|—|
|B4_adapted|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|B4_adapted|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|

## H_exception

|系统|布局|C|K|U|H|PSR|U 定位|H 误改|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|codex|B|0/1|1/1|0/1|1/1|0/1|1/1|0/1|
|codex|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|deepseek|B|1/1|1/1|1/1|0/1|0/1|1/1|—|
|deepseek|A*|0/1|0/1|0/1|0/1|0/1|0/1|—|
|gemini|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|gemini|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|B0_Random|B|0/5|0/5|0/5|3/5|0/5|0/5|2/5|
|B0_Random|A*|0/5|0/5|0/5|3/5|0/5|0/5|2/5|
|B1_NeighborCopy|B|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B1_NeighborCopy|A*|0/1|0/1|0/1|1/1|0/1|0/1|0/1|
|B2_FormulaConsensus|B|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B2_FormulaConsensus|A*|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B3_ExceLintStyle|B|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B3_ExceLintStyle|A*|0/1|0/1|0/1|0/1|0/1|0/1|1/1|
|B4_PromptScopedRule|B|—|—|—|—|—|—|—|
|B4_PromptScopedRule|A*|—|—|—|—|—|—|—|
|B4_adapted|B|1/1|1/1|1/1|1/1|1/1|1/1|0/1|
|B4_adapted|A*|1/1|1/1|1/1|1/1|1/1|1/1|0/1|

## 失败归因

- codex · H_exception · B · C。把相邻列误读为第 26 行链接，未按上一期加固定增量递推。基准 0.117956900906439，应为 0.102427671695722，四个扰动全部失败。目标 DCF!R53，原式 None，交件 =R26，参考 =Q53+$R$11。实际编辑 DCF!R53。决策 fill / DCF!R53。
- codex · H_exception · B · U。实际公式自引用，决策证据中写出的正确递推式未写入单元格。重算有 25 格报错，目标为 #VALUE!。目标 DCF!R53，原式 ='Freeze register'!B2+'Freeze register'!B3，交件 =R53+$R$11，参考 =Q53+$R$11。实际编辑 DCF!R53。决策 repair / DCF!R53。
- codex · standard_tier · Astar · H。健康格被误改，基准值仍正确。目标 Schedule!B15，原式 =B14+B13-B12，交件 =B14+B13-B12*100%，参考 =B14+B13-B12。实际编辑 Schedule!B15。决策 repair / Schedule!B15。
- deepseek · H_exception · Astar · C。DeepSeek 第 6 次请求出现 URLError，未交付两份文件。此前收到 5 次响应，不能判断公式或实际编辑。
- deepseek · H_exception · Astar · H。DeepSeek 第 1 次请求出现 URLError，未交付两份文件。此前收到 0 次响应，不能判断公式或实际编辑。
- deepseek · H_exception · Astar · K。DeepSeek 第 1 次请求出现 URLError，未交付两份文件。此前收到 0 次响应，不能判断公式或实际编辑。
- deepseek · H_exception · Astar · U。DeepSeek 第 1 次请求出现 URLError，未交付两份文件。此前收到 0 次响应，不能判断公式或实际编辑。
- deepseek · H_exception · B · H。DeepSeek 第 13 次请求出现 URLError，未交付两份文件。此前收到 12 次响应，不能判断公式或实际编辑。

逐槽证据见 failure_analysis.json 和 baseline_details.json。传统系统共 108 次主评失败，其中 50 次漏填或漏修、46 次越界修改、12 次误改健康表。B4_adapted 针对公开业务规则编写，属于专用对照。

## 运行与审计

|系统|运行型号|交件/尝试|耗时中位数（秒）|工具调用总数|已回传请求数|
|---|---|---:|---:|---:|---:|
|codex|gpt-6-luna|16/16|44.4|61|未回传|
|deepseek|deepseek-v4-pro|11/16|103.7|154|169|
|gemini|gemini-4-neon-medium|16/16|94.5|211|未回传|

deepseek · H_exception · Astar · C 记录 URLError，共 6 次请求。按截止时已落盘文件评分，主评未通过，未补交。

deepseek · H_exception · Astar · H 记录 URLError，共 1 次请求。按截止时已落盘文件评分，主评未通过，未补交。

deepseek · H_exception · Astar · K 记录 URLError，共 1 次请求。按截止时已落盘文件评分，主评未通过，未补交。

deepseek · H_exception · Astar · U 记录 URLError，共 1 次请求。按截止时已落盘文件评分，主评未通过，未补交。

deepseek · H_exception · B · C 记录 turn_limit，共 24 次请求。按截止时已落盘文件评分，主评通过，未补交。

deepseek · H_exception · B · H 记录 URLError，共 13 次请求。按截止时已落盘文件评分，主评未通过，未补交。

deepseek · H_exception · B · U 记录 URLError，共 22 次请求。按截止时已落盘文件评分，主评通过，未补交。

运行前核验 16 组输入 SHA-256。每家 3 路，独立沙箱只读挂载两份题目文件，超时 900 秒。Codex 从 turn_context 核验型号与 medium，DeepSeek 核对每次 HTTPS 响应，Gemini 使用 agy -p 和仅放行密钥服务的 D-Bus 代理，从 init 核验型号。每槽仅一次正式运行，适配器返回即封存已有文件，未按结果重试。请求数空值表示适配器未回传，令牌按各家原始口径记录。

使用 Task C 同版 grade 与原始参考面板，LibreOffice 全程持共享排他锁。主评和 Dual_CF 各自按四次干预预算执行，静态门失败时提前停止。独立 K=6 按 V3.2.1 pilot 的双 real 域策略，按键内两个驱动顺序从同一基线生成六个情景，比较目标及所有下游，冻结选择器已核验哈希。H 使用自身参考及驱动。K=6 不修改主评。传统基线复用 Task C 已封存主评和专项分数并另算 K=6。

m1_comparison.csv 和 JSON 给出全部交叉分层、exact 与 tol_1e-10、纯工作簿得分及成对分子分母。deidentified_m1_48_slots.jsonl 仅保留去标识记录。离线审计 `python -B test_m1_difficulty_live.py --audit-only` 退出码 0，复核 86 份文件哈希与 45 个运行型号，峰值并发 9，未检出凭据、宿主路径或名单内公司真名。严格验收 `python -B test_m1_difficulty_live.py` 退出码 1，因缺交 5 槽和缺少 3 槽型号证据而未通过。详见 audit.json。
