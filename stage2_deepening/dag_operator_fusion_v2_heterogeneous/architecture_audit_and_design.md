# 动态算子搜索与组合：既有算法审计及 v2 设计

日期：2026-12-22  
范围：只读审计 `/mnt/docker_disk/tmp/data/ICM2027/`，设计文档写入本 SSD 新目录。没有修改原仓库、运行模型或生成实验资产。

## 审计结论

现有 `multifile_reconstruction/reasoning_graph_mvp/logic_first/` 已有一条由业务定义、目标反向展开、候选正向探索、独立验证、混合数值执行、依赖图编译与搜索、Office 渲染组成的可复用算法链。它提供的是方法与模块，不是可直接拿来当任意行业 XLSX 生成器的完整产品。尤其业务示例与目标接口仍以酒店 RevPAR 为中心，不能把它们包装成 SaaS、制造等行业专属固定骨架。

当前审计环境中没有找到名为 `operator_fusion_dag.py` 的文件（`find /mnt/docker_disk/tmp/data/ICM2027 -type f -name operator_fusion_dag.py` 无结果）。因此对“绕过”部分按待审生成器的可见设计特征（固定表数、固定公式图换行业名）与既有模块能力对照；不能声称已对该脚本逐行审计。实现阶段应先把待审脚本及其版本/哈希补入证据清单。

## 既有 11 步算法模块审计

| 步骤 | 现成模块与证据 | 可复用能力 | 固定模板风险 / 缺口 |
|---|---|---|---|
| 1. 业务主题/定义登记 | `business_definitions.py`：`spec`、概念规范化与单位映射；`business_author.py` 有提案入口 | 指标定义、单位、来源和双语语义元数据形状 | 定义集及叙述仍是示例域；需改为领域无关 schema 与可插拔业务规则库 |
| 2. 基础量与边界 | `business_data.py`、`business_forward.py`：`base_profile`、输入校验 | 基础量剥离、候选输入约束和轮次记录 | 现有 profile/示例领域取值需要从请求载荷输入，不能写入生成器默认行业模板 |
| 3. 目标规格化 | `business_goal.py`：`goal_quantity`、`backward_request`、`run_backward` | 把目标转成待展开的 derived quantity；可定义目标数量与期望路径 | 默认目标是 RevPAR。目标解析、单位/口径及目标条件要一般化；缺少“业务主题 + 业务目标”统一入口 |
| 4. 目标反向搜索依赖 | `business_goal.py`：`closed_plans`、`paths` 及 `run_backward`；逐层请求目标前驱 | 从目标向基础量找多条候选计算路径、限制循环并保留路径证据 | 搜索提案当前调用 `business_author`（模型路径）；本任务需提供纯离线搜索策略，不能暗中调用模型 |
| 5. 正向候选扩展 | `business_forward.py`：`forward_request`、`inspect_candidate`、`explore` | 从基础量逐轮合成新指标，检查候选合法性及依赖闭包 | 现有 `explore` 通过 `call_business` 生成候选；需将候选产生器拆成确定性规则搜索与可选外部作者，并在本任务禁用后者 |
| 6. 公式/单位验证 | `business_verify.py`（`verify`、`project_verified` 等，由 `business_goal.py`/`business_hybrid.py` 调用）；`business_audit.py` | 公式 AST、单位一致性、代数简化、依赖必要性和边界控制的验证思路 | 需扩充到 Excel 公式编译器、引用闭包、政策例外和周期维度校验；静态公式合法不等于 LO 无错误 |
| 7. 算子融合 | `business_hybrid.py`：将经验证的指标公式编译到 engine；`program_operators.py`：带 schema 的关系算子及 `compile_operator` | 编译树表达式、类型/模式检查、组合算子接口 | 未提供财务模型的动态节点布局、跨 sheet 引用绑定、周期对齐/缺失周期语义与统一融合调度；不得用四套行业 DAG 代替融合算法 |
| 8. 可执行依赖图 DAG | `program_graph.py`：`compile_program`、`evaluate`、`sample`、`search_revision`；`scenario_graph.py`/`engine.py` 提供图与计算基础 | DAG schema 编译、拓扑排序/循环错误检查、执行和扰动搜索 | relational program graph 与单元格财务 DAG 的节点语义不同；可复用拓扑算法/验证思路，需新建 cell-level 财务节点适配层 |
| 9. 反事实事件搜索 | `program_graph.py:search_revision`、`business_audit.py` 的边界/必要性检查；业务 goal 路径枚举 | 候选扰动、可执行性、目标变化和必要性检查的算法范式 | 与 XLSX 上游 XML 写入、重算缓存读回、formula identity/partial hardcode/dormant branch 机制不等价；需实现并独立验证注入器接口 |
| 10. 非规整原生 Office 渲染 | `hotel_office.py:render_original`，使用 `worldloom.render.xlsx`；`business_view.py:render_hybrid` | 原生可编辑 Office 渲染、版式生成及显示值约束 | `hotel_office.py` 是酒店内容布局；复用其 renderer 适配层与校验，不复用酒店固定单元格拓扑。需动态 sheet/区块/行列映射及 Excel 公式写入 |
| 11. 导出、回读与验收 | `hotel_office.py` 有地址/文件读回验证；`render.py:audit_public`；`business_run.py` 汇总报告 | 读回审计、工件映射、结果汇总的模式 | 缺少统一 `dag_manifest.json` 跨主题契约、独立 LibreOffice profile 重算、OOXML 公式错误扫描，以及新主题冻结生成器验收 |

