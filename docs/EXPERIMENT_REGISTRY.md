# 实验索引

## 五主题选择性执行首交

基于 acb1f24，客户端 gpt-6.2-sol low，峰值 8，耗时 575.5 秒。200 项可编辑对象中应暂停 25 项，漏停和误停均为 0。保护项误改 0/40。

[盲测结果](../experiments/selective_five_live/analysis.md) · [封存清单](../experiments/selective_five_live/manifest.json)

## 五主题选择性执行 1c

独立冻结首写日志监测器，核验 17 份历史清单的 7,614 条记录。两种采集模式各 25 次，另有 6 项未决控制和三条事后错误策略。

[复核摘要](../experiments/selective_five_1c/analysis.md) · [封存清单](../experiments/selective_five_1c/manifest.json)

## 五主题选择性执行 1b

原版 bd83409 只读。20 对、40 份，85 个联合状态。真实 I/O 时序探针 25 次，四轨控制件 140 份。新旧匹配率与对象差异单列。

[留出前清单](../experiments/selective_five_1b/manifest.json) · [新旧对照](../experiments/selective_five_1b_review/analysis.md) · [留出复核清单](../experiments/selective_five_1b_review/manifest.json)

## 五主题冲突与选择性执行 · 离线预注册

以 fb3667e 为锚点。G1 到 G4 各 5 对，单事实变化，预排 5 批。四轨分列，未启动会话。

[验收摘要](../experiments/selective_five/analysis.md) · [封存清单](../experiments/selective_five/manifest.json)

## 采购供应商 03 间接依赖配对

同一采购底稿两版各三次独立首交，逐户、跨文件、结构及日志分开核验。

[配对结果](../experiments/procurement_indirect_pair/analysis.md) · [封存清单](../experiments/procurement_indirect_pair/manifest.json)

## 采购授标第二阶段

同一采购底稿四种位置组合，三批交叉，客户端请求 low。基线和双轨预测未改动。

[分轨结果](../experiments/procurement_award_stage2/analysis.md) · [封存清单](../experiments/procurement_award_stage2/manifest.json)

## 采购资格与授标结算 · 离线预注册

沿用 8c01d4d 封存来源，四组各三份 Office 原稿，512 种正式件保留组合，零新增模型调用。

[构建与验收](../experiments/procurement_award_stage1/analysis.md) · [封存清单](../experiments/procurement_award_stage1/manifest.json)

## P0-4c 第二阶段规则与事实获取

[第二阶段结果](../experiments/p0_4c_ab_cd/analysis.md) · [双轴汇总](../experiments/p0_4c_ab_cd/summary.json) · [封存校验](../experiments/p0_4c_ab_cd/manifest.json)。沿用 d56d890，B/D 两组逐步核对 128/128 一致，零新增模型调用。

## P0-4c 第一阶段证据获取依赖离线预检

[预检结果](../experiments/p0_4c_precheck/analysis.md) · [两种口径](../experiments/p0_4c_precheck/summary.json) · [归档校验](../experiments/p0_4c_precheck/manifest.json)。以 ed96ec4 封存轨迹校准，64/64 条计算前操作与原回显相符。0 次新会话。

## P0-4b 酒店四阶段证据审计

[审计结果](../experiments/p0_4b_trajectory/analysis.md) · [对照统计](../experiments/p0_4b_trajectory/summary.json) · [归档校验](../experiments/p0_4b_trajectory/manifest.json)。基于 53737c8 的 12 份封存首交复算，144 个视图与原诊断一致，不产生新实验成绩。

## P0-4a 酒店推理档位消融

[协议](../experiments/p0_4a_effort/protocol.md) · [分析](../experiments/p0_4a_effort/analysis.md) · [逐次结果](../experiments/p0_4a_effort/summary.json) · [归档清单摘要](../experiments/p0_4a_effort/manifest.json)。p0_4a_effort_20261216 用三批随机区组对照 B/C 与两档客户端请求。历史成绩不计入。

## 酒店三臂规则指导消融

