# 项目进度

## 五主题选择性执行首交

五批 40 份首交已封存，重试 0 次。业务、同步、结构均为 20/20 对，日志原判 40 份未决。第三方只测连通性，未发送业务题。

[盲测结果](../experiments/selective_five_live/analysis.md) · [封存清单](../experiments/selective_five_live/manifest.json)

## 五主题选择性执行 1c

40 题及真值保持 8ebfe2a 原样。首写时序探针 50/50，日志轨重放 100/100，答题调用 0 次。停机待审。

[复核摘要](../experiments/selective_five_1c/analysis.md) · [封存清单](../experiments/selective_five_1c/manifest.json)

## 五主题选择性执行 1b

1b 五项门槛达标。40 份公开原稿先冻结至 8ebfe2a，三条留出策略均未匹配全套，答题调用为零。已停机待审。

[留出前清单](../experiments/selective_five_1b/manifest.json) · [新旧对照](../experiments/selective_five_1b_review/analysis.md) · [留出复核清单](../experiments/selective_five_1b_review/manifest.json)

## 五主题冲突与选择性执行 · 离线预注册

第一阶段完成五主题 20 对离线构建、双路径真值和 140 份评分控制件核查。已冻结，答题调用为零，等待单独放行。

[验收摘要](../experiments/selective_five/analysis.md) · [封存清单](../experiments/selective_five/manifest.json)

## 采购供应商 03 间接依赖配对

按实际首交复核，三对均正确响应单条验收记录变化。预期剪枝错误未复现，稳定性仍未决。停止在该底稿上加难，不补跑。

[配对结果](../experiments/procurement_indirect_pair/analysis.md) · [封存清单](../experiments/procurement_indirect_pair/manifest.json)

## 采购授标第二阶段

采购盲测已收齐 12 份独立首交。按冻结协议分列四轨，不扩样。服务端实际推理档位不可核实。

[分轨结果](../experiments/procurement_award_stage2/analysis.md) · [封存清单](../experiments/procurement_award_stage2/manifest.json)

## 采购资格与授标结算 · 离线预注册

采购图阶段一完成。四组同一底稿，Python 与 SQLite 双路径一致，事前风险与反事实后果分开封存。零新增模型调用，盲测未启动。

[构建与验收](../experiments/procurement_award_stage1/analysis.md) · [封存清单](../experiments/procurement_award_stage1/manifest.json)

## P0-4c 第二阶段规则与事实获取

[规则与双签事实双轴离线预检](../experiments/p0_4c_ab_cd/analysis.md) 已完成。四组累计覆盖 12、8、7、7 条历史路径。四次旧 36 小时路径只有规则与双签事实同时可见时取齐。没有新增会话，盲测仍暂停。

## P0-4c 第一阶段证据获取依赖离线预检

[酒店共同获取预检](../experiments/p0_4c_precheck/analysis.md) 已完成。12 条旧路径首次同取制度为 12/12 与 0/12。加上双签稿后首次均为 0/12，累计为 8/12 和 7/12。停止在离线阶段，未调用模型。

## P0-4b 酒店四阶段证据审计

[P0-4b 离线深审](../experiments/p0_4b_trajectory/analysis.md) 核对 98 条命令、315 条修改理由和 12 次首交。四次固定使用常规口径，一次在规则回显后直接列错名单。没有新增模型调用。

## P0-4a 酒店推理档位消融

[酒店推理档位对照](../experiments/p0_4a_effort/analysis.md) 完成 12 次新首交。客户端 medium 业务 5/6，low 2/6。同步同分，结构与日志均 12/12。单底稿探索，未扩样。

## 酒店三臂规则指导消融

[审批规则指导与分散对照](../experiments/guidance_dispersion/analysis.md) 已完成。单一 GD-581 底稿，三臂各两次。Office 结构与重算、业务裁决、日志三轨分别 6/6。B 两份执行记录均自行枚举和翻转缺票。没有观察到去指导后成功率下降，未扩样。

## 酒店历史错账与局部撤回

[酒店双线先导](../experiments/hotel_recovery_dual/analysis.md) 已完成。12 会话、16 份首交，业务 16/16，冻结严格原分 8/16。主线四组均 2/2，辅助线普通 40→40、联动 29→29。辅助线参考件误改原单表头，修正副本后 8/8。没有复现业务失败，停止扩样。

## 跨轮备忘权限对照

