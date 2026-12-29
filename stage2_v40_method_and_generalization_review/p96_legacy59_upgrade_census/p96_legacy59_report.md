# P96｜旧 59 组能复用多少底稿

**59 组旧题来自 32 份不同的原始工作簿。** 按 P65 无同页兄弟、无显式校验且未新增孤儿数值输入的口径，可在 7 份原簿上另出压力题，映射到 12 组。若要求所有被引用的中间格也保留使用者，则为 **6 份、11 组**。新候选与旧错格没有坐标交集，能证明原错误本身被直接升级的有 **0 组**。同一底稿的多组映射只代表一个出题机会。

|冻结来源|旧组|来源簿|可换题组|可换题簿|原 U 通过/可评分槽|
|---|---:|---:|---:|---:|---:|
|MIT R1|26|13|2|1|65/74|
|MIT L2|8|8|5|5|34/40|
|SB2V Debugging|15|3|5|1|19/43|
|WTM|10|10|0|0|18/20|
|跨来源 SHA-256 去重后|59|32|12|7|136/177|

R1 与 L2 共享 B5_019、B8_012。R1 每簿 Astar、B 各一组，SB2V 的 03、05、07 分别有 5、4、6 组。旧 U 分母随来源和模型变化，仅作历史描述。未对新题调用模型，不能据此估算漏修率。

## 冻结定义与复核路径

下列路径相对于本目录的上一级。以 paper_v40_draft_tables/V40_PAPER_TABLES_AND_FIGURES.md 表 2 和 build_v40_paper_assets.py 的四个套件为准。由 p0_gpt88_full_clean_reaudit/five_way_ablation.csv 的 uid 提取套件和去掉末尾状态的任务名，跨模型合并。同一组的 K 已知修复、C 补全、U 盲审、H 健康对照不重复计组。按 uid 连接 p1_auto_clean_dynamic_grader/auto_grader_ablation.csv 的 AutoCleanDynamic-Full，缺测记 NA。核对 sources.json 两个文件摘要与 Table2a_profiles.csv 各状态分母和分子。CSV 保留逐组类别、各模型成绩、旧 U/H 文件及原簿三种摘要。

- R1 取 ../v38_confirmatory_generalization/p0a_holdout13_freeze/v38_holdout_26_groups.csv 与 v38_independence_audit.json 的 families.file_sha256。旧 holdout13 与 P76 留出集定义不同，布局变体的 ref_sha256 不能代替源哈希。
- L2 取 p1_tierL2_anticeiling/v40_tierL2_manifest.csv 中 source_sha256。
- SB2V 取 p0_external_sb2v_transfer/v40_sb2v_manifest.csv，按 dec3 外部归档 内 Debugging/dataset.json 的 golden_response_path 读原簿。
- WTM 取 p0_external_wtm_bench_transfer/summary.json 的 frozen 及 官方数据集 Backward_EnronFuse_v3/metadata/ExpectedWorkbook 中对应文件，避免混入空白题版和派生 H。

## 基线可见性与新题覆盖

逐组重算冻结 U 与 H，59/59 全簿摘要不同，且变更格至少一处数值差超过 1e-5。仅 **2/59**（07_06、07_08）新增下游公式错误，变更格本身未报错。C018_B_B、G018_C_B 的 H 已有相同错误，另 55 组两版都无报错。故 57 组没有新增错误码。能对照金标测出偏差，不代表审计者只看 U 就能发现错误。

|口径|组 / 59|独立原簿 / 32|
|---|---:|---:|
|在 P76 303 池|43|19|
|物理合格|35|14|
|Path A 护栏 G1 / G2 / G5（有重叠）|7 / 9 / 7|3 / 4 / 3|
|Path A 非夹紧 F1、F2、F3|各 0|各 0|
|Path A 并集|12/59 (20.34%)|7/32 (21.88%)|
|其中无兄弟、无显式校验，零新增孤儿数值输入|12|7|
|再要求全部引用仍有使用者|11|6|
|Path B 原生未封顶 / 缺 ABS 同比|0 / 0|0 / 0|
|Path A ∪ Path B|12/59|7/32|

