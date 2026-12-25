# P 线｜独立作答条件下的双向差异

C、K、U、H 是四个独立作答条件（independent evaluation arms），每槽只分析本次首交。C 单独核查歧义与金标原式。PSR 为同任务同布局的 U 与 H 都通过的复合指标，缺任一可评臂则不入共同配对。overall 只合计四臂槽。

OpenAI（O，身份 unverified）与 Gemini（G，verified）原八族共同可评 146 槽。G 通过 141，O 通过 124。G 独过 18，其中 K 有 4、U 有 9、H 有 2、C 有 3。O 独过 B4_015_B_B_C，G 写回但基准值不符。四例双败均为预标 C。去掉全部七个预标 C 后净胜仍为 17。全计划按 G 配额异常计零，O 独过增加六例，净胜降至 11。异常中三例原判通过，不能据此推断模型能力。

model_calls=0，approved=false，public_release=hold，external_model_input=hold。仅离线读取 I、P0-2、P0-3、T9A2、首交锁与决策、G1 复核和 C 金标。

## 双向四格与族间不确定性

原八族的 Strict 与 FloatTol 逐槽一致，共用此表。净差方向为 G 减 O。先在每族内平均，再对有观测的族等权。列出精确百分点分数、枚举所有族符号的双侧 p、整族有放回百分位 Bootstrap 95% CI（B=10000，seed=20261225）与逐族删除范围。区间以百分点计，p 未校正多重比较。样本仅八族，计划口径下 overall 的 p 增至 0.28125。

|范围|条件|数|双过|仅 G|仅 O|双败|净数|槽差 pp|族差 pp|p|95% CI|LOFO|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|joint146|C|37|29|3|1|4|2|5.4054|25/4|0.5|-2.083 至 16.667|2.381 至 9.524|
|joint146|K|36|32|4|0|0|4|11.1111|275/24|0.125|3.125 至 19.792|9.524 至 13.095|
|joint146|U|37|28|9|0|0|9|24.3243|275/12|0.0625|9.375 至 37.500|19.048 至 26.190|
|joint146|H|36|34|2|0|0|2|5.5556|25/4|0.5|0.000 至 15.625|3.571 至 7.143|
|joint146|PSR|36|25|11|0|0|11|30.5556|125/4|0.0625|12.500 至 43.750|28.571 至 35.714|
|joint146|overall|146|123|18|1|4|17|11.6438|1165/96|0.015625|7.031 至 16.823|11.012 至 13.869|
|planned152|C|38|29|3|2|4|1|2.6316|25/12|1.0|-4.167 至 8.333|0.000 至 4.762|
|planned152|K|38|32|4|2|0|2|5.2632|125/24|0.75|-12.500 至 18.750|2.381 至 13.095|
|planned152|U|38|28|9|1|0|8|21.0526|75/4|0.125|6.250 至 34.375|14.286 至 21.429|
|planned152|H|38|34|2|2|0|0|0.0|0|1.0|-15.625 至 12.500|-3.571 至 7.143|
|planned152|PSR|38|25|11|2|0|9|23.6842|175/8|0.125|3.125 至 43.750|17.857 至 28.571|
|planned152|overall|152|123|18|7|4|11|7.2368|625/96|0.28125|-3.646 至 14.583|4.762 至 11.012|
|unflagged139|C|30|26|3|1|0|2|6.6667|25/3|0.375|-2.083 至 20.833|4.762 至 11.905|
|unflagged139|K|36|32|4|0|0|4|11.1111|275/24|0.125|3.125 至 19.792|9.524 至 13.095|
|unflagged139|U|37|28|9|0|0|9|24.3243|275/12|0.0625|9.375 至 37.500|19.048 至 26.190|
|unflagged139|H|36|34|2|0|0|2|5.5556|25/4|0.5|0.000 至 15.625|3.571 至 7.143|
|unflagged139|PSR|36|25|11|0|0|11|30.5556|125/4|0.0625|12.500 至 43.750|28.571 至 35.714|
|unflagged139|overall|139|120|18|1|0|17|12.2302|715/56|0.015625|7.329 至 17.976|11.531 至 14.592|