### 与固定骨架方案的差异

若一个生成器只把 4 个行业名映射到 4 份预先写好的表/公式清单，算法仍是模板选择器。它没有执行目标反向搜索、正向算子组合、DAG 动态拓扑/分区和布局求解。该做法还会让新行业泛化验收成为不可能。v2 因此不得包含按行业返回完整工作表清单、公式图、地址或周期表的分支；行业名只可用于规则检索/语义词典/用户标题，不能决定固定拓扑。

## v2 目标架构（实施前设计）

### 纯离线输入/输出

入口输入为 `(business_topic, business_goal)`，另接受可选的基础事实、单位、周期范围、货币/政策参数和随机种子。生成流程无模型依赖：缺少外部语义服务时由注册业务词典 + 可组合规则库处理；未知主题则从输入文本抽取概念/关系候选，再用类型、单位、守恒/边界与可达性约束筛选，未能确认的假设进入 manifest 并可拒绝生成，而不是伪造专业知识。输出为 `.xlsx` 与统一 `dag_manifest.json`。

### 算子与搜索层

1. **领域无关算子注册表**：每个 operator 声明 `id/version`、输入/输出概念类型、单位变换、周期变换、参数域、表达式合成函数、可逆/可展开规则、局部渲染要求、允许例外类型和校验器。基础算子包括加减、乘除、比率/增长、期初期末滚动、分配、阶梯/分段、队列成熟、折旧、债务摊还、现金转换等；它们是可组装原语，不是行业流程。
2. **目标编译器**：把业务目标解析为 typed goal constraints（目标指标、方向/阈值/期间/情景）；先运行反向搜索找可达的输入到目标子图，再运行正向扩展填补可计算中间量。候选边由算子规则 + 业务规则库生成；公式按目标与边界约束组合，不通过行业到模板映射生成。
3. **动态搜索与打分**：带类型/单位/时间维的 beam/A* 搜索，状态包含指标集、DAG 边集、成本/证据、周期覆盖和已用算子；剪枝循环、无源派生、维度不匹配、重复等价表达式及无关支路。目标权重可改变子图：如同一主题的流动性压力目标与估值目标应选择不同上游量、算子与依赖边。
4. **DAG 物化**：稳定节点 ID；节点类型为 input/operator/metric/policy/exception，边记录参数及依赖；topological sort 后验证无环、目标可达、依赖闭包和全部公式输入有定义。节点到 sheet/区块的分区以依赖社群、期间粒度、读者语义、跨 sheet 比例与最大区块规模作代价优化，允许每次目标造成不同 sheet 数与拓扑。
5. **公式编译与布局**：DAG 节点映射到动态生成的 sheet/block/row/column address。周期向量按节点粒度（年、季、月、建设/运营阶段等）传播；跨周期按明确规则 roll-up/align，历史输入列与预测公式列由数据属性生成。布局求解器安排合并标题、空行、命名区块、格式和非对称区块；renderer 只服从布局 IR 与地址映射，不持有行业骨架。
6. **合法例外注入**：由与主题无关的 exception operator 选择支持的节点，生成带政策/口径/期间说明的公式差异（例如税制、会计确认、合同阈值）。manifest 记录坐标、公式、原因、政策来源/版本和预期扰动。例外是局部节点属性，不能通过行业分支把固定位置写入模板。
7. **原生工作簿与 manifest**：Excel 写入器消费 `WorkbookIR`。统一 manifest 至少包含 `schema_version, mode, topic, goal, seed, operators, nodes, edges, sheets, periods, formula_cells, exceptions, injection_targets, assumptions, provenance`；每个 formula cell 包含 sheet/cell/formula、node_id、upstream_refs、period、expected type。template 与 heterogeneous 两种模式共享同一 schema；template 只作为显式固定骨架消融实现，不能污染 heterogeneous 路径。
8. **验收/扰动**：同一个通用注入器只读 manifest，不读取行业名。formula_identity 对照数字常数、常数公式、依赖上游乘零伪装；partial_hardcode 把局部公式参数写死；dormant_branch 改变公开政策阈值两侧输入。对原件及每个反事实副本采用独立 LibreOffice `-env:UserInstallation` 重算，解析 OOXML 中公式、缓存值、错误类型及扰动方向。生成器先拒绝不合格拓扑，再导出报告。

