# V4.0 离线复核

先读 V40_CLOSING_REPORT_FOR_GPT.md。context12_three_families 提供逐槽 Strict、配对汇总和 Tier-L2，external_benchmarks 提供双基准，full_clean_reaudit_1193 与 auto_clean_dynamic_grader 以 uid 和锁哈希关联，l3_single_silent_and_forensics 提供逐槽、逐格及重算记录，global_status 汇总对账。分项报告保留原实验环境的历史说明，涉及的原表、网页、运行器与私有映射不在包中。接口返回的 verified 仅表示接口记录一致。

在本目录执行以下命令。总验仅需 Python 3.10+ 标准库，读取冻结结果，不重跑模型或表格引擎。清单覆盖除自身以外的全部文件。

```sh
r=$(pwd)
(cd / && python3 -B "$r/audit_stage2_v40_review.py")
(cd /tmp && python3 -B "$r/audit_stage2_v40_review.py")
python3 -B auto_clean_dynamic_grader/test_static.py
```

公式 CSV 按纯文本读取。不要把本包分发给盲审员。weighted_review.py 已移除可推导编号的生成逻辑，需私下提供第三参数（匿名编号到 uid 的 JSON 映射）。L3 合并仅对照空模板校验编号。两者均未产生真人结论。保持 hold。
