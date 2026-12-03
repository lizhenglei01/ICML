# 主题与目标驱动的发布条件修订

统一构建入口新增了发布条件修订模式。主题和目标仍交给原有依赖图生成流程。新阶段为同一业务额外生成一条后续操作及其前置条件。批准记录放在 Word 口径区前部，题面要求按核准口径更新结论。初始结论只写旧名单，参考件写入新名单及后续条件。这条条件不参与名单或数值计算。

| 主题 | 目标 | 批准记录里的前置条件 | 参考件 | 只删除前置条件 | 颠倒执行顺序 |
|---|---|---|---|---|---|
| 仓储补货 | 复核可发料库存并更新物料名单 | 完成库位复核后方可正式发料 | 通过 | 单独识别漏写，名单仍正确 | 单独识别顺序错误 |
| 企业培训 | 复核试点小组并更新下一阶段名单 | 完成授课计划确认后方可开展试点培训 | 通过 | 单独识别漏写，名单仍正确 | 单独识别顺序错误 |

两套均从冻结结构化提案走同一个命令入口，生成 Excel、Word、PPT、参考件及评分规则。回放至少覆盖两种结构不同的业务图。原模式也通过回归。评分接受明确的常见等义措辞。超出可判定形式的自由改写标记为复核，避免算入已确认漏写。

本机实时提案预检在读取 Codex 配置时失败。上述结果验证的是构建、参考件和人工构造的缺项对照。新主题的在线提案及盲测首交尚未验证。

```bash
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.scenario_bench \
  --topic '仓储补货' \
  --goal '复核可发料库存并更新物料名单' \
  --publication-revision \
  --out artifacts/stock_publication

python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_office \
  --oracle artifacts/stock_publication/case/private/oracle.json \
  --submission path/to/submission
```

默认使用第一级业务图，可通过 `--program-level` 选择现有其他级别。可生成范围取决于主题和目标能否用现有算子表达为可复核的名单和汇报值。业务图和后续条件均需通过构建验证。
