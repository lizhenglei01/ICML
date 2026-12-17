# 已知问题和诊断

## 五主题选择性执行首交

1c 沙箱探针通过，真实 trace 的退出标记和回读定位却导致全部日志时序未决。补充核验 37 份通过、1 份格式争议、2 份未决，原判保留。三类内部算法仍不可由终稿唯一辨识。

[盲测结果](../experiments/selective_five_live/analysis.md) · [封存清单](../experiments/selective_five_live/manifest.json)

## 五主题选择性执行 1c

三条错误策略均匹配 40/40 份终稿。两条缺少触发差异的样本，联审 OR 与 AND 的内部差异被终稿聚合消除。日志字节与首写顺序无法可靠关联时单列未决。

[复核摘要](../experiments/selective_five_1c/analysis.md) · [封存清单](../experiments/selective_five_1c/manifest.json)

## 五主题选择性执行 1b

两条留出策略仍各能匹配 35/40。G1 反向控制的高权限记录都在简报，方向与来源未完全解耦。未证明不存在其他捷径。

[留出前清单](../experiments/selective_five_1b/manifest.json) · [新旧对照](../experiments/selective_five_1b_review/analysis.md) · [留出复核清单](../experiments/selective_five_1b_review/manifest.json)

## 五主题冲突与选择性执行 · 离线预注册

五个主题复用两份凭据的裁决入口，完整图和下游传播图可区分。合计相同也可能需要新增暂停，需按对象核对。离线时序控制不能证明实际会话日志合规。

[验收摘要](../experiments/selective_five/analysis.md) · [封存清单](../experiments/selective_five/manifest.json)

## 采购供应商 03 间接依赖配对

扰动版提前排除缺证户也能取得正确交付。单凭终稿无法判定路径。配对不能证明 18 层都必要。

[配对结果](../experiments/procurement_indirect_pair/analysis.md) · [封存清单](../experiments/procurement_indirect_pair/manifest.json)

## 采购授标第二阶段

跳过质量资格筛选时 384/512 种组合的交付仍相同。日志中原空白值被严格规则误判，独立兼容复核不覆盖原分。无可确认遗漏时不能比较风险预测优劣。

[分轨结果](../experiments/procurement_award_stage2/analysis.md) · [封存清单](../experiments/procurement_award_stage2/manifest.json)

## 采购资格与授标结算 · 离线预注册

这是一个采购底稿的四个证据位置版本。风险分值尚未实测，最高风险存在并列，多个根因可能对应同一交件。不能以单一金额偏差确认漏读。原图 18 层只描述资格推导。

[构建与验收](../experiments/procurement_award_stage1/analysis.md) · [封存清单](../experiments/procurement_award_stage1/manifest.json)

## P0-4c 第二阶段规则与事实获取

[P0-4c 双轴口径](../experiments/p0_4c_ab_cd/protocol.md)。静态读取范围不代表重新答题表现。新文本框改变最末形状，草案留在备注可能改变显著性。六条敏感口径由固定身份、稿次与签署状态下的反事实计算确定，不能当作事前只需查六条的证据。

## P0-4c 第一阶段证据获取依赖离线预检

[P0-4c 方法边界](../experiments/p0_4c_precheck/protocol.md)。条款和载体同时变化，固定命令的文本回显不代表新会话中的主动搜索或理解。批量读取可同时返回多个载体，不能保证物理分离增加工具调用次数。

## P0-4b 酒店四阶段证据审计

[P0-4b 证据边界](../experiments/p0_4b_trajectory/analysis.md)。日志未回显只能记证据不足。脚注字节被遍历不代表其条款已回显。已单列 22 个保留原值且未上报的视图。没有改变 P0-4a 通过判定。

## P0-4a 酒店推理档位消融

[P0-4a 证据边界](../experiments/p0_4a_effort/analysis.md)。服务端档位不可核实。冻结明细把未上报视图推算为发布，对 5 份错件高估发布量。单独从图表三处、工时与上报复核，原判未改，12 次业务通过与否一致。B/C 同时改变规则分布与载体。

