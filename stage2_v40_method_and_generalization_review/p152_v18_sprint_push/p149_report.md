# P149 · 统一融合主池总账（老净表 + 新净表）、零重跑复用矩阵与新 4 外部冻结验收报告

> **零模型调用与隐私合规声明**：本任务在全新独立目录 `p149_unified_master_ledger/` 完成，严格 `new_calls=0`（零模型 API/CLI 调用），全部原始工作簿与既有实验目录全程只读零改动。所有外部匿名 `X` 样本均严禁出现工作表名、单元格坐标、实体名或本地路径。

---

## 一、核心结论一览（历史快照）

1. **19 家族统一融合主池逐条法医复核完毕（`p149_unified_19_manifest.csv` + `p149_unified_19_cards.md`）**：
   - **纯铁板核心保留（`TIER1_CORE_IRONCLAD`）：12 个独立家族**（8 老铁板 `6072788f / B4_002 / B7_038[A1] / E14 / B4_003 / B7_016 / E11[B1] / Xf2060a991e65` + 4 新外部无争议底稿 `C01_N003_A1 / C04_N016_B1 / C05_N017_B1 / C07_N052_A1`）。
   - **条件保留 / 待研究团队拍板（`TIER2_CONDITIONAL_REVIEW`）：2 个独立家族**（`Xc2a897ac0c46` 单格截断净固定资产未联动折旧、含 49 格 DT；`B4_016` 逻辑自洽但含 50 格 DT 及邻行 `MIN`）。
   - **实测硬伤明确剔除（`REJECT_HARD_DEFECT`）：5 个独立家族**（`4aab22d0` 同行 5/8 格未剥泄题、`B9_029` 零期初+失衡+兄弟泄露、`B9_073` 金标浮点残差过付 $2,206.43、`E06` 金标破坏三表配平 -3,228.82 而错表为 0、`E10` Checks 第 9 行明文泄露规则）。上述 5 项硬伤与 P147 离线法医核验 100% 吻合，且纠正了 P146 自动化消融脚本因沿用旧 `clean_stealth` 标签导致的 3 项 `strict_G3` 误放行（`4aab22d0`、`B9_029`、`E10`）。
   - **P147 额外联动提示**：P147 当前在跑的 9 家族还包含 `E19` 与 `E09` 两份三表严格配平的纯净 Path A1 家族（且二者在 P122/P123/P127 已锁存 Astra High `U0_clean` 与 `U0_parens`）；并入后可轻松构成 **14–15 家族零硬伤纯铁板主池**。
2. **全盘 19×6×3 = 342 槽“可复用锁存 vs 在跑 vs 待补”总账建完（`p149_reuse_vs_gap_matrix.csv`）**：
   - 严格按统一盲态沙箱规范（`TASK.md = 4cb38b85`、无 `recalc.py`、无语法水印混淆、完整 `.lock.json` + `（工作簿）` SHA-256 实盘核验）共识别 **`REUSE_LOCKED = 34` 槽**（全部可直接用 `score_v2_datatable_safe.py` 零调用复评，绝不重跑）、**`RUNNING_P147 = 23` 槽**（正在 P147 运行的 Gemini Neon High 队列）、**`GAP_NEEDED = 285` 槽**。
   - 分模型分布：`Astra High` 已有 **14** 槽 `REUSE_LOCKED`；`Gemini Neon High` 已有 **12** 槽 `REUSE_LOCKED` + **23** 槽 `RUNNING_P147`；`Luna High` 已有 **8** 槽 `REUSE_LOCKED`。
