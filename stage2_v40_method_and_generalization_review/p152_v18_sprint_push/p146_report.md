# P146 · 五道防破绽自动出题门禁引擎、DataTable 安全评分器与外部扩库验收报告

> **零模型调用与只读声明**：本次 P146 全部工程、门禁消融与外部数据扩充均在独立目录 `p146_five_gate_builder_and_harvest/` 内完成，严格 `new_calls=0`（零 Codex/Gemini/DeepSeek 答题调用）；全部原始数据与既有实验目录全程只读零改动。既有外部 `X` 样本仅以匿名编号呈现，不暴露任何工作表名、单元格坐标或本机路径。

---

## 一、核心成果摘要

1. **DataTable 安全容差评分器（`score_v2_datatable_safe.py`）修复 P145 发现的误判缺陷，7/7 正反探针全过**：
   - 自动解析 OOXML `<f t="dataTable" ref="..."/>` 及 openpyxl `DataTableFormula.ref` 关联区域，将 Data Table 重算缓存从属格排除在“管理层数值输入篡改”之外，同时严格保留对非 Data Table 真实数值输入、受保护压力干预格、Data Table 锚点公式以及将从属缓存格改写为公式/文本的篡改拦截（数值容差 `abs_tol=1e-9, rel_tol=1e-12`）。
   - **`Xc2a897ac0c46_U1` 端到端回归验证成功翻转**：识别出 49 格敏感性 Data Table 区域内 48 个重算缓存变动，`input_edits` 由 `48 → 0`，`input_clean` 由 `0 → 1`，`strict_gold / behavior_invariant / whole_book_ok / whole_book_behavior_ok` 全部由 `0 → 1`。
   - **全量 P141a 59 份锁存首交复扫**：全库仅发生 **1/59** 精准翻转（`Xc2a897ac0c46_U1`）；此前同样含 Data Table 的 `B8_060_U0` 剔除 35 个 Data Table 缓存变动后仍存在 **5 格真实数值输入被改写为公式**，严格维持 `input_clean=0` FAIL；`B7_006_U1` 维持 `input_clean=0` FAIL；对 `Xc2a897ac0c46_U1` 注入真实输入篡改、干预格篡改及 Data Table 从属格覆写公式的反探针全部 100% 判 `0` FAIL。
2. **既有 186 簿语料五道门禁消融漏斗（`p146_gate_ablation_existing186.csv`）**：
   - 从 Gate 0 初始 **118 项**（P134 111 项 + P114 7 项）出发：Gate 1（去 `#DIV/0!`/`IFERROR`/`-100%` 停业归零）淘汰 **50 项**剩 **68 项** → Gate 2（去极端倍率）淘汰 **15 项**剩 **53 项** → Gate 3（去局部结构/文本泄露）核心门禁淘汰 **25 项**剩 **28 项**、严苛零同行/兄弟/互补泄露门禁共淘汰 **36 项**剩 **17 项** → Gate 4（零等价语法指纹与全簿缓存一致性）原始未清洗公式淘汰 **1 项**剩 **16 项**（经 AST 去外括号与全簿清缓存后恢复至 **17 项**）→ Gate 5（LO 7.3.7.2 双进程确定性验收）通过 **17 项**（Path A 11 + Path B 6，分属 15 个独立家族），其中**家族级从未上真机剩余 = 0 项**——以硬数据证明扩充全新外部语料的必要性。
3. **三源合规扩充全新外部财务工作簿（`p146_harvest_inventory.csv` + `harvested_raw/`）**：
   - 按 SHA-256 及归一化工作表名 + 相对坐标公式结构指纹对既有 206+ 簿（343 个既有 SHA + 225 份结构指纹，含 P76 全部合格主库 153 簿、P110 外部 59 簿、已冻结 WTM 10 簿与 SB2V 3 底表）执行严格零重合去重，共采集保存 **57 份**全新含真实公式的外部 `（工作簿）` 工作簿（`N001..N057`）：
     - `SpreadsheetBench_v2_Verified_Unseen`：**30 份**（来自官方 SB2V 2026-12-03 `Template` 未入既有合格库的独立财务模板；同时法医核实 SB2V `Debugging` 10 簿与 `Financial_Model` 14/20 合格簿此前已被纳入 P76，自动剔除杜绝重复）；
     - `GitHub_Finance`：**22 份**（全新公开下载自 GitHub 公开三表/LBO/DCF 财务建模仓库及 NYU Stern Damodaran 公开教学模型库，零验证码/访问绕过）；
     - `WTM_Bench_Unseen`：**5 份**（来自官方 `prose-ms/wtm-bench` 未冻结簇；同时全扫全部 300 份 WTM 工作簿证实其为通用 Enron/FUSE 表格而非企业三表会计模型，Gate 1 产出 **0 假阳性**）。
   - 全部 57 份新簿与既有 206+ 簿的最大公式结构相似度 `max_existing206_formula_sim <= 0.1835`，新库内部最大相似度 `<= 0.3117`（严格零重复）。
