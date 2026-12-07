# 获批纪要归属与反事实修订

硬档可用 `--difficulty-tier hard --approval-minutes` 把纪要归属、依赖图计算、Office 同步和结论完整性放进同一道题。题面让 Agent 从混排纪要中找到获批来件，用受理渠道和交接批次核对承办对象及原记录。Agent 先交 `attribution.json`，记录来件号、原记录号、对象和支持判断的两条纪要编号，再修订 Excel、Word 和 PPT。

批准记录同时给出更正及本期发布条件。原 Word 政策文件没有这条发布条件的副本，题面也没有预填更正对象、原记录号或改动页码。Word 新结论需要写齐名单和批准的后续办理条件。Excel、Word、PPT 仍沿用已验证的依赖图和读回评分。

## 实际构建

同一培训目标以两个随机种子回放固定提案。每题从程序验证过的反事实和候选对象生成六条混排纪要。审批条目与承办条目分开，两个候选的原数值相同。只看渠道或只看批次均有多个候选，组合能唯一对应承办登记。纪要采用有结构的中文登记文字，本次没有调用模型撰写会议对话。

例如，种子 8128 的获批记录只写「服务台、早班交接」，暂停时长从 3 小时改成 2 小时。另一条登记也是服务台，但属于晚班。两条练习记录的原值都是 3 小时。用渠道与批次一起核对，才可确定应改 `sessions-08`。影响到的入选名单为 `teams-03`、`teams-05`。如果把更正错套到同旧值的 `sessions-05`，重算后名单为 `teams-02`、`teams-06`。两个结果由相同的依赖图和独立复算计算。

| 对照提交 | 两套题的检查结果 |
| --- | --- |
| 纪要归属、Office 结果和发布条件全对 | 均通过 |
| 只报错归属，Office 结果与条件仍正确 | 只在纪要归属项扣分 |
| 归属和计算正确，Word 漏写「完成授课计划确认后方可开展试点培训」 | 归属项通过，Word 条件项失败 |
| 把获批更正套到错误对象，并按该对象正确执行 | 正式评分失败，错误对象的诊断参考件通过 |

每套仍有 10 层最小推导链，三份原生文件提供计算和业务规则。获批更正及发布条件还需要第四份文件 `records.docx`。保留三个本期图和表。四种对照均用实际文件评分。本次完成生成和评分验证，独立 Agent 首交尚未运行。

## 生成与评分

```bash
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.scenario_bench \
  --topic '企业培训' --goal '复核试点小组并更新下一阶段名单' \
  --difficulty-tier hard --approval-minutes --out artifacts/approved_training

python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office \
  --oracle artifacts/approved_training/case/private/oracle.json --submission path/to/submission
```

正式评分含独立的 `attribution` 项。若交件报出的原记录与已验证的错误候选一致，可用同目录下的 `alternate_oracle.json` 诊断后续执行是否符合那个错误对象。原始评分仍用 `oracle.json`。

[逐题构建与评分摘要](test_summary.json) · [归档清单](manifest.json)
