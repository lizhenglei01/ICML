# DocOps clean contract preflight report

模型调用：0。所有改动和运行均在 `v25_docops_clean_contract/` 隔离副本内；源资产与旧目录未修改。

## 最终门禁

**PASS_GATE：0 道。** 8 道已对齐题在隔离副本 verifier 中加入 `SUBMISSION_DIR` 路径映射，默认仍为 `/root/submission`，断言表达式保持不变。逐题运行了空交付与损坏/无关交付的完整 pytest 负控。

8 道均标记 `FAILED_NEG_CTRL`：空交付先触发缺失输出断言，但后续内容测试继续打开文件并抛未处理 `FileNotFoundError`；损坏/无关交付也触发未处理解析/文件异常。因此虽然路径权限问题已消除，题目仍未满足“干净断言级 FAIL”。题包无金标，逐题标注 `no_gold_available`。运行摘要和堆栈尾部在 `negative_controls/results_mapped.json`。

涉及题号：043、048、049、056、062、066、072、080。

## 其他排除题

042、047、050、052、058、061、068、073 仍为 `EXCLUDED`：基线中 verifier 对未改输入产生 KeyError、worksheet lookup 或 FileNotFoundError 等未处理异常，尚无不改变题意/schema 的无损修复。

清单含每题文件数、格式组合与状态。剩余阻塞是 verifier 在缺失/损坏输出后的异常级联，需要维护方添加存在性/格式保护，再重跑门禁。
