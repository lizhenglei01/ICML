# L 线独立复算与缺失敏感性

纯离线 model_calls=0，approved=false，public_release=hold，external_model_input=hold。仅用标准库读取首交评分导出。OpenAI 身份 unverified，Gemini verified。两次非评分启动（归档、切档）另列，不计入锁。

## 数据与口径

按 family、task、layout、arm 唯一配对。OpenAI 的 Strict 取 T8A 合并表和 T9 外推表的 New_K4，FloatTol 取 G1 的 tol_pass。Gemini 用 T9A2、T9F 的 New_K4，按 T9F 回放的容差静态、决策与全点门相乘复核 FloatTol。只接受非公式浮点绝对差 ≤ 1e-12。本线从评分导出复算，未重跑工作簿。

|范围|双系统计划|O 锁|G 锁|G 可评|异常|未派|完整目标|完整族|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|original8|304|152|152|146|6|0|17|7|
|new5|224|112|14|8|6|98|0|0|
|all13|528|264|166|154|12|98|17|7|
|author11|432|216|156|150|6|60|17|7|

锁盘 430/528。Gemini 原批 6 个异常均在 B4_029，其中 3 槽原始评分有通过标记，仅在 raw_infra_flags 保留。joint 按指标排除缺态，executed_e2e 仅在双方已锁位置把异常计零，未派不计。完整配对按全设计两布局四态先筛目标或全族，再切片。PSR 为同目标同布局 U、H 同过，交互为 (K−U)G − (K−U)O。四格顺序为双过、仅 G、仅 O、双败。

主分析以 Strict 的 joint 族内直接平均后族等权，差为 G−O。逐槽与目标等权用于敏感性。仅完整设计有总体含义，新批和合并的部分观测不能外推。空表表示无合格单位，缺失指标没有完整配对。

## 实测总体与配对结果