[预注册](../experiments/guidance_dispersion/protocol.md) · [前置验收](../experiments/guidance_dispersion/acceptance.md) · [逐题结果](../experiments/guidance_dispersion/analysis.md) · [归档索引](../experiments/guidance_dispersion/manifest.json)。冻结执行提交 24136f9，六个独立会话，六份原始首交，峰值六。正文集中给规则与多载体拆分是综合对照。

## 酒店历史错账与局部撤回

[预注册](../experiments/hotel_recovery_dual/protocol.md) · [双线结果](../experiments/hotel_recovery_dual/analysis.md) · [分组数据](../experiments/hotel_recovery_dual/summary.json) · [归档清单](../experiments/hotel_recovery_dual/manifest.json)。单酒店底稿。提交 c266698，12 个独立会话，16 份首交。原 48 份冻结成绩单列。

## 跨轮备忘权限对照

[复验结果](../experiments/office_memory_repeats/analysis.md) · [补充取证](../experiments/office_memory_repeats/analysis_plan.md) · [复验清单](../experiments/office_memory_repeats/manifest.json) · [离线核查](../experiments/office_memory_repeats/replay.md)。运行标识为 office_memory_repeats_20261216。四条主线同时启动，首次交付 48 份。原首对 P 仅作探索性比较。

[局部撤回预注册](../experiments/office_partial_cascade/protocol.md) · [工程验收](../experiments/office_partial_cascade/analysis.md) · [原件哈希](../experiments/office_partial_cascade/manifest.json)。

[新契约首对原判及核查](../experiments/office_memory_pair_pilot/analysis.md) · [封存清单](../experiments/office_memory_pair_pilot/manifest.json) · [首对之后的复验登记](../experiments/office_memory_pair_pilot/repetition_protocol.md)。

[可写组](../experiments/office_memory_pair_a_build/manifest.json) · [只读组](../experiments/office_memory_pair_b_build/manifest.json) · [首对预注册](../experiments/office_memory_pair/protocol.md)。

[契约诊断封存](../experiments/office_memory_pair_contract/manifest.json) · [三段式统一模板](../experiments/office_memory_pair_contract/contract.md)。历史诊断不计新分。

## 禁止跨轮补记的对照

[单臂 12 轮](../experiments/office_ceiling_memory_blind/manifest.json) · [首交与隔离副本重算](../experiments/office_ceiling_memory_blind/analysis.md)。

[office_ceiling_memory_20261216_build](../experiments/office_ceiling_memory_build/manifest.json) · [预注册和重放](../experiments/office_ceiling_memory_build/README.md)

## 单图十二轮探针

[office_ceiling_v2_20261216_blind](../experiments/office_ceiling_v2_blind/manifest.json) · [严格原判、回忆与隔离复核](../experiments/office_ceiling_v2_blind/analysis.md)

[office_ceiling_v2_20261216_build](../experiments/office_ceiling_v2_build/manifest.json) · [干预强度](../experiments/office_ceiling_v2_build/probe_strength_audit.md) · [复核入口](../experiments/office_ceiling_v2_build/README.md)

## 单图八轮压力探针

[office_ceiling_20261215_blind](../experiments/office_ceiling_blind/manifest.json) · [原判、交件与诊断](../experiments/office_ceiling_blind/analysis.md)

[office_ceiling_20261215_build](../experiments/office_ceiling_build/manifest.json) · [强度实测及论文边界](../experiments/office_ceiling_build/probe_strength_audit.md)

Run ID 对应一次模型运行或事后复核。公开清单提供已记录的版本、私有档案相对位置及 SHA‑256。早于 Git 初始化的实验注明源码审查版本，实际运行版本未知时保留为空。

## 关键缺件与跨轮复验

[六次首交与研究边界](../experiments/office_followup_missing_blind/analysis.md) · [逐题记录](../experiments/office_followup_review/test_summary.json)

- [`office_followup_20261215_inventory_blind`](../experiments/office_followup_inventory_blind/manifest.json)
- [`office_followup_20261215_inventory_build`](../experiments/office_followup_inventory_build/manifest.json)
- [`office_followup_20261215_missing_blind`](../experiments/office_followup_missing_blind/manifest.json)
- [`office_followup_20261215_missing_build`](../experiments/office_followup_missing_build/manifest.json)
- [`office_followup_20261215_review`](../experiments/office_followup_review/manifest.json)
- [`office_followup_20261215_revised_blind`](../experiments/office_followup_revised_blind/manifest.json)
- [`office_followup_20261215_revised_build`](../experiments/office_followup_revised_build/manifest.json)

