> 早期快照。链接指向公开摘要，最终规模请见[总报告](../V3.3_MASTER_REPORT.md)。

# ICML 2027 | 财务工作簿配对审计数据说明书

V3.3 · 2026-12-25 · Q30 离线整理 · model_calls = 0 · public_release = "hold" · actual_model_status=unverified

## 1. Motivation

工作簿查错要求同时修复错误并保留正确公式。把同一计算逻辑放进完整布局 B 和压缩布局 A*，可检查定位、修复和过度编辑如何随上下文变化。面向电子表格评测研究者。项目资助、维护人及对外联络方式尚未登记。

## 2. Composition

来源 | 冻结范围及计数单位
---|---
dev | 4 套开发底稿供构题调试和回放，不能算新盲测。
GitHub | GitHub 五批 117 家（6 + 21 + 30 + 30 + 30），v326 成题 18 家，v328-prep 成题 19 家，严格新盲测 8 家。含早期 C061 的真机组为 9 家。[26](../q26_paper_tables_figures/paper_ledger.json) [09](../q09_mainline_stats_g1_g4/mainline_summary_tables.csv)
Enron | 1 个企业档案来源。首批 18 本取 4 本代表，第二批 40 本成题 6 本，5 本通过双布局验收，合计 9 套。近似复核单列。
EUSES | EUSES 财务语料库两批冻结 25 + 60 本，成题 4 本，独立验收通过 3/4。EU2_048 未通过第 5 项打包检查。[19B](../q19b_euses_scale_and_verify/q19b_euses_scale_report.md)

Q20 对 29 本 B/H 按相对公式骨架包含度 ≥0.70 连边，得到 24 个分量。去除含 dev 的分量剩 20 个，其中 Enron 4 个、GitHub 16 个，另排开发回放 C033 后 GitHub 净 15 个。该审计覆盖早期子集，不能外推到后来增补的工作簿。[20](../q20_template_dedup_audit/q20_template_dedup_report.md)

Q28 按健康 B 的公式格数给 36 套题包分档，含全部成题的 EUSES 工作簿。范围 56–10316，Compact（<250）10 套，Standard（250–999）19 套，Large-Complex（≥1000）7 套。结构规模未校准为难度，题包、企业和模板分量各有分母。[28](../q28_complexity_taxonomy/q28_complexity_taxonomy_report.md)

## 3. Collection Process

GitHub 按财务关键词、说明文档和权利信息筛选，冻结版本及顺序，记录内容摘要，失败不替补。Enron 分别使用历史格式转档和原生工作簿。EUSES v1 财务子集按文件摘要、公式量和结构筛选。便利抽样可能偏向文档齐全、可重算的小表。来源文件可能包含个人或商业信息，未建立逐人同意或逐本再分发授权。

## 4. Preprocessing & Verification

离线转档与重算采用 LibreOffice（LO 7.3.7.2）。开发消融中 M0 有效 2/40，M3 有效 40/40。整本与最大公式页对照 7 本中 4 本可配对。[10](../q10_builder_ablation_160/q10_builder_ablation_160_report.md) [03](../q03_single_sheet_scope/q03_single_sheet_scope_report.md)

先规范化并检查往返一致性，再构造 B/A* 各 C、K、U、H 四槽。K 提供目标坐标，U 要求盲查，H 为健康对照。Tier-1 的 10 项机器验收依据 [Q06](../q06_github_verify_b0b4/q06_github_verify_b0b4_report.md)：

1. 两布局同源。
2. 四槽计算逻辑一致。
3. K 与 U 仅坐标提示不同。
4. U 与 H 题面相同。
5. XML、文件名及打包元数据无定位捷径。
6. 公开规则 H 零报警、U 唯一命中。
7. 十个情景跨布局最大误差为零。
8. 检查目标唯一性和未声明业务例外。
9. 答案动态联动，拒绝冻结常量。
10. 原样提交、正确修复和误伤其他格的控制判定正确。

双评审员盲核 pending。种子 731，分层抽 20 族各一槽，两人独立判断清晰度、定位泄露及财务合理性。锁定原判后计算一致率、Cohen κ 和区间，争议交第三人仲裁。[18](../q18_predictors_and_human_audit/q18_predictors_and_human_audit_report.md)

## 5. Uses & Intended Scope

Tier-1 评估邻格定位与健康表防卫，B4 直接利用入选规则。Tier-2 考查非邻格语义查错，按 B4 失效筛选，部分题面提示业务规则。PSR 要求同一对 U 修复和 H 保护均成功。两层分开报告，不据此估计自然错误率、真实财务风险或通用模型排名。

## 6. Distribution & Licensing Hold Policy

原件、派生工作簿、仓库映射及原始交卷不公开。仅脱敏代码、汇总统计和审计证据可在权利核验和复扫后申请公开。仓库许可与 EUSES 集合许可不能代替第三方内容授权。外部模型输入另需批准。本文相对链接供内部追溯，不授予访问或发布权限。

## 7. Maintenance & Limitations

新增批次保留冻结首交及哈希，按版本另列更正、回放与排除原因。发布前复查授权、模板交叉和打包目录。更新周期、撤回渠道与长期托管待指定。

第六批 0/30 成题，显示长尾枯竭风险。日期冻结回放成题 0/14 本。[14](../q14_date_freeze_proto/q14_date_freeze_report.md) 易变函数、数组公式和模拟运算表可能导致缓存缺失或往返漂移，Q16 已知失败回放 13 本仅 2 本通过往返，成题 0 本。[12C](../q12c_batch6_30_blind/q12c_batch6_30_blind_report.md) [16](../q16_array_datatable_proto/q16_array_datatable_report.md) 单一重算引擎、有限扰动和单故障偏重限制外推。历史模型身份未验证，C061 有 7 槽独立取证，九族 OpenAI 失败记录中有 6 个缺交槽原因不明。[05](../q05_c061_7slot_forensics/q05_c061_forensics_report.md) [22](../q22_openai_10fail_forensics/q22_openai_10fail_report.md) 人工盲核尚无结果。详细证据见[审稿矩阵](ICML2027_REVIEWER_GAP_MATRIX.md)。
