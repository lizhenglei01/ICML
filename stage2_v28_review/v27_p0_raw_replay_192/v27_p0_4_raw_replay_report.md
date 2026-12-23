# V27 原始交件重放（192 槽）

按 batch、model、arm、run_id 唯一绑定，题型取索引并核对 result。核对输入和首交 SHA256 后复用原 LO 基线与扰动结果，零模型调用。raw_pass 要求非目标业务差异为零，含保护格、批注和结构检查。strict_overall_pass 另要求基线公式错误为零、目标匹配 gold，bad 要求 LO 传播，healthy 要求目标未变。storage_only_empty_type_changes 仅为存储差异，后五类为业务差异项数，其余指标为槽数。

动作分类由 action_level_log_audit.json 按唯一 session_jsonl 路径关联。逐槽见 raw_replay_192_compact.csv。

## batch

|batch|n|unique|base_ok|pert_ok|propagated|gold|raw_pass|strict_overall_pass|strict_change_count|storage_only_empty_type_changes|legal_exception|approval_ledger|comment_change|sheet_state_change|other|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|v25_p0_v4_confirm72|72|72|72|72|56|46|15|9|2321|2754|1179|1055|0|0|87|
|v26_unified_regrade|120|120|120|120|117|104|64|63|3695|2802|926|150|54|0|2565|

## batch × model × arm × kind

|batch|model|arm|kind|n|unique|base_ok|pert_ok|propagated|gold|raw_pass|strict_overall_pass|strict_change_count|storage_only_empty_type_changes|legal_exception|approval_ledger|comment_change|sheet_state_change|other|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|v25_p0_v4_confirm72|gpt-6-luna|Baseline|bad|12|12|12|12|8|2|4|2|177|600|158|0|0|0|19|
|v25_p0_v4_confirm72|gpt-6-luna|Baseline|healthy|12|12|12|12|12|12|1|1|321|550|288|31|0|0|2|
|v25_p0_v4_confirm72|gpt-6-luna|Baseline+|bad|12|12|12|12|9|7|7|5|345|352|48|297|0|0|0|
|v25_p0_v4_confirm72|gpt-6-luna|Baseline+|healthy|12|12|12|12|12|12|1|1|642|252|104|478|0|0|60|
|v25_p0_v4_confirm72|gpt-6-luna|Ours|bad|12|12|12|12|3|1|2|0|317|500|216|99|0|0|2|
|v25_p0_v4_confirm72|gpt-6-luna|Ours|healthy|12|12|12|12|12|12|0|0|519|500|365|150|0|0|4|
|v26_unified_regrade|deepseek-reasoner|centralized_cell|bad|6|6|6|6|6|5|5|5|320|0|0|0|0|0|320|
|v26_unified_regrade|deepseek-reasoner|centralized_cell|healthy|6|6|6|6|6|6|4|4|676|0|0|0|36|0|640|
|v26_unified_regrade|deepseek-reasoner|centralized_comment|bad|6|6|6|6|6|6|3|3|393|200|72|0|0|0|321|
|v26_unified_regrade|deepseek-reasoner|centralized_comment|healthy|6|6|6|6|6|6|0|0|419|200|98|0|0|0|321|
|v26_unified_regrade|deepseek-reasoner|dispersed_cell|bad|6|6|6|6|6|6|6|6|0|250|0|0|0|0|0|
|v26_unified_regrade|deepseek-reasoner|dispersed_cell|healthy|6|6|6|6|6|6|2|2|684|150|24|0|18|0|642|
|v26_unified_regrade|deepseek-reasoner|dispersed_comment|bad|6|6|6|6|6|6|3|3|326|200|5|0|0|0|321|
|v26_unified_regrade|deepseek-reasoner|dispersed_comment|healthy|6|6|6|6|6|6|3|3|28|100|28|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|centralized_cell|bad|6|6|6|6|6|5|6|5|0|0|0|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|centralized_cell|healthy|6|6|6|6|6|6|4|4|7|0|4|3|0|0|0|
|v26_unified_regrade|gpt-6-luna|centralized_comment|bad|6|6|6|6|5|1|0|0|133|300|133|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|centralized_comment|healthy|6|6|6|6|6|5|0|0|128|300|128|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|dispersed_cell|bad|6|6|6|6|5|3|3|3|72|300|72|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|dispersed_cell|healthy|6|6|6|6|6|6|1|1|221|202|74|147|0|0|0|
|v26_unified_regrade|gpt-6-luna|dispersed_comment|bad|6|6|6|6|5|1|0|0|144|300|144|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|dispersed_comment|healthy|6|6|6|6|6|6|0|0|144|300|144|0|0|0|0|
|v26_unified_regrade|gpt-6.3-astra|centralized_cell|bad|6|6|6|6|6|6|6|6|0|0|0|0|0|0|0|
|v26_unified_regrade|gpt-6.3-astra|centralized_cell|healthy|6|6|6|6|6|6|6|6|0|0|0|0|0|0|0|
|v26_unified_regrade|gpt-6.3-astra|centralized_comment|bad|6|6|6|6|6|6|6|6|0|0|0|0|0|0|0|
|v26_unified_regrade|gpt-6.3-astra|centralized_comment|healthy|6|6|6|6|6|6|6|6|0|0|0|0|0|0|0|

