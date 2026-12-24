from base import *
s=load('builder_summary.json');t=s['total'];reg=load('reconciled_registry_summary.json')
z=load('selftest.json')
r=f"""# Track C · V3.2.1 开发验证

## 结论

固定 4 份开发底稿、每份 3 个种子、每轮最多 8 个候选，各方法共 12 轮。同一底稿内重复轮次不能当作独立样本。

|方法|有效 B|有效 B 且 A* 配对|不同有效 U 哈希|
|---|---:|---:|---:|
"""
for k,v in s['methods'].items():r+=f"|{k}|{v['valid']}/12|{v['joint']}/12|{v['unique_U']}|\n"
r+="""
12 组配对的 U 哈希逐组一致，观测到的联合通过率相同。该开发样本不能证明两种方法具有相同的总体表现。

两法使用 Task H 静态筛选、固定种子 731/732/733、相同前八项和端点计费。M2+ 首个内部候选即发射，单独调用共享重建。M3 在同一前缀检查同质序列、探针、四态和原生重建，生成失败可继续。相同底稿、方法、目标和注入式的确定性结果可复用。两者均用独立 V3.2 score 裁判，裁判反馈不影响抽样。逐步记录见 ablation_fixed.csv。

## 全枚举

|开发件|静态候选|有效 B|联合通过|去重 B|有效模板|
|---|---:|---:|---:|---:|---:|
"""
for k,v in list(s['books'].items())+[('全部',t)]:r+=f"|{k}|{v['candidates']}|{v['valid_B']}|{v['joint']}|{v['unique_B']}|{v['unique_templates']}|\n"
r+=f"""
dev_02 历史原件流程有 37 个静态候选，19 个因 core drift 剔除。本次先规范化后有 56 个候选，不能直接沿用旧枚举的产量。

19 项联合失败均位于 dev_03。重建版 Schedule!E15:E19 未通过序列检查，B 构造已完成，单独送交独立裁判后 19 项 B 均有效。共 130 个有效 B、111 个配对，配对比例 85.38%。

all_static_candidates.csv 记录每个通过 E 静态筛选的目标。模板用 REF/RANGE 归一化标量及范围，逐行保留原式、故障、作用域、探针、排序、裁判布尔值和失败阶段。A* 重建失败的 B 另行独立评分，联合失败按阶段统计为 {s['failures']}。budget_curves.csv 对每本、每种子逐前缀统计，保留 E 的 1001–1010 及 731–733，预算 1/2/4/8/16，只取实际存在的候选。E 的同质内部候选池与 B 的含端点候选池不同。

## 封存与授权

222 份文件仅流式计算整文件 SHA-256，前后差异 0。70 个本地文件由 43 + 27 构成。39 + 22 口径有 61 个不同本地代表。src_044、src_048 与 src_057、src_058 均附于 src_020，补入 src_054 和 src_055。所有文件逐一对应固定提交、哈希与合并族 ID。

**不能声称合并口径下有 61 个独立族。** 历史 192 项图中，src_019 经同公司 C015、src_026 经同哈希 C013 被远端 C041 簇连通，二者均为 F061。仅本地去重仍保留两个不同来源，跨集合切分按 60 个合并 ID 保守处理。

GitHub 只核对公开仓库元数据、许可端点响应头和错误体。仓库结果 {reg['repo_checks']}，许可端点结果 {reg['license_checks']}。404 指该端点返回 Not Found，403 依据错误消息或剩余额度判定。当前响应不能还原旧请求。代码许可未证实适用于底稿、数据或派生件，四项全部 sealed_pending，放行数均为零。

## 裁剪与难度

bcrop_30_scenarios_detail.csv 展开历史 Task C 的 comparison.json，三份 clean 输入均逐字节匹配本次冻结件。每族 H/U 各含基准和四次单输入扰动，0 表示无扰动。三版对应下游按映射顺序核对，最大绝对误差为 {max(float(i['max_abs_error']) for i in rows('bcrop_30_scenarios_detail.csv'))}。候选格数是序列覆盖格的并集，图节点包括边端点与解析和未解析的公式节点。此处复核已有面板，未另行重算裁剪件。

standard_tier 从 dev_01 自动筛出债务桥，补入现金适用比例。H_exception 在 dev_04 的期间递推中添加锁定费率、调整和审批登记。两者均属 controlled_synthetic_augmentation，不能视为自动发现的原生制度。baseline_summary.csv 与 baseline_records.json 原样保留历史公开规则分数，包括原 B4 不适用与 B4_adapted。每层仅一个来源。仅分发 anonymous_blind_manual_audit_v321.csv 和 anonymous_inputs 给盲核者，16 项 pending，无代签。private 不外发。

## 复现

依次用 python -B 运行 base.py、registry.py、freeze.py、sweep.py、ablate.py、b_only.py、evidence.py、summarize_v321.py、test_trackC_v321.py、report_v321.py。保留的网络响应与同批候选结果可复用。冻结采用 V3.1.3 规范化器，dev_03 增补公司、同行、作者与链接替换。所有构题输入仅取 private/canonical，双哈希见 canonical_dev4_manifest.json。LO 通过 V3.2 锁定版 batch/version 使用共享排他锁，score 外无重复加锁。模型答题调用 0。验收覆盖输出对账、已知凭据模式和盲表字段检查，结果见 selftest.json。
"""
(O/'trackC_v321_report.md').write_text(r)