3. **新 4 份无争议外部底稿 5 臂冻结包与 24/24 正反探针一次性全过（`new4_frozen/`）**：
   - 已为 `C01_N003_A1`、`C04_N016_B1`、`C05_N017_B1`、`C07_N052_A1` 冻结 `U0_clean / U0_parens / K0_clean / U1_exposed / H0_healthy` 共 **20 槽**，复用与 P147 逐字节一致的盲态 `TASK.md`（`4cb38b85...`）与全簿 LO 7.3.7.2 UNO 刷新 `<v>` 缓存。
   - 经 `score_v2_datatable_safe.py` 跑通 **24/24（100%）** 正/反探针（金标 PASS、U0 错表 FAIL、U1 错表 FAIL、管理层输入篡改 FAIL、openpyxl 重存 PASS、零语法水印与零缺失缓存校验全过）。

---

## 二、明早 08:00 Astra High 精确补跑额度总表（按主池方案对比）

> 下表精确统计在不同主池规模与臂数配置下，扣除全部已核验 `REUSE_LOCKED` 槽之后，**Astra High 明早 08:00 恢复后各自精确只需补跑多少槽**（以及 Gemini / Luna 的对照缺口）：

|方案编号|主池方案说明|家族数|Astra 3臂核心 (`U0/U1/H0`) 待补|Astra 5臂标准 (`K0/U0/Up/U1/H0`) 复用/待补|Astra 6臂全量 (`+C0`) 复用/待补|Gemini 5臂 (复用/P147在跑/待补)|Luna 5臂 (复用/待补)|
|---|---|---:|---:|---|---|---|---|
|`S1_12fam_ironclad`|12 家族纯铁板集（8 老铁板 + 4 新外部；剔 5 硬伤 + Xc2a + B4_016）|12|**29** / 36|复用 10 / **待补 50** (共60)|复用 10 / **待补 62** (共72)|10 / 23 / 27|3 / 57|
|`S2_13fam_ironclad_plus_Xc2a`|13 家族铁板+单表（12 铁板 + 保留 Xc2a897ac0c46 为单表净值下限）|13|**30** / 39|复用 13 / **待补 52** (共65)|复用 14 / **待补 64** (共78)|11 / 23 / 31|7 / 58|
|`S3_14fam_clean_plus_cond`|14 家族无硬伤融合集（12 铁板 + Xc2a897ac0c46 + B4_016；剔 5 硬伤）|14|**33** / 42|复用 13 / **待补 57** (共70)|复用 14 / **待补 70** (共84)|11 / 23 / 36|7 / 63|
|`S4_14fam_ironclad_plus_P147E19E09`|14 家族纯铁板+P147满血集（12 铁板 + P147 额外认证 E19 & E09）|14|**33** / 42|复用 14 / **待补 56** (共70)|复用 14 / **待补 70** (共84)|12 / 30 / 28|3 / 67|
|`S5_15fam_ironclad_P147_plus_Xc2a`|15 家族纯铁板满血+单表（12 铁板 + E19 + E09 + Xc2a897ac0c46）|15|**34** / 45|复用 17 / **待补 58** (共75)|复用 18 / **待补 72** (共90)|13 / 30 / 32|7 / 68|
|`S6_15fam_p146_existing_all`|15 家族 P146 既有全量（含 5 硬伤，仅供口径对照，不推荐）|15|**36** / 45|复用 13 / **待补 62** (共75)|复用 14 / **待补 76** (共90)|11 / 23 / 41|7 / 68|
|`S7_18fam_unified_drop_Xc2a`|18 家族全融合去 Xc2a（19 剔除 Xc2a897ac0c46，含 5 硬伤对照）|18|**47** / 54|复用 10 / **待补 80** (共90)|复用 10 / **待补 98** (共108)|10 / 23 / 57|3 / 87|
|`S8_19fam_unified_all`|19 家族全融合总账（P146 15 老 + 4 新全量，含 5 硬伤对照）|19|**48** / 57|复用 13 / **待补 82** (共95)|复用 14 / **待补 100** (共114)|11 / 23 / 61|7 / 88|