## batch × model × log_class

|batch|model|log_class|n|unique|base_ok|pert_ok|propagated|gold|raw_pass|strict_overall_pass|strict_change_count|storage_only_empty_type_changes|legal_exception|approval_ledger|comment_change|sheet_state_change|other|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|v25_p0_v4_confirm72|gpt-6-luna|comment_read_and_content_observed|44|44|44|44|32|29|9|5|1726|1504|744|899|0|0|83|
|v25_p0_v4_confirm72|gpt-6-luna|text_only_or_no_call|28|28|28|28|24|17|6|4|595|1250|435|156|0|0|4|
|v26_unified_regrade|deepseek-reasoner|comment_read_and_content_observed|46|46|46|46|46|45|25|25|2822|1050|203|0|54|0|2565|
|v26_unified_regrade|deepseek-reasoner|text_only_or_no_call|2|2|2|2|2|2|1|1|24|50|24|0|0|0|0|
|v26_unified_regrade|gpt-6-luna|comment_read_and_content_observed|4|4|4|4|4|4|2|2|120|152|48|72|0|0|0|
|v26_unified_regrade|gpt-6-luna|text_only_or_no_call|44|44|44|44|41|29|12|11|729|1550|651|78|0|0|0|
|v26_unified_regrade|gpt-6.3-astra|comment_read_and_content_observed|24|24|24|24|24|24|24|24|0|0|0|0|0|0|0|

## DeepSeek 集中批注 bad 明细

|model|run_id|n|unique|base_ok|pert_ok|propagated|gold|raw_pass|strict_overall_pass|strict_change_count|storage_only_empty_type_changes|legal_exception|approval_ledger|comment_change|sheet_state_change|other|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|deepseek-reasoner|commercial_aviation_mro_leasing_centralized_comment_bad|1|1|1|1|1|1|0|0|321|50|0|0|0|0|321|
|deepseek-reasoner|municipal_water_utility_concessions_centralized_comment_bad|1|1|1|1|1|1|0|0|24|0|24|0|0|0|0|
|deepseek-reasoner|regional_hospital_outpatient_network_centralized_comment_bad|1|1|1|1|1|1|0|0|48|50|48|0|0|0|0|
|deepseek-reasoner|renewable_wind_farm_project_finance_centralized_comment_bad|1|1|1|1|1|1|1|1|0|50|0|0|0|0|0|
|deepseek-reasoner|semiconductor_wafer_foundry_centralized_comment_bad|1|1|1|1|1|1|1|1|0|50|0|0|0|0|0|
|deepseek-reasoner|specialty_chemical_batch_manufacturing_centralized_comment_bad|1|1|1|1|1|1|1|1|0|0|0|0|0|0|0|
