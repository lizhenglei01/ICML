# V3 第一轮离线成果

本目录收录四路脚本、报告、元数据与选定测试结果。完整复现实验和验证 A 的归档清单需要本地原件。

| 目录 | 内容 | 省略的工作簿（共 259 个 .xlsx，含子目录） |
| --- | --- | --- |
| [taskA_runcheck_and_dualgraph](taskA_runcheck_and_dualgraph/v30_dualgraph_real_corp_report.md) | 代码可运行性审计与双图选点对照 | archive/ 8 个 |
| [taskB_unknown_builder](taskB_unknown_builder/v30_unknown_builder_report.md) | 四状态样本构建与评分自测 | private/ 91 个、public/ 12 个、demo_run/ 9 个 |
| [taskC_coldstart_asset_registry](taskC_coldstart_asset_registry/v30_coldstart_registry_report.md) | 冷启动来源登记、筛选与历史排除记录 | sealed_raw_workbooks/ 43 个，封存原件全部留在本地 |
| [taskD_grader_calibration](taskD_grader_calibration/v30_grader_calibration_report.md) | 评分器校准套件与评估结果 | inputs/ 8 个、suite/ 88 个 |

另省略 A 的 `dualgraph_real_corp_results.json`（2,413,875 字节，超过 2 MB，SHA-256 为 `d893781441347268f71c2451f04efce0e60be9607f2ec71657d07e0ac4ce2c01`）。固定步长下，R_only 与 Dual_priority 在 2 次和 4 次预算下分别检出 15/20 和 16/20，八个正控均无误报。