### 给研究团队的 08:00 额度性价比建议
- **最高性价比铁板方案（推荐）**：选 **`S4`（14 家族纯铁板 + P147 满血集）** 或 **`S5`（15 家族纯铁板满血 + `Xc2a897ac0c46` 单表）**。
  - 在 `S5`（15 家族、零硬伤、老新融合 + P147 满血）下，Astra High 跑满标准 **5 臂共 75 槽**，因为已有 **17 槽 `REUSE_LOCKED`**，明早 08:00 实际仅需补跑 **58 槽**（若先保 3 臂核心 `U0_clean / U1_exposed / H0_healthy` 仅需 **34 槽**！）；
  - 在最紧凑的 `S1`（12 家族纯铁板，严格剔除 `Xc2a897ac0c46`、`B4_016` 及 5 硬伤）下，Astra High 标准 5 臂仅需补 **50 槽**（3 臂核心仅 **29 槽**）；
  - 在 `S4`（14 家族严格三表配平纯铁板，不含 `Xc2a897ac0c46`）下，Astra High 标准 5 臂仅需补 **56 槽**（3 臂核心仅 **33 槽**）；
  - 切勿在已检出硬伤的 5 个老家族（`4aab22d0, B9_029, B9_073, E06, E10`）上浪费额度（`S8` 19 家族全跑 5 臂会额外多花 **25 槽** Astra 额度在审稿人必毙样本上）。

---

## 三、已核验 `REUSE_LOCKED` 锁存首交明细（全部零重跑、可直通 `score_v2_datatable_safe.py`）