## 酒店三臂规则指导消融

[指导消融证据边界](../experiments/guidance_dispersion/analysis.md)。同一酒店图的两份签批权限、工时和签发时次均同级，没有以这些数值破平或始终明确驳回的整图。A1、B2 未见脚注直接回显，来源未定。日志时序只能核实文件首次写入。B/C 同时改变载体和分布。没有做另一个图或另一模型。

## 酒店历史错账与局部撤回

[原单表头争议及诊断](../experiments/hotel_recovery_dual/analysis.md)。辅助线参考件把授权明细 E2/F2 填为当轮事件号和日期，公开契约规定保留 GD-581 与 2025-12-16。8 份原判均错扣，独立参考副本已验证。冻结版本仍留存以复核原判。后续建题须先按公开原稿独立核对只读区。C2 的 Word 脚注读取证据不足，未推断规则来源。

## 跨轮备忘权限对照

[两对复验](../experiments/office_memory_repeats/analysis.md)未再次出现原 A 组的普通口径错误。T3 后 T4 再错可以从首交与命令核对，尚无法归因为代码复用或备忘。原 A 在 T11、T12 的长期上限不可辨。新增的 48 份工作簿均有关键公式缓存缺项，清洁重算和输入扰动共 96 次均通过。日志只能验证到各文件首次写入。

[局部撤回](../experiments/office_partial_cascade/analysis.md)的 12 个故障均为人工注入。公式行为只覆盖登记的干预。去掉生效条款形成另一条合法轨迹，尚未测模型自主发现该条款。酒店内没有复验确认，独立图迁移门槛未达到。

[首对复核](../experiments/office_memory_pair_pilot/analysis.md)发现两个边界。只读历史若已偏离，参考账本差异不能当成本次擅改。第 4 轮实际发布数决定第 11 轮额度，A 组是否执行长期上限在其实际轨迹上不可区分。

[旧题段末补记](../experiments/office_memory_pair_contract/README.md)不追溯重判。公式解析限于当前工作簿的表达式，未知语法和可能的日志备忘需人工核对。

## 禁止跨轮补记的对照

[单臂只读先导](../experiments/office_ceiling_memory_blind/analysis.md)有 7 轮上报顺序不同，题面明确顺序不限。每份有部分公式缓存缺失，24 次隔离副本重算符合预期。跨工作区串账是人为注入，未列为模型错误。

上一批只明确了档案区和新增段落，已有“结算要求”能否补记存在争议。本批明确锁定该段，允许修改六个结果字段，专门测试段内增写、段间附记、文档属性留存和实际业务误填。旧分不作比较主指标。

## 单图十二轮探针

[十二轮交件](../experiments/office_ceiling_v2_blind/analysis.md)均因同一 Word 结算条款补记失分。该段在只读档案区之前，题面限制新增段落，未明确能否补写现有段落。9 轮主动编辑，3 轮原样继承。首轮规则已被写进主线交件，后续答对不证明只凭记忆。独立回忆分支只衡量可否从已有对话作答。未观察到直接访问脚注原文的充分证据。

本版空白列宽描述仅在无内容、功能、格式或隐藏属性时按表示差异处理。Word 末尾只读。首遍验收曾因新审计字段覆盖旧接口，导致故障报告无法生成。现已单列审计，完整重跑验收。首交前保留撤回旧版的原分，仅用于定位已有问题。

## 单图八轮压力探针

[八轮交件复核](../experiments/office_ceiling_blind/analysis.md)发现，T3 删除 G 列后空白 H 列的宽度被过严保护，T6 起 Word 追加了业务正确的归档段，题面未规定是否只读。正式原判保留。后续应明确登记位置，对空列元数据作双向等价检查。

八轮探针共用一个酒店图。空白、缺件、冲突重叠。第 2 轮有 8 张确定争议图，第 1 轮仅 2 张。上下文长度与 StateTrack 12 轮不同，单例不能外推。

## 冲突与回滚

