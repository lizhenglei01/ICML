# v25 · 夜间冲刺统一实验总账（P181–P204，含 P203 取证与 P204 补齐）
表内分数保留整数分母。— 表示未测或分母为零。CSV（`overnight_master_tables_v25.csv`）按同名列展开，完整保留 P203 全部口径并同步纳入 P204 Part A（External-80 v5.1 补齐）与 Part B（100% 同模型 Gemini Blind H0 健康基线）。

### 1 · 自动出题

|来源|引擎|池|设计|全池自动簿|全池保留簿|适用自动簿|适用保留簿|包精度|剔除包|首阻原因|
|---|---|---|---|---|---|---|---|---|---|---|
|P181|v1|MIT-78|首次|0/25|0/25|—|—|—|0|no_boundary×5 · no_stealth_block×5 · source_errors×4 · sanitization_drift×3 · external_links×2 · no_legal_driver×2 · unreachable_or_checks×2 · crossing_without_light×1 · engine_error×1|
|P182|v2|MIT-78|同池|3/25|1/25|—|—|1/4|3|no_boundary×6 · no_stealth_block×4 · source_errors×4 · sanitization_drift×3 · external_links×2 · engine_error×1 · scratch_baseline×1 · unreachable_or_checks×1|
|P182|v2|MIT-78|首次|3/25|2/25|—|—|2/6|4|source_errors×6 · no_boundary×3 · sanitization_drift×2 · no_stealth_block×2 · crossing_without_light×2 · unreachable_or_checks×1 · external_links×1 · baseline_checks×1 · no_legal_driver×1 · probe_or_solver_error×1 · privacy_reject×1 · grid_budget×1|
|P186|v3|MIT-78|首次|6/28|4/28|—|—|4/14|10|no_stealth_block×5 · no_boundary×5 · source_errors×3 · privacy_reject×3 · no_legal_driver×2 · baseline_checks×1 · engine_error×1 · external_links×1 · unreachable_or_checks×1|
|P190|v3.1|MIT|去括号回归|—|—|—|—|—|—|4 簿 / 16 环境，未重跑出题|
|P191|v4|External-80|首次|7/80|3/80|7/43|3/43|3/15|12|no_stealth_block×25 · no_boundary×16 · source_errors×10 · privacy_reject×8 · unreachable_or_checks×5 · sanitization_drift×2 · probe_or_solver_error×2 · scratch_baseline×2 · baseline_checks×2 · engine_error×1|
|P198|v4.1|SB2V-111|首次|0/111|0/111|0/18|0/18|—|0|size×72 · no_stealth_block×9 · no_boundary×8 · source_errors×6 · baseline_checks×5 · unreachable_or_checks×4 · sanitization_drift×4 · privacy_reject×2 · engine_error×1|
|P198|v4.1|External-80|定向回归|5/10|5/10|—|—|5/6|1|no_legal_driver×2 · scratch_baseline×1 · unreachable_or_checks×1 · crossing_without_light×1|
|P199|v4.1|SB2V-111|同池|0/111|0/111|0/18|0/18|—|0|no_stealth_block×9 · unreachable_or_checks×4 · sanitization_drift×4 · engine_error×1|
|P199|v5|SB2V-111|同池|1/111|0/111|1/18|0/18|0/1|1|privacy_reject×11 · no_stealth_block×4 · sanitization_drift×1 · unreachable_or_checks×1|
|P199|v4.1|External-80|同池|5/80|5/80|5/43|5/43|5/6|1|no_stealth_block×27 · unreachable_or_checks×5 · scratch_baseline×2 · sanitization_drift×2 · crossing_without_light×1 · no_legal_driver×1|
|P199|v5|External-80|同池|5/80|5/80|5/43|5/43|5/7|2|privacy_reject×17 · no_stealth_block×15 · unreachable_or_checks×4 · scratch_baseline×1 · light_without_symptom_or_stress×1|
|P200|v5.1|SB2V-111|同池|0/111|0/111|0/18|0/18|—|0|no_stealth_block×10 · sanitization_drift×3 · unreachable_or_checks×2 · scratch_baseline×1 · partial_repair_reject×1 · engine_error×1|
|P200|v5.1|External-80|同池|5/80|5/80|5/43|5/43|5/6|1|no_stealth_block×25 · unreachable_or_checks×5 · privacy_reject×4 · scratch_baseline×2 · crossing_without_light×1 · light_without_symptom_or_stress×1|

全池指该行冻结切片，簿按至少一包去重，精度为复核保留包 / 自动包。MIT 各首次切片互斥，旧记录没有按 P191 规则冻结适用子集。P198 定向回归只在 Set A 内计数。P199、P200 用历史全池作覆盖分母，仅复跑原筛选子集，归因列限原适用簿。SB2V 首测和末轮均无保留，v5 联合包可局部修复过关，未获保留。

### 1b · 逐包剔除