[酒店两对预注册复验](../experiments/office_memory_repeats/analysis.md) 已结束。新增严格通过 48/48，特殊规则可辨轮次 36/36，独立回忆 4/4，长期上限执行 8/8。原首对 A 的遗漏未复现，停在同一业务底稿。

[第三阶段离线验证](../experiments/office_partial_cascade/analysis.md)以同一酒店底稿核对局部撤回、跨表联动和证据反转。三份参考状态通过，12 个故障均命中。没有新增答题会话。

一对酒店底稿 [12 轮首交](../experiments/office_memory_pair_pilot/analysis.md) 已封存。允许备忘与禁止备忘的原始 Office 分别为 0/12 和 12/12。首次偏差发生在第一轮的联签例外，不据此判断记忆衰减。

[两臂原稿已冻结](../experiments/office_memory_pair/protocol.md)。94 份共用文件与既有底稿逐字节匹配。两次新会话各自继承首交。

[记忆消融第一阶段](../experiments/office_memory_pair_contract/README.md)已完成。原题仅做副本诊断，20 个许可对照和 48 个故障对照均符合预期，严格成绩与业务行为分开记录。

## 禁止跨轮补记的对照

[单臂只读先导](../experiments/office_ceiling_memory_blind/analysis.md)结束。业务与 Office 均 12/12，无文件回忆 1/1，受限发布正确 2/2。与正式 A/B 首对分开。

[只读契约对照](../experiments/office_ceiling_memory_build/README.md)封存。保留 v2 的原稿、事件和 Oracle，单独测试禁止把通知写进交件，T11 之前做一次无工具回忆。

## 单图十二轮探针

[十二轮首交复核](../experiments/office_ceiling_v2_blind/analysis.md)完成。一个酒店底稿，严格原分 0/12，业务机制 12/12，隔离回忆 5/5。37 次视图修改和 107 次保护均正确。Word 原段补记有契约争议，逐轮删除该后缀的诊断副本 12/12。没有确认的业务失败，不扩样。

[十二轮探针](../experiments/office_ceiling_v2_build/README.md)已通过构建验收。1 个既有酒店图，12 轮事件，5 次回忆分支另计。12 份参考件和 5 个等价正例通过，35 个负例全部在指定层被拦。这里不计模型成绩。

## 单图八轮压力探针

[八轮首交已完成](../experiments/office_ceiling_blind/analysis.md)。同一会话连续 8 轮，冻结 Office 通过 2/8，业务机制 8/8。27 次图表切换全部正确，69 次保护无误改。空白列宽和 Word 追加归档已分开诊断，未达到扩样门槛。

[八轮压力探针](../experiments/office_ceiling_build/README.md)已封存。8 个参考状态、2 个等价提交与 24 个负例通过验收。评分验收和模型表现分开报告。

项目研究依赖图驱动的业务工作空间构建与Agent维护评测，保留酒店、Lite 38和真实应用的持续演化实验。当前冻结主题驱动构建器，重点核查其生成资产质量与实际评测价值。

2026-11-26 酒店和采购的8套静态修订任务完成三模型共24次独立试验。冻结原生评分为GPT-6.2-sol 4/8、Qwen4-Max 8/8、DeepSeek V4-Pro 6/8。GPT四项失分仅为同值小数末尾零；DeepSeek两题成员正确但违反明确排序要求。未发现数值、资格成员或受保护内容的真实错误，尚不能证明深层或分散布局降低业务正确率。独立GT核查164项一致，同时发现数据现实合理性、Excel排版和评分表示比较问题。详见[质量与模型试验](../experiments/automatic_business_agent_pilot/analysis.md)。构建器和原Oracle保持不变。

2026-11-23 的首个有状态实验中，GPT‑6.2‑sol 的连续组和独立组都通过了三轮测试。原型验证了跨调用状态保存、操作顺序和名额释放依赖。该结果来自一个人工构造的酒店案例。

2026-11-24 的升级范围对照把实时 Word/PPT 状态和不可变签发快照纳入同一审批流程。窄版和扩大版都通过了 21 条共同测试。扩大版原判 30/36，字段口径复核后为 36/36。两版数据及原因均保留在实验索引中。

2026-12-15 [七参数构建首轮](../experiments/controlled_profiles_initial/analysis.md)和[分支修订轮](../experiments/controlled_profiles/analysis.md)各用相同的 20 个种子生成三档仓配任务。修订轮 60/60 通过构建及参考验收，460 个负对照均被拦截。尚无本批次 Agent 交件，分档成功率待测。[基线审计与对照计划](baseline_audit.md)

