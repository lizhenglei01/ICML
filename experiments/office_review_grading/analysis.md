# 规模实验前的 Office 评分校准

保留冻结原评分，并增加单独的业务复核入口。该入口接受不要求顺序时的同一培训片区集合，以及写在同一 Word 复核结论章节内的有效发布条件。它只在评分投影中合并受支持的独立段落。原交件不会写回。放在其他章节、改变业务条件、漏写类别或误改受保护内容仍会失败。

| 已归档首交样本 | 数量 | 冻结评分通过 | 程序复核通过 |
| --- | ---: | ---: | ---: |
| 三档培训首交 | 6 | 3 | 4 |
| 直接提示和混排纪要首交 | 4 | 0 | 4 |
| 共计 | 10 | 3 | 8 |

三档首交里，一份中档结果使用不同的片区列举顺序和连接词。四份纪要对照首交把发布条件另起一段，段落仍在结论章节中。两处修正共恢复五份交件的业务通过。两份高档首交缺少规定的发布条件，复核仍未通过。十份首交的冻结评分与归档评分分组相同，并复核了实际提交的文件哈希。

这些旧样本用于评分校准。先导与正式评测使用新样本。相关的 17 项单元及回归测试全部通过。

```bash
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.review_grading \
  --oracle path/to/oracle.json --submission path/to/submission --report path/to/review.json
```

[第三章实验计划](../../docs/CHAPTER3_EXPERIMENT_PLAN.md) · [逐题复评分数](test_summary.json) · [归档清单](manifest.json)
