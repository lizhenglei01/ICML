# 已知问题和诊断

## 当前自动构建案例

- 两主题的独立GT复算一致，但酒店费用/收入比例和采购不合格率存在极端样本；两个反事实都是大幅减少分母的账本更正。没有验证行业代表性。
- 实际Excel长标签被相邻单元格遮挡，集中版定义段落横向分页；PPT资格轴名和部分单位不够自然。24份Office重新导出成功，只实际查看10页图像，不能称为所有页面视觉通过。
- 冻结评分器按原生文字精确比较，错误拒绝等值数字末尾零；本批数字单元格也未启用新公式重算。保留GPT原判4/8和独立数值表示诊断，不事后替换原分。
- DeepSeek两道采购集中题违反明确的Unicode排序要求，属于交付要求未满足；成员相同不能免除这项要求，也不能把它说成资格计算错误。
- 初版包装器把外部模型的非致命元数据回退警告记成运行异常，复核完成状态后补做原评分。并行交接中一份后启动重复被取消，原轨迹与开始时间保留，不计入24次有效试验。后续运行入口支持24路独立并行。
- 当前只有两个案例、每布局每模型一次运行，没有表现出稳定的推理深度或文件跨度效应。[完整核查与边界](../experiments/automatic_business_agent_pilot/analysis.md)

## 已复查的实验

- 早期酒店路由实验的 B 组有 16 项原始失败，涉及不适用续约分支时的中间值。原评分和业务复核均保留。
- 酒店公式工作流的释放标志与候补重排名可分别计算。标准和模型提交都能产生正确终态，但阻断释放标志不会停止候补。后续有状态版本以持久化释放记录作为递补前提。
- Navidrome 的部分测试受镜像迁移冲突或模拟组件接口影响。同一提交的修正复测单独记录。浏览器实际编辑结果的结论限于复现的操作路径。
- SWE-Milestone 官方逐轮日志可列目录，实际读取返回 `401 GatedRepo`。跨仓库新增回归发生率尚未统计。本地 Navidrome 的缺失结果也限制了可比较范围。[逐轮复核](../experiments/swe_milestone_regression_audit/analysis.md)
- 升级范围对照原题未明确退款冲销后已释放申请重回候补时的审查房价口径。扩大版原判 30/36，保持提交原样的诊断重放为 36/36。下一次冻结同类题目前应明确该字段何时刷新。

## 仍需验证