2026-12-15 [图表同步提示与负载盲测](../experiments/chart_scope_factorial/analysis.md)完成 10 组四版共 40 份首交，整题严格通过 39/40。Excel 业务结果 40/40，必改图完成 200/200，保护图数据误改 0/280。唯一失分已定位为 Excel 重复插行。

2026-12-15 [图表适用规则三版先导](../experiments/chart_applicability_pilot/analysis.md)完成 10 组、30 次首交。直接登记、跨文件审批链以及近似候选版均 10/10。120 张必改图全部同步，240 张保护图无误改。

2026-12-15 [签批适用范围防泄露小批](../experiments/chart_applicability_leak_gate/analysis.md)完成四张不同业务图、12 道原生 Office 题的生成及验收。历史 30/30 原分保留。新版仍待人工放行，模型调用数为 0。

2026-12-15 [Office 核心日期复核](../experiments/chart_applicability_metadata_fix/analysis.md)完成。旧版 12 道均被新日期门槛拦截，修订后 12 道重新通过验收。新公开材料 SHA-256 已冻结，等待人工放行。

2026-12-15 [修订版签批范围 12 道盲测](../experiments/chart_applicability_blind12/analysis.md)已完成。GPT-6.2-sol medium 的 A/B/C 各 4/4，必改图 48/48，保护图误改 0/96，范围误选与同步差错均为 0。四组配对均未达到扩样门槛。

[参数化签批冲突小批](../experiments/chart_applicability_controlled_conflict/analysis.md)完成三张不同业务图、9 道配对题的自动验收。旧原型的三个无首交调试会话独立归档。

[参数化签批冲突盲测](../experiments/chart_applicability_controlled_conflict_blind/analysis.md)完成正式 9 道。GPT-6.2-sol medium 的 A/B/C 各 3/3，必改图 36/36、保护误改 0/72。业务范围、同步和结构均未出现失败，本批冻结为负结果。

[一图三项诊断盲测](../experiments/chart_approval_diagnostic_blind/analysis.md)完成。规则覆盖、实际发布路径和中间状态三道首交均正确，原生交件 3/3；范围、路径、中间状态、同步及结构错误均为零。停止扩样。

[冲突裁决与跨轮回滚适配审计](../experiments/office_borrow_adapt/borrow_adapt.md)已核 9 项来源和 7 份历史清单。旧四批原分只读保留，未新增题目、调用模型或重评。现有两条解析路径在同权冲突中都可能按编号选边。正式接入前要验证编号置换不改变行为，以及撤回时的选择性保留。

[选择性暂停与三轮回滚](../experiments/office_selective_blind/analysis.md)已完成。编号置换修复及验收通过。四次首交原判 3/4。末轮先筛人数再选签批，比冻结答案多发三张图、多扣 23 小时。旧单未复活。人数门槛适用时点仍有歧义，一份底稿不触发扩样。

[T3 顺序审计](../experiments/office_t3_order_audit/analysis.md)判定最低复核数的适用时点有歧义。原分 3/4，兼容复核 4/4，排除歧义题为 3/3。在该次离线审计时只修订题面，没有调用模型，未登记能力失败。

[证据缺失与跨轮复验](../experiments/office_followup_missing_blind/analysis.md)已完成后续独立盲测。酒店缺件和修订 T3 均通过，库存缺件和三轮连续首交均通过。6 份首交来自两个底稿，无可复核的机制错误，不触发扩样。

<!-- archive-start -->

