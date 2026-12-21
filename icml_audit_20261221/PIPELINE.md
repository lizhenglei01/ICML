# 业务生成器与工作簿实验的 11 步对照

**现有数据不能证明原业务生成器的效果。** 旧入口位于 multifile_reconstruction/reasoning_graph_mvp/logic_first 下。下表是静态调用链审计，未另做端到端对接实验。代码引用按原文件的函数名定位，脱敏副本行号会变化。

|步骤|原流程及证据|v31–v33 实际路径|
|---|---|---|
|1 主题目标|business_run.main 选 topic 或 goal|固定任务为企业表格审计，未调用主题生成|
|2 LLM 指标|business_author.propose|未走。沿用工作簿已有指标|
|3 正反向关系搜索|business_forward.explore、business_goal.run_backward 为不同入口|未走。refs 和 ancestors 追踪已有公式，不能替代关系搜索|
|4 LLM 判断汇总|business_run.main 可见 business_verify.verify 的程序核验。未证实每条旧路径都有 LLM 汇总|未见该汇总。模型作为答题者，不负责生成验证规则|
|5 可执行图|engine.execute、program_graph.evaluate|独立实现。v33_dep_verifier.ancestors 只解析受支持的地址和有界范围|
|6 基础数据|business_hybrid.build_hybrid|替换。v31.build 复用 v30._refresh，v33.build 修改一个选定的企业假设|
|7 反事实事件|program_graph.search_revision|独立注入同格重复项、错引、硬编码；验证期上游扰动另计|
|8 证据难度|旧业务任务的条件与依赖深度|独立控制。v31 三机制，v32 build 读取 v31 计划后给工作表或单格提示，另有健康对照|
|9 Office 资产|business_view.render_hybrid|已有 XLSX 的变体。没有用旧生成器从图渲染多文件资产|
|10 任务、GT 和评分|automatic_business_eval.grade_submission(directory, oracle, frozen) 返回分组结构|v31.score(case_dir, workbook_path) 返回错误码。v32 evaluate.grade 调用该评分与 LO。v33.grade(gold, sub, key, arm) 比较单元格映射|
|11 自动验证|business_verify.verify、definition_controls|新实现及局部复用。v33 用 v31.fixed_address 和 v30.classify_s2_error，加重算、回滚、保护与结构检查|

## 接口边界

- 旧图对象、GT 和分组评分结果的类型与需要的元数据不一致，不能原样传入上述新函数。v31 还需要目标元数据和配套健康表。v33_dep_verifier.setup 按版本读取不同的目标描述。
- XLSX 是共同容器。没有发现旧生成器到 v31–v33 的适配器或集成测试。能打开工作簿不能证明业务语义合格，也没有证据断言 XLSX 格式本身不兼容。
- v33_holdout_bench.build 需要 raw、lo、pairs、候选索引 PICKS 及部分手选 DRIVER。v33_dep_verifier.prepare 也使用手工限定的连续输入 INDICES。表格初筛、公式追踪、数值比较和三态检查有自动化；选点并非全自动，相关私有映射未公开。
- 证据入口为 [旧链结构视图](views/multifile_reconstruction/reasoning_graph_mvp/logic_first/business_run.py.txt)、[v31 构建视图](views/cfbench/v31_confirmatory_6x3.py.txt)、[v32 构建视图](views/archive/pilot_v32_loc_decomp/build.py.txt)、[v32 评分](archive/pilot_v32_loc_decomp/evaluate.py)、[v33 构建](cfbench/v33_holdout_bench.py) 和 [验证器](cfbench/v33_dep_verifier.py)。
