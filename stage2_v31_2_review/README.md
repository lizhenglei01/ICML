# V3.1.2 离线复核包

本包按 GPT 对 `53391ff` 的复核意见整理。六项均为离线证据，真实模型调用为 0。开发池结果不能用于估计盲测表现。

|目录与报告|复核意见及处理|仅留本地的资产|
|---|---|---|
|[A 逐探针证据](taskA_backfill/taskA_backfill_report.md)|补齐 gzip 原始结果、哈希清单及 3 份归档 JSON。核验 2,880 条运行记录、8,640 次探针。|企业工作簿|
|[B 未知工作簿构题](taskB_v31_2_builder/v31_builder_upgrade_report.md)|提供构题脚本、漏斗、自检和回放。4 份开发底稿均配对，U/H 共用盲查题面，双口径评分拦截布尔冒充数值、证据缺失和批注作者篡改。|开发底稿及 public、private 工作簿|
|[C 原池预审](taskC_merged_coldstart/track1_local_43/v31_coldstart_compliance_report.md) · [合并台账](taskC_merged_coldstart/merged_192/v31_merged_coldstart_report.md)|保留合规审计、去重脚本、192 条台账和封存哈希。两批共 70 份、61 族，正式放行 0 族。|原池 43 份及新增 22 组 27 份封存工作簿|
|[D 评分校准](taskD_v31_2_fixed/taskD_v31_report.md)|回放 88 份交件和 8 份相消对照。三种动态方法各用 4 个不同地址，缺证停审，拒绝布尔与数值混用。|校准工作簿、临时扰动副本|
|[E 四态统一运行器](taskE_unified_runner/v31_runner_report.md)|收录适配器、预检、盲查兼容性、凭据扫描及配对统计。参考图和双图各用 4 次扰动，回归覆盖布尔类型、缺证和批注作者。统计表来自模拟交件。|runs、mock_fixture、exact 等运行目录及工作簿|
|[F 跨文件附表原型](taskF_multiasset_proto/v31_multiasset_proto_report.md)|收录构建、评分和自检。两种结构核对表格重算值与文档、幻灯片的一致性，H 按哈希检查，独立于主榜。|public、private 下的 Excel、Word、PowerPoint 文件|

## 独立复核

在本目录的临时副本中运行以下命令。A 仅需 Python 3 标准库，D 另需 openpyxl，会重写副本中的自检 JSON。

```sh
python3 taskA_backfill/verify_taskA_backfill.py
python3 taskD_v31_2_fixed/test_v31_d_calibration.py
```

A 应输出 OK 和计数 2880、8640，D 应输出 PASS。D 从已保存的数值对重建判定。完整重算及其余任务的端到端复现依赖本地资产或原目录环境，详见各报告。本包唯一压缩文件为 A 的 gzip JSON，未上传办公文件、PDF 或模型凭据。