| 实验 | 最新归档结果 |
|---|---|
| [第三章的 18 道先导题首交](../experiments/chapter3_pilot_first_attempt/analysis.md) | 18/18 交齐，完整业务复核低 0/6、中 1/6、高 0/6。17 份漏写共同发布条件。各档其余要求为 6/6、6/6、5/6，高档一份多插了一条记录。 |
| [第三章的 18 道先导题](../experiments/chapter3_pilot/analysis.md) | 三主题三档各两套数据，同主题的发布条件一致，18 套参考交件通过。 |
| [规模实验前的 Office 评分校准](../experiments/office_review_grading/analysis.md) | 既有 10 份首交原判 3 份通过，程序复核 8 份通过，2 份真漏写保留失败。[第三章实验计划](CHAPTER3_EXPERIMENT_PLAN.md) |
| [混排纪要难度对照与主题化生成](../experiments/approval_minutes_difficulty/analysis.md) | 两组归属和业务均 2/2，原评分均因 Word 段落位置 0/2。主题化线索在培训、仓配回放通过。 |
| [获批纪要归属与反事实修订](../experiments/approval_minutes_revision/analysis.md) | 两套硬档融合题均通过。隔离验证了归属错配、漏写发布条件和错配后的执行。 |
| [同一培训目标三档难度的六次首交](../experiments/office_difficulty_first_attempt/analysis.md) | 原评低 2/2、中 1/2、高 0/2。业务复核低中均 2/2，高档两份均漏写发布前置条件。 |
| [原生 Office 修订的低、中、高难度](../experiments/office_difficulty_profiles/analysis.md) | 同一培训目标的三档实测为 4、9、10 层，三套参考件通过。模型首交通过率待测。 |
| [同一业务更正同步到三张图和三张表](../experiments/ppt_multi_view_first_attempt/analysis.md) | 四份首交均通过，12 张本期图及 12 张本期表全部正确同步。 |
| [本期图与发布快照的四次 Agent 首交](../experiments/ppt_chart_scope_first_attempt/analysis.md) | 四份均通过，本期图与内嵌数据均正确同步，历史图均保留。 |
| [本期图表与发布快照的同步范围](../experiments/ppt_chart_scope/analysis.md) | 配送、采购共四套材料生成同值双图，参考件均通过，漏改本期图及误改快照均检出。 |
| [隐藏修改位置的发布复核题面](../experiments/ppt_review_guidance_unlisted/analysis.md) | 去除逐文件目标清单。同一批四份附件和评分规则已核对一致，参考件和隔离对照通过。 |
| [发布结论与固定核对指引的成对实验](../experiments/ppt_review_guidance/analysis.md) | 采购和配送均可生成相邻版与分开版。四次独立首交均正确更新结论并保留核对指引。 |
| [采购简报业务说明的首交测试](../experiments/ppt_business_notes_model_trials/analysis.md) | 资格新增、退出两题均正确更新 PPT 地区说明并保留审批条件。Word 两题都漏写发布条件。 |
| [采购简报的业务说明编辑范围](../experiments/ppt_business_notes/analysis.md) | 已从采购条件生成地区覆盖说明和采购审批说明。两套标准件通过，漏改和多改对照可区分。 |
| [原生 PPT 图旁说明的首交测试](../experiments/ppt_scope_model_trials/analysis.md) | 两题 PPT 均无漏改、多改。培训题的 Word 名单正确，漏写授课计划确认条件。 |
| [原生 PPT 图旁说明的编辑范围](../experiments/ppt_scope_revision/analysis.md) | 新主题生成 Excel、Word、PPT 和参考件。PPT 同页生成一处应更新说明和一处应保留说明，隔离验证漏改与多改。 |
| [公共图书馆延时开放现场出题与首交](../experiments/publication_revision_live_library/analysis.md) | 现场提案生成三份 Office 文件。真实首交名单与数值正确，漏写值守排班前置条件。 |
| [主题与目标驱动的发布条件修订](../experiments/publication_revision_end_to_end/analysis.md) | 仓储和培训冻结提案均生成三份 Office 文件，参考件通过，漏写前置条件可独立识别。 |
| [采购批准记录前置对照](../experiments/compound_roster_early_approval/analysis.md) | 首交名单和数值正确，Word 结论只写名单。脚本实际读到了核准记录。 |
| [采购入选结论的下单条件首交](../experiments/compound_roster_purchase_approval/analysis.md) | 模型引用批准记录并写全前置条件，单项通过。整体自动评分旧有匹配误判，逐句复核通过。 |
| [供应商结论完整性首交对照](../experiments/compound_roster_revision/analysis.md) | 固定采购图，移动一条规则，逐句复核两份首交均写全。自动原判两份未通过。 |
| [原始数据错录及下游结果修复](../experiments/source_data_repair/analysis.md) | m01 试题验收通过，区分源值修复、结果更新及误改，尚未盲测 |
| [完整旧成品恢复逐条纪要归属](../experiments/completed_full_attribution_replay/analysis.md) | 逐条归属 299/303，逐条与 Office 均通过 6/10，获批来件和 Office 各 10/10 |
| [去除纪要固定配对词的同题复测](../experiments/completed_attribution_revision_notes_replay/analysis.md) | 固定原成品、题面和评分，10 道题归属及修订全部通过 |
| [完整旧成品上的纪要归属与反事实更新](../experiments/completed_attribution_revision/analysis.md) | 五主题各两题，10/10 完整首交通过，两类业务错误各 0/10 |
| [自动构建任务质量核查与三模型试验](../experiments/automatic_business_agent_pilot/analysis.md) | deepseek 完成 8/8，原生原判通过 6；gpt62 完成 8/8，原生原判通过 4；qwen4 完成 8/8，原生原判通过 8 |
| [酒店与采购端到端自动构建](../experiments/automatic_business_construction/analysis.md) | 2 个业务案例，8 组原生文件与 Oracle 通过验证 |
| [Office 评分修复与共享预算对照](../experiments/automatic_business_decisions/analysis.md) | 24 份原提交重评，2 套配对参考资产通过 |
| [五主题 Office 难度因素对照](../experiments/automatic_business_difficulty_study/analysis.md) | 5 个案例，原判通过 60 次，复核通过 68/80，未评分 10 次 |
| [采购政策步骤与业务定义对照](../experiments/automatic_business_policy_presentation/analysis.md) | 两种政策表达、三种模型，原始评分通过 4/6 次 |
| [对象关联、分组与排名构建](../experiments/automatic_business_programs/analysis.md) | Level 3／4 各生成一题，36 次节点复算一致 |
| [统一业务对象与依赖图构建](../experiments/automatic_business_unified/analysis.md) | 模型提出 3 张表，40 次节点复算一致 |
| [18 层采购案例三模型实测](../experiments/automatic_business_unified_agent_eval/analysis.md) | 完成 3/3 次运行，原始评分通过 2 次 |
| [财务 F 发布状态标签对照](../experiments/finance_f_header_control/analysis.md) | 4/8 次可评分，1 次通过 |
| [酒店业务升级范围对照](../experiments/gpt62_upgrade_20261123T161601107239Z/analysis.md) | 原始评分 3/4 次运行通过 |
| [酒店政策路由对照](../experiments/hotel_policy_routing/analysis.md) | 原始评分 3/4 次运行通过 |
| [酒店公式工作流](../experiments/hotel_workflow_001/analysis.md) | 原始评分 4/4 次运行通过 |
| [有状态酒店审批](../experiments/hotel_workflow_002/analysis.md) | 原始评分 5/5 次运行通过 |
| [Office 两因素交互筛选](../experiments/office_composition_screen/analysis.md) | 新增 6/6 次，复核通过 6 次 |
| [Office 候选难度因素筛选](../experiments/office_factor_screen/analysis.md) | 27 个变体，新增可评分 54/54 次，原样复用 6 份基础版 |
| [Office 编号交接对照](../experiments/office_handover_mapping/analysis.md) | 新增 4/4 次，复核通过 4 次 |
| [Office 中间汇总表有无对照](../experiments/office_lineage_study/analysis.md) | 3 个案例，18/27 次可评分，通过 18 次 |
| [Office 发布状态失分审计](../experiments/office_publication_failure_audit/analysis.md) | 审计 12 份失分提交，9 份状态含义歧义，1 份仅格式，2 份有额外改写 |
| [夜间双线 A/B 实验](../experiments/overnight_ab_study/analysis.md) | 归属 6 对双过，修表 3 对双过、1 对仅 A 通过 |
| [跨文件记录归属 A/B 配对](../experiments/source_attribution_ab/analysis.md) | 3 对，首交可评分 6/6 次，全项通过 6 次 |
| [SWE-Milestone Navidrome 九轮对照](../experiments/swe_milestone_navidrome/analysis.md) | 原始评分 3 轮通过，6 轮失败 |