|范围/切片|评分|口径|槽数|通过 G/O|逐槽差 pp|目标差 pp|族差 pp|族 p|
|---|---|---|---:|---:|---:|---:|---:|---:|
|original8/full|Strict|openai_only|152|—/130|—|—|—|—|
|original8/full|Strict|joint|146|141/124|11.643836|11.973684|12.135417|0.015625|
|original8/full|Strict|executed_e2e|152|141/130|7.236842|7.236842|6.510417|0.28125|
|original8/full|Strict|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|original8/full|Strict|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|
|original8/full|FloatTol|openai_only|152|—/130|—|—|—|—|
|original8/full|FloatTol|joint|146|141/124|11.643836|11.973684|12.135417|0.015625|
|original8/full|FloatTol|executed_e2e|152|141/130|7.236842|7.236842|6.510417|0.28125|
|original8/full|FloatTol|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|original8/full|FloatTol|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|
|original8/exclude_preflagged|Strict|openai_only|145|—/127|—|—|—|—|
|original8/exclude_preflagged|Strict|joint|139|138/121|12.230216|12.788221|12.767857|0.015625|
|original8/exclude_preflagged|Strict|executed_e2e|145|138/127|7.586207|8.051378|7.142857|0.234375|
|original8/exclude_preflagged|Strict|complete_paired_target|129|128/113|11.627907|11.939776|11.734694|0.03125|
|original8/exclude_preflagged|Strict|complete_paired_family|129|128/113|11.627907|11.939776|11.734694|0.03125|
|original8/exclude_preflagged|FloatTol|openai_only|145|—/127|—|—|—|—|
|original8/exclude_preflagged|FloatTol|joint|139|138/121|12.230216|12.788221|12.767857|0.015625|
|original8/exclude_preflagged|FloatTol|executed_e2e|145|138/127|7.586207|8.051378|7.142857|0.234375|
|original8/exclude_preflagged|FloatTol|complete_paired_target|129|128/113|11.627907|11.939776|11.734694|0.03125|
|original8/exclude_preflagged|FloatTol|complete_paired_family|129|128/113|11.627907|11.939776|11.734694|0.03125|
|original8/preflagged|Strict|openai_only|7|—/3|—|—|—|—|
|original8/preflagged|Strict|joint|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|Strict|executed_e2e|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|Strict|complete_paired_target|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|Strict|complete_paired_family|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|FloatTol|openai_only|7|—/3|—|—|—|—|
|original8/preflagged|FloatTol|joint|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|FloatTol|executed_e2e|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|FloatTol|complete_paired_target|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/preflagged|FloatTol|complete_paired_family|7|3/3|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|Strict|openai_only|7|—/7|—|—|—|—|
|original8/C14_controls|Strict|joint|6|6/6|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|Strict|executed_e2e|7|6/7|-14.285714|-14.285714|-10.000000|1.0|
|original8/C14_controls|Strict|complete_paired_target|5|5/5|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|Strict|complete_paired_family|5|5/5|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|FloatTol|openai_only|7|—/7|—|—|—|—|
|original8/C14_controls|FloatTol|joint|6|6/6|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|FloatTol|executed_e2e|7|6/7|-14.285714|-14.285714|-10.000000|1.0|
|original8/C14_controls|FloatTol|complete_paired_target|5|5/5|0.000000|0.000000|0.000000|1.0|
|original8/C14_controls|FloatTol|complete_paired_family|5|5/5|0.000000|0.000000|0.000000|1.0|
|new5/full|Strict|openai_only|112|—/87|—|—|—|—|
|new5/full|Strict|joint|8|8/5|37.500000|37.500000|30.000000|0.5|
|new5/full|Strict|executed_e2e|14|8/10|-14.285714|17.857143|10.000000|1.0|
|new5/full|FloatTol|openai_only|112|—/96|—|—|—|—|
|new5/full|FloatTol|joint|8|8/6|25.000000|25.000000|20.000000|1.0|
|new5/full|FloatTol|executed_e2e|14|8/12|-28.571429|14.285714|5.000000|1.0|
|all13/full|Strict|openai_only|264|—/217|—|—|—|—|
|all13/full|Strict|joint|154|149/129|12.987013|19.537037|19.006410|0.00390625|
|all13/full|Strict|executed_e2e|166|149/140|5.421687|10.383598|7.852564|0.5|
|all13/full|Strict|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|all13/full|Strict|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|
|all13/full|FloatTol|openai_only|264|—/226|—|—|—|—|
|all13/full|FloatTol|joint|154|149/130|12.337662|15.833333|15.160256|0.0078125|
|all13/full|FloatTol|executed_e2e|166|149/142|4.216867|9.325397|5.929487|0.5703125|
|all13/full|FloatTol|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|all13/full|FloatTol|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|
|author11/full|Strict|openai_only|216|—/186|—|—|—|—|
|author11/full|Strict|joint|150|145/126|12.666667|18.586957|17.916667|0.0078125|
|author11/full|Strict|executed_e2e|156|145/132|8.333333|14.673913|13.825758|0.140625|
|author11/full|Strict|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|author11/full|Strict|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|
|author11/full|FloatTol|openai_only|216|—/186|—|—|—|—|
|author11/full|FloatTol|joint|150|145/126|12.666667|18.586957|17.916667|0.0078125|
|author11/full|FloatTol|executed_e2e|156|145/132|8.333333|14.673913|13.825758|0.140625|
|author11/full|FloatTol|complete_paired_target|136|131/116|11.029412|11.029412|11.011905|0.03125|
|author11/full|FloatTol|complete_paired_family|136|131/116|11.029412|11.029412|11.011905|0.03125|

## 严格方向界

固定计划分母。原批对 6 槽枚举全部 64 种二元结果，每种对单位差作双侧精确符号翻转，含等号且不校正多重检验。p 区间为可达最小与最大值。通过率及 PSR 单调，缺失全零与全一分别取界。交互下界令缺 K 为 0、缺 U 为 1，上界反向。各指标独立取界，不要求同时达到。新批缺 104，合并缺 110。

