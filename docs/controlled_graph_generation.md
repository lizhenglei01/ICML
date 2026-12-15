# 可控依赖图生成：实现说明与复现

**首版搜索器的基准版本**  `97d4fe9f1dd81b55c089f6834ac648aa61fccf42`（`lizhenglei01/ICML` 的 `main`，2026-12-07）。本说明第 1–3 节介绍原有搜索器，第 4 节介绍在 5377c38 基础上新增的七参数模式。保留原有 `unified_office.py` 或其他基线构建器。原有依赖、推理传输、业务算子和 Office 渲染环境继续沿用。

## 1. 算法范围

本次实现的是研究二第一部分的一个**有限候选空间、目标导向的约束搜索生成器**。模型提供业务事实 schema、目标和具有相同业务含义的局部算子候选（可以为同一语义节点提供多个算子及输入绑定）；程序选择主链、局部规则和依赖边，而不是接受模型已经选定的整张图。

生成流程：

1. 读取业务目标及结构配置，通过既有 `propose_unified('observations', ...)` 生成源事实 schema，通过新 `propose_inventory` 生成局部语义规则候选池。
2. 从最终名单或报告节点反向搜索，选择恰好 D 个计算节点的源事实到目标路径，作为主链；其余输入暂列待补全。
3. 选择待补全的输入或报告节点，按业务功能、算子、具体实例三级组织候选；每次绑定一个候选节点及其输入，检查环、节点数下界、计算深度下界、入度、出度和辅助分支深度。对尚未绑定的上游输入检查可能的输出类型；字段、单位和键域在上游 schema 可用后调用现有 `compile_operator` 验证。非法扩展立即剪枝，局部死路回溯。
4. 对合法扩展分别模拟 K 次完整补全。未完成或未通过终态验收的轨迹奖励为 0。合规图的奖励为 `exp(lambda_s*Q_s + lambda_e*Q_e + lambda_d*Q_d)`；依据平均奖励加 epsilon 后归一化采样，保留探索机会，并在失败时回溯其他合法候选。
5. 完整图必须满足 D、N 等目标以及现有 `partial`、`finalize` 的业务约束；对同一批源数据样本调用现有正向计算器和独立 SQLite 路径，结果不一致即拒绝。执行阶段仍沿用原有正反向推导验证、单源事实更正搜索、证据布局、Office 资产和评分规则的生成与验收。

### 结构控制口径

| 参数 | 含义 | 约束 |
|---|---|---|
| `--depth D` | 源事实层为 0，计算节点（包括计算型报告，不含文件展示对象和 `policy_gate`）的最长路径深度 | 精确等于 D |
| `--nodes N` | 核心可执行计算节点数 | 精确等于 N；沿用原编译器 36 个节点上限 |
| `--max-in W_in` | 计算节点显式数据输入数量（包括源事实输入） | 上限 |
| `--max-out W_out` | 计算节点直接连接的下游计算节点数，包括主链延伸方向 | 上限；源事实出度不计 |
| `--branch-depth D_b` | 任意依赖路径上连续位于选定主链之外的计算节点最大数量 | 默认上限；加 `--exact-branch-depth` 则要求精确相等 |

主链有多个等长解时，搜索选定其中一条作为主链。该度量不等于材料布置后 Agent 的最小证据推导深度，后者继续由原有证据布局模块单独报告。

### 奖励口径和限制

- Q_s：候选规则作者给出的业务语义启发式评分的均值（不是校准的置信度，也不保证候选语义等价）；类型与实际业务结构另由确定性编译器验收。
- Q_e：同一批采样世界中成功执行并与独立参考一致的比例；默认至少 4/8 个世界有效，一旦发现已执行世界复算不一致即拒绝。有限采样不是全域等价证明。
- Q_d：与历史接受图的算子、入度和算子间边类型多重集指纹的最小 Jaccard 距离；没有历史图时取 0。不等价于图编辑距离或语义多样性。
- epsilon > 0；K=0 表示关闭前瞻奖励（结构约束保留）。全局候选检查预算覆盖主链与所有前瞻模拟。无解或预算耗尽显式报错，不输出未验收图。部分约束只在输入绑定后可完整检查。
- 搜索范围为作者提供的有限候选池，不能保证任意结构配置必然可解。本版没有直接训练 GFlowNet，也未复制第三方仓库源码。主链初始化采用有界的随机回溯，前瞻奖励用于后续局部扩展。候选池的覆盖度和语义质量仍须实证评估。
- 单源更正和旧版保护项布局适用于未指定任务配置的入口。七参数模式增加两类干扰产物和本期图表组数的联合验收，仍限定单笔更正。

## 2. 模块与运行

新增模块均位于 `multifile_reconstruction/reasoning_graph_mvp/logic_first/`：

- `controlled_graph.py`：无第三方依赖的搜索核心、结构度量、剪枝、前瞻采样与回溯。
- `controlled_program.py`：连接现有业务算子注册表、编译器、参考复算和奖励计算。
- `controlled_office.py`：新端到端构建入口，旧有生成器保持不变。
- `controlled_search_eval.py`：冻结候选池下奖励引导 / 无奖励配对消融。
- `test_controlled_graph.py`、`test_controlled_program.py`：独立搜索测试与真实仓库接口集成测试。

从仓库根目录执行（需原项目的运行环境及模型调用配置）：

```bash
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_office \
  --topic '仓配补发' --goal '根据业务规则更新补发名单和统计' --level 1 \
  --depth 4 --nodes 6 --max-in 2 --max-out 2 --branch-depth 2 \
  --rollouts 3 --max-checks 20000 --seed 8128 \
  --out artifacts/controlled_graph_demo
```