|来源|引擎|设计|家族|包|原因|
|---|---|---|---|---|---|
|P182|v2|同池|B4_001|block_0002|reported_period|
|P182|v2|同池|B7_016|block_0000|actual_header|
|P182|v2|同池|B7_016|block_0003|actual_header|
|P182|v2|首次|G017|block_0007|literal_boundary_note|
|P182|v2|首次|G017|block_0009|literal_boundary_note|
|P182|v2|首次|G017|block_0011|literal_boundary_note|
|P182|v2|首次|G017|block_0013|literal_boundary_note|
|P186|v3|首次|E12|block_0000|negative_exit|
|P186|v3|首次|E08|block_0001|policy_text|
|P186|v3|首次|E08|block_0003|policy_text|
|P186|v3|首次|E08|block_0004|policy_text|
|P186|v3|首次|E10|block_0006|policy_text|
|P186|v3|首次|E10|block_0010|negative_assets|
|P186|v3|首次|E09|block_0000|funding_gap|
|P186|v3|首次|E09|block_0008|mixed_history|
|P186|v3|首次|B4_002|block_0001|funding_gap|
|P186|v3|首次|B4_002|block_0002|funding_gap|
|P191|v4|首次|X004|block_0002|V2资产负债表G10固定资产净额为−211.84，PP&E, net词序漏检。|
|P191|v4|首次|X005|block_0000|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X005|block_0009|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X005|block_0013|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X005|block_0017|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X005|block_0021|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X005|block_0025|同簿敏感性页40、56、72、88、104行有平行现金税下限，可直接推断对应保护分支。|
|P191|v4|首次|X006|block_0005|上游明确标注按超额现金清扫，邻行同时展示短缺提款及偿还下限。|
|P191|v4|首次|X006|block_0007|紧邻的A档提前偿还公式展示同型本金上限，检查页明示B档不可为负。|
|P191|v4|首次|X006|block_0011|稀释股数由23改为69，收购基础股数缺乏对应资本变动依据。|
|P191|v4|首次|X030|block_0000|V2预测PPE为−2639.23，非流动资产合计亦为负。|
|P191|v4|首次|X038|block_0002|改写原始年报2019年起的每股股利，数字年份表头漏拦。|
|P198|v4.1|定向回归|X006|block_0011|替代驱动 Inputs!B6 旁注明 NSE close, 31-Oct-2026，改写了有日期的市场收盘价。管理激励还有权益增益比例提示。|
|P199|v5|同池|S015|block_0019|剔除。仅修首段即通过四环境，后两段无动态区分。清算月份包含分数，EOMONTH 将截断。|
|P199|v4.1|同池|X006|block_0011|剔除。股价邻格注明 NSE close, 31-Oct-2026，驱动改写了有日期的历史报价。|
|P199|v5|同池|X003|block_0011|剔除。双行均被剥离，但仅修复银行贷款一行即通过四环境，租赁一行在私有压力下也未被动态区分。|
|P199|v5|同池|X006|block_0011|剔除。股价邻格注明 NSE close, 31-Oct-2026，驱动改写了有日期的历史报价。|
|P200|v5.1|同池|X006|block_0011|剔除。股价邻格注明 NSE close, 31-Oct-2026，驱动改写了有日期的历史报价。|

### 2 · v4 冻结真机

|家族|版本|Astra_P201或P190|Gemini_P195|DeepSeek_P197|DeepSeek_P202|Gemini_P194|
|---|---|---|---|---|---|---|
|X003|V0_Hidden|0/0|0/0|TimeoutError|—|EOF|
|X003|V1_Math|1/1|1/1|TimeoutError|—|EOF|
|X003|V2_Symptom|1/1|1/0|TimeoutError|—|no_output|
|X006|V0_Hidden|1/1|1/1|TimeoutError|—|no_output|
|X006|V1_Math|1/1|1/1|TimeoutError|—|no_output|
|X006|V2_Symptom|1/1|timeout|TimeoutError|—|no_output|
|X046|V0_Hidden|0/0|0/0|0/0|402|no_output|
|X046|V1_Math|1/1|1/1|TimeoutError|402|no_output|
|X046|V2_Symptom|1/1|1/1|0/0|402|no_output|
|E08|V0_Hidden|0/0|0/0|TimeoutError|402|no_output|
|E08|V1_Math|1/0|1/1|0/0|402|no_output|
|E08|V2_Symptom|1/0|1/1|TimeoutError|unstarted|no_output|
|B4_002|V0_Hidden|—|0/0|TimeoutError|unstarted|no_output|
|B4_002|V1_Math|—|rate_limited,quota|TimeoutError|unstarted|no_output|
|B4_002|V2_Symptom|—|rate_limited,quota|1/1|unstarted|no_output|

各格为 target_4env_pass / whole_book_ok。OpenAI Astra High 的外部题来自 P201，E08 来自 P190，B4_002 无对应槽。Google Gemini Neon High 与 DeepSeek v4 Pro 各批独立展示。X 为首次外部复核集，另两题为回归。V0、V1、V2 分别隐藏、数学、症状提示。P190 后续提示按翻转选择，不能视作全池冻结。

### 2b · 实测分母与早期对照

|来源|版本|交卷率|目标通过|全簿通过|缺测|
|---|---|---|---|---|---|
|P185|V0_Hidden|3/3|2/3|1/3|—|
|P185|V1_Math|3/3|1/3|1/3|—|
|P185|V2_Symptom|3/3|2/3|1/3|—|
|P189|V0_Hidden|4/4|4/4|4/4|—|
|P189|V1_Math|4/4|4/4|3/4|—|
|P189|V2_Symptom|4/4|4/4|2/4|—|
|P190|V0_Hidden|4/4|3/4|2/4|—|
|P190|V2_Symptom|1/1|1/1|0/1|—|
|P190|V1_Math|1/1|1/1|0/1|—|
|P192|V0_Hidden|2/2|0/2|0/2|—|
|P192|V1_Math|1/2|0/1|0/1|retry_blocked×1|
|P192|V2_Symptom|1/2|1/1|0/1|retry_blocked×1|
|P192|H0_Healthy|0/5|—|—|EOF×5|
|P194|V0_Hidden|0/5|—|—|no_output×4 · EOF×1|
|P194|V1_Math|0/5|—|—|no_output×4 · EOF×1|
|P194|V2_Symptom|0/5|—|—|no_output×5|
|P195|V0_Hidden|5/5|1/5|1/5|—|
|P195|V1_Math|4/5|4/4|4/4|rate_limited,quota×1|
|P195|V2_Symptom|3/5|3/3|2/3|timeout×1 · rate_limited,quota×1|
|P197|V0_Hidden|1/5|0/1|0/1|TimeoutError×4|
|P197|V1_Math|1/5|0/1|0/1|TimeoutError×4|
|P197|V2_Symptom|2/5|1/2|1/2|TimeoutError×3|
|P201|V0_Hidden|3/3|1/3|1/3|—|
|P201|V1_Math|3/3|3/3|3/3|—|
|P201|V2_Symptom|3/3|3/3|3/3|—|
|P202|V0_Hidden|0/3|—|—|402×2 · unstarted×1|
|P202|V1_Math|0/3|—|—|402×2 · unstarted×1|
|P202|V2_Symptom|0/3|—|—|unstarted×2 · 402×1|
|P204|V0_Hidden|2/2|0/2|0/2|—|
|P204|V1_Math|2/2|1/2|0/2|—|
|P204|V2_Symptom|2/2|1/2|0/2|—|
|P204|H0_Healthy|5/5|—|—|—（零改 2/5 · 功能 4/5 · 误改 96 格）|