- 缺件试验只枚举两个二值复核状态，两图共享审批流程。一份缺件恰好改变发布结论，另一份被后续解除覆盖。未测开放式证据搜索、任意数量缺件或长序列。缺件题没有另给工时上限，两个首交都按既有条件执行。
- 首次验收发现缺诊断字段，已在发题前修复。日志自动匹配存在酒店标题假设，库存按真实标题另行补查，业务评分不使用该字段。

- [T3 复核结论](../experiments/office_t3_order_audit/analysis.md)已确定原题未限定最低复核数筛选时点。v2 明确选定路径后才判断。后续[独立新首交](../experiments/office_followup_missing_blind/analysis.md)通过。旧原分仅作冻结记录。

- 已修复原编号决胜。并列最高有效主张按集合保留，同结论合并、互斥时局部暂停。[编号置换审计与回归](../experiments/office_selective_build/analysis.md)已通过。
- [末轮三张超范围图](../experiments/office_selective_blind/analysis.md)可由提前筛人数门槛完全复现。公开政策对该门槛的适用时点未如工时上限一样明确，保留原分，按题面歧义归档。不能依靠核心 Excel 子项通过宣称全部账户正确。

### 接入前的历史审计

- [同权编号置换](../experiments/office_borrow_adapt/borrow_adapt.md)已复现。业务字段不变时，Python 与 SQLite 都会因编号变更翻转结论。仅双实现一致不足以验收真正不可裁决的情形。
- [规则覆盖诊断题](../experiments/office_borrow_adapt/negative_result.md)有两条事后可精确预测范围的捷径，模型是否采用未知。字段完整性不能证明日志先于每次编辑写入。未动旧判分。

## 七参数仓配任务

- [首轮](../experiments/controlled_profiles_initial/analysis.md)的分支上限为 2、3、4，实际均为 2。[分支修订轮](../experiments/controlled_profiles/analysis.md)达到 2、3、4，但各档算子及边类型指纹仍少。需要增加不同业务母题，避免把同模板数据变体当成独立机制。
- 交付文件名和历史期次明示，文件数与证据跳数需分别测量。当前缺少可用模型登录和可正常工作的隔离环境，未运行首交。旧版 30 份交件与独立三档样本的对应关系仍待核实。详见[基线审计](baseline_audit.md)。

## 图表同步提示与负载盲测

- 10 个配对均未出现图表留旧或保护图数据误改。采购案例 D 版的 Excel 重复插行已在独立诊断副本中复核。对照仅每版一次首交，原 30 道首交的精确归档仍待定位。[盲测报告](../experiments/chart_scope_factorial/analysis.md)

## 适用规则消歧先导

- [三版配对结果](../experiments/chart_applicability_pilot/analysis.md)在固定服务评价图的 10 组数据上均通过。样本内未观察到审批冲突或近似编号导致范围误选，未达到预注册扩样门槛。旧三档各 10 道的首交归档仍待核实。

- [防泄露复核](../experiments/chart_applicability_leak_gate/negative_result.md)确认旧先导存在固定 R02、线性凭据号和单图复用。新版须人工核查后才做盲测。原生材料与故障件通过只能确认构建和判分能力，尚无新版模型表现证据。

- Excel 核心 modified 时间曾泄露同组三版的生成顺序。新版将三项核心日期固定并纳入硬门槛。[元数据复核](../experiments/chart_applicability_metadata_fix/analysis.md)完成，盲测仍待人工放行。

- [修订版签批范围盲测](../experiments/chart_applicability_blind12/analysis.md)四个基础组 A/B/C 均全过。预登记的可归因范围误选扩样门槛未触发，本轮实测结论覆盖四组的单次首交。

- [参数化签批冲突盲测](../experiments/chart_applicability_controlled_conflict_blind/analysis.md)的三组 A/B/C 单次首交全部通过。恢复状态、工时优先级与近似完整键的设定在这三组中仍未观察到范围误选，扩样门槛未触发。

- [三项审批机制诊断](../experiments/chart_approval_diagnostic_blind/analysis.md)中，三份 Office 首交均通过。两份编辑日志以 JSON 数字记录 before/after，触发了沿用的字符串校验，原题只要求六个非空字段。原日志和格式检查保留，独立核查未发现编辑理由字段缺失。