上例仅为参数调用示例，不是已实测通过的任务配置。不同业务主题和局部候选池可能无法满足该配置。程序会记录失败原因，不会自动放宽参数。`--level` 仍受原有业务层级的算子路径约束。

接受任务后，`summary.json` 记录实际结构参数、主链、搜索诊断和验收结果；`proposals/attempt_XX/` 记录候选池、选定程序及失败信息；`case/private/controlled_search.json` 包含私有搜索元数据，不应提供给 Agent。

指定已验收图指纹的 JSON 列表 `--history history.json` 可启用跨图结构多样性奖励。列表元素可取自已接受任务 `summary.json` 的 `fingerprint` 字段。`--reuse` 用于原始请求和候选池均已归档的同参数回放。

## 3. 公平消融实验

从一个生成尝试的 `observations/proposal.json` 和 `inventory/proposal.json` 提取冻结输入：

```bash
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.controlled_search_eval \
  --observations PATH/observations/proposal.json \
  --inventory PATH/inventory/proposal.json --level 1 \
  --depth 4 --nodes 6 --max-in 2 --max-out 2 --branch-depth 2 \
  --rollouts 3 --max-checks 20000 --seeds 11 22 33 44 55 \
  --out artifacts/controlled_ablation.json
```

配对比较共用业务事实 schema、候选池、结构参数、随机种子及参考验证数据，记录有效生成率、候选检查次数、终态检查次数、回溯次数、搜索耗时及成功图奖励。这仅评价冻结候选池内的搜索贡献，不包含模型提案阶段或 Office 渲染开销。进一步比较新旧端到端构建器时，还应分别记录模型调用量、token 成本、整题生成成本、结构参数达成率以及真实任务质量。不得将该消融中成功图的均值解释为所有尝试的无条件平均性能。

## 4. 七参数生成和验收

| 档位 | 深度 D | 节点 N | 最大出度上限 W | 关联干扰 | 非关联干扰 | 本期必改图表组 | 最少必需文件 |
|---|---:|---:|---:|---:|---:|---:|---:|
| low | 4 | 6 | 2 | 1 | 1 | 2 | 3 |
| medium | 7 | 12 | 3 | 2 | 2 | 5 | 5 |
| high | 11 | 22 | 4 | 3 | 4 | 8 | 8 |

在仓库根目录可离线复现仓配案例。批次输出目录必须为新目录。下方三个命令分别构建一题、构建三档各 20 题、检查一题的隔离环境。最后一步要求本地有可用的模型通道及隔离运行环境。

```bash
P=multifile_reconstruction.reasoning_graph_mvp.logic_first
python3 -m "$P.controlled_office" --tier high --seed 8128 --attempts 1 --out artifacts/seven_demo
python3 -m "$P.controlled_profile_suite" --out artifacts/seven_suite --workers 4 --per-tier 20 --first-seed 8128
python3 automatic_business_eval.py --source artifacts/seven_suite --route gpt62 --task low_8128 --workers 1 --preflight-only --out artifacts/seven_check
```

- `--tier` 选取预设档位。自定义时一起指定 `--depth --nodes --max-out --n-c --n-u --chart-groups --minimum-files`。W 是上限，其余六项按目标值验收。可另行设置入度及辅助分支深度。缺少合规候选时拒收并记录原因。
- 仅提供档位或七个参数时，`controlled_profiles.py` 用有限的仓配规则族生成候选池，仍经过原有编译、前瞻、独立复算与更正验证。离线模式不覆盖任意业务主题或图形。加上 `--topic --goal --level` 可启用模型提案模式，尝试补充能影响业务输出的候选规则。模型路线尚未完成本轮在线验证。
- `controlled_products.py` 按单笔更正的实际可达性及语义变化筛选关联保留项，另建独立历史分支。选择发生变化的本期图表组。图表组和发生变化的数据点分别计量。
- `controlled_evidence.py` 布置事实列与规则，枚举公开文件子集并检验字段变化能否影响目标。最少文件数依据登记的证据和计算规则测量，仍需用盲测排查自然语言线索和等价捷径。文件数不能替代证据跳数。
- `controlled_render.py` 和 `controlled_native.py` 渲染后回读原生对象，核对私有参考、保护对象及故障对照。单题的 `case/private/acceptance.json` 提供七项请求和实测值。仅允许答题智能体访问公开材料，参考答案和私有证据不得放入答题环境。

批次目录含 `plan.json`、`rows.json`、`summary.json` 及逐题冻结哈希。构建程序不调用答题智能体。预检通过后，可用独立输出目录首交，示例为一条模型路线。

```bash
python3 automatic_business_eval.py --source artifacts/seven_suite --route gpt62 --shuffle-seed 8128 --workers 1 --out artifacts/seven_first
```

评测前重验批次完整性与文件哈希。按路线拆分的 `tier_scores.json` 单列可评分数和未评分数，空分母记为 null。预检、未运行和基础设施异常不能计作模型失败。下一轮同题对照设计见[基线审计与先导计划](baseline_audit.md)。

## 5. 回归测试

使用 Bash 运行本轮覆盖的单元测试与集成测试。

```bash
L=multifile_reconstruction/reasoning_graph_mvp/logic_first
python3 -m pytest -q test_automatic_business_eval.py "$L"/test_{controlled_graph,controlled_program,unified_program,hotel_agent,hotel_visibility,program_operators,controlled_profiles}.py
```