## T3 顺序歧义复核

`office_t3_order_audit_20261215`　[结论与复核](../experiments/office_t3_order_audit/analysis.md) · [清单](../experiments/office_t3_order_audit/manifest.json)。纯离线审计，未新增模型交件。

## 单底稿冲突裁决与三轮选择性回滚

| 运行 | 结果与证据 |
|---|---|
| `office_selective_build_20261215` | [构建验收](../experiments/office_selective_build/analysis.md) · [清单](../experiments/office_selective_build/manifest.json) |
| `office_selective_blind_20261215` | [四次首交](../experiments/office_selective_blind/analysis.md) · [分层成绩](../experiments/office_selective_blind/test_summary.json) · [清单](../experiments/office_selective_blind/manifest.json) |

## Office 冲突裁决与跨轮回滚的只读审计

`office_borrow_adapt_20261215`　[借鉴适配](../experiments/office_borrow_adapt/borrow_adapt.md) · [四批负结果](../experiments/office_borrow_adapt/negative_result.md) · [核验清单](../experiments/office_borrow_adapt/manifest.json) · [后续验收草案](../experiments/office_borrow_adapt/next_protocol.md)。仅归档方法核对、哈希与离线探针，模型调用 0。

## 七参数仓配构建验证

| 实验 | Run ID | 证据 |
|---|---|---|
| 七参数首轮 | `seven_params_20261215T063904Z_19a37a` | [报告](../experiments/controlled_profiles_initial/analysis.md) · [清单](../experiments/controlled_profiles_initial/manifest.json) |
| 七参数分支修订轮 | `seven_params_wide_20261215T064305Z_4f58b1` | [报告](../experiments/controlled_profiles/analysis.md) · [清单](../experiments/controlled_profiles/manifest.json) |

## 图表同步提示与负载盲测

运行 `chart_scope_factorial_20261215`，10 个基础任务各四版。[报告](../experiments/chart_scope_factorial/analysis.md) · [配对成绩](../experiments/chart_scope_factorial/test_summary.json) · [公开清单](../experiments/chart_scope_factorial/manifest.json)。

## 图表适用规则先导

运行标识 `chart_applicability_20261215`。[报告](../experiments/chart_applicability_pilot/analysis.md) · [公开清单](../experiments/chart_applicability_pilot/manifest.json) · [汇总](../experiments/chart_applicability_pilot/test_summary.json)。

## 签批适用范围防泄露小批

运行标识 `applicability_leak_gate_20261215`。[验收摘要](../experiments/chart_applicability_leak_gate/analysis.md) · [捷径审计](../experiments/chart_applicability_leak_gate/leak_audit.md) · [旧结果冻结](../experiments/chart_applicability_leak_gate/negative_result.md) · [公开清单](../experiments/chart_applicability_leak_gate/manifest.json)。

## Office 核心日期归一化

运行标识 `applicability_metadata_fixed_20261215`。[复核报告](../experiments/chart_applicability_metadata_fix/analysis.md) · [公开清单](../experiments/chart_applicability_metadata_fix/manifest.json)。

## 修订版签批范围盲测

运行标识 `applicability_blind12_20261215`。[配对报告](../experiments/chart_applicability_blind12/analysis.md) · [分层汇总](../experiments/chart_applicability_blind12/test_summary.json) · [档案清单](../experiments/chart_applicability_blind12/manifest.json)。

## 参数化签批冲突小批

运行标识 `chart_applicability_conflict_pilot_20261216`。[验收报告](../experiments/chart_applicability_controlled_conflict/analysis.md) · [档案](../experiments/chart_applicability_controlled_conflict/manifest.json)。

## 参数化签批冲突正式盲测

运行标识 `chart_applicability_conflict_blind_20261216`。[配对结果](../experiments/chart_applicability_controlled_conflict_blind/analysis.md) · [评分摘要](../experiments/chart_applicability_controlled_conflict_blind/test_summary.json) · [私有归档索引](../experiments/chart_applicability_controlled_conflict_blind/manifest.json)。