## 逐槽反查

全计划所有单方通过和双败如下。去掉配额行得到共同可评，再删除预标行得到未标组的非双过案例。PSR 配对明细含两个独立臂的记录，见 JSON 各口径 cases。行为依次列动作、报告命中、目标改动、其他格实改、动态通过、原式相同及归类。缺证据用 unknown。

|槽 ID|任务|布局|范围|结果|Gemini|OpenAI|
|---|---|---|---|---|---|---|
|B4_007_B_B_K|B4_007_B|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|repair / 1 / 0 / 0 / 0 / 0 / localized_no_writeback|
|B4_015_B_Astar_U|B4_015_B|A*|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_015_B_B_C|B4_015_B|B|共同未标|openai_only_pass|repair / 1 / 1 / 0 / 0 / 0 / formula_logic_error|repair / 1 / 1 / 0 / 1 / 1 / pass|
|B4_015_B_B_K|B4_015_B|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_015_B_B_U|B4_015_B|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_015_C_Astar_U|B4_015_C|A*|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_020_A_B_U|B4_020_A|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|repair / 1 / 0 / 0 / 0 / 0 / localized_no_writeback|
|B4_020_B_B_C|B4_020_B|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / 1 / pass|repair / 1 / 1 / 0 / 0 / 0 / formula_logic_error|
|B4_020_C_Astar_U|B4_020_C|A*|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_020_C_B_U|B4_020_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B4_022_C_B_C|B4_022_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / 1 / pass|repair / 1 / 1 / 0 / 0 / 0 / formula_logic_error|
|B4_029_B_Astar_U|B4_029_B|A*|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|repair / 1 / 0 / 0 / 0 / 0 / localized_no_writeback|
|B4_029_B_B_H|B4_029_B|B|配额|openai_only_pass|unknown / unknown / unknown / unknown / unknown / unknown / infra_or_quota_error error_empty|preserve / unknown / 0 / 0 / 1 / 1 / pass|
|B4_029_B_B_K|B4_029_B|B|配额|openai_only_pass|unknown / unknown / 1 / 0 / 1 / unknown / infra_or_quota_error book_only|repair / 1 / 1 / 0 / 1 / 1 / pass|
|B4_029_B_B_U|B4_029_B|B|配额|openai_only_pass|unknown / unknown / unknown / unknown / unknown / unknown / infra_or_quota_error error_empty|repair / 1 / 1 / 0 / 1 / 1 / pass|
|B4_029_C_Astar_C|B4_029_C|A*|配额|openai_only_pass|repair / 1 / 1 / 0 / 1 / 1 / infra_or_quota_error both|repair / 1 / 1 / 0 / 1 / 0 / pass|
|B4_029_C_Astar_H|B4_029_C|A*|配额|openai_only_pass|preserve / unknown / 0 / 0 / 1 / unknown / infra_or_quota_error both|preserve / unknown / 0 / 0 / 1 / 1 / pass|
|B4_029_C_Astar_K|B4_029_C|A*|配额|openai_only_pass|repair / 1 / 1 / 0 / 1 / unknown / infra_or_quota_error both|repair / 1 / 1 / 0 / 1 / 1 / pass|
|B4_029_C_B_C|B4_029_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / 1 / pass|repair / 1 / 1 / 0 / 0 / 0 / formula_logic_error|
|B5_003_B_B_U|B5_003_B|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|B5_003_C_Astar_H|B5_003_C|A*|共同未标|gemini_only_pass|preserve / unknown / 0 / 0 / 1 / unknown / pass|repair / 1 / 1 / 0 / 0 / 0 / healthy_collateral_edit|
|B5_003_C_B_K|B5_003_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|F063_B_Astar_C|F063_B|A*|预标|both_fail|ambiguous / 1 / 0 / 0 / 0 / 0 / business_judgment_error|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|
|F063_C_Astar_C|F063_C|A*|预标|both_fail|ambiguous / 1 / 0 / 0 / 0 / 0 / business_judgment_error|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|
|G015_B_Astar_C|G015_B|A*|预标|both_fail|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|
|G015_B_Astar_H|G015_B|A*|共同未标|gemini_only_pass|preserve / unknown / 0 / 0 / 1 / unknown / pass|repair / 0 / 0 / 1 / 0 / 1 / healthy_collateral_edit|
|G015_C_Astar_C|G015_C|A*|预标|both_fail|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|repair / 1 / 1 / 0 / 0 / 0 / business_judgment_error|
|G015_C_B_K|G015_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|
|G015_C_B_U|G015_C|B|共同未标|gemini_only_pass|repair / 1 / 1 / 0 / 1 / unknown / pass|preserve / unknown / 0 / 0 / 0 / 0 / error_detection_failure|