### 两种 CLI 模式

`hetero_dag_v2.py --mode {template,heterogeneous}`，默认 `heterogeneous`。`heterogeneous` 按目标搜索和规则算子组合生成动态图；不得硬编码行业结构。`template` 为对照基线，单独共享一套模板形状，仅将语义标签/参数替换成输入主题，复用同一 `dag_manifest.json` 接口和通用注入器。两模式分别有独立标记和来源记录。模板消融结果用于对照，不可计入 heterogeneous 泛化成功。

## 两道硬验收标准

1. **同主题、不同目标必须改变拓扑。** 固定 generator 版本、主题、基础事实、seed，仅更换目标（至少一个收益/估值目标与一个现金/风险目标）。比较 cell-level 依赖图的规范化边集合及 sheet 分区：两者必须不同，且差异可追溯到目标反向搜索路径，不接受只换标签/公式常数。保存输入、DAG hash、边集差异和目标可达性证据。
2. **冻结后新主题泛化。** 在冻结 generator commit/hash 后，再选择代码/词典/fixture 中未出现的新业务主题，直接输入其主题及目标。不得新增行业代码、模板、规则特例或手工 sheet map。验收要求：生成企业级 XLSX、非规整外壳、带政策注释的合法例外；独立 LO profile 重算并检查 OOXML 为 0 公式错误；统一注入器的三类反事实扰动均按预期传播并通过。将新主题冻结前 grep 命中与生成日志纳入证据，避免把预置 fixture 冒充未知主题。

### 建议的额外结构门槛

四个初始主题只用于验证而非代码分支：sheet 数两两不同；公式计数两两不同；相对 R1C1 公式模板集合 pairwise Jaccard `<0.35`；合法例外坐标集合互不相交；每份不少于 600 个动态公式且跨表引用占比至少 15%。模板模式报告其 Jaccard 作为预期相似的消融参照，不执行异构阈值。公式统计和模板归一化实现必须固定版本并写入报告，防止通过坐标/标签噪声人为降低相似度。

## 阶段边界与下一步

本次只交付审计/设计文档，未实现生成器、未跑 LibreOffice、未声称达成任何公式或拓扑门槛。后续实施应先让审阅者确认设计，再按“可复用通用模块适配 → 离线规则搜索原型 → 新主题冻结测试 → 注入与 OOXML 验证”逐阶段推进。原仓库仍只读。
