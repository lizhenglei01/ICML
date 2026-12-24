# V3.2.9 ｜ C061 首交、资产扩容与 M2+ 离线构题

在本目录运行 `python3 -B audit_v329_pack.py`（Python 3.10+，标准库，启用断言）。清单覆盖自身以外的全部文件。审计仅使用公开导出和合成准入样例，不访问模型、工作簿或授权原件，不重跑 LibreOffice。

## C061 的 24 个首交槽

|系统|通过 / 可评|U、H 同时通过 / 完整配对|基础设施错误|
|---|---:|---:|---:|
|Gemini|8/8|2/2|0|
|OpenAI|7/8|1/2|0|
|DeepSeek|2/2|不可评|6|

[首交报告](track1_c061_live24/track1_c061_live24_report.md) 记录型号核验和交件情况。每个系统在 B、Astar 各有 C/K/U/H 四槽。先按 adjudication 排除 infra，再计分，缺交记失败。四个口径逐槽一致，审计以 20 次乱序复算完整统计。逐槽评分、首交遥测与文件摘要可交叉核对。原运行和评分脚本仅供审阅，依赖未分发的环境、授权和原件。

## 资产扩容

[扩容报告](track2_asset_expansion/track2_asset_expansion_report.md) 与冻结清单列出 21 个待复核来源。审计用历史 70 行、60 族的仓库所有者名称摘要比对，名称经 casefold 处理。新候选之间也检查 Git blob 唯一性。该方法无法识别同一人控制的不同账号。58 KB 与 120 KB 同权利样例均准入，大小只影响分层。实际候选审批前预算为零，审批后首轮至多 20 份。

## M2+ 可移植 CLI

单独复制 [m2plus_portable](track3_enron18_m2plus_cli/m2plus_portable/README_m2plus_portable.md) 目录，按其中说明安装依赖、配置自有的 16+2 份 Enron 输入清单，分别选择 v326 或 v328_prep。包内无真实 Enron 输入。进入该目录运行 `python3 -B test_m2plus_portable.py` 可完整复跑 LibreOffice 合成冒烟。快速审计只核对已有的 [冒烟记录](track3_enron18_m2plus_cli/smoke_results.txt)，两种模式均为 8 个原始输入、1 个完整集合、8 个有效槽，首个合成样例按预期被拒。