## 三种分母下的通过数

O8 为原八族，O5 为新增五族，O13 为合并，O11 剔除 B7_016、B7_026。O146、G146 同槽。G152 首列为全计划，条件分母按 I 线仅用可用交付。另在 JSON 保留含异常实物的两项条件率。分子是相应集合内通过数。0/0 无定义。H 保持原状也能通过。实改样本经行为筛选，不能外推到全部请求。

OpenAI 合并 U 在 FloatTol 下全请求 50/66，任意改 50/52，目标改 50/51。B8_003_B_Astar_U 只改错格，B8_007_A_Astar_U 恢复目标原式又误改其他格。K 同口径为 59/66、59/59、59/59。

|组|评分|臂|全部请求|任意实改|目标实改|
|---|---|---|---|---|---|
|O8|Strict|C|31/38|31/38|31/38|
|O8|Strict|K|34/38|34/34|34/34|
|O8|Strict|U|29/38|29/29|29/29|
|O8|Strict|H|36/38|0/2|0/1|
|O8|Strict|KU|63/76|63/63|63/63|
|O8|Strict|overall|130/152|94/103|94/102|
|O8|FloatTol|C|31/38|31/38|31/38|
|O8|FloatTol|K|34/38|34/34|34/34|
|O8|FloatTol|U|29/38|29/29|29/29|
|O8|FloatTol|H|36/38|0/2|0/1|
|O8|FloatTol|KU|63/76|63/63|63/63|
|O8|FloatTol|overall|130/152|94/103|94/102|
|O5|Strict|C|21/28|21/28|21/28|
|O5|Strict|K|22/28|22/25|22/25|
|O5|Strict|U|18/28|18/23|18/22|
|O5|Strict|H|26/28|0/2|NA (0/0)|
|O5|Strict|KU|40/56|40/48|40/47|
|O5|Strict|overall|87/112|61/78|61/75|
|O5|FloatTol|C|24/28|24/28|24/28|
|O5|FloatTol|K|25/28|25/25|25/25|
|O5|FloatTol|U|21/28|21/23|21/22|
|O5|FloatTol|H|26/28|0/2|NA (0/0)|
|O5|FloatTol|KU|46/56|46/48|46/47|
|O5|FloatTol|overall|96/112|70/78|70/75|
|O13|Strict|C|52/66|52/66|52/66|
|O13|Strict|K|56/66|56/59|56/59|
|O13|Strict|U|47/66|47/52|47/51|
|O13|Strict|H|62/66|0/4|0/1|
|O13|Strict|KU|103/132|103/111|103/110|
|O13|Strict|overall|217/264|155/181|155/177|
|O13|FloatTol|C|55/66|55/66|55/66|
|O13|FloatTol|K|59/66|59/59|59/59|
|O13|FloatTol|U|50/66|50/52|50/51|
|O13|FloatTol|H|62/66|0/4|0/1|
|O13|FloatTol|KU|109/132|109/111|109/110|
|O13|FloatTol|overall|226/264|164/181|164/177|
|O11|Strict|C|46/54|46/54|46/54|
|O11|Strict|K|49/54|49/49|49/49|
|O11|Strict|U|40/54|40/42|40/41|
|O11|Strict|H|51/54|0/3|0/1|
|O11|Strict|KU|89/108|89/91|89/90|
|O11|Strict|overall|186/216|135/148|135/145|
|O11|FloatTol|C|46/54|46/54|46/54|
|O11|FloatTol|K|49/54|49/49|49/49|
|O11|FloatTol|U|40/54|40/42|40/41|
|O11|FloatTol|H|51/54|0/3|0/1|
|O11|FloatTol|KU|89/108|89/91|89/90|
|O11|FloatTol|overall|186/216|135/148|135/145|
|O146|Strict|C|30/37|30/37|30/37|
|O146|Strict|K|32/36|32/32|32/32|
|O146|Strict|U|28/37|28/28|28/28|
|O146|Strict|H|34/36|0/2|0/1|
|O146|Strict|KU|60/73|60/60|60/60|
|O146|Strict|overall|124/146|90/99|90/98|
|O146|FloatTol|C|30/37|30/37|30/37|
|O146|FloatTol|K|32/36|32/32|32/32|
|O146|FloatTol|U|28/37|28/28|28/28|
|O146|FloatTol|H|34/36|0/2|0/1|
|O146|FloatTol|KU|60/73|60/60|60/60|
|O146|FloatTol|overall|124/146|90/99|90/98|
|G146|Strict|C|32/37|32/35|32/35|
|G146|Strict|K|36/36|36/36|36/36|
|G146|Strict|U|37/37|37/37|37/37|
|G146|Strict|H|36/36|NA (0/0)|NA (0/0)|
|G146|Strict|KU|73/73|73/73|73/73|
|G146|Strict|overall|141/146|105/108|105/108|
|G146|FloatTol|C|32/37|32/35|32/35|
|G146|FloatTol|K|36/36|36/36|36/36|
|G146|FloatTol|U|37/37|37/37|37/37|
|G146|FloatTol|H|36/36|NA (0/0)|NA (0/0)|
|G146|FloatTol|KU|73/73|73/73|73/73|
|G146|FloatTol|overall|141/146|105/108|105/108|
|G152|Strict|C|32/38|32/35|32/35|
|G152|Strict|K|36/38|36/36|36/36|
|G152|Strict|U|37/38|37/37|37/37|
|G152|Strict|H|36/38|NA (0/0)|NA (0/0)|
|G152|Strict|KU|73/76|73/73|73/73|
|G152|Strict|overall|141/152|105/108|105/108|
|G152|FloatTol|C|32/38|32/35|32/35|
|G152|FloatTol|K|36/38|36/36|36/36|
|G152|FloatTol|U|37/38|37/37|37/37|
|G152|FloatTol|H|36/38|NA (0/0)|NA (0/0)|
|G152|FloatTol|KU|73/76|73/73|73/73|
|G152|FloatTol|overall|141/152|105/108|105/108|

## 归因和证据边界

primary_cause 沿用 I 的互斥类别，按评分另列。Strict 九个尾差失败经 FloatTol 复核通过，保留 scorer_false_rejection 标签。secondary_tags 是可共存观察，direct_evidence 含失配点及行为，lock_sha256 定位原记录。预标业务风险只能作为分类依据，主观意图 unknown。公式逻辑类表示与参考输出不符，不能确认具体推理错误。

valid_decision 检查格式，decision_ok 另看判分要求。无 first_cell 时位置未知。wrong_cell_edited 为禁止的实改（H 包含健康目标），other_cells_damaged 以非目标格实改为保护违例，业务损失未知。实改排除数值尾差。dynamic_verified 只看基准和第 5 至 8 点是否一致，独立于静态门槛。C 原式用目标公式字符串与金标逐字比对。

|主归因|Strict|FloatTol|
|---|---|---|
|business_judgment_error|9|9|
|error_detection_failure|15|15|
|localization_failure|2|2|
|localized_no_writeback|6|6|
|formula_logic_error|7|7|
|healthy_collateral_edit|4|4|
|missing_or_empty_delivery|0|0|
|scorer_false_rejection|9|0|
|infra_or_quota_error|6|6|
|pass|358|367|