- 单一酒店案例尚未观测到自然发生的旧功能回归。
- 功能数量、分支和依赖复杂度仍缺少独立的跨任务对照。
- 扩大版已验证 Excel 状态能驱动 Word/PPT 当前报告、原生图表和签发快照。后续仍需验证源证据也分散在各文件的工作流。
- 旧运行的系统配置和随机种子有缺项。此类字段按缺失记录。
- 已记录的推理档位在两类实验间有差异。Navidrome 使用 max，酒店使用 medium，比较时应保留这个条件。
- Lite 38 员工调动试验的第一次本地复核把日期口径的月末人数与无日期的当前在职人数比较，造成一条假失败；独立 Oracle 改为按报告日期重算后，标准工作簿和 GPT 提交均为 13/13。该评分口径问题已修复。
- Lite 38 的原工作簿在 LibreOffice 全表重算时包含既存公式错误；本次只对声明的员工调动和旧功能路径评分。全表错误单元格数量不作为总质量指标。
- Lite 38 通用调动功能首轮的 v1 评分器在年度和期初日期设置上有误，v2 事后诊断为 44/45。首轮提交未接受一条离职员工调动记录。冻结 v2 后的干净复跑接受该记录，月初人数也与预期一致。
- Lite 38 通用调动功能的冻结 v2 评分仍假定年度报表位于参考实现的隐藏辅助表。模型将年度报表放到可见的月度查询页下方。复跑保存原判 41/45，按实际报表位置读取后复核为 45/45。两组使用同一批重算文件和 GT。评分器的报表接口仍需解决定位问题。
- Lite 38 借调 M2 用工作簿级名称读取年度输出。两条轨迹在不同报表布局上通过冻结测试。两组的会话内 LibreOffice 自检均遇到启动问题，外部正式评分成功重算。第一条轨迹修复了离职员工调动的旧缺陷，两条轨迹均未观测到旧功能回归。
- Lite 38 M3 的轨迹二因隐藏模板内的月度活动副本被扣四项，冻结原判 223/227。可见月报和年度命名范围都正确，范围复核 223/223。后续阶段的新增活动检查采用题面规定的可见接口。
- Lite 38 M7 的轨迹二有九项旧检查由通过变失败。月初和年初的在职判断从严格晚于入职日变成含入职日，诊断副本恢复严格边界后复验通过。另有三项台账保护扣分由 Calc 导出日期序号导致，原记录经日期归一化均一致。冻结原判和两个诊断分别归档。
- Lite 38 Qwen3.5-27B 在 M2 因免费额度用尽中断。该轮无提交和分数，M1 的已提交工作簿和冻结评分完整保留。[Qwen3.5-27B 结果](../experiments/lite38_model_comparison_qwen/analysis.md)
- Lite 38 Qwen4-Max M2 的原月报日期公式在 Calc 中返回 `#VALUE!`。同业务日期归一化后，四项旧月末人数候选回归消失。保留冻结分 66/133 和诊断分 118/133。[M2 日期复核](../experiments/lite38_model_comparison_qwen4_m2_diagnostic/analysis.md)
- Lite 38 Qwen4-Max M4 因百炼 `403 AccessDenied.Unpurchased` 中断，最小请求同样被拒绝。保存 M1–M3 成绩，归档了可用于 M4 续跑的实际 M3 提交。[运行报告](../experiments/lite38_model_comparison_qwen4/analysis.md)
- Lite 38 DeepSeek V4-Pro M5 因 `402 Insufficient Balance` 中断。已写出的文件另行离线诊断。新增的薪资月份解析可在 Calc 中触发旧成本汇总 `#VALUE!`。续跑起点是已完成的实际 M4 提交。[运行报告](../experiments/lite38_model_comparison_deepseek/analysis.md)
- AQI 对照中的两套插件有真实版本历史，集中版及两套插件的共同离线工作空间由实验构造。已验证两个 HTML 和历史聚合入口，没有核验 PurpleAir 地图、固件与插件的同一生产部署。[证据边界](../experiments/aqi_version_history/analysis.md)
- 康州 2025 ArcGIS 县级图层与官网快照覆盖不同。旧县当期失业率仍可通过官网查到，但地图只含规划区，现有资料没有要求地图同时覆盖旧县。官网已重放当前前端读取历史与当期发布的数据，完整生产导出流程、2024 前端部署代码及地区迁移提交未取得。[证据边界](../experiments/connecticut_geography_migration/analysis.md)
- 康州 RShiny 试验从真实公开版本出发，维护题面为实验构造。三个版本均在同一套本地 R 4.5.3 环境评分，与上游锁定的 4.4.2 有差异。结果来自一次 GPT‑6.2‑sol 运行。[任务与评分范围](../experiments/connecticut_shiny_pilot/analysis.md)
- Lite 38 调动试验中，个人合同提醒单元格的 LibreOffice 缓存结果为空；只确认其公式未改动及首页到期汇总未变，不能说个人提醒数值行为已重算验证。
- 合成 HR 原型的测试记录需按代码版本区分：修复前的中间版本为 8/12，修复日期比较及单元格更新问题后的同一原型测试为 12/12。它不是 Lite 38 原始工作簿的分数；原始工作簿成绩见 Lite 38 独立实验归档。

## 自动更新的评分异常索引

<!-- archive-start -->