<!-- archive-end -->

后续研究重点是扩展可重放的业务状态与旧功能回归覆盖，再检验能否从已验证的任务结构生成更多案例。

2026-11-25 依据 Workspace-Bench Lite 38 的 14 表 HR 工作簿完成了初始成熟 Office 系统规格草案。方案把既有查询、统计、提醒、成本分析与新设计的审批、状态更新、归档和报告快照连接起来，并列出 M1 前基线验收。当前仅为待讨论设计，尚未生成工作簿、Word、PPT 或脚本，也未运行模型。

2026-11-25 按研究方向调整，暂停从零构建 HR 初始系统，源码与本地产物保留。转而在 Workspace-Bench Lite 38 原始员工工作簿副本上做单次生效日期调动试验。GPT-6.2-sol 完成调动记录、当前档案及按日期统计；修正月末人数评分口径后，模型提交和标准工作簿均通过 13/13 独立检查。该任务仍是单员工的部门人数变化探针，没有暴露模型能力缺陷，不能代表 SWE-Milestone 级别持续演化。

2026-11-25 在 Lite 38 原始工作簿上进行通用调动功能测试。GPT-6.2-sol 提交了带调动账本和公式的工作簿。首轮修正评分器的年度和期初日期设置后，诊断重算为 44/45，旧功能保护 21/21。首轮提交未接受一条离职员工调动记录。详见 [通用调动功能实验](../experiments/lite38_generic_transfer_m1/analysis.md)。

