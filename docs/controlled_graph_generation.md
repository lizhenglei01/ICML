# 可控依赖图生成：实现说明与复现

**基准版本：** `97d4fe9f1dd81b55c089f6834ac648aa61fccf42`（`lizhenglei01/ICML` 的 `main`，2026-12-07）。本次新增模块，不覆盖原有 `unified_office.py` 或其他基线构建器。原有依赖、推理传输、业务算子和 Office 渲染环境继续沿用。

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
- **反事实参数精确控制不在本次修改范围内。** 旧版单源更正搜索及输出/保护项生成仍然适用；未新增必改项、关联干扰项、非关联干扰项数量的联合约束求解，也未新增多源更正数量控制。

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

## 4. 测试与交付状态

在当前受限执行环境中已完成 Python 语法检查，并运行独立测试：

```bash
PYTHONPATH=. python -m pytest -q \
  multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_graph.py
```

结果：**10 passed**。完整仓库和依赖不可在此环境克隆、安装，以下真实集成测试已编写但尚未在原仓库执行：

```bash
python -m pytest -q \
  multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_graph.py \
  multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_program.py
```

**只有集成测试和实际业务构建成功后，才应宣称整个 Office 生成链路通过验证。** 不报告未实际进行的端到端性能提升。

当前 GitHub 连接权限为 `pull=true, push=false`，无法创建或推送远程提交。本补丁基于上述可读取提交的源码接口设计，包含新增源码、测试和本文档；没有覆盖用户已有文件。

在具有仓库写权限的本地检出中，可先检查当前分支，再应用补丁、测试并提交（替换补丁路径）：

```bash
git status --short
git apply --check /path/to/ICML_controlled_graph.patch
git apply /path/to/ICML_controlled_graph.patch
python -m pytest -q \
  multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_graph.py \
  multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_program.py
git add docs/controlled_graph_generation.md multifile_reconstruction/reasoning_graph_mvp/logic_first/controlled_*.py multifile_reconstruction/reasoning_graph_mvp/logic_first/test_controlled_*.py
git commit -m 'Add constrained incremental business dependency graph search'
# 按仓库分支策略审核后再推送；不自动修改默认分支。
git push origin HEAD
```