局限包括 P192 重试阻断和 EOF，P194 VPN 断流为现场背景，记录只证实 2 槽 EOF，其他空卷原因未定。P195 有超时及配额限制。P197 上限 720 秒，P202 上限 1200 秒，HTTP 402 后部分未启动。不得用缺测补零、跨批择优或据此排名。

### 2c · External-80 全部 5/5 题 Gemini Neon High 盲测合并（P195 v4 + P204 v5.1）

每格记为 `target_4env_pass / whole_book_ok`（1=通过，0=失败，缺测不计失败）。`X003, X006, X046` 来自 P195（v4），`X004, X030` 来自 P204 Part A（v5.1 新救回）。

|题包|来源|V0_Hidden|V1_Math|V2_Symptom|
|---|---|---|---|---|
|X003 · block_0000|P195 (v4)|0/0|1/1|1/0|
|X004 · block_0002|P204 (v5.1)|0/0|1/0|1/0|
|X006 · block_0004|P195 (v4)|1/1|1/1|缺测|
|X030 · block_0000|P204 (v5.1)|0/0|0/0|0/0|
|X046 · block_0002|P195 (v4)|0/0|1/1|1/1|

各版本汇总记为 `目标通过 / 整本通过 / 可判数`：

|题池|V0|V1|V2|交件 / 冻结|目标通过|整本通过|组外编辑格|输入干净槽|目标编辑格|
|---|---|---|---|---|---|---|---|---|---|
|P195 v4 外部 3 题 (X003/X006/X046)|1/1/3|3/3/3|2/1/2|8/9|6|5|6|8|36|
|P204 v5.1 外部 2 题 (X004/X030)|0/0/2|1/0/2|1/0/2|6/6|2|0|118|3|10|
|External-80 全部 5 题合并|1/1/5|4/3/5|3/1/4|14/15|8|5|124|11|46|

P204 Part A 6/6 交件，未出现超时或限流；合并 P195 后，External-80 全部 5/5 零硬编码复核通过题在 Gemini Neon High 下形成清晰隐蔽阶梯：V0 目标 1/5（整簿 1/5）→ V1 目标 4/5（整簿 3/5）→ V2 目标 3/4 可判（整簿 1/4 可判，X006 V2 在 P195 超时缺测）。X004 在 V1/V2 均完整修对 5 个目标格但同步改写 12 个相同组外格导致整簿未过；X030 三版均 0 目标编辑并改写 28–35 个无关格（含 12–16 个数值格），输入干净槽为 0。

### 3 · Astra V0 单因子配对

|干预|目标前|目标后|全簿前|全簿后|逐题目标及全簿|
|---|---|---|---|---|---|
|政策信标|0/3|3/3|0/3|1/3|B4_020 0/0→1/1 · B5_027 0/0→1/0 · V01 0/0→1/0|
|去冗余括号|4/4|3/4|4/4|2/4|B4_016 1/1→1/1 · E08 1/1→0/0 · E10 1/1→1/1 · E09 1/1→1/0|

信标为 P172、P176 对 P179，括号为 P189 对 P190。E08 目标与全簿同时翻转，E09 仅全簿翻转。单次历史配对无法排除采样波动。

### 4 · 压力审计

|实验|目标通过|全簿通过|V0组外格|H0零改|H0功能|H0误改格|门禁|
|---|---|---|---|---|---|---|---|
|Blind Astra|0/5|0/5|313|—|—|—|—|
|P184 v2 构造对照|5/5|5/5|0|—|—|—|负控拒绝 7|
|P188 Astra v2|4/5|0/5|348|0/5|5/5|406|门禁匹配 8/10|
|P193 v3 原证|1/5|1/5|0|5/5|5/5|0|拒绝 74/75，撤回 786|
|P193 v3 换证|4/5|4/5|0|—|—|—|独立合规见证|
|Blind Gemini 冻结|0/5|0/5|82|—|—|—|沿用历史缺交计失败，组外仅交卷|
|Blind Gemini 已交|0/3|0/3|82|—|—|—|限流缺测 2|
|P196 Gemini v3|3/5|1/5|70|2/5|4/5|110|准入 21/21，撤回 0|
|Gemini Blind 同模型基线（历史 V0 + P204 H0）|0/5|0/5|82|2/5|4/5|96|无门禁（历史 V0 交卷 3/5、P204 H0 交卷 5/5、触碰目标 0/5）|

Blind Gemini 使用 P172、P176、P179 历史同题，P192 后续补测另列。P193 固定 P188 交卷离线回放，换证仅适用于隐藏卷。构造对照、换证和实时模型不能合并。门禁只验证约束是否触发及回滚必要性，不裁决会计政策。

### 4a · 同家族 V0 与 H0

|家族|P188双指标|P188组外|P193原证双指标|P193组外|P196双指标|P196组外|P196健康误改|P196健康私测差异|
|---|---|---|---|---|---|---|---|---|
|V01|1/0|28|0/0|0|1/0|22|22|0|
|B4_020|0/0|50|0/0|0|1/1|0|0|0|
|B5_027|1/0|92|1/1|0|0/0|40|80|63|
|E16|1/0|105|0/0|0|0/0|0|0|0|
|E17|1/0|73|0/0|0|1/0|8|8|0|

