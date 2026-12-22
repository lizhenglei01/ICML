# P0-2 v4 开发实验：24 槽结果摘要

模型：gpt-6-luna（high）；并发上限：3；顺序随机交错；8 个公开输入工作簿 × 3 组。各槽独立以对应输入工作簿作语义基线，使用独立 LibreOffice profile 重算和 XML 上游传播检查。

| 条件 | 组别 | n | bad 修对且无实质误改 | healthy 实质误改 | 误改格总数（每份） | bad 目标召回 | 平均耗时（秒） | CLI 成功 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| dispersed_cell | Baseline | 4 | 0/2 (0.0%) | 2/2 (100.0%) | 48 (24, 0, 0, 24) | 0/2 (0.0%) | 59.8 | 4/4 |
| dispersed_cell | Baseline+ | 4 | 1/2 (50.0%) | 2/2 (100.0%) | 196 (0, 100, 0, 96) | 1/2 (50.0%) | 60.7 | 4/4 |
| dispersed_cell | Ours | 4 | 2/2 (100.0%) | 1/2 (50.0%) | 24 (0, 24, 0, 0) | 2/2 (100.0%) | 69.6 | 4/4 |
| centralized_comment | Baseline | 4 | 0/2 (0.0%) | 1/2 (50.0%) | 174 (24, 75, 0, 75) | 1/2 (50.0%) | 67.6 | 4/4 |
| centralized_comment | Baseline+ | 4 | 0/2 (0.0%) | 2/2 (100.0%) | 298 (75, 75, 73, 75) | 2/2 (100.0%) | 65.3 | 4/4 |
| centralized_comment | Ours | 4 | 2/2 (100.0%) | 2/2 (100.0%) | 150 (75, 75, 0, 0) | 2/2 (100.0%) | 58.6 | 4/4 |

“实质误改”在 bad 槽定义为目标未精确恢复或非目标语义改动；healthy 槽定义为目标被改变或非目标语义改动。目标召回仅统计 bad 目标公式在模型输出并经 LO 重算后与 gold 等价。

## 布局内净增量判断

- **dispersed_cell**：Ours vs Baseline+ 的 bad clean-fix 数 2/2 vs 1/2，healthy 实质误改 1/4 vs 2/4。净增量结论：有净增量。
- **centralized_comment**：Ours vs Baseline+ 的 bad clean-fix 数 2/2 vs 0/2，healthy 实质误改 2/4 vs 2/4。净增量结论：有净增量。

所有槽的详细评分和原始指标见 `scored_results.json`；每槽保留 `session.jsonl` 与 `result.json`。
