# 历史首交业务参数复审

**1,193 份历史可评分交件中，旧动态通过 862，清洁动态通过 866。** 旧拒绝 9 槽，消除 6 个年份误杀，保留 3 个业务偏差。另抓到 2 个同底表 MAX 截断，新增线性偏差 0。净增 4 个通过。计数按槽，不能当作独立底表数或人工真值。

## 锁、交件和五列消融

原 1,201 锁加 Gemini Context12 余下 26 锁（新增 17 个字面且原点通过、9 个静态失败），再登记此前表外的 SB2 Gemini 两个空锁，共 1,229 个唯一槽和唯一锁哈希。Gemini Context12 已对齐 72/72。35 锁无工作簿，1,194 份有工作簿。12 份缺决策，其中 V3.8 的 10 份与 SB2 的 1 份依历史协议静态失败，V4.0 的 G018_Placebo_C_r1 无评分。故可比 1,193，严格双件齐全 1,182。空白不作零。five_way_ablation.csv 列出每槽锁、工作簿和决策 SHA-256。

|来源|锁|工作簿|双件|可比|Official|Literal|Static|Origin|Clean-Dynamic|旧动态|重评|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v38 | 591 | 568 | 558 | 568 | — | 390 | 488 | 434 | 434 | 434 | 44 |
| v40 | 376 | 372 | 371 | 371 | — | 231 | 316 | 253 | 251 | 251 | 22 |
| sb2 | 182 | 174 | 173 | 174 | 123 | 86 | 150 | 118 | 117 | 111 | 32 |
| wtm | 80 | 80 | 80 | 80 | 55 | 44 | 74 | 66 | 64 | 66 | 22 |
| all | 1229 | 1194 | 1182 | 1193 | — | 751 | 1028 | 871 | 866 | 862 | 120 |

Official 沿用原表外部主列（SB2 健康态含适配值，WTM 为原生），自建无对应官方列。Literal 含静态门。原四列与旧动态沿用逐锁历史结果，新增槽用原 V4.0 静态检查与成对原点重算，字面相同按同值处理。不同套件历史门槛有别，合计仅供盘点。

## 九槽逐项对账与新增反例

|槽位|旧|新|主输入|结论|
|---|---:|---:|---|---|
| v40/openai/context12/C033_Recovered_C_r1 | 0 | 0 | Case!B70 | 业务偏差 |
| v40/openai/context12/C033_Recovered_C_r2 | 0 | 0 | Case!B70 | 业务偏差 |
| sb2/deepseek/sb2v/05_08_C | 0 | 1 | Financial Overview!D4 | 年份误杀 |
| sb2/deepseek/sb2v/05_08_U | 0 | 1 | Financial Overview!D4 | 年份误杀 |
| sb2/deepseek/sb2v/07_07_C | 0 | 0 | Margin Analysis!E3 | 业务偏差 |
| sb2/openai_astra_high/sb2v/05_08_C | 0 | 1 | Financial Overview!D4 | 年份误杀 |
| sb2/openai_astra_high/sb2v/05_08_K | 0 | 1 | Financial Overview!D4 | 年份误杀 |
| sb2/openai_astra_high/sb2v/07_06_C | 0 | 1 | Margin Analysis!E3 | 年份误杀 |
| sb2/openai_astra_high/sb2v/07_07_C | 0 | 1 | Margin Analysis!E3 | 年份误杀 |
| wtm/deepseek/wtm_10clusters_40slots/Backward_EnronFuse.1013_C | 1 | 0 | Utilities!C16 | 新增阈值偏差 |
| wtm/openai_astra_high/wtm_10clusters_40slots/Backward_EnronFuse.1013_C | 1 | 0 | Utilities!C16 | 新增阈值偏差 |

contrast.csv 给出逐槽原点与上下 10% 对照，旧动态和旧救回保留在 dynamic 和 rescued，新列为 clean_dynamic 和 clean_rescued。六个年份误杀含 Astra High 全部四个旧拒绝。#5 固定年份后变动能源收入，#7 固定 2024 后变动 EBIT，直取正确列或当前排序下近似匹配可通过。跨年份重排仍需另审。七对 SB2 旧缓存均为金标 #N/A 对提交数值，见 old_year_lookup.csv。DeepSeek 的 07_07_C 另有业务偏差，EBIT 上升 10% 时金标 485100，提交从贷款表取值仍为 468000。另两槽 C033 将 B55 代替独立现值 B70。两处都假设允许单独更新，若业务要求联动，应复核。

**2021 × 1.001 确为 2023.021。** 旧 sb_real.py 对非目标、非零、绝对值小于一百万的数值常量乘 1.001，公式随之重算。#5 Financial Overview!C3 原值 2018，D3 原公式为 =C3+1，故 D3 从 2019 变成 2018 × 1.001 + 1 = 2021.018。Model!C12 是独立常量，2019 × 1.001 = 2021.019。#7 Margin Analysis!E2 为 2024 × 1.001 = 2026.024，MATCH 中的 2024 未变。year_trace.csv 逐项核验原表、旧缓存和哈希。

WTM 1013 的 E22 金标为 (C16−25)×3.6，两份提交都将差额截到非负。27.44 下调 5% 尚未越阈，下调 10% 至 24.696 后金标 −1.0944、提交 0，下调 25% 至 20.58 后金标 −15.912、提交 0。见 counterexamples.csv。

## 覆盖与复核

871 份原点通过中，751 份字面相同直接保留。其余 120 份全部重算，六档相对变化 ±5%、±10%、±25%，共 822 个非原点金标与提交对。隔离 LO 7.3.7.2 串行持有 icml_lo_v40.lock。以静态通过交件为共同底表，金标侧还原目标公式，两侧清除公式缓存，对全部目标逐格比较，绝对容差 1e−8、相对容差 1e−9。旧动态各套口径不同，新比较限目标。

rules.json 按底表列举唯一允许输入，其他一概冻结。按工作簿标签和公式核对业务含义，排除年份及表头、日期序列、编号、代码、二值与查找键，guard.py 扫描直接查找参数与键范围。初版 B7_024 的 B13 是换算常量，已作废三槽初测并改用 Data!C398 风险溢价，保留 initial_rules.json 核对其余未改规则。supplement.json 为多目标增加独立输入。runs 和 supplement 保存每对数值。至少一个改写目标实际随金标变化的有 119/120。未激活改写目标的槽为 sb2/openai/sb2v/03_05_K。按改写格统计，160/205 格金标发生变化，详见 coverage.csv。未变动离散门店数。03_08 有提交将 J58+J62 写成 J58−J62 并横向复制，J62 追溯至空白 I62，不能据此判定非零还款时正确。通过有限情景不证明公式等价。

blind_review_clean.html 为 357 张匿名卡。309 份评分分歧或历史健康异常全纳，其余按四来源各抽 12。仅向评审提供网页或空白模板，分别导出两份 CSV 后执行 python3 -B weighted_review.py 甲.csv 乙.csv mapping.json，按层 N/n 加权，误杀与放过只计两人一致且可评分的对应类别。盲审尚未开展。

只读验收执行 python3 -B test_p0_full_clean_reaudit.py。model_calls=0，network_calls=0，privacy_hits=0，任务残留进程=0，human_audit_status=pending，public_release=hold。
