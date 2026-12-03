# 采购批准记录前置对照

沿用同一张采购图、同一笔订单更正、相同的 Excel 和 PPT 原生内容，以及同一句正确结论。把 Word 的 Q4-01 批准记录从第 3 页结论上方移到第 2 页口径区开头，改为核准规则正文。题面只要求按本次核准版本更新结论，去掉完整性提醒。控制交件的判定与上一版一致。

| 版式与题面 | 模型首交 | 下单审批条件 | 结论完整性 |
|---|---:|---|---|
| 批准记录在结论上方，明确须注明 | 1 | 写入 | 完整 |
| 批准记录在较前的口径区，题面要求按核准版本更新 | 1 | 漏写 | 只写入选名单 |

新首交的 Excel、PPT、入选名单、人数和金额全部正确。Word 结论漏掉品类排名、质量门槛和下单前置条件，292 项原生对象保护检查全过。只删下单条件的构造对照由自动评分单独识别。留存的首交编辑脚本按编号读取了 Q4-01，并从中提取排名和分数门槛，用于重算名单。Word 写入代码仅拼接入选供应商编号。

两版同时改变了批准记录位置、表述和题面提示。较前版题面没有逐项列出结论需写入的内容。本试验只展示这个案例中出现的漏写机制。两个独立会话只收到各自的题面和输入文件，文件系统共享。实际首交、原评分与逐段复核分开保存。

```bash
python -m experiments.compound_roster_revision.pilot build artifacts/compound_roster_early --purchase-approval --earlier-approval
python -m experiments.compound_roster_revision.pilot score artifacts/compound_roster_early/case PATH_TO_SUBMISSION
```