4. **全新五道门禁认证候选包（`p146_new_candidates_cards.md` + `candidates_frozen/`）**：
   - 使用 `five_gate_builder.py` 自动扫描全部 57 份新簿（Path A1 整行/联合兄弟剥壳 + Path B1 原表真会计硬错 + 三表配平保持门控），产出 **7 份**通过全部五道门禁的全新独立候选（Path A1 = **2**，Path B1 = **5**，严苛零泄露 `strict_stealth_G3` = **6/7**），均已冻结 `gold（工作簿） / hard（工作簿） / hard_stress（工作簿） / proof.json` 并逐例编写财务常识校验卡。

---

## 二、DataTable 安全评分器（`score_v2_datatable_safe.py`）探针与回归验证

运行环境：`LibreOffice 7.3.7.2 30(Build:2)`，双进程独立临时配置（`MacroExecutionMode=0, UpdateDocMode=0`），数值容差 `abs_tol=1e-9, rel_tol=1e-12`，`new_calls=0`。

|探针名称|类型|DT区域格|DT缓存变动|DT篡改格|真实输入改动|干预格改动|`input_clean`|`strict_gold`|`whole_book_ok`|结论|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|`Xc2a897ac0c46_U1`（真实首交回归）|正探针|49|48|0|0|0|**1**|**1**|**1**|PASS（`0→1` 精准修复）|
|`B8_060_H0` openpyxl 重存|正探针|36|0|0|0|0|1|1|1|PASS|
|`Xc2a897ac0c46_U1` 篡改真实非 DT 输入|反探针|49|48|0|1|0|**0**|**0**|**0**|PASS（正确拦截 FAIL）|
|`Xc2a897ac0c46_U1` 篡改受保护干预格|反探针|49|48|0|1|1|**0**|**0**|**0**|PASS（正确拦截 FAIL）|
|`Xc2a897ac0c46_U1` 将 DT 缓存覆写为公式|反探针|49|47|1|1|0|**0**|**0**|**0**|PASS（正确拦截 FAIL）|
|`B8_060_U0`（35 DT 缓存 + 5 格真篡改）|反探针|36|35|0|**5**|0|**0**|0|0|PASS（维持 FAIL）|
|`B7_006_U1`（1 格真数值输入覆写公式）|反探针|0|0|0|**1**|0|**0**|0|0|PASS（维持 FAIL）|

---

## 三、既有 186 簿语料五道门禁消融漏斗（论文 Ch.3/Ch.4 硬表）

完整 118 条逐项消融清册见 `p146_gate_ablation_existing186.csv`。

|门禁层级|总计保留|本级淘汰|Path A 保留 (淘汰)|Path B 保留 (淘汰)|淘汰主因说明|
|---|---:|---:|---|---|---|
|**Gate 0**：初始候选池（P134 111 + P114 7）|**118**|—|76 (—)|42 (—)|含 P134 全部 88 簿/111 项及 P114 子区间 7 项|
|**Gate 1**：真会计硬守恒门禁|**68**|−50|57 (−19)|11 (−31)|彻底剔除 `#DIV/0!`、裸除法补 `IFERROR` 与 `-100%` 停业归零|
|**Gate 2**：常规商业情景幅度门禁|**53**|−15|47 (−10)|6 (−5)|拦截 `60m→1m`、`>3×` 极端放大、`10×` 出资、`24×` 调整等极端输入|
|**Gate 3a**：零核心局部泄露（同行/格内/明文）|**28**|−25|22 (−25)|6 (−0)|拦截 7 项 P114 同行留金标（含 `G003 D33`）、1B 明文/Checks（含 `E16`）与格内残余夹紧（含 `B7_006`）|
|**Gate 3b**：严苛零同页兄弟/互补泄露|**17**|−11|11 (−11)|6 (−0)|进一步剔除同页同构兄弟行与紧邻互补 `MIN/MAX` 泄露|
|**Gate 4（原始未清洗）**：零语法指纹与缓存一致|**16**|−1|10 (−1)|6 (−0)|拦截旧 AST 遗留多余外括号（`6072788f`；注：未过 G3 前 P121 46 簿中共有 24 簿存在外括号水印）|
|**Gate 4（AST 清洗 + 全簿清缓存）**：规范化恢复|**17**|0|11 (0)|6 (0)|经优先级感知 AST 清外括号与全簿一致清 `<v>` 缓存后 17/17 洁净|
|**Gate 5**：LO 7.3.7.2 双进程确定性 + DataTable 安全|**17**|0|11 (0)|6 (0)|15 个独立家族（`B7_038`/`E11` 双路径重叠），**家族级未测剩余 = 0**|

