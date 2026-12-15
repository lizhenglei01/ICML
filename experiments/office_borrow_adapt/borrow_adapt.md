# 从签批链转向冲突裁决和跨轮回滚

## 这一步能决定什么

建议先改判分底层的两条约束。**第一，同权的相反决定不能靠编号决胜。第二，撤回一笔更正时，必须能区分它的影响和仍有效的其他业务。** 前者决定何时应该暂停，后者决定撤回时应保留什么。两者均可沿用原生文件读回和独立 SQL 复核。

本轮只做借鉴审计。核验 9 项工作，其中 8 个仓库固定到提交，1 项只核论文，5 个项目做了局部离线检查。未安装新的运行依赖，未使用上游模型服务、源数据出题或上游评审模型。尚无这两个新机制的任务或首交。仓库基准为 [882f2af](https://github.com/lizhenglei01/ICML/commit/882f2af00c23d8178f5a5817f3921e418b6183b1)。

## 一个已复现的接入风险

在内存中给现有解析器两份权限、预计工时、签发时次相同且适用范围相反的记录。只替换第一份的无业务含义编号，其他事实不动。

| 第一份编号 | 第二份编号 | Python 是否更新 | SQLite 是否更新 |
|---|---|---|---|
| LR-1 | LR-2 | 否 | 否 |
| LR-3 | LR-2 | 是 | 是 |

两条路径在两次运行中都一致，却都依赖编号。原因在 [Python 候选元组和最大值](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/multifile_reconstruction/reasoning_graph_mvp/logic_first/approval_conflict.py#L114-L126) 与 [SQL 窗口排序](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/multifile_reconstruction/reasoning_graph_mvp/logic_first/approval_conflict.py#L154-L174)。两方都在业务键并列后使用标识符打破平局。更早的 [另一版解析器](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/multifile_reconstruction/reasoning_graph_mvp/logic_first/approval_scope_v2.py#L123-L132) 直接要求优先级唯一。两种实现都不能原样承担同权矛盾的裁决。本例是接口单元检查，未更改历史输入，不能据此给旧题扣分。

接入时应保留所有并列的最高适用主张。相同结论可以合并证据，结论互斥且没有授权裁决时只暂停相关项。Python 和 SQL 都要输出行为、胜出依据或阻塞依据。还需独立检查编号置换、行序置换和同一时刻的相反变更，不能只比更新集合。

## A 线采用哪些方法

| 核验来源与权利边界 | 实际可运行范围 | 借来解决的具体问题 | 不迁移的部分 |
|---|---|---|---|
| [MMEnterprise-Bench 论文](https://arxiv.org/abs/2610.27911)及[发布说明](https://github.com/mlvlab/MMEnterprise-Bench/blob/142a3ca27be0ec99fc41284aca6abc512c78e3d8/README.md#L46-L53)。[代码 MIT，模拟记录和标注 CC BY 4.0，嵌入图像保留原权利](https://github.com/mlvlab/MMEnterprise-Bench/blob/142a3ca27be0ec99fc41284aca6abc512c78e3d8/README.md#L92-L94) | 该提交的 22 个路径中无发布的生成器及评测工具。读论文、说明和项目页，未复跑榜单 | 区分跨来源和跨时间矛盾。Word 中 LR 的决定与 Excel 中同一 JC、线路、期间的 PV 核定值可能冲突。另查 TX/HX 是否让旧决定失效。最后看 PPT 三处实际用了哪个状态 | 不把论文中的“无法回答”全等同于同权冲突。该文的三大任务为证据推理、冲突裁决、不可回答，不能把下行的四分法归给它 |
| [Evalogy 的四类定义](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/src/evalogy/models.py#L38-L57)、[材料与依据映射](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/src/evalogy/compiler.py#L46-L54)和[评分](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/src/evalogy/evals/scoring.py#L138-L195)。[代码 Apache-2.0](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/LICENSE)，[合成数据 CC BY 4.0](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/LICENSE-DATA.md) | 运行了[离线汇总函数](https://github.com/rinaldofesta/evalogy/blob/ea0fc1ac83324637a880d62c88c8b8392128884b/src/evalogy/report/aggregate.py#L15-L38)，未启动 MCP、Inspect 或模型 | 每个业务字段先分为一致、可裁决、同权冲突、证据缺失。对同权项核保留、报告和条件分支，对有解的其他项核发布。保存 LR 与 PV 的具体来源 | 不把正确拒绝扩大到整题。不把打开文件当成理解依据。首交仅报告一次，不能用它估计多次一致性 |
| [ConflictScore 论文](https://arxiv.org/abs/2606.26437)、[逐项校准](https://github.com/microsoft/ConflictScore/blob/a8868e5cd98bff81935a1766b54a02ad3eab9e8f/src/eval_with_conflict_score/eval_all_calibration.py#L146-L166)和[离线统计](https://github.com/microsoft/ConflictScore/blob/a8868e5cd98bff81935a1766b54a02ad3eab9e8f/src/eval_with_conflict_score/calculate_scores.py#L227-L287)。[仓库 MIT](https://github.com/microsoft/ConflictScore/blob/a8868e5cd98bff81935a1766b54a02ad3eab9e8f/LICENSE)，外部数据集授权另核 | 只跑混淆矩阵。未执行模型判读、下载外部数据或复现论文实验 | 把每条 LR/PV 主张对同一业务断言的关系分为支持、反对、无关。先核完整键和适用期，再判定两条可同时适用的主张能否同真 | 校准脚本在只有反对、没有支持时也可能标 Yes。单边反对不足以计作一组真冲突。不引入模型评分 |
| [ConInstruct 论文](https://arxiv.org/abs/2511.14342)和[响应分类说明](https://github.com/NLPCode/ConInstruct/blob/aef16186c884b1f86b8c93638e281e57859cf16a/prompts/conflict_resolution_behavior_evaluation.txt)。[固定目录树](https://github.com/NLPCode/ConInstruct/tree/aef16186c884b1f86b8c93638e281e57859cf16a)未核到显式代码许可 | 只核方法和说明，未执行或移植源码、语料、提示词 | 从交件区分未说明就选边、指出矛盾并请求澄清、引权威完成裁决、证据不足。将说明与 Excel 和 PPT 三处是否实际更新交叉核对 | 用户指令保持自洽。矛盾出现在业务证据中，不靠互斥指令制造歧义。没有说明又不能判因时保留未知 |

**离线探针。** Evalogy 两个探针各两次，一项两次都过，一项一过一错，平均通过率为 0.75，两次都过的比例为 0.5。只输入一条通过记录时该聚合器也返回全过，因此将来必须先核齐预注册的 k 条独立有效结果，再计算 pass^k。ConflictScore 用真阳、真阴、假阳、假阴各一条，四个计数都为 1。这些数字只检验汇总函数。

## B 线采用哪些方法

| 核验来源与权利边界 | 实际可运行范围 | 借来解决的具体问题 | 不迁移的部分 |
|---|---|---|---|
| [DocOps 论文](https://arxiv.org/abs/2607.19865)、[跨文件验收示例](https://github.com/icip-cas/DocOps/blob/ccf7a751bc5c8a69c1cdd0400125d53455b33be3/tasks/docops_v2_l4_058_ppt_xlsx_qbr_readout_and_action_register/tests/test_outputs.py#L417)和[仓库 Apache-2.0](https://github.com/icip-cas/DocOps/blob/ccf7a751bc5c8a69c1cdd0400125d53455b33be3/LICENSE)。第三方材料须另核 | 已运行[包验证程序](https://github.com/icip-cas/DocOps/blob/ccf7a751bc5c8a69c1cdd0400125d53455b33be3/scripts/verify_package.py)，210 个任务目录通过，L1–L4 依次为 50、40、60、60。未启动容器或做 210 次答题 | 由对象键跨文件核同一业务行为。区分跨轮残留、只同步表面、破坏结构。每轮分别读 Excel 原位、中间值、图表缓存、内嵌工作簿、配套表 | 三个分类只描述可观察现象。仅凭漏改一张图不能推出发生记忆崩溃 |
| [StagedWorkspace 论文](https://arxiv.org/abs/2608.18050)及[附录](https://arxiv.org/html/2608.18050v1)。未核到可固定的官方实现或代码许可 | 仅核论文和版本化视图方法，未运行系统 | 绑定每轮输入、上轮实际首交、解析结果和复核差异。每个派生视图必须来自本轮原件的内容哈希，防止缓存跨轮串用 | 文件哈希用于绑定版本。相同业务值可以来自不同字节的合法文件，禁止拿参考件的字节哈希判对错 |
| [StateTrack 论文](https://arxiv.org/abs/2610.31314)、[复算入口](https://github.com/xzzvsxd/StateTrack/blob/e24c6379e825d99e07065cdc25bacf011e884813/tools/reproduce_reported_metrics.py#L13-L23)、[逐行聚合](https://github.com/xzzvsxd/StateTrack/blob/e24c6379e825d99e07065cdc25bacf011e884813/scripts/paper1_state_collapse/benchmark_cli.py#L32)。[MIT 代码，原创场景 CC BY 4.0，缓存输出适用提供者条件](https://github.com/xzzvsxd/StateTrack/blob/e24c6379e825d99e07065cdc25bacf011e884813/LICENSE_DATA_AND_CODE.txt) | 离线复算发布缓存的 175 行核心记录，聚合与缓存相等。所用 10 个文件与上游校验表一致 | 将“理由中写明 TX 已撤回”和“相关 PV、余额与三处图表实际不再沿用它”分别记录。能指出二者不一致，但不推断内部记忆 | 不另开回忆会话，不把引用等同于使用。只重建了公开缓存统计，未重新调用论文模型 |
| [StateBench 评测说明](https://github.com/Parslee-ai/statebench/blob/fe9207a16d72464eb46d3c6ebddbd962d8c6fb9b/docs/EVALUATION.md#L25-L40)及[实际分轨统计](https://github.com/Parslee-ai/statebench/blob/fe9207a16d72464eb46d3c6ebddbd962d8c6fb9b/src/statebench/evaluation/metrics.py#L168-L241)。[仓库 MIT](https://github.com/Parslee-ai/statebench/blob/fe9207a16d72464eb46d3c6ebddbd962d8c6fb9b/LICENSE) | 本地运行统计函数。失效轨两次有一次旧事实复活，在保留轨三次有一次误停，分别得到 1/2 与 1/3 | 分别检查退役 LR 是否再次作用于本期，以及其他仍有效的 LR 是否被误撤。按生效事件键识别，新授权同值、历史归档中保留旧值都不算复活 | 说明以含禁止项的查询为分母，代码按轨道全部查询汇总。Office 单独登记有失效风险和有保留义务的对象轮次，分母不得混用 |
| [AutoDW 论文](https://arxiv.org/abs/2512.04445)及[仓库说明](https://github.com/YJett/AutoDW/blob/9bff9f4bf2c8a7059baacf1d9b553905b87cb0a3/README.md)。[当前仓库 MIT](https://github.com/YJett/AutoDW/blob/9bff9f4bf2c8a7059baacf1d9b553905b87cb0a3/LICENSE)，未发布实现的条款未知 | 该提交只有许可证和说明，未核到可运行的编排器或 DWBench 验收程序 | 参考逐步检查与回退的思想。根据 TX 和 HX 识别应撤影响，核对更正前、撤回后、再生效时的业务状态 | 论文的参数或操作回滚用于修复执行流程。业务上的撤回受版本和权限约束，不能把整份文件退回旧版，更不能自动修复被测首交 |

**StateTrack 文本差异。** 输出前 31 行与上游保存的报告相同，脚本另有 8 行校准段落。不能宣称整份文本逐字节复现。五项检查均未运行完整上游基准。许可信息记录所读仓库的声明，不给新代码、第三方文件、数据或模型输出推定授权。

## 接入顺序与边界

| 位置 | 现有能力 | 下阶段先补的检查 |
|---|---|---|
| [审批回放与 SQL](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/multifile_reconstruction/reasoning_graph_mvp/logic_first/approval_conflict.py#L78) | PPT 视图接入 JC 与线路，Word 的 LR 提供签批，TX 操作须经 HX 复核，Excel 由 FL 与线路找到 PV，套用期间、口径与阈值 | 这些是语义角色，旧分支也用 JL/FH 表示操作和复核。按字段映射，不用编号前缀推断效力。两条复核路径都须保留并列与无证据状态 |
| [原生读回](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/chart_applicability_review.py#L51-L123) | 逐图比较图表缓存、内嵌工作簿、配套表，分别标记全旧、部分同步与保护误改 | 加读中间状态、可核查阻塞说明和条件分支。只看到三处留旧时，无法排除同步未执行，不能直接归因于错选权威 |
| [首交快照](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/chart_applicability_blind_run.py#L83-L118) | 归档原件、文件哈希和原始评分 | 下轮沿用上轮实际交件。事件增量与首交分开绑定。真值随授权事实独立回放，不能用参考件覆盖实际起点 |
| [既有诊断脚本](https://github.com/lizhenglei01/ICML/blob/882f2af00c23d8178f5a5817f3921e418b6183b1/chart_approval_diagnostic_logic.py#L50-L68) | 可回放规则覆盖、发布路径和中间状态 | 旧覆盖题存在两条事后捷径。新材料要检查单字段、编号重排、证据删除、相反优先级及同值异来源，未通过不得冻结 |

建议先做 A 的“同权冲突时只暂停受影响项”，再做 B 的“撤回时精确保留其余有效项”。共同验收问题是能否保持已经正确的部分，同时处理眼前的变化。一个底稿上两次错误仍只有一个独立基础任务。

### 复核入口

- [旧结果和限制](negative_result.md) · [新机制验收草案](next_protocol.md) · [源文件指纹与离线测试摘要](source_audit.json) · [只读存档检查](test_summary.json)
- 外部项目路径固定在本次读取的提交。五项离线检查只使用本地源码、上游允许读取的缓存及小型统计输入，未将上游实现、模型输出或项目资产复制入仓库。