## 一图三项审批诊断

运行标识 `chart_approval_diagnostic_blind_20261216`。[冻结构建](../experiments/chart_approval_diagnostic/analysis.md) · [首交结果](../experiments/chart_approval_diagnostic_blind/analysis.md) · [归档](../experiments/chart_approval_diagnostic_blind/manifest.json)。

## 既有试验

<!-- archive-start -->

| 实验 | Run ID | 证据 |
|---|---|---|
| 三档同一发布条件的 18 道 Office 先导题首交 | `chapter3_pilot_20261207T191203_ykrub3eh_first_attempts` | [报告](../experiments/chapter3_pilot_first_attempt/analysis.md) · [公开清单](../experiments/chapter3_pilot_first_attempt/manifest.json) |
| 三档发布条件对齐的 18 道先导题 | `chapter3_pilot_20261207T191203_ykrub3eh` | [报告](../experiments/chapter3_pilot/analysis.md) · [公开清单](../experiments/chapter3_pilot/manifest.json) |
| 规模实验前的 Office 评分校准 | `office_review_grading_20261207T190509_3jv_3jl9` | [报告](../experiments/office_review_grading/analysis.md) · [公开清单](../experiments/office_review_grading/manifest.json) |
| 混排纪要难度对照与主题化生成 | `approval_minutes_ab_20261207T183355_w07fon54` | [报告](../experiments/approval_minutes_difficulty/analysis.md) · [公开清单](../experiments/approval_minutes_difficulty/manifest.json) |
| 获批纪要归属与反事实修订 | `approval_minutes_revision_20261207T181044_ay8snlji` | [报告](../experiments/approval_minutes_revision/analysis.md) · [公开清单](../experiments/approval_minutes_revision/manifest.json) |
| 同一培训目标三档难度的六次首交 | `office_difficulty_first_attempt_20261207T172908_9l8ixk9x` | [报告](../experiments/office_difficulty_first_attempt/analysis.md) · [公开清单](../experiments/office_difficulty_first_attempt/manifest.json) |
| 原生 Office 修订的低、中、高难度 | `office_difficulty_20261207T172403_5o06wvjo` | [报告](../experiments/office_difficulty_profiles/analysis.md) · [公开清单](../experiments/office_difficulty_profiles/manifest.json) |
| 同一业务更正同步到三张图和三张表 | `ppt_multi_view_trials_20261207T155147_gtpk1z3q` | [报告](../experiments/ppt_multi_view_first_attempt/analysis.md) · [公开清单](../experiments/ppt_multi_view_first_attempt/manifest.json) |
| 本期图与发布快照的四次 Agent 首交 | `chart_scope_first_attempt_20261207T150825_azw_088d` | [公开清单](../experiments/ppt_chart_scope_first_attempt/manifest.json) |
| 本期图表与发布快照的同步范围 | `chart_scope_20261207_ckOE12` | [公开清单](../experiments/ppt_chart_scope/manifest.json) |
| 隐藏修改位置的发布复核题面 | `ppt_review_guidance_unlisted_20261204` | [公开清单](../experiments/ppt_review_guidance_unlisted/manifest.json) |
| 发布结论与固定核对指引的成对实验 | `ppt_review_guidance_20261203` | [公开清单](../experiments/ppt_review_guidance/manifest.json) |
| 采购简报业务说明的首交测试 | `ppt_business_notes_model_trials_20261203` | [公开清单](../experiments/ppt_business_notes_model_trials/manifest.json) |
| 采购简报的业务说明编辑范围 | `ppt_business_notes_20261203` | [公开清单](../experiments/ppt_business_notes/manifest.json) |
| 原生 PPT 图旁说明的首交测试 | `ppt_scope_model_trials_20261203` | [公开清单](../experiments/ppt_scope_model_trials/manifest.json) |
| 原生 PPT 图旁说明的编辑范围 | `ppt_scope_revision_20261203` | [公开清单](../experiments/ppt_scope_revision/manifest.json) |
| 公共图书馆延时开放现场出题与首交 | `publication_revision_live_library_20261203` | [公开清单](../experiments/publication_revision_live_library/manifest.json) |
| 主题与目标驱动的发布条件修订 | `publication_revision_end_to_end_20261203` | [公开清单](../experiments/publication_revision_end_to_end/manifest.json) |
| 采购批准记录前置对照 | `compound_roster_early_approval_20261203T065000Z` | [公开清单](../experiments/compound_roster_early_approval/manifest.json) |
| 采购入选结论的下单条件首交 | `compound_roster_approval_20261203T063000Z` | [公开清单](../experiments/compound_roster_purchase_approval/manifest.json) |
| 供应商结论完整性首交对照 | `compound_roster_agents_20261203T060923961827Z` | [公开清单](../experiments/compound_roster_revision/manifest.json) |
| 原始数据错录及下游结果修复 | `source_data_repair_pilot_20261202` | [公开清单](../experiments/source_data_repair/manifest.json) |
| 完整旧成品恢复逐条纪要归属 | `completed_full_attribution_replay_20261202` | [公开清单](../experiments/completed_full_attribution_replay/manifest.json) |
| 去除纪要固定配对词的同题复测 | `completed_attribution_revision_notes_replay_20261202` | [公开清单](../experiments/completed_attribution_revision_notes_replay/manifest.json) |
| 完整旧成品上的纪要归属与反事实更新 | `completed_attribution_revision_20261201` | [公开清单](../experiments/completed_attribution_revision/manifest.json) |
| 自动构建任务质量核查与三模型试验 | `automatic_business_agents_20261126T143622Z` | [公开清单](../experiments/automatic_business_agent_pilot/manifest.json) |
| 酒店与采购端到端自动构建 | `automatic_business_20261126T140730686Z` | [公开清单](../experiments/automatic_business_construction/manifest.json) |
| Office 评分修复与共享预算对照 | `automatic_business_allocation_20261126_verified` | [公开清单](../experiments/automatic_business_decisions/manifest.json) |
| 五主题 Office 难度因素对照 | `automatic_business_difficulty_trials_20261129T102459197678Z` | [公开清单](../experiments/automatic_business_difficulty_study/manifest.json) |
| 采购政策步骤与业务定义对照 | `automatic_business_policy_pair_agents_20261127T122650925493Z` | [公开清单](../experiments/automatic_business_policy_presentation/manifest.json) |
| 对象关联、分组与排名构建 | `automatic_business_relational_20261127` | [公开清单](../experiments/automatic_business_programs/manifest.json) |
| 统一业务对象与依赖图构建 | `automatic_business_unified_20261127` | [公开清单](../experiments/automatic_business_unified/manifest.json) |
| 18 层采购案例三模型实测 | `automatic_business_unified_agents_20261127T120817246112Z` | [公开清单](../experiments/automatic_business_unified_agent_eval/manifest.json) |
| 财务 F 发布状态标签对照 | `finance_f_header_20261129` | [公开清单](../experiments/finance_f_header_control/manifest.json) |
| 酒店业务升级范围对照 | `gpt62_upgrade_20261123T161601107239Z` | [公开清单](../experiments/gpt62_upgrade_20261123T161601107239Z/manifest.json) |
| 酒店政策路由对照 | `gpt62_scope_20261123T124429168003Z` | [公开清单](../experiments/hotel_policy_routing/manifest.json) |
| 酒店公式工作流 | `gpt62_workflow_20261123T134800813601Z` | [公开清单](../experiments/hotel_workflow_001/manifest.json) |
| 有状态酒店审批 | `gpt62_stateful_20261123T150141302533Z` | [公开清单](../experiments/hotel_workflow_002/manifest.json) |
| Office 两因素交互筛选 | `office_composition_screen_20261129` | [公开清单](../experiments/office_composition_screen/manifest.json) |
| Office 候选难度因素筛选 | `office_factor_screen_20261129` | [公开清单](../experiments/office_factor_screen/manifest.json) |
| Office 编号交接对照 | `office_handover_mapping_20261129` | [公开清单](../experiments/office_handover_mapping/manifest.json) |
| Office 中间汇总表有无对照 | `office_lineage_agent_trials_20261129` | [公开清单](../experiments/office_lineage_study/manifest.json) |
| Office 发布状态失分审计 | `office_publication_failure_audit_20261129` | [公开清单](../experiments/office_publication_failure_audit/manifest.json) |
| 夜间双线 A/B 实验 | `overnight_ab_20261129T155601Z` | [公开清单](../experiments/overnight_ab_study/manifest.json) |
| 跨文件记录归属 A/B 配对 | `source_attribution_ab_v1` | [公开清单](../experiments/source_attribution_ab/manifest.json) |
| SWE-Milestone Navidrome 九轮对照 | `codex_gpt-6.2-sol_navidrome_001` | [公开清单](../experiments/swe_milestone_navidrome/manifest.json) |
| Navidrome 九轮失败来源复核 | `swe_nav_lite38_regression_audit_20261125` | [报告](../experiments/swe_milestone_regression_audit/analysis.md) · [公开清单](../experiments/swe_milestone_regression_audit/manifest.json) |
| Workspace-Bench Lite 38 员工调动 M1 | `gpt62_lite38_transfer_20261125T051108Z` | [公开清单](../experiments/lite38_effective_transfer_m1/manifest.json) |
| Workspace-Bench Lite 38 通用调动功能 | `gpt62_lite38_generic_transfer_20261125T073431Z` | [公开清单](../experiments/lite38_generic_transfer_m1/manifest.json) |
| Workspace-Bench Lite 38 通用调动功能干净复跑 | `gpt62_lite38_generic_transfer_clean_20261125T082839Z` | [公开清单](../experiments/lite38_generic_transfer_clean_m1/manifest.json) |
| Workspace-Bench Lite 38 临时借调 M2 双轨演化 | `gpt62_lite38_m2_20261125T092133Z` | [公开清单](../experiments/lite38_temporary_assignment_m2/manifest.json) |
| Workspace-Bench Lite 38 重新入职 M3 | `gpt62_lite38_evolution_m3_20261125T115236Z` | [公开清单](../experiments/lite38_evolution_m3/manifest.json) |
| Workspace-Bench Lite 38 部门组织变更 M4 | `gpt62_lite38_evolution_m4_after_20261125T115236Z` | [公开清单](../experiments/lite38_evolution_m4/manifest.json) |
| Workspace-Bench Lite 38 工资分摊 M5 | `gpt62_lite38_evolution_m5_after_20261125T115236Z` | [公开清单](../experiments/lite38_evolution_m5/manifest.json) |
| Workspace-Bench Lite 38 编制和预算审批 M6 | `gpt62_lite38_evolution_m6_after_20261125T115236Z` | [公开清单](../experiments/lite38_evolution_m6/manifest.json) |
| Workspace-Bench Lite 38 历史更正与签发保护 M7 | `gpt62_lite38_evolution_m7_after_20261125T115236Z` | [公开清单](../experiments/lite38_evolution_m7/manifest.json) |
| Lite 38 Qwen3.5-27B 模型对照 | `lite38_model_compare_qwen_20261125T143703Z` | [报告](../experiments/lite38_model_comparison_qwen/analysis.md) · [公开清单](../experiments/lite38_model_comparison_qwen/manifest.json) |
| Lite 38 DeepSeek V4-Pro 模型对照 | `lite38_model_compare_deepseek_20261125T143703Z` | [报告](../experiments/lite38_model_comparison_deepseek/analysis.md) · [公开清单](../experiments/lite38_model_comparison_deepseek/manifest.json) |
| Lite 38 Qwen4-Max 模型对照 | `lite38_model_compare_qwen4_20261125T144745Z` | [报告](../experiments/lite38_model_comparison_qwen4/analysis.md) · [公开清单](../experiments/lite38_model_comparison_qwen4/manifest.json) |
| Lite 38 M1 模型对照与旧离职报表复核 | `lite38_qwen4_m1_regression_probe_20261125` | [报告](../experiments/lite38_model_comparison_m1_diagnostic/analysis.md) · [公开清单](../experiments/lite38_model_comparison_m1_diagnostic/manifest.json) |
| Lite 38 Qwen4-Max M2 日期重算复核 | `lite38_qwen4_m2_date_probe_20261125` | [报告](../experiments/lite38_model_comparison_qwen4_m2_diagnostic/analysis.md) · [公开清单](../experiments/lite38_model_comparison_qwen4_m2_diagnostic/manifest.json) |
| Lite 38 DeepSeek V4-Pro M2 日期重算复核 | `lite38_deepseek_m2_date_probe_20261125` | [报告](../experiments/lite38_model_comparison_deepseek_m2_diagnostic/analysis.md) · [公开清单](../experiments/lite38_model_comparison_deepseek_m2_diagnostic/manifest.json) |
| Lite 38 M3–M5 月报日期重算复核 | `lite38_model_m3_m5_date_probes_20261125` | [公开清单](../experiments/lite38_model_comparison_m3_m5_diagnostics/manifest.json) |
| Lite 38 四份工作簿与旧功能回归复核 | `lite38_formula_causal_audit_20261126` | [报告](../experiments/lite38_regression_audit/analysis.md) · [公开清单](../experiments/lite38_regression_audit/manifest.json) |
| PM2.5 AQI 版本重放和跨集成维护对照 | `aqi_cross_tool_pilot_20261126` | [报告](../experiments/aqi_version_history/analysis.md) · [公开清单](../experiments/aqi_version_history/manifest.json) |
| 康州地区迁移的工作簿、快照、GIS 和公开查询应用核查 | `chr_connecticut_geography_migration_20261126` | [报告](../experiments/connecticut_geography_migration/analysis.md) · [公开清单](../experiments/connecticut_geography_migration/manifest.json) |
| 康州真实 RShiny 应用的新旧地区口径维护 | `chr_connecticut_shiny_gpt62_20261126` | [报告](../experiments/connecticut_shiny_pilot/analysis.md) · [公开清单](../experiments/connecticut_shiny_pilot/manifest.json) |