- [会展租金混排纪要去除重复线索复测](../experiments/arrangement_attribution_no_shortcut/analysis.md) 复用原题包与答案，修改措辞后独立首交一次。
- [相似业务安排的归属对照](../experiments/arrangement_attribution_pilot/analysis.md) 基于冻结业务图实测自动写作，每个验收案例每版一次。
- [会展租金混排纪要第二次手工改写复测](../experiments/arrangement_attribution_workflow_replay/analysis.md) 复用原题包与答案，修改措辞后独立首交一次。
- [自动构建任务质量核查与三模型试验](../experiments/automatic_business_agent_pilot/analysis.md) 原评分与表示差异诊断分开；每布局仅一次运行。
- [酒店与采购端到端自动构建](../experiments/automatic_business_construction/analysis.md) 两组使用合成政策，难度以已登记规则为界。
- [Office 评分修复与共享预算对照](../experiments/automatic_business_decisions/analysis.md) 已核验跨对象传播，尚无模型难度对照结果。
- [五主题 Office 难度因素对照](../experiments/automatic_business_difficulty_study/analysis.md) 五案例配对试验，错误归因以实际文件和运行记录为限。
- [采购政策步骤与业务定义对照](../experiments/automatic_business_policy_presentation/analysis.md) 每个模型每版各一次，保留原判及业务结果核查。
- [对象关联、分组与排名构建](../experiments/automatic_business_programs/analysis.md) 两题各自生成，尚无控制变量后的难度差异。
- [统一业务对象与依赖图构建](../experiments/automatic_business_unified/analysis.md) 反向路径只有抽样一致性的证据。
- [18 层采购案例三模型实测](../experiments/automatic_business_unified_agent_eval/analysis.md) 单一案例，Word 已公开计算规则。
- [自动生成相似交接背景](../experiments/automatic_shared_scene_pilot/analysis.md) 基于冻结业务图实测自动写作，每个验收案例每版一次。
- [地磅混排纪要逐条累加改写](../experiments/dock_attribution_cumulative/analysis.md) 改写次序固定，观察到的变化以逐版首交和相邻复测为依据。
- [旧地磅纪要的 Office 接入对照](../experiments/dock_office_replay/analysis.md) 旧题回放，每版各一次。
- [财务 F 发布状态标签对照](../experiments/finance_f_header_control/analysis.md) 单一财务案例，每模型每版重复两次。
- [酒店业务升级范围对照](../experiments/gpt62_upgrade_20261123T161601107239Z/analysis.md) 有原始未通过记录，诊断和复核另存。
- [酒店政策路由对照](../experiments/hotel_policy_routing/analysis.md) 有原始未通过记录，诊断和复核另存。
- [独立交接原稿生成验收](../experiments/independent_minutes_pilot/analysis.md) 第三稿通过完整材料核对，删线索后仍欠缺可信的另一候选。
- [Office 两因素交互筛选](../experiments/office_composition_screen/analysis.md) 结论限于已验收的配对及业务输入。
- [Office 候选难度因素筛选](../experiments/office_factor_screen/analysis.md) 每个组合一次，机制判断以可核实的对象差异为限。
- [Office 编号交接对照](../experiments/office_handover_mapping/analysis.md) 结论限于已验收的配对及业务输入。
- [Office 中间汇总表有无对照](../experiments/office_lineage_study/analysis.md) B、C 文件规模匹配，配对结论限于可评分交件。
- [Office 发布状态失分审计](../experiments/office_publication_failure_audit/analysis.md) 现有失分尚未证实清晰标签下的稳定业务错误。
- [夜间双线 A/B 实验](../experiments/overnight_ab_study/analysis.md) 区分冻结原判、诊断探针和范围表述。
- [从业务主题生成的交接归属题](../experiments/procurement_attribution_topic_e2e/analysis.md) 两份混排首交用来件号给纪要分组，格式原分与归属诊断并列；仅三案各测一轮。
- [十道采购题接入构建器后的复测](../experiments/procurement_attribution_office_replay/analysis.md) 从冻结材料进入第 8 步，原先失分的五题用相同的 Word 题包重复测试。
- [十道采购题的纪要归属与填表对照](../experiments/procurement_attribution_ten/analysis.md) 两阶段为可见提交，逐条来源分不证明每句话可唯一复原。
- [会展租金混排纪要十版手工复测](../experiments/rental_attribution_ten_replays/analysis.md) 同一租金案例的十种纪要写法，各版一次首交。
- [租金纪要结构化干扰试验](../experiments/rental_evidence_factory/analysis.md) 纯文本原型，每份正式材料只有一个共同签认选择。
- [租金纪要只测来件归属](../experiments/rental_minutes_attribution/analysis.md) 同一个租金题的两种纪要，分别独立作答三次。
- [租金纪要纯文本十档归属盲测](../experiments/rental_minutes_difficulty/analysis.md) 同一个租金案例的十档手工改写，各档首交三次。
- [相似起因与独立会议纪要对照](../experiments/shared_scene_minutes_pilot/analysis.md) 单一案例由研究者设定共同业务起因。
- [跨文件记录归属 A/B 配对](../experiments/source_attribution_ab/analysis.md) 结论限于当前三对使用明示交接线索的任务。
- [相似纪要归属对照](../experiments/source_attribution_contrast/analysis.md) 每案例四版各一次，结论限于已验收的材料。
- [只重写原始纪要的归属对照](../experiments/source_attribution_stage1_rewrite/analysis.md) 每案例四版各一次，结论限于已验收的材料。
- [SWE-Milestone Navidrome 九轮对照](../experiments/swe_milestone_navidrome/analysis.md) 保留覆盖不完整和测试接口异常的诊断。

<!-- archive-end -->