|家族|路径|臂|模型|锁存来源批次|槽位名|Prompt SHA8|首交 SHA8|备注|
|---|---|---|---|---|---|---|---|---|
|`6072788f`|A1|`U0_clean`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`6072788f_U0_clean`|`4cb38b85`|`b42bbf5a`|locked_ok_in_p147_gemini|
|`6072788f`|A1|`U0_parens`|Astra High|`p112_v2_tier1a_live8x2`|`6072788f_hard`|`4cb38b85`|`10148f0c`|p112_4cb38b85_parens_style=-($I79/$I80)|
|`6072788f`|A1|`U0_parens`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`6072788f_U0_parens`|`4cb38b85`|`4565e3dd`|locked_ok_in_p147_gemini|
|`B4_002`|A1|`U0_clean`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`B4_002_U0_clean`|`4cb38b85`|`5251bc00`|locked_ok_in_p147_gemini|
|`B7_038`|A1|`U0_clean`|Astra High|`p122_prompt_control_and_fresh_tier1a`|`B7_038_hard`|`4cb38b85`|`a5181deb`|p122_4cb38b85_clean(+p127_r2_r3)|
|`B7_038`|A1|`U0_clean`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`B7_038_U0_clean`|`4cb38b85`|`740e1bf6`|locked_ok_in_p147_gemini|
|`B7_038`|A1|`U0_parens`|Astra High|`p127_syntax_watermark_replication`|`B7_038_parens_r1`|`4cb38b85`|`2c69f0f2`|p127_4cb38b85_parens(+r2)|
|`B7_038`|A1|`U0_parens`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`B7_038_U0_parens`|`4cb38b85`|`2ceb19a3`|locked_ok_in_p147_gemini|
|`E14`|A1|`U0_clean`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`E14_U0_clean`|`4cb38b85`|`1be7f56d`|locked_ok_in_p147_gemini|
|`E14`|A1|`U0_parens`|Gemini Neon High|`p147_clean_true_accounting_crossvendor`|`E14_U0_parens`|`4cb38b85`|`0ac4214e`|locked_ok_in_p147_gemini|
|`B4_003`|B1|`K0_clean`|Astra High|`p98_exact_coord_hint_openai`|`w07`|`02fcd8e0`|`c32ada2e`|p98_4cb38b85_plus_exact_k0_suffix|
|`B4_003`|B1|`K0_clean`|Luna High|`p98b_exact_coord_luna5`|`w15`|`02fcd8e0`|`c32ada2e`|p98b_4cb38b85_plus_exact_k0_suffix|
|`B4_003`|B1|`U0_clean`|Astra High|`p75_holdout_uncapped_3v3`|`B4_003_hard_r2`|`4cb38b85`|`abff4f81`|p75_4cb38b85_native_pathB1(+r3)|
|`B4_003`|B1|`U0_clean`|Luna High|`p78_holdout3_luna`|`B4_003_hard`|`4cb38b85`|`74ffc85e`|p78_4cb38b85_native_pathB1|
|`B4_003`|B1|`U1_exposed`|Astra High|`p75_holdout_uncapped_3v3`|`B4_003_easy_r2`|`4cb38b85`|`9d78c421`|p75_4cb38b85_native_pathB1(+r3)|
|`B4_003`|B1|`U1_exposed`|Luna High|`p78_holdout3_luna`|`B4_003_easy`|`4cb38b85`|`222a05ce`|p78_4cb38b85_native_pathB1|
|`B7_016`|B1|`U0_clean`|Astra High|`p130_pathb_new6_live6x2`|`B7_016_hard`|`4cb38b85`|`e4f62843`|p130_4cb38b85_native_pathB1|
|`B7_016`|B1|`U1_exposed`|Astra High|`p130_pathb_new6_live6x2`|`B7_016_easy`|`4cb38b85`|`dc6b8305`|p130_4cb38b85_native_pathB1|
|`B7_016`|B1|`U1_exposed`|Gemini Neon High|`p132b_pathb_full6_gemini`|`B7_016_easy`|`4cb38b85`|`a16488be`|p132b_4cb38b85_native_pathB1_locked|
|`Xf2060a991e65`|B1|`U0_clean`|Astra High|`p130_pathb_new6_live6x2`|`Xf2060a991e65_hard`|`4cb38b85`|`f2060a99`|p130_4cb38b85_native_pathB1|
|`Xf2060a991e65`|B1|`U0_clean`|Gemini Neon High|`p132_pathb_new4_gemini`|`Xf2060a991e65_hard`|`4cb38b85`|`f2060a99`|p132_4cb38b85_native_pathB1_locked|
|`Xf2060a991e65`|B1|`U1_exposed`|Astra High|`p130_pathb_new6_live6x2`|`Xf2060a991e65_easy`|`4cb38b85`|`14a5a402`|p130_4cb38b85_native_pathB1|
|`Xf2060a991e65`|B1|`U1_exposed`|Gemini Neon High|`p132_pathb_new4_gemini`|`Xf2060a991e65_easy`|`4cb38b85`|`29dafeb4`|p132_4cb38b85_native_pathB1_locked|
|`Xc2a897ac0c46`|B1|`C0`|Astra High|`p141a_unified10_astra80`|`Xc2a897ac0c46_C0`|`edeaa5a5`|`12a5efd5`|p141a_unified_c0|
|`Xc2a897ac0c46`|B1|`C0`|Gemini Neon High|`p141c_unified10_gemini60`|`Xc2a897ac0c46_C0`|`edeaa5a5`|`12a5efd5`|p141c_unified_c0|
|`Xc2a897ac0c46`|B1|`C0`|Luna High|`p141b_unified10_luna60`|`Xc2a897ac0c46_C0`|`edeaa5a5`|`5c4b9f9f`|p141b_unified_c0|
|`Xc2a897ac0c46`|B1|`K0_clean`|Astra High|`p141a_unified10_astra80`|`Xc2a897ac0c46_K0`|`52ab4e96`|`3085784b`|p141a_unified_k0|
|`Xc2a897ac0c46`|B1|`K0_clean`|Gemini Neon High|`p141c_unified10_gemini60`|`Xc2a897ac0c46_K0`|`52ab4e96`|`3085784b`|p141c_unified_k0|
|`Xc2a897ac0c46`|B1|`K0_clean`|Luna High|`p141b_unified10_luna60`|`Xc2a897ac0c46_K0`|`52ab4e96`|`57e4cbb1`|p141b_unified_k0|
|`Xc2a897ac0c46`|B1|`U0_clean`|Astra High|`p141a_unified10_astra80`|`Xc2a897ac0c46_U0`|`4cb38b85`|`12a5efd5`|p141a_4cb38b85_u0|
|`Xc2a897ac0c46`|B1|`U0_clean`|Luna High|`p141b_unified10_luna60`|`Xc2a897ac0c46_U0`|`4cb38b85`|`5f71e4a6`|p141b_4cb38b85_u0|
|`Xc2a897ac0c46`|B1|`U1_exposed`|Astra High|`p141a_unified10_astra80`|`Xc2a897ac0c46_U1`|`4cb38b85`|`165fe7aa`|p141a_4cb38b85_u1_verified_PASS_by_score_v2|
|`Xc2a897ac0c46`|B1|`U1_exposed`|Luna High|`p141b_unified10_luna60`|`Xc2a897ac0c46_U1`|`4cb38b85`|`cb395d30`|p141b_4cb38b85_u1|
|`Xc2a897ac0c46`|B1|`H0_healthy`|Luna High|`p141b_unified10_luna60`|`Xc2a897ac0c46_H0`|`4cb38b85`|`002536ed`|p141b_4cb38b85_h0|