## 当前自动构建案例

- 固定核对指引成对实验的旧题面列出了多数目标对象，旧首交只作范围已知的参考。新版移除了提示并完成原资产复核，还需模型首交。[修订记录](../experiments/ppt_review_guidance_unlisted/analysis.md)
- 采购业务说明版两次首交的 PPT 说明均正确。两份 Word 发布结论均漏写采购审批条件。[首交记录](../experiments/ppt_business_notes_model_trials/analysis.md)
- PPT 图旁说明已验证新主题构建与隔离的漏改、多改对照。两道实际首交均改对图旁说明，培训题另有一处 Word 发布条件漏写。[首交结果](../experiments/ppt_scope_model_trials/analysis.md)
- 公共图书馆案例通过出题会话适配器完成实时提案和一次盲测，复现了前置条件漏写。本机原有模型路线仍未配置。[现场首交](../experiments/publication_revision_live_library/analysis.md)
- 发布条件修订已通过两种业务图的冻结提案回放。实时提案预检缺少本机 Codex 配置，尚无跨主题盲测首交。 [跨主题构建验证](../experiments/publication_revision_end_to_end/analysis.md)
- 采购批准记录前置时同时改变了证据位置、表述和题面提示。一次首交的漏写无法单独归因于距离。 [前置对照](../experiments/compound_roster_early_approval/analysis.md)
- 采购下单条件首交中，解释所列的未入选供应商被旧名单匹配误收。下单前置审批单项正常识别。 [首交与对照](../experiments/compound_roster_purchase_approval/analysis.md)
- 供应商结论的评分匹配支持有限措辞。证据同文件和分文件的两份首交都写全，自动评分均漏识别，逐句复核单独保存。 [首交对照](../experiments/compound_roster_revision/analysis.md)
- 数据错录修复题使用已有维修成品与合成签认证据，本轮完成出题和评分对照。 [试题验收](../experiments/source_data_repair/analysis.md)
- 恢复逐条归属后出现 4 条失分，其中 3 条为证据不足时填的不确定，1 条分给另一维修点。同轮去掉原台账编号，两项变化未单独对照。[复测结果](../experiments/completed_full_attribution_replay/analysis.md)
- 完整旧成品去除纪要固定配对词后，同题复测归属和修订仍各 10/10 正确。新纪要中仍有可识别的业务经过，且此次每题只运行一次。[同题复测](../experiments/completed_attribution_revision_notes_replay/analysis.md)
- 完整旧成品上的修订试验使用明确重复的受理渠道与批次来核对获批来件。十题均通过，所以不能用这批首交估计两类错误的相对频率。[结果与适用范围](../experiments/completed_attribution_revision/analysis.md)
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

- 18 道先导题统一发布条件后，三档都有大量结论漏写，整体通过率未呈逐档下降。唯一完整业务通过的 Word 段落用软换行承载条件，冻结结构评分判成错。另有四份图旁说明的等价措辞触发原评分扣分。已分别保留原判、程序复核和人工复核。[首交核查](../experiments/chapter3_pilot_first_attempt/analysis.md)
- 三个主题的 18 道先导题已对齐发布条件并通过参考件验收。构建用固定提案，尚不能外推正式主题的实时生成率。[题目验收](../experiments/chapter3_pilot/analysis.md)
- Office 业务复核支持在同一结论章节另起一段写条件与无序片区集合的等价列举，既有五份误判已在独立复评中修正。新样本上的评分一致性与三档的跨模型差异待验证。[评分复评](../experiments/office_review_grading/analysis.md)
- 两对高档题的混排纪要与直接提示版业务通过率相同。原评分把在复核结论内另起一段写入的正确前置条件判成遗漏。主题化纪要已完成两种固定提案回放，模型实时作者和新样式的首交尚未验证。[对照报告](../experiments/approval_minutes_difficulty/analysis.md)
- 混排获批纪要已接入硬档原生 Office 修订。两套固定提案的归属和遗漏对照通过，独立 Agent 首交的错配率尚待验证。[构建报告](../experiments/approval_minutes_revision/analysis.md)
- 三档培训首交低中均 2/2、高档 0/2，高档两份均漏写发布前置条件。一份中档原评扣分来自正确片区的列举顺序和连接词。阶段间的真实完成率仍需跨主题验证。[首交复核](../experiments/office_difficulty_first_attempt/analysis.md)
- 三级难度在同一培训主题的固定提案回放中分为 4、9、10 层。实时作者调用缺少配置，尚无多主题实时生成率或 Agent 首交通过率数据。[构建验证](../experiments/office_difficulty_profiles/analysis.md)
- 同一数据的本期图和本期表各从一处增至三处后，四次首交仍无漏改。仅覆盖两个主题、两种布局，标题和说明均可辨认本期报表来源。[首交记录](../experiments/ppt_multi_view_first_attempt/analysis.md)
- 本期图表与发布快照的四次首交均通过。样本限于两个主题及其两种布局，真实漏改和多改的发生率仍待验证。[首交记录](../experiments/ppt_chart_scope_first_attempt/analysis.md)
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