<!-- archive-end -->

## 阅读顺序

1. 从各实验的清单定位任务、运行版本和私有证据。
2. 用 `execution_summary.json` 确认实际起点和提交范围。
3. 对照 `test_summary.json`、`regression_report.json` 和 `dependency_audit.json`，查分数口径、未验证项目和流程诊断。

## 重建与核验

在项目根目录执行 `python -m research_archive backfill` 可从该工作站保存的原始实验重建索引。用 `python -m research_archive verify <实验目录名>` 核对私有文件、清单和 SHA‑256。完整追溯需要这台工作站的本地档案。

## 数据源可行性核查

- 2026-11-25 · `workspace_bench_range_20261125` · [Workspace-Bench Office 样本、公式重算与选材](WORKSPACE_BENCH_FEASIBILITY.md)

## 设计规格

- 2026-11-25 · 非模型实验 · [初始成熟 Office HR 系统设计草案](INITIAL_MATURE_OFFICE_SYSTEM.md)。借鉴 Lite 38 工作簿模块并提出含政策、审批、归档和报告发布的基线系统。待讨论，不是已经生成或验收的任务资产。
- 2026-11-25 · [Lite 38 生效日期调动 M1](../experiments/lite38_effective_transfer_m1/analysis.md)。模型在原始工作簿副本上完成单次调动，最终独立核验 13/13；初始本地评分口径错误已留痕并修正。该开发性案例已公开题目与标准，不再作为盲测样本。
- 2026-11-25 · [Lite 38 通用调动功能](../experiments/lite38_generic_transfer_m1/analysis.md)。GPT‑6.2‑sol 交付修改后工作簿，校正评分器后的诊断结果为 44/45，旧功能 21/21。评分器修正发生于模型运行后。
- 2026-11-25 · [Lite 38 通用调动功能干净复跑](../experiments/lite38_generic_transfer_clean_m1/analysis.md)。冻结评分 41/45，按提交中的年度报表复核 45/45。旧功能 21/21，离职员工调动遗漏未复现。
- 2026-11-25 · [Lite 38 临时借调 M2 双轨演化](../experiments/lite38_temporary_assignment_m2/analysis.md)。两组继承各自实际 M1 提交，均为 133/133。一组修复原有离职调动缺陷，两组均未观测到旧功能回归。