2026-11-25 冻结修正版评分器并以原题、原工作簿开启新会话复跑。原判 41/45，旧功能保护 21/21。四项扣分来自评分器读入指定的隐藏辅助表。对模型实际交付的年度报表按同一份 GT 复核后为 45/45。此次离职员工调动记录有效，月初人数统计正确。详见 [干净复跑](../experiments/lite38_generic_transfer_clean_m1/analysis.md)。

2026-11-25 两份实际 M1 提交分别继承到临时借调 M2。两组 GPT‑6.2‑sol 均通过冻结后的 133 项检查。第一组修复了一项原有离职员工调动功能，第二组保留了原有功能，两组均未观测到旧功能回归。详见 [M2 双轨演化](../experiments/lite38_temporary_assignment_m2/analysis.md)。

2026-11-25 两条轨迹继续从实际 M2 文件执行重新入职 M3。冻结原分分别为 227/227 和 223/227，累计旧检查均为 133/133。轨迹二四项差异来自隐藏模板内的活动统计，题面所列实际报表全部通过。两份 M3 实际提交均归档。详见 [M3 结果](../experiments/lite38_evolution_m3/analysis.md)。

2026-11-25 两条轨迹分别从实际 M3 文件执行部门组织变更 M4。两份提交的冻结原分均为 307/307，222 项累计旧检查无回归。M5 继续继承两份实际提交。详见 [M4 结果](../experiments/lite38_evolution_m4/analysis.md)。

2026-11-25 两条轨迹分别从实际 M4 文件执行工资分摊 M5，冻结原分均为 367/367，307 项累计旧检查无回归。M6 以两份 M5 实际提交作为起点。详见 [M5 结果](../experiments/lite38_evolution_m5/analysis.md)。

2026-11-25 两条轨迹分别从实际 M5 文件执行编制与工资预算审批 M6，冻结原分均为 451/451，367 项累计旧检查无回归。M7 以这两份实际提交作为起点。详见 [M6 结果](../experiments/lite38_evolution_m6/analysis.md)。

2026-11-25 Lite 38 双轨演化实验完成至 M7。轨迹一为 531/531，轨迹二冻结原分 512/531，台账日期归一化诊断为 515/531。轨迹二改变了入职日人数边界，九项旧检查由通过变为失败，诊断副本重算已定位根因。见 [M7 及五轮累计结果](../experiments/lite38_evolution_m7/analysis.md)。

2026-11-25 重计本地 Navidrome 的九轮原始结果。最后一轮 56 项计分旧测试在前一轮已失败。另一轮的四项计分旧测试从通过变为失败，日志显示在模拟组件异常处中断。Lite 38 的两条轨迹在 M2–M7 确认一轮真实旧功能回归。论文实验日志需授权，整体频率还无法比较。[逐轮复核](../experiments/swe_milestone_regression_audit/analysis.md)

Lite 38 模型对照复用了 M1–M7 的冻结题面、GT 和评分器。DeepSeek V4-Pro 与 Qwen3.5-27B 通过了独立工作簿工具预检。当前 ChatGPT 登录下，Codex CLI 返回 GPT-5.3-Codex 不可用。工具预检未提交正式里程碑分数。[对照入口](../multifile_reconstruction/workspace_bench_lite38/model_comparison.py)

Qwen3.5-27B 已完成 Lite 38 M1，冻结评分 21/45。模型提交的调动台账列布局与题面约定不符，旧功能检查 21/21。M2 免费额度用尽，未评分。北京工作空间接口已验证 `qwen4-max` 登录可用，另起轨迹。[Qwen3.5-27B 结果](../experiments/lite38_model_comparison_qwen/analysis.md)