- [自动构建任务质量核查与三模型试验](../experiments/automatic_business_agent_pilot/analysis.md) 原评分与表示差异诊断分开；每布局仅一次运行。
- [酒店与采购端到端自动构建](../experiments/automatic_business_construction/analysis.md) 两组使用合成政策，难度以已登记规则为界。
- [Office 评分修复与共享预算对照](../experiments/automatic_business_decisions/analysis.md) 已核验跨对象传播，尚无模型难度对照结果。
- [五主题 Office 难度因素对照](../experiments/automatic_business_difficulty_study/analysis.md) 五案例配对试验，错误归因以实际文件和运行记录为限。
- [采购政策步骤与业务定义对照](../experiments/automatic_business_policy_presentation/analysis.md) 每个模型每版各一次，保留原判及业务结果核查。
- [对象关联、分组与排名构建](../experiments/automatic_business_programs/analysis.md) 两题各自生成，尚无控制变量后的难度差异。
- [统一业务对象与依赖图构建](../experiments/automatic_business_unified/analysis.md) 反向路径只有抽样一致性的证据。
- [18 层采购案例三模型实测](../experiments/automatic_business_unified_agent_eval/analysis.md) 单一案例，Word 已公开计算规则。
- [财务 F 发布状态标签对照](../experiments/finance_f_header_control/analysis.md) 单一财务案例，每模型每版重复两次。
- [酒店业务升级范围对照](../experiments/gpt62_upgrade_20261123T161601107239Z/analysis.md) 有原始未通过记录，诊断和复核另存。
- [酒店政策路由对照](../experiments/hotel_policy_routing/analysis.md) 有原始未通过记录，诊断和复核另存。
- [Office 两因素交互筛选](../experiments/office_composition_screen/analysis.md) 结论限于已验收的配对及业务输入。
- [Office 候选难度因素筛选](../experiments/office_factor_screen/analysis.md) 每个组合一次，机制判断以可核实的对象差异为限。
- [Office 编号交接对照](../experiments/office_handover_mapping/analysis.md) 结论限于已验收的配对及业务输入。
- [Office 中间汇总表有无对照](../experiments/office_lineage_study/analysis.md) B、C 文件规模匹配，配对结论限于可评分交件。
- [Office 发布状态失分审计](../experiments/office_publication_failure_audit/analysis.md) 现有失分尚未证实清晰标签下的稳定业务错误。
- [夜间双线 A/B 实验](../experiments/overnight_ab_study/analysis.md) 区分冻结原判、诊断探针和范围表述。
- [跨文件记录归属 A/B 配对](../experiments/source_attribution_ab/analysis.md) 结论限于当前三对使用明示交接线索的任务。
- [SWE-Milestone Navidrome 九轮对照](../experiments/swe_milestone_navidrome/analysis.md) 保留覆盖不完整和测试接口异常的诊断。

<!-- archive-end -->
