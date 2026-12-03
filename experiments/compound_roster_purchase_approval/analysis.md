# 采购入选结论的下单条件首交

沿用此前采购题的图、同一笔订单更正和既有 Word 结论。Excel 和 PPT 的原生对象保持一致。仅在 Word 口径区、结论上方加一条批准记录，明确要求在发布结论中写入下单前置审批条件。题面指向批准记录并要求同步完整核准内容。

程序构造的漏写交件保留正确名单和资格依据，只删去采购审批条件。评分器仅报该条件缺失。同义表达通过该条件检查，反转审批和下单的顺序或取消审批要求均未通过。原题的默认构建及五份对照评分保持一致。

独立会话首次交件引用了批准记录，在目标 Word 结论里写明下单前须完成采购审批。逐句复核也确认了名单、排名和质量门槛。自动评分的下单条件检查通过，整题原始失败来自旧的名单与资格依据匹配。答案解释中提到未入选供应商，名单判定将这些编号一并读取。模型对排名和门槛的表述也超出了旧匹配格式。整题自动原分和语义复核分别存档。其余原生对象检查全部通过，292 项保护检查全部通过。

这是同一采购案例的一次模型首交。会话仅收到题面和输入文件，工具文件系统与复核方共享。

```bash
python -m experiments.compound_roster_revision.pilot build artifacts/compound_roster_purchase --purchase-approval
python -m experiments.compound_roster_revision.pilot score artifacts/compound_roster_purchase/case PATH_TO_SUBMISSION
```
