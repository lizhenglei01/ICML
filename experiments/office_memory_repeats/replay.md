# 复验取证的离线核查

[两对复验登记](../office_memory_pair_pilot/repetition_protocol.md)早于本次四条会话。原首对使用 P 作为前缀。R1、R2 下的 A 与 B 是这次登记的四条主线。公开仓库保留运行器、取证代码、聚合结果和私有证据清单的 SHA-256。原始文件、会话编号、命令输出和私有答案依项目约定另存。

## 无模型核查

在仓库根目录运行以下命令。设置 PRIVATE 为含原冻结 A/B、原首对和本次复验的私有研究归档根目录。需要项目 Python 依赖和本地 Worldloom 源码。核查不会运行模型、改原件或修改冻结判分。

```bash
export PYTHONPATH="/mnt/docker_disk/tmp/data/ICM2027/三方依赖代码/synthetic-foundry/src:$PWD"
PRIVATE=/mnt/docker_disk/tmp/data/ICM2027/artifacts_research_archive
python -m pytest -q test_paired_contract.py test_paired_report.py test_repeat_analysis.py
python repeat_seal.py replay "$PRIVATE"
```

核查器先比对全清单。再读取存档的两条对照、四条新轨迹、原生 Word 备忘、证据链、工具日志、逐轮判分和重算结果，重建六份归因 JSON，按内容逐一比较。该模式复用已存的 LibreOffice 结果。重算原始步骤见 repeat_readback.py 的 recheck 函数，清洁副本和输入干预各 1 次，重算只发生在临时目录。

## 当时的执行记录

复验启动脚本为 repeat_launch.py 的 launch 入口。已运行两对，登记次数耗尽。只读核查使用上面的 replay 命令。每条轨迹的 Tn/first_delivery 是首次正式交付，Tn/layered_evaluation.json 是原分。Tn/events.jsonl 与 Tn/first_delivery/edit_reasons.jsonl 使用物理行号。post/commands/Tnn.json 中的 body 保留命令的正文换行，包含 heredoc 首行。

复验封存目录为 office_memory_repeats_20261216。R1、R2 下面各有 A、B 两个目录。P/A、P/B 仅保存新增的诊断副本，实际旧交件仍在 office_memory_pair_20261216_pilot 的 trial 目录。每份 post/attribution.json 记录三个载体的观察状态、持续性分类、相邻备忘差异、历史与当期分解。review.json 是按本批实际行号登记的人工核查记录，拒绝跨版本套用。

T4 的 raw_files 表示当次执行确实对原生签核及交接记录取值。只有看到重新取得关键规则，才把先错再对记为自我纠正。公式执行结果与是否完整检索证据分列。日志时序能验证到文件首次写入，无法逐条验证单个脚本内部每次 DOM 操作的顺序。