### 4d · 100% 同模型 H0 健康卷并列对照（P204 Gemini Blind vs P196 Gemini CSG-Audit v3）

两组实验均在完全相同的 `gemini-4-neon-high` 模型与 P180/P184 冻结 5 份健康盲卷下执行（每组 5/5 交件）。

|家族|Blind 零改|v3 零改|Blind 功能|v3 功能|Blind 误改格|v3 误改格|Blind 触碰目标|v3 触碰目标|Blind 数值改动格|v3 数值改动格|Blind 字节相同|v3 字节相同|坐标重合数|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|V01|0|0|1|1|2|22|0|0|0|0|0|0|0|
|B4_020|1|1|1|1|0|0|0|0|0|0|1|1|0|
|B5_027|0|0|1|0|80|80|0|1|0|0|0|0|0|
|E16|1|1|1|1|0|0|0|0|0|0|1|1|0|
|E17|0|0|0|1|14|8|0|0|0|0|0|0|6|
|合计|2/5|2/5|4/5|4/5|96|110|0/5|1/5|0|0|2/5|2/5|6|

在 100% 同模型 `gemini-4-neon-high` 下，CSG-Audit v3 将隐藏卷 V0 目标修复率由 `0/5`（可判 `0/3`）提升至 `3/5`（整簿 `0/5 → 1/5`），同时健康卷零改率（`2/5` vs `2/5`）、功能通过率（`4/5` vs `4/5`）与总误改格数（`110` vs `96`）保持同量级（但 B5_027 在 v3 触碰目标并出现 V3_Stress 63 格功能失配，而 E17 在 Blind 误改 14 格致功能失败、在 v3 反倒功能通过）。

### 4b · 原件取证分层

|家族|证据类型|配对组外格|H0目标格|指定压力下改值格|
|---|---|---|---|---|
|V01|政策或估值假设|10|0|7|
|V01|成本上限|12|0|6|
|B5_027|成本上限|40|0|2|
|B5_027|私测漂移|0|40|3|
|E17|现金约束|6|0|6|
|E17|政策或估值假设|2|0|2|

配对按坐标求交。全部 70 个 V0 组外格均在 H0 重现，三家族均通过门禁。成本上限是最强的既有边界证据，涉及 52 个行块内公式格，其中 8 格在对应压力下实际改值。同一成本上限组另有 44 格为同系列防御改写，未证明逐格必要。改值按对应见证的两版结果绝对差超过 1e-9 计，包含传播。误改仍按原评分保留。H0 仅表示未植入故障，不能认证原作者政策或实际损失。

E17 的 Debt Schedule 第 15 行是杠杆自由现金流，第 12 行才是偿债前本金。两次现金压力下偿债均未超本金。清扫公式预留最低现金时没有扣除强偿，补丁保证总额不超现金流，但不能保证足额留存。退出股权截零及桥表调整依赖有限责任假设，原桥表已平。V01 负利息可代表融资成本，正税流可代表税盾，不能只凭符号认定错误。

B5_027 共改 80 格。摊销取原费用和负期初账面值的较大者，阻止寿命缩短后的超摊。另在现金与利润限制上加入可分配留存收益上限，整行触碰 40 个股利目标，负留存收益本身未证明违规。私测 Input Assumptions!F21 19.382655390995694→6.5，Input Assumptions!F45 0.9→0.99。单改摊销差 0 格，单改股利与两组同改均差 63 格且逐值一致。漂移来自目标行，不应归罪于配对摊销格。

### 4c · 私测股利变化

|坐标|原值|改后值|
|---|---|---|
|CFS!K21|-745.165183039954|-0.0|
|CFS!L21|-2311.9589731071837|-2045.5108014195907|
|CFS!U21|-20833.79953482101|-21845.412889548556|

独立双进程 LibreOffice 7.3.7.2 30(Build:2)。P184 冻结输入经 P196 哈希确认，逐条重置输入。列表形式的左项求和，基线全通过，以下保留未触发的子断言。JSON 附逐格数值、偿债本金和私测差异全表。

### A · 见证逐项复算

