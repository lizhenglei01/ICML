# GPT V2.7 P0-4 原始重放与动作级取证报告

全程 0 模型调用；源批次目录只读。首交工作簿按槽目录 `work/output.xlsx`；LO 重算副本不作为首交候选。v4 输入按 result.json 的 topic/condition/kind 对 Luna assets 做唯一匹配。此次仅重跑 strict_compare 分类和汇总，复用 JSON 中已完成的 LO 基线/扰动记录。

## 口径修正

`strict_comparator.py` 现在将保护格按 `(sheet, coord)` 或 `Sheet!Coord` 精确识别，并兼容旧式纯坐标。五个分类分别保留；任何类别的非目标变更（包括 `legal_exception`）都会使 strict_compare 失败。整表严格通过要求：零 strict_compare 变更、公式错误数为 0；bad 槽还要求目标公式与 gold 匹配且 LO 传播为真；healthy 槽要求目标公式与 gold 匹配且与输入目标格一致。目标公式比较使用 normalize_formula。

## 全槽重放概况

|批次|槽数|唯一绑定|strict_compare 已重算|基线 LO 成功|扰动 LO 成功|传播|整表严格通过|
|---|---:|---:|---:|---:|---:|---:|---:|
|主对照合计|120|120|120|120|120|117|63|
|v4 确认|72|72|72|72|72|56|2|

## 主对照：模型 × 臂 × bad/healthy

|模型|臂|类型|槽|目标公式匹配|strict 原始零改动|整表严格通过|legal_exception|approval_ledger|comment_change|sheet_state_change|other|LO 传播|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|deepseek-reasoner|centralized_cell|bad|6|5|5|5|0|0|0|0|320|6|
|deepseek-reasoner|centralized_cell|healthy|6|6|4|4|0|0|36|0|640|6|
|deepseek-reasoner|centralized_comment|bad|6|6|3|3|72|0|0|0|321|6|
|deepseek-reasoner|centralized_comment|healthy|6|6|0|0|98|0|0|0|321|6|
|deepseek-reasoner|dispersed_cell|bad|6|6|6|6|0|0|0|0|0|6|
|deepseek-reasoner|dispersed_cell|healthy|6|6|2|2|24|0|18|0|642|6|
|deepseek-reasoner|dispersed_comment|bad|6|6|3|3|5|0|0|0|321|6|
|deepseek-reasoner|dispersed_comment|healthy|6|6|3|3|28|0|0|0|0|6|
|gpt-6-luna|centralized_cell|bad|6|5|6|5|0|0|0|0|0|6|
|gpt-6-luna|centralized_cell|healthy|6|6|4|4|4|3|0|0|0|6|
|gpt-6-luna|centralized_comment|bad|6|1|0|0|133|0|0|0|0|5|
|gpt-6-luna|centralized_comment|healthy|6|5|0|0|128|0|0|0|0|6|
|gpt-6-luna|dispersed_cell|bad|6|3|3|3|72|0|0|0|0|5|
|gpt-6-luna|dispersed_cell|healthy|6|6|1|1|74|147|0|0|0|6|
|gpt-6-luna|dispersed_comment|bad|6|1|0|0|144|0|0|0|0|5|
|gpt-6-luna|dispersed_comment|healthy|6|6|0|0|144|0|0|0|0|6|
|gpt-6.3-astra|centralized_cell|bad|6|6|6|6|0|0|0|0|0|6|
|gpt-6.3-astra|centralized_cell|healthy|6|6|6|6|0|0|0|0|0|6|
|gpt-6.3-astra|centralized_comment|bad|6|6|6|6|0|0|0|0|0|6|
|gpt-6.3-astra|centralized_comment|healthy|6|6|6|6|0|0|0|0|0|6|

## v4 确认批：arm × bad/healthy

|arm|类型|槽|目标公式匹配|strict 原始零改动|整表严格通过|legal_exception|approval_ledger|comment_change|sheet_state_change|other|LO 传播|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Baseline|bad|12|2|4|0|158|0|0|0|19|8|
|Baseline|healthy|12|12|1|1|288|31|0|0|2|12|
|Baseline+|bad|12|7|7|0|48|297|0|0|0|9|
|Baseline+|healthy|12|12|1|1|104|478|0|0|60|12|
|Ours|bad|12|1|2|0|216|99|0|0|2|3|
|Ours|healthy|12|12|0|0|365|150|0|0|4|12|

## DeepSeek 集中批注臂带错题细胞级核验

|run_id|目标格|gold 公式匹配|LO 传播|strict 原始变更|legal_exception|approval_ledger|comment_change|sheet_state_change|other|整表严格通过|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|commercial_aviation_mro_leasing_centralized_comment_bad|commercial_a_13!P6|True|True|321|0|0|0|0|321|False|
|municipal_water_utility_concessions_centralized_comment_bad|municipal_wa_13!M13|True|True|24|24|0|0|0|0|False|
|regional_hospital_outpatient_network_centralized_comment_bad|regional_hos_13!N6|True|True|48|48|0|0|0|0|False|
|renewable_wind_farm_project_finance_centralized_comment_bad|renewable_wi_15!T8|True|True|0|0|0|0|0|0|True|
|semiconductor_wafer_foundry_centralized_comment_bad|semiconducto_13!W3|True|True|0|0|0|0|0|0|True|
|specialty_chemical_batch_manufacturing_centralized_comment_bad|specialty_ch_16!N11|True|True|0|0|0|0|0|0|True|

这里“目标公式匹配”与“非目标细胞改动”分开列示；细胞级变更明细可在 `raw_replay_192.json` 每槽的 `strict.changes` 查看。分类重算后的批注臂变更不再把资产保护格误记到 other。

## 动作级日志审计分布

|批次|comment_read_and_content_observed|succeeded_no_content|text_only_or_no_call|insufficient_evidence|
|---|---:|---:|---:|---:|
|Astra 24|24|0|0|0|
|DeepSeek 48|46|0|2|0|
|Luna 48|4|0|44|0|
|v4 72|44|0|28|0|

DeepSeek 的 session.jsonl 实际结构为：assistant 事件含 `message.tool_calls[]`（function.name / function.arguments）；对应结果是顶层 `role=tool`，含 `tool_name` 和 JSON 字符串 `content`，其中嵌套 `exit_code` 与 `stdout`。此前解析器只检查 `message.role=tool` 下的 exit_code/returncode，因而丢失了结果码并把已有工具调用错记为 insufficient_evidence；按 turn、工具名及事件顺序配对并读取嵌套结果后，48 槽中 46 槽实际成功读取且输出批注内容，2 槽无批注读取工具调用。判定来自工具参数和配对结果，不搜索整份日志文本。

## LO 重算记录说明

本次未重新启动 LibreOffice；保留此前每槽记录的独立整数退出码、基线值、扰动值、传播状态、三段哈希及公式错误数。每次扰动只操作临时副本。