Lite 38 M1 对照中，DeepSeek V4-Pro 为 35/45、Qwen4-Max 为 33/45。两者有可复核的历史人员统计错误。Qwen4-Max 另有两条旧离职报表检查从通过变为失败，诊断副本恢复原公式后通过。两条连续轨迹按用户要求在 M5 截止。[M1 对照与复核](../experiments/lite38_model_comparison_m1_diagnostic/analysis.md)

两组分别继承实际 M1 交付完成 M2。统一月报日期的诊断中，DeepSeek V4-Pro 借调重点检查为 5/12，Qwen4-Max 为 12/12。四条原始 Qwen4-Max 候选回归在日期复核中消失。两组原始评分保留。[M2 同口径结果](../experiments/lite38_model_comparison_deepseek_m2_diagnostic/analysis.md)

两组已完成 M3。归一化报告日期后，DeepSeek V4-Pro 为 158/227、重点 16/27，Qwen4-Max 为 178/227、重点 17/27。两组均观察到前轮错误延续，本轮旧测试没有新出现的通过→失败。Qwen4-Max 在 M4 遇到百炼访问拒绝，保留 M3 提交作为续跑起点。[DeepSeek 结果](../experiments/lite38_model_comparison_deepseek/analysis.md) · [Qwen4 结果](../experiments/lite38_model_comparison_qwen4/analysis.md)

DeepSeek V4-Pro 已完成 M4，冻结分 135/307，日期复核为 198/307，部门合并重点检查 12/36。69 条旧检查在相同日期复核中延续了旧失败，未观测到新的通过→失败。M5 使用实际 M4 工作簿。[DeepSeek 连续对照](../experiments/lite38_model_comparison_deepseek/analysis.md)

模型对照评测已归档到各自可执行的最后一轮。DeepSeek 比较到 M4，M5 因余额不足中断。中断时保存的工作簿已完成离线复核，冻结方法为 112/367，日期复核 188/367。Qwen4-Max 比较到 M3，M4 因百炼访问拒绝中断。Qwen3.5-27B 比较到 M1，M2 因免费额度用尽中断。三条轨迹都已验证续跑起点，M6 和 M7 没有启动。[DeepSeek](../experiments/lite38_model_comparison_deepseek/analysis.md) · [Qwen4-Max](../experiments/lite38_model_comparison_qwen4/analysis.md) · [Qwen3.5-27B](../experiments/lite38_model_comparison_qwen/analysis.md)

2026-11-26 从 EPA 规范追到两套 WeeWX 插件的实际版本和 HTML 报表，复现 PM2.5 AQI 高浓度换算变更。只更新一套插件时，另一套报表仍用旧值。以旧插件组成的分散版与人为集中规则的对照，两版 GPT‑6.2‑sol 各跑两次，均为 128/128。本例验证了检测漏改的能力，四次提交均未漏改。[真实版本重放与对照](../experiments/aqi_version_history/analysis.md)

2026-11-26 补齐 Lite 38 两个旧功能回归的公式因果链。四份 M6/M7 工作簿和两种针对性复核确认，轨迹二同日边界造成 9 条旧检查和 2 条本轮次要检查失分，签发效果丢失造成 5 条失分，其中 2 条属于 M7 重点检查。[回归复核](../experiments/lite38_regression_audit/analysis.md)

2026-11-26 核查康州地区迁移的真实发布资产。2025 Excel 与官网快照都保留 Fairfield 的当期失业率，并使用新区发布 Greater Bridgeport 人口。ArcGIS 的 2025 县级图层只收录新规划区。公开简版应用的 SQL 可查到 2025 Fairfield，但选区目录缺少该旧县。官网实际页面与数据已离线重放，模型未启动。[迁移核查](../experiments/connecticut_geography_migration/analysis.md)

2026-11-26 在真实 RShiny 源码和数据上完成一次 GPT‑6.2‑sol 维护探索。原版 6/14，参考修复 14/14，模型提交 14/14。浏览器验证正常地区选择、页面和 CSV 输出、历史查询以及指标缺失，原本通过的六项全部保留。[实际模型试验](../experiments/connecticut_shiny_pilot/analysis.md)

参考 [研究设计](RESEARCH_DESIGN.md)、[实验索引](EXPERIMENT_REGISTRY.md) 和 [已知问题](KNOWN_ISSUES.md)。