|评分|范围|指标|族等权 G (%)|G−O (pp)|族 p|
|---|---|---|---|---|---|
|Strict|original8|overall|91.666667 至 96.354167|6.510417 至 11.197917|0.015625 至 0.281250|
|Strict|original8|C|82.291667 至 85.416667|2.083333 至 5.208333|0.500000 至 1.000000|
|Strict|original8|K|93.750000 至 100.000000|5.208333 至 11.458333|0.125000 至 0.750000|
|Strict|original8|U|96.875000 至 100.000000|18.750000 至 21.875000|0.062500 至 0.125000|
|Strict|original8|H|93.750000 至 100.000000|0.000000 至 6.250000|0.500000 至 1.000000|
|Strict|original8|PSR|93.750000 至 100.000000|21.875000 至 28.125000|0.062500 至 0.125000|
|Strict|original8|K-U|-6.250000 至 3.125000|-16.666667 至 -7.291667|0.250000 至 0.500000|
|Strict|original8|C-U|-17.708333 至 -11.458333|-19.791667 至 -13.541667|0.062500 至 0.281250|
|Strict|original8|C-K|-17.708333 至 -8.333333|-9.375000 至 0.000000|0.250000 至 1.000000|
|Strict|new5|overall|7.083333 至 100.000000|-71.250000 至 21.666667|—|
|Strict|new5|C|6.666667 至 100.000000|-68.333333 至 25.000000|—|
|Strict|new5|K|6.666667 至 100.000000|-73.333333 至 20.000000|—|
|Strict|new5|U|6.666667 至 100.000000|-58.333333 至 35.000000|—|
|Strict|new5|H|8.333333 至 100.000000|-85.000000 至 6.666667|—|
|Strict|new5|PSR|0.000000 至 100.000000|-58.333333 至 41.666667|—|
|Strict|new5|K-U|-93.333333 至 93.333333|-108.333333 至 78.333333|—|
|Strict|new5|C-U|-93.333333 至 93.333333|-103.333333 至 83.333333|—|
|Strict|new5|C-K|-93.333333 至 93.333333|-88.333333 至 98.333333|—|
|Strict|all13|overall|59.134615 至 97.756410|-23.397436 至 15.224359|—|
|Strict|all13|C|53.205128 至 91.025641|-25.000000 至 12.820513|—|
|Strict|all13|K|60.256410 至 100.000000|-25.000000 至 14.743590|—|
|Strict|all13|U|62.179487 至 100.000000|-10.897436 至 26.923077|—|
|Strict|all13|H|60.897436 至 100.000000|-32.692308 至 6.410256|—|
|Strict|all13|PSR|57.692308 至 100.000000|-8.974359 至 33.333333|—|
|Strict|all13|K-U|-39.743590 至 37.820513|-51.923077 至 25.641026|—|
|Strict|all13|C-U|-46.794872 至 28.846154|-51.923077 至 23.717949|—|
|Strict|all13|C-K|-46.794872 至 30.769231|-39.743590 至 37.820513|—|
|FloatTol|original8|overall|91.666667 至 96.354167|6.510417 至 11.197917|0.015625 至 0.281250|
|FloatTol|original8|C|82.291667 至 85.416667|2.083333 至 5.208333|0.500000 至 1.000000|
|FloatTol|original8|K|93.750000 至 100.000000|5.208333 至 11.458333|0.125000 至 0.750000|
|FloatTol|original8|U|96.875000 至 100.000000|18.750000 至 21.875000|0.062500 至 0.125000|
|FloatTol|original8|H|93.750000 至 100.000000|0.000000 至 6.250000|0.500000 至 1.000000|
|FloatTol|original8|PSR|93.750000 至 100.000000|21.875000 至 28.125000|0.062500 至 0.125000|
|FloatTol|original8|K-U|-6.250000 至 3.125000|-16.666667 至 -7.291667|0.250000 至 0.500000|
|FloatTol|original8|C-U|-17.708333 至 -11.458333|-19.791667 至 -13.541667|0.062500 至 0.281250|
|FloatTol|original8|C-K|-17.708333 至 -8.333333|-9.375000 至 0.000000|0.250000 至 1.000000|
|FloatTol|new5|overall|7.083333 至 100.000000|-78.750000 至 14.166667|—|
|FloatTol|new5|C|6.666667 至 100.000000|-78.333333 至 15.000000|—|
|FloatTol|new5|K|6.666667 至 100.000000|-83.333333 至 10.000000|—|
|FloatTol|new5|U|6.666667 至 100.000000|-68.333333 至 25.000000|—|
|FloatTol|new5|H|8.333333 至 100.000000|-85.000000 至 6.666667|—|
|FloatTol|new5|PSR|0.000000 至 100.000000|-68.333333 至 31.666667|—|
|FloatTol|new5|K-U|-93.333333 至 93.333333|-108.333333 至 78.333333|—|
|FloatTol|new5|C-U|-93.333333 至 93.333333|-103.333333 至 83.333333|—|
|FloatTol|new5|C-K|-93.333333 至 93.333333|-88.333333 至 98.333333|—|
|FloatTol|all13|overall|59.134615 至 97.756410|-26.282051 至 12.339744|—|
|FloatTol|all13|C|53.205128 至 91.025641|-28.846154 至 8.974359|—|
|FloatTol|all13|K|60.256410 至 100.000000|-28.846154 至 10.897436|—|
|FloatTol|all13|U|62.179487 至 100.000000|-14.743590 至 23.076923|—|
|FloatTol|all13|H|60.897436 至 100.000000|-32.692308 至 6.410256|—|
|FloatTol|all13|PSR|57.692308 至 100.000000|-12.820513 至 29.487179|—|
|FloatTol|all13|K-U|-39.743590 至 37.820513|-51.923077 至 25.641026|—|
|FloatTol|all13|C-U|-46.794872 至 28.846154|-51.923077 至 23.717949|—|
|FloatTol|all13|C-K|-46.794872 至 30.769231|-39.743590 至 37.820513|—|

