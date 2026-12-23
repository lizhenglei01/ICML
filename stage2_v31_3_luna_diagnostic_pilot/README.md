# gpt-6-luna 开发集 24 槽诊断先导

本轮使用 V3.1.3 旧冻结集，运行时尚未修复 A* XML 的 `<v>` 问题。旧 roster 的 SHA-256 为 `e659521a74e7494bf9a40c2998d784930865fd7286792a9647f1a2f0ba1c0d66`。归档时主线正在推进 V3.1.4 的 XML 修复与重新冻结。本轮结果不能用于 V3.1.4 正式先导验收。

[诊断报告](pilot_report_and_logs/v31_3_dev24_luna_pilot_report.md)对照了评分器修复前后的结果。修前 18 槽通过、5 槽静态失败、1 槽停审。复评沿用首交，未新增模型调用。dev_04 B/H 的 N36 改动引入循环引用，评分器将该槽从环境或流程异常改判为健康误改。复评后 18 槽通过、6 槽静态失败，仍待人工终审。

## 如何核对

- [运行证据](pilot_report_and_logs/runs/pilot313_dev24_luna/)包含全部顶层 JSON、JSONL 和日志。按 slot_id 对照 pre_fix_graded.jsonl 与 graded.jsonl，结合 n36_causal_audit.json 查看循环引用实验。
- [六个失败槽的事件流](pilot_report_and_logs/failed_6slots_events.json.gz)解压后为 JSON 对象，键为 slot_id，值为按原始顺序排列的事件数组。打包前逐槽核对 first_submission_lock.json 中的 events 摘要，打包后核对全部 122 个事件。
- [运行代码](runner_code/)收录归档时全部顶层 Python 源码、循环引用归因修复及回归结果。pilot_guard.patch 为原审阅补丁，预检代码已包含相应保护。v31_4_guard_results.json 记录离线预检，模型调用为零。当前源码包含先导之后的更新，运行时文件摘要见 pilot_counts.json。
- pilot313_old_freeze_manifest.json 记录旧冻结集摘要。未附工作簿、公司名表、私钥目录或完整运行沙箱。报告的本地复审命令需要原始环境。报告内链接已按归档布局调整。credential_scan.json 是源目录的历史扫描记录。

在本目录运行 `sha256sum -c SHA256SUMS.txt` 校验除清单自身外的所有文件。