P76 合格条件为至少 2 页、150 条公式、10 条乘除公式，且未保护、重算无错无漂移。只看合格子集，覆盖 11/35 组、6/14 簿，进一步要求全部引用保留则为 10/35 组、5/14 簿。B7_037 只有 76 条公式，但能构题。B4_014 折叠后 SOFR_Forward_Curve!E5:E14 的 10 个中间公式失去最后一个使用者，底层输入仍有引用。CSV 的 strict_flag 对应无兄弟无校验，all_refs_retained 对应更严条件。保留使用者不保证每条原依赖边均存在。

## 代表题复核

按源 SHA-256 对齐 P65、P76 与 P87。池外 16 组对应 B9_014、C018、G018 和 10 份 WTM，全部补跑 P58/P65、P76 的 P68/P70 流程及 P87 两路扫描。池内 6 份物理不合格簿也补扫 P87。旧 U/H 与下列每簿一个严格代表均经 LibreOffice 7.3.7.2 双强制重算，禁宏和外链更新，独立可写副本核对前后 SHA-256。代表题基线全簿摘要一致、零错误、零漂移。末列先列单输入变化，再列压力下金标与退化值。

|原簿|代表改式|压力见证|
|---|---|---|
|B9_073|`G2 Solar Only!C6 =MAX(0,B6-C8) → =B6-C8`|`Inputs!C13 25→12, Solar Only!O6 0→-2206.43`|
|B7_024|`G5 Base!C11 =MAX(C10,0)*Inputs!C25 → =C10*Inputs!C25`|`Inputs!C22 0.044→0.1, Base!C11 0→-2.771082`|
|B5_001|`G5 IS Forecast!F40 =MAX(F38,0)*F39 → =F38*F39`|`Assumptions!C33 0.02→0.5, IS Forecast!G40 0→-98.53978`|
|B4_002|`G2 LBO Model!D39 =MIN(D38,$C$25*$C$15) → =$C$25*$C$15`|`LBO Model!C25 0.05→0.5, LBO Model!F39 0→420`|
|B4_014|`G1 SOFR_Forward_Curve!F5 =MAX(D5, E5) → =D5`|`Assumptions_Inputs!E20 0.02→0.05, SOFR_Forward_Curve!F5 0.05→0.043`|
|B7_037|`G2 LBO!B17 =MIN(Assumptions!$B$7*Assumptions!$B$13,B16) → =Assumptions!$B$7*Assumptions!$B$13`|`Assumptions!B13 0.2→0.5, LBO!D17 0→60`|
|9f7ddfd6|`G2 LBO!J52 =-MIN($C$37*$I$54, J51) → =-($C$37*$I$54)`|`LBO!C37 0.01→0.5, LBO!L52 -0→-787.5`|

## 未命中原因（互斥主因）

|主因|组|簿|底稿|
|---|---:|---:|---|
|单页且仅 2–16 条公式|10|10|全部 WTM|
|多页但公式少于 150|7|4|B4_006、B4_010、B5_016、B7_008|
|原簿公式错误|4|2|C018、G018|
|受保护|2|1|G004|
|同比改式未过基线|10|2|6072788f、59a0d949|
|压力直接覆盖历史小计或无有效分叉|3|1|B8_012|
|未找到合规且有压力见证的候选|11|5|B4_026、B5_019、B5_029、B9_014、G008|
|合计|47|25| |

物理标签仅用于归类，未用来跳过扫描。未命中仅说明冻结算法和压力集未验证通过。old/ 保存逐组变更与重算见证，guards/ 保存代表题，physical/、baseline/、plans/、plansB/ 等保存补扫证据。全程新增模型调用为 0。