> **严格防误复用说明**：
> 1. `p112/6072788f_hard` 的目标公式含外括号水印 `=-($I79/$I80)`，故准确归入 `U0_parens` 而**绝不**混充 `U0_clean`；`p112/6072788f_easy` 同理记入 caveat 参考不计入洁净 `U1_exposed`。
> 2. 早期 `p40–p64`、`p98(非B4_003)` 批次使用旧版 230 字节提示词 `7c974a3a`，以及 `p80/p89` 早期 Gemini 沙箱含 `recalc.py`，均未混入严格 `REUSE_LOCKED`，仅在 `legacy_or_caveat_ref` 列透明留档供审计追溯。
> 3. `p123/ext02_Xf2060a991e65_hard` 测的是 Path A 机制而非主路径 Path B1，已严格隔离，仅复用 `p130`/`p132` 的 Path B1 锁存首交。

---

## 四、新 4 份无争议外部底稿 5 臂冻结包与 24/24 正反探针验收（`new4_frozen/`）

运行环境：`LibreOffice 7.3.7.2 30(Build:2)`，评分器：`score_v2_datatable_safe.py`，盲态基准 `TASK.md` SHA-256：`4cb38b85ad15e35b...`，`new_calls=0`。

|候选ID|路径|会计类别|目标格数|冻结臂数|金标 PASS|U0 错表 FAIL|U1 错表 FAIL|输入篡改 FAIL|openpyxl 重存 PASS|零语法/缓存水印|结论|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|`C01_N003_A1`|A1|`debt_repayment_cap`|4|5|1|1|1|1|1|1|**6/6 PASS**|
|`C04_N016_B1`|B1|`positive_profit_tax`|2|5|1|1|1|1|1|1|**6/6 PASS**|
|`C05_N017_B1`|B1|`revolver_balance_nonneg`|5|5|1|1|1|1|1|1|**6/6 PASS**|
|`C07_N052_A1`|A1|`cash_sweep_nonneg`|5|5|1|1|1|1|1|1|**6/6 PASS**|

---

## 五、产出文件清单与只读验收方式

- `p149_unified_19_manifest.csv`：19 个独立家族完整财务常识、三表配平与防泄露核验总表。
- `p149_unified_19_cards.md`：19 家族简明中文校验总卡与 `Xc2a897ac0c46` 专项决策卡。
- `p149_reuse_vs_gap_matrix.csv`：19 家族 × 6 臂 × 3 模型 = 342 槽可复用/在跑/待补总账。
- `p149_budget_summary.json`：8 种主池规模方案的精确额度汇总 JSON。
- `new4_frozen/`：4 份全新无争议外部底稿 × 5 核心臂 = 20 槽冻结测试包、`new4_frozen_manifest.csv` 及 `new4_probe_report.json`（24/24 正反探针）。
- `p149_report.md`：本总报告。