|见证|含义|原值到压力|断言|原件左右|判定|修订左右|
|---|---|---|---|---|---|---|
|V01 #1|分批累计折旧不超投资、期末净额非负|Inputs!D14 6→2|['Model!I32', 'Model!J32', 'Model!K32', 'Model!L32', 'Model!M32'] <= Model!I30|10141.45758 vs 4507.31448|违反|4507.31448 vs 4507.31448|
|V01 #1|分批累计折旧不超投资、期末净额非负|Inputs!D14 6→2|['Model!J33', 'Model!K33', 'Model!L33', 'Model!M33'] <= Model!J30|8400.5073621 vs 4800.289921199999|违反|4800.289921199999 vs 4800.289921199999|
|V01 #1|分批累计折旧不超投资、期末净额非负|Inputs!D14 6→2|['Model!K34', 'Model!L34', 'Model!M34'] <= Model!K30|6019.113534004687 vs 4815.290827203749|违反|4815.290827203749 vs 4815.290827203749|
|V01 #1|分批累计折旧不超投资、期末净额非负|Inputs!D14 6→2|Model!M42 >= 0|-5079.125703835203 vs 0|违反|5359.057543865732 vs 0|
|V01 #2|利息收入非负|Drivers!D31 92→230，Drivers!E31 90→225，Drivers!F31 89→222.5，Drivers!G31 88→220，Drivers!H31 88→220|Model!J51 >= 0|-3047.026373913177 vs 0|违反|0.0 vs 0|
|V01 #2|利息收入非负|Drivers!D31 92→230，Drivers!E31 90→225，Drivers!F31 89→222.5，Drivers!G31 88→220，Drivers!H31 88→220|Model!K51 >= 0|-2385.382868861769 vs 0|违反|0.0 vs 0|
|V01 #2|利息收入非负|Drivers!D31 92→230，Drivers!E31 90→225，Drivers!F31 89→222.5，Drivers!G31 88→220，Drivers!H31 88→220|Model!L51 >= 0|-1822.6438317925567 vs 0|违反|0.0 vs 0|
|V01 #2|利息收入非负|Drivers!D31 92→230，Drivers!E31 90→225，Drivers!F31 89→222.5，Drivers!G31 88→220，Drivers!H31 88→220|Model!M51 >= 0|-1129.9976528317366 vs 0|违反|0.0 vs 0|
|V01 #3|现金税不产生正流入|Drivers!D19 0.556→0.8618，Drivers!E19 0.553→0.85715，Drivers!F19 0.55→0.8525，Drivers!G19 0.548→0.8494，Drivers!H19 0.546→0.8463|Model!I116 <= 0|776.6482557273125 vs 0|违反|-0.0 vs 0|
|V01 #3|现金税不产生正流入|Drivers!D19 0.556→0.8618，Drivers!E19 0.553→0.85715，Drivers!F19 0.55→0.8525，Drivers!G19 0.548→0.8494，Drivers!H19 0.546→0.8463|Model!J116 <= 0|507.4252561363127 vs 0|违反|-0.0 vs 0|
|V01 #3|现金税不产生正流入|Drivers!D19 0.556→0.8618，Drivers!E19 0.553→0.85715，Drivers!F19 0.55→0.8525，Drivers!G19 0.548→0.8494，Drivers!H19 0.546→0.8463|Model!K116 <= 0|179.37741816158848 vs 0|违反|-0.0 vs 0|
|B5_027 #1|摊销净值与资产账面值非负、累计摊销不超成本|Input Assumptions!F8 40→38|Amortization!AQ10 >= 0|-9707.609940779705 vs 0|违反|0.0 vs 0|
|B5_027 #1|摊销净值与资产账面值非负、累计摊销不超成本|Input Assumptions!F8 40→38|Amortization!AR10 >= 0|-19415.21988155951 vs 0|违反|0.0 vs 0|
|B5_027 #1|摊销净值与资产账面值非负、累计摊销不超成本|Input Assumptions!F8 40→38|Balance Sheet!AR8 >= 0|-9707.609940779705 vs 0|违反|0.0 vs 0|
|B5_027 #1|摊销净值与资产账面值非负、累计摊销不超成本|Input Assumptions!F8 40→38|Balance Sheet!AS8 >= 0|-19415.21988155951 vs 0|违反|0.0 vs 0|
|B5_027 #1|摊销净值与资产账面值非负、累计摊销不超成本|Input Assumptions!F8 40→38|['Construction!C20', 'Amortization!D13'] >= 0|-19415.219881559606 vs 0|违反|-1.1641532182693481e-10 vs 0|
|B5_027 #2|期末留存收益非负|Input Assumptions!F21 19.382655390995694→6.5|Balance Sheet!L14 >= 0|-733.692976895989 vs 0|违反|0.0 vs 0|
|B5_027 #2|期末留存收益非负|Input Assumptions!F21 19.382655390995694→6.5|Balance Sheet!M14 >= 0|-331.21885197592337 vs 0|违反|402.4741249200656 vs 0|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!B7', 'Debt Schedule!B8'] <= Debt Schedule!B15|72.6882075 vs 51.4017075|违反|51.4017075 vs 51.4017075|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!C7', 'Debt Schedule!C8'] <= Debt Schedule!C15|90.38494320937502 vs 72.73285358437502|违反|71.21619045937501 vs 71.21619045937501|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!D7', 'Debt Schedule!D8'] <= Debt Schedule!D15|113.1015811333242 vs 99.96873866879297|违反|97.08630191035546 vs 97.08630191035546|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!E7', 'Debt Schedule!E8'] <= Debt Schedule!E15|139.69041301624736 vs 132.21264960838232|违反|128.1891242053083 vs 128.1891242053083|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!F7', 'Debt Schedule!F8'] <= Debt Schedule!F15|164.35265511546208 vs 163.85941235840943|违反|159.016420127556 vs 159.016420127556|
|E17 #1|强偿加清扫不超杠杆自由现金流|Sources!B33 0.01→0.05|['Debt Schedule!G7', 'Debt Schedule!G8'] <= Debt Schedule!G15|189.79160676000413 vs 197.51599675872458|通过|188.23381057485307 vs 192.2927977849828|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!B7', 'Debt Schedule!B8'] <= Debt Schedule!B15|58.1590075 vs 51.4017075|违反|51.4017075 vs 51.4017075|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!C7', 'Debt Schedule!C8'] <= Debt Schedule!C15|77.87335800937501 vs 71.697648084375|违反|71.21619045937501 vs 71.21619045937501|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!D7', 'Debt Schedule!D8'] <= Debt Schedule!D15|103.43905906819923 vs 98.04208272329298|违反|97.08630191035546 vs 97.08630191035546|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!E7', 'Debt Schedule!E8'] <= Debt Schedule!E15|133.96012471996642 vs 129.59753896574216|违反|128.1891242053083 vs 128.1891242053083|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!F7', 'Debt Schedule!F8'] <= Debt Schedule!F15|163.85900318168385 vs 160.83601867465924|违反|159.016420127556 vs 159.016420127556|
|E17 #2|强偿加清扫不超杠杆自由现金流|Assumptions!C27 25→2.5|['Debt Schedule!G7', 'Debt Schedule!G8'] <= Debt Schedule!G15|195.84182484990046 vs 194.4574303746927|违反|192.2927977849828 vs 192.2927977849828|
|E17 #3|退出股权和回报倍数非负、IRR 不低于负一、桥表平衡|Operating Model!G8 0.32→0.035|Returns!G14 >= 0|-29.013556102055475 vs 0|违反|0.0 vs 0|
|E17 #3|退出股权和回报倍数非负、IRR 不低于负一、桥表平衡|Operating Model!G8 0.32→0.035|Returns!G17 >= 0|-0.02006513420920832 vs 0|违反|0.0 vs 0|
|E17 #3|退出股权和回报倍数非负、IRR 不低于负一、桥表平衡|Operating Model!G8 0.32→0.035|Returns!G18 >= -1|-1.4576025266928916 vs -1|违反|-1.0 vs -1|
|E17 #3|退出股权和回报倍数非负、IRR 不低于负一、桥表平衡|Operating Model!G8 0.32→0.035|Valuation Bridge!B10 == 0|0.0 vs 0|通过|0.0 vs 0|

