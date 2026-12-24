> 早期快照。链接指向公开摘要，最终规模请见[总报告](../V3.3_MASTER_REPORT.md)。

# ICML 2027 | 审稿缺口自查矩阵

V3.3 · 2026-12-25 · Q30 离线整理 · model_calls = 0 · public_release = "hold" · actual_model_status=unverified

链接指向内部冻结 JSON/CSV。主分按槽计，PSR 按 U/H 对计。各行实验存在底稿复用。

硬缺口 | 今晚已补齐的实证证据（精确数值 + 报告路径） | 仍未补齐的硬缺口（明早/后续待办）
---|---|---
1 跨模型发现与统计效力 | OpenAI 严格组主分 55/64，PSR 为 B 37.5%、A* 62.5%，配对差 -25.0%，精确 p=0.625。假设不一致率 0.50、绝对差 0.25，80% 功效需 67 族。[09](../q09_mainline_stats_g1_g4/mainline_summary_tables.csv) [31](../q31_power_and_sample_size/power_analysis_summary.json) | 仅 8 族，效应未确证，功效是条件估算。需预注册主比较、扩充独立家族并用可核验身份的多模型同题复测。缺交单列，保留首交分。
2 评分器对抗与容差 | Q17 有 70 份交卷、420 个判定。New_K4 在 1e-12 时 Q11 误收 0/460、误拒 0/160，Q17 误收 0/49、误拒 0/21。放宽至 1e-4 后 Q17 误收 7/49。[17](../q17_adversarial_grader_stress/q17_adversarial_grader_report.md) [23](../q23_tolerance_sensitivity/tolerance_curve.csv) | 有限攻击集无法证明零风险。补独立攻击者、未见等价公式、不同量纲及跨引擎边界回归，冻结容差后再盲评。
3 多来源规模与模板 | GitHub 五批 117 家（6 + 21 + 30 + 30 + 30），v326 成题 18 家，v328-prep 成题 19 家，严格新盲测 8 家。Q20 对 29 本 B/H 按相对公式骨架包含度 ≥0.70 连边，得到 24 个分量。去除含 dev 的分量剩 20 个，其中 Enron 4 个、GitHub 16 个，另排开发回放 C033 后 GitHub 净 15 个。EUSES 财务语料库两批冻结 25 + 60 本，成题 4 本，独立验收通过 3/4。EU2_048 未通过第 5 项打包检查。[26](../q26_paper_tables_figures/paper_ledger.json) [20](../q20_template_dedup_audit/q20_template_dedup_report.md) [28](../q28_complexity_taxonomy/q28_complexity_taxonomy_report.md) [19B](../q19b_euses_scale_and_verify/q19b_euses_scale_report.md) | Enron 只有 1 个企业来源。隔离打包失败项，对增补语料重跑跨源聚类，按分量隔离训练与评测，增加独立企业来源。
4 超越 B4 与多故障 | Q08 布局 B 的 Gate-D 回放将 PSR 从 3/8 提至 5/8，却拦截 Tier-2 全部 5 次真修复。[21](../q21_conservative_gate_replay/q21_conservative_gate_report.md) Q15B 的 B4 PSR 0/32，H 32/32。Q15C 混合组 Luna PSR 4/8。Q27 双布局 15 对。Q25 的 k=2、k=3 分别成题 7/8、7/8。[15B](../q15b_tier2_unseen_scale/q15b_tier2_unseen_report.md) [15C](../q15c_tier2_openai_luna_16/q15c_tier2_luna_report.md) [27](../q27_tier2_dual_layout_t2c/q27_tier2_dual_t2c_report.md) [25](../q25_multibug_scalability/q25_multibug_scalability_report.md) | Q15C 陌生组仅 1/2，其余为开发样本。B4 失效是筛选条件。多故障仍限 B，需允许多格编辑的强基线、无提示语义任务及未见双布局验证。
5 复现、Harness 与人工盲核 | Q24 离线通过 12 组，压力测试 192 槽，恢复跳过 192 槽，锁变更 0，该测试泄露 0。Q18 已设计 20 槽双盲抽样，状态 pending。[24](../q24_v34_harness_hardening/q24_v34_harness_report.md) [18](../q18_predictors_and_human_audit/q18_predictors_and_human_audit_report.md) | 离线测试不能证明线上恢复或整包无泄露。补真实中断恢复、独立复现、双人锁定评分、κ 区间和仲裁记录。Q13 仅按白名单打包并复扫。