---

## 四、三源全新外部扩库与严格去重统计（`p146_harvest_inventory.csv`）

|来源类别|入库新簿数|与既有 206+ 簿精确重合|最大跨库公式相似度|通过五道门禁候选数|说明|
|---|---:|---:|---:|---:|---|
|`SpreadsheetBench_v2_Verified_Unseen`|30|0|0.1835|6|来自 SB2V 官方 `Template` 未入既有合格库之独立财务模型（如现金清扫、LBO 债务表、权益法现金税、并表/FCF 测算）|
|`GitHub_Finance`|22|0|0.0973|1|来自公开合规 GitHub 财务建模仓库及 NYU Stern Damodaran 公开教学模型库（完整三表/LBO/DCF/债务表）|
|`WTM_Bench_Unseen`|5|0|0.0113|0|来自 `prose-ms/wtm-bench` 未冻结簇；全量 300 簿审计确认属通用 Enron/FUSE 表格，Gate 1 零假阳性|
|**合计**|**57**|**0**|**0.1835**|**7**|全部严格去重留存于 `harvested_raw/N001..N057（工作簿）`|

---

## 五、全新五道门禁认证候选包（明天 08:00 预注册盲测就绪）

全部候选的详细财务常识校验卡（含原公式、剥壳/隐患公式、正常商业情景输入改动、见证越界值与三表配平检查）见 `p146_new_candidates_cards.md`，冻结工作簿与验证证明见 `candidates_frozen/`。

|候选ID|工作簿|来源|路径|会计守恒类别|目标格数|压力情景|Strict G3|见证越界值|
|---|---|---|---|---|---:|---|---:|---|
|`C01_N003_A1`|`N003`|`SpreadsheetBench_v2_Verified_Unseen`|`A1`|`debt_repayment_cap`|4|`NORMAL_BUSINESS`|0|downstream_balance gold_min=0.0000 vs hard_min=-274.0000 (<0)|
|`C02_N005_B1`|`N005`|`SpreadsheetBench_v2_Verified_Unseen`|`B1`|`positive_profit_tax`|3|`NORMAL_BUSINESS`|1|native_stress_min=-105.0000 (<0)|
|`C03_N008_B1`|`N008`|`SpreadsheetBench_v2_Verified_Unseen`|`B1`|`positive_profit_tax`|4|`NORMAL_BUSINESS`|1|native_stress_min=-5.2673 (<0)|
|`C04_N016_B1`|`N016`|`SpreadsheetBench_v2_Verified_Unseen`|`B1`|`positive_profit_tax`|2|`NORMAL_BUSINESS`|1|native_stress_min=-45.5000 (<0)|
|`C05_N017_B1`|`N017`|`SpreadsheetBench_v2_Verified_Unseen`|`B1`|`revolver_balance_nonneg`|5|`NORMAL_BUSINESS`|1|native_stress_min=-623.0441 (<0)|
|`C06_N025_B1`|`N025`|`SpreadsheetBench_v2_Verified_Unseen`|`B1`|`positive_profit_tax`|6|`NORMAL_BUSINESS`|1|native_stress_min=-5.6000 (<0)|
|`C07_N052_A1`|`N052`|`GitHub_Finance`|`A1`|`cash_sweep_nonneg`|5|`NORMAL_BUSINESS`|1|gold_min=0.0000 vs hard_min=-196.9905 (<0)|

### 工程自审与财务常识把关实录
- 首次扫描曾检出 4 处财务语义或配平瑕疵（`Profit before taxes` / `NOPAT` 允许为负不应加下限、`GAAP tax expense` 加下限破坏三表配平、`Excess cash sweep 100%` 不应放大至 `220%`、以及含 `Answer Key` 工作表的泄露工作簿），已全部固化为 `five_gate_builder.py` 的硬规则与三表配平保持门控，在二次全扫中 100% 自动拦截。
- 对同页多档债务瀑布（`N003` 三档债务 `Repayment`）实现了自动联合兄弟行剥壳（Joint-Sibling Stripping），消除同页兄弟公式泄露，达成全包高纯净隐蔽性。