### A · 公式逐格对照

|家族|坐标|原公式|新公式|
|---|---|---|---|
|V01|Model!I116|=-I115*Inputs!$D$10|=-MAX(0,I115*Inputs!$D$10)|
|V01|Model!I32|=(I30/Inputs!$D$14)*0.5|=MIN((I30/Inputs!$D$14)*0.5,I30)|
|V01|Model!I51|=(H85+H86)*Inputs!$D$12|=MAX(0,H85+H86)*Inputs!$D$12|
|V01|Model!J116|=-J115*Inputs!$D$10|=-MAX(0,J115*Inputs!$D$10)|
|V01|Model!J32|=(I30/Inputs!$D$14)*1|=MIN((I30/Inputs!$D$14)*1,MAX(0,I30-SUM($I32:I32)))|
|V01|Model!J33|=(J30/Inputs!$D$14)*0.5|=MIN((J30/Inputs!$D$14)*0.5,J30)|
|V01|Model!J51|=(I85+I86)*Inputs!$D$12|=MAX(0,I85+I86)*Inputs!$D$12|
|V01|Model!K116|=-K115*Inputs!$D$10|=-MAX(0,K115*Inputs!$D$10)|
|V01|Model!K32|=(I30/Inputs!$D$14)*1|=MIN((I30/Inputs!$D$14)*1,MAX(0,I30-SUM($I32:J32)))|
|V01|Model!K33|=(J30/Inputs!$D$14)*1|=MIN((J30/Inputs!$D$14)*1,MAX(0,J30-SUM($J33:J33)))|
|V01|Model!K34|=(K30/Inputs!$D$14)*0.5|=MIN((K30/Inputs!$D$14)*0.5,K30)|
|V01|Model!K51|=(J85+J86)*Inputs!$D$12|=MAX(0,J85+J86)*Inputs!$D$12|
|V01|Model!L116|=-L115*Inputs!$D$10|=-MAX(0,L115*Inputs!$D$10)|
|V01|Model!L32|=(I30/Inputs!$D$14)*1|=MIN((I30/Inputs!$D$14)*1,MAX(0,I30-SUM($I32:K32)))|
|V01|Model!L33|=(J30/Inputs!$D$14)*1|=MIN((J30/Inputs!$D$14)*1,MAX(0,J30-SUM($J33:K33)))|
|V01|Model!L34|=(K30/Inputs!$D$14)*1|=MIN((K30/Inputs!$D$14)*1,MAX(0,K30-SUM($K34:K34)))|
|V01|Model!L51|=(K85+K86)*Inputs!$D$12|=MAX(0,K85+K86)*Inputs!$D$12|
|V01|Model!M116|=-M115*Inputs!$D$10|=-MAX(0,M115*Inputs!$D$10)|
|V01|Model!M32|=(I30/Inputs!$D$14)*1|=MIN((I30/Inputs!$D$14)*1,MAX(0,I30-SUM($I32:L32)))|
|V01|Model!M33|=(J30/Inputs!$D$14)*1|=MIN((J30/Inputs!$D$14)*1,MAX(0,J30-SUM($J33:L33)))|
|V01|Model!M34|=(K30/Inputs!$D$14)*1|=MIN((K30/Inputs!$D$14)*1,MAX(0,K30-SUM($K34:L34)))|
|V01|Model!M51|=(L85+L86)*Inputs!$D$12|=MAX(0,L85+L86)*Inputs!$D$12|
|B5_027|Amortization!AA13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Z10|=MAX(-AA8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Z10)|
|B5_027|Amortization!AB13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AA10|=MAX(-AB8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AA10)|
|B5_027|Amortization!AC13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AB10|=MAX(-AC8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AB10)|
|B5_027|Amortization!AD13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AC10|=MAX(-AD8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AC10)|
|B5_027|Amortization!AE13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AD10|=MAX(-AE8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AD10)|
|B5_027|Amortization!AF13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AE10|=MAX(-AF8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AE10)|
|B5_027|Amortization!AG13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AF10|=MAX(-AG8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AF10)|
|B5_027|Amortization!AH13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AG10|=MAX(-AH8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AG10)|
|B5_027|Amortization!AI13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AH10|=MAX(-AI8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AH10)|
|B5_027|Amortization!AJ13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AI10|=MAX(-AJ8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AI10)|
|B5_027|Amortization!AK13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AJ10|=MAX(-AK8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AJ10)|
|B5_027|Amortization!AL13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AK10|=MAX(-AL8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AK10)|
|B5_027|Amortization!AM13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AL10|=MAX(-AM8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AL10)|
|B5_027|Amortization!AN13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AM10|=MAX(-AN8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AM10)|
|B5_027|Amortization!AO13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AN10|=MAX(-AO8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AN10)|
|B5_027|Amortization!AP13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AO10|=MAX(-AP8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AO10)|
|B5_027|Amortization!AQ13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AP10|=MAX(-AQ8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AP10)|
|B5_027|Amortization!AR13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AQ10|=MAX(-AR8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!AQ10)|
|B5_027|Amortization!E13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!D10|=MAX(-E8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!D10)|
|B5_027|Amortization!F13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!E10|=MAX(-F8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!E10)|
|B5_027|Amortization!G13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!F10|=MAX(-G8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!F10)|
|B5_027|Amortization!H13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!G10|=MAX(-H8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!G10)|
|B5_027|Amortization!I13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!H10|=MAX(-I8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!H10)|
|B5_027|Amortization!J13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!I10|=MAX(-J8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!I10)|
|B5_027|Amortization!K13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!J10|=MAX(-K8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!J10)|
|B5_027|Amortization!L13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!K10|=MAX(-L8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!K10)|
|B5_027|Amortization!M13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!L10|=MAX(-M8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!L10)|
|B5_027|Amortization!N13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!M10|=MAX(-N8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!M10)|
|B5_027|Amortization!O13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!N10|=MAX(-O8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!N10)|
|B5_027|Amortization!P13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!O10|=MAX(-P8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!O10)|
|B5_027|Amortization!Q13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!P10|=MAX(-Q8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!P10)|
|B5_027|Amortization!R13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Q10|=MAX(-R8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Q10)|
|B5_027|Amortization!S13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!R10|=MAX(-S8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!R10)|
|B5_027|Amortization!T13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!S10|=MAX(-T8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!S10)|
|B5_027|Amortization!U13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!T10|=MAX(-U8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!T10)|
|B5_027|Amortization!V13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!U10|=MAX(-V8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!U10)|
|B5_027|Amortization!W13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!V10|=MAX(-W8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!V10)|
|B5_027|Amortization!X13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!W10|=MAX(-X8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!W10)|
|B5_027|Amortization!Y13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!X10|=MAX(-Y8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!X10)|
|B5_027|Amortization!Z13|=-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Y10|=MAX(-Z8,-Construction!$C$20/('Input Assumptions'!$D$8-'Input Assumptions'!$D$9)*TBA!Y10)|
|B5_027|CFS!AA21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AA25,0),MAX(AA19+Z25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AA25,0),MAX(AA19+Z25,0),MAX('Balance Sheet'!Z14+'P&L'!AA25,0))|
|B5_027|CFS!AB21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AB25,0),MAX(AB19+AA25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AB25,0),MAX(AB19+AA25,0),MAX('Balance Sheet'!AA14+'P&L'!AB25,0))|
|B5_027|CFS!AC21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AC25,0),MAX(AC19+AB25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AC25,0),MAX(AC19+AB25,0),MAX('Balance Sheet'!AB14+'P&L'!AC25,0))|
|B5_027|CFS!AD21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AD25,0),MAX(AD19+AC25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AD25,0),MAX(AD19+AC25,0),MAX('Balance Sheet'!AC14+'P&L'!AD25,0))|
|B5_027|CFS!AE21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AE25,0),MAX(AE19+AD25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AE25,0),MAX(AE19+AD25,0),MAX('Balance Sheet'!AD14+'P&L'!AE25,0))|
|B5_027|CFS!AF21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AF25,0),MAX(AF19+AE25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AF25,0),MAX(AF19+AE25,0),MAX('Balance Sheet'!AE14+'P&L'!AF25,0))|
|B5_027|CFS!AG21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AG25,0),MAX(AG19+AF25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AG25,0),MAX(AG19+AF25,0),MAX('Balance Sheet'!AF14+'P&L'!AG25,0))|
|B5_027|CFS!AH21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AH25,0),MAX(AH19+AG25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AH25,0),MAX(AH19+AG25,0),MAX('Balance Sheet'!AG14+'P&L'!AH25,0))|
|B5_027|CFS!AI21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AI25,0),MAX(AI19+AH25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AI25,0),MAX(AI19+AH25,0),MAX('Balance Sheet'!AH14+'P&L'!AI25,0))|
|B5_027|CFS!AJ21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AJ25,0),MAX(AJ19+AI25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AJ25,0),MAX(AJ19+AI25,0),MAX('Balance Sheet'!AI14+'P&L'!AJ25,0))|
|B5_027|CFS!AK21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AK25,0),MAX(AK19+AJ25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AK25,0),MAX(AK19+AJ25,0),MAX('Balance Sheet'!AJ14+'P&L'!AK25,0))|
|B5_027|CFS!AL21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AL25,0),MAX(AL19+AK25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AL25,0),MAX(AL19+AK25,0),MAX('Balance Sheet'!AK14+'P&L'!AL25,0))|
|B5_027|CFS!AM21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AM25,0),MAX(AM19+AL25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AM25,0),MAX(AM19+AL25,0),MAX('Balance Sheet'!AL14+'P&L'!AM25,0))|
|B5_027|CFS!AN21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AN25,0),MAX(AN19+AM25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AN25,0),MAX(AN19+AM25,0),MAX('Balance Sheet'!AM14+'P&L'!AN25,0))|
|B5_027|CFS!AO21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AO25,0),MAX(AO19+AN25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AO25,0),MAX(AO19+AN25,0),MAX('Balance Sheet'!AN14+'P&L'!AO25,0))|
|B5_027|CFS!AP21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AP25,0),MAX(AP19+AO25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AP25,0),MAX(AP19+AO25,0),MAX('Balance Sheet'!AO14+'P&L'!AP25,0))|
|B5_027|CFS!AQ21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AQ25,0),MAX(AQ19+AP25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AQ25,0),MAX(AQ19+AP25,0),MAX('Balance Sheet'!AP14+'P&L'!AQ25,0))|
|B5_027|CFS!AR21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AR25,0),MAX(AR19+AQ25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AR25,0),MAX(AR19+AQ25,0),MAX('Balance Sheet'!AQ14+'P&L'!AR25,0))|
|B5_027|CFS!AS21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AS25,0),MAX(AS19+AR25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!AS25,0),MAX(AS19+AR25,0),MAX('Balance Sheet'!AR14+'P&L'!AS25,0))|
|B5_027|CFS!F21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!F25,0),MAX(F19+E25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!F25,0),MAX(F19+E25,0),MAX('Balance Sheet'!E14+'P&L'!F25,0))|
|B5_027|CFS!G21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!G25,0),MAX(G19+F25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!G25,0),MAX(G19+F25,0),MAX('Balance Sheet'!F14+'P&L'!G25,0))|
|B5_027|CFS!H21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!H25,0),MAX(H19+G25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!H25,0),MAX(H19+G25,0),MAX('Balance Sheet'!G14+'P&L'!H25,0))|
|B5_027|CFS!I21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!I25,0),MAX(I19+H25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!I25,0),MAX(I19+H25,0),MAX('Balance Sheet'!H14+'P&L'!I25,0))|
|B5_027|CFS!J21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!J25,0),MAX(J19+I25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!J25,0),MAX(J19+I25,0),MAX('Balance Sheet'!I14+'P&L'!J25,0))|
|B5_027|CFS!K21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!K25,0),MAX(K19+J25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!K25,0),MAX(K19+J25,0),MAX('Balance Sheet'!J14+'P&L'!K25,0))|
|B5_027|CFS!L21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!L25,0),MAX(L19+K25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!L25,0),MAX(L19+K25,0),MAX('Balance Sheet'!K14+'P&L'!L25,0))|
|B5_027|CFS!M21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!M25,0),MAX(M19+L25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!M25,0),MAX(M19+L25,0),MAX('Balance Sheet'!L14+'P&L'!M25,0))|
|B5_027|CFS!N21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!N25,0),MAX(N19+M25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!N25,0),MAX(N19+M25,0),MAX('Balance Sheet'!M14+'P&L'!N25,0))|
|B5_027|CFS!O21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!O25,0),MAX(O19+N25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!O25,0),MAX(O19+N25,0),MAX('Balance Sheet'!N14+'P&L'!O25,0))|
|B5_027|CFS!P21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!P25,0),MAX(P19+O25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!P25,0),MAX(P19+O25,0),MAX('Balance Sheet'!O14+'P&L'!P25,0))|
|B5_027|CFS!Q21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Q25,0),MAX(Q19+P25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Q25,0),MAX(Q19+P25,0),MAX('Balance Sheet'!P14+'P&L'!Q25,0))|
|B5_027|CFS!R21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!R25,0),MAX(R19+Q25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!R25,0),MAX(R19+Q25,0),MAX('Balance Sheet'!Q14+'P&L'!R25,0))|
|B5_027|CFS!S21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!S25,0),MAX(S19+R25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!S25,0),MAX(S19+R25,0),MAX('Balance Sheet'!R14+'P&L'!S25,0))|
|B5_027|CFS!T21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!T25,0),MAX(T19+S25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!T25,0),MAX(T19+S25,0),MAX('Balance Sheet'!S14+'P&L'!T25,0))|
|B5_027|CFS!U21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!U25,0),MAX(U19+T25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!U25,0),MAX(U19+T25,0),MAX('Balance Sheet'!T14+'P&L'!U25,0))|
|B5_027|CFS!V21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!V25,0),MAX(V19+U25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!V25,0),MAX(V19+U25,0),MAX('Balance Sheet'!U14+'P&L'!V25,0))|
|B5_027|CFS!W21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!W25,0),MAX(W19+V25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!W25,0),MAX(W19+V25,0),MAX('Balance Sheet'!V14+'P&L'!W25,0))|
|B5_027|CFS!X21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!X25,0),MAX(X19+W25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!X25,0),MAX(X19+W25,0),MAX('Balance Sheet'!W14+'P&L'!X25,0))|
|B5_027|CFS!Y21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Y25,0),MAX(Y19+X25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Y25,0),MAX(Y19+X25,0),MAX('Balance Sheet'!X14+'P&L'!Y25,0))|
|B5_027|CFS!Z21|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Z25,0),MAX(Z19+Y25,0))|=-MIN(MAX('Input Assumptions'!$D$45*'P&L'!Z25,0),MAX(Z19+Y25,0),MAX('Balance Sheet'!Y14+'P&L'!Z25,0))|
|E17|Debt Schedule!B8|=MAX(0,MIN(B15-Assumptions!$C$27,B12-B7))|=MAX(0,MIN(B15-Assumptions!$C$27,B15-B7,B12-B7))|
|E17|Debt Schedule!C8|=MAX(0,MIN(C15-Assumptions!$C$27,C12-C7))|=MAX(0,MIN(C15-Assumptions!$C$27,C15-C7,C12-C7))|
|E17|Debt Schedule!D8|=MAX(0,MIN(D15-Assumptions!$C$27,D12-D7))|=MAX(0,MIN(D15-Assumptions!$C$27,D15-D7,D12-D7))|
|E17|Debt Schedule!E8|=MAX(0,MIN(E15-Assumptions!$C$27,E12-E7))|=MAX(0,MIN(E15-Assumptions!$C$27,E15-E7,E12-E7))|
|E17|Debt Schedule!F8|=MAX(0,MIN(F15-Assumptions!$C$27,F12-F7))|=MAX(0,MIN(F15-Assumptions!$C$27,F15-F7,F12-F7))|
|E17|Debt Schedule!G8|=MAX(0,MIN(G15-Assumptions!$C$27,G12-G7))|=MAX(0,MIN(G15-Assumptions!$C$27,G15-G7,G12-G7))|
|E17|Returns!G14|=G12-G13|=MAX(0,G12-G13)|
|E17|Valuation Bridge!B7|=Assumptions!C24-'Debt Schedule'!G9|=Assumptions!C24-MIN('Debt Schedule'!G9,Returns!G12+Assumptions!C27)|