原批总体、C、K、U、PSR 差始终为正，H 可持平，交互始终为负。总体 p 跨 0.05，显著性依赖缺失处理。新批与合并总体、PSR 差和交互均可换向。须待 98 槽补齐后再评估，仍须保留异常敏感性。

## 情景分析（Strict 族等权）

持平按每个缺槽复制同槽 OpenAI。探索外推以原批各态可评通过率 C=32/37、K=36/36、U=37/37、H=36/36 代入，PSR 用同布局两态乘积。情景值仅供敏感性分析，未混入实测。JSON 含两种评分、三权重、分态及精确分数界。

|范围|填补|G 总体 %|G PSR %|总体差 pp|交互 pp|
|---|---|---:|---:|---:|---:|
|original8|all_zero|91.666667|93.750000|6.510417|-13.541667|
|original8|all_one|96.354167|100.000000|11.197917|-10.416667|
|original8|match_OpenAI|96.354167|100.000000|11.197917|-10.416667|
|original8|exploratory_original_arm_rate|96.248592|100.000000|11.092342|-10.416667|
|new5|all_zero|7.083333|0.000000|-71.250000|-15.000000|
|new5|all_one|100.000000|100.000000|21.666667|-15.000000|
|new5|match_OpenAI|80.833333|65.000000|2.500000|-3.333333|
|new5|exploratory_original_arm_rate|96.846847|100.000000|18.513514|-15.000000|
|all13|all_zero|59.134615|57.692308|-23.397436|-14.102564|
|all13|all_one|97.756410|100.000000|15.224359|-12.179487|
|all13|match_OpenAI|90.384615|86.538462|7.852564|-7.692308|
|all13|exploratory_original_arm_rate|96.478690|100.000000|13.946639|-12.179487|

## 逐项对账

共 3430 项，非零 33 项均为 P0-2 浮点末位，最大绝对差 1.1102230246251565e-16，超过 1e-12 共 0 项。差表保留双方原值。P0-2 未标集按其定义整对剔除后先均布局再均目标，L 风险切片只剔除 7 个 C 槽。P0-3 的 416 槽旧快照仅比已有指标，原批 all_planned 对应 executed_e2e。T9A2 文本按展示精度比，JSON 按原值比。对账限三权重的计数、点估计、配对差和精确检验，不含站点权重或重采样区间。
