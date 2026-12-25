# M 线｜U 与 H 同过能增加多少排序信息？

model_calls=0 · approved=false · public_release=hold · external_model_input=hold

共同可用的 36 对上，OpenAI 同过 25 对，Gemini 同过 36 对。PSR 差为 −11/36，其绝对值大于 U 的 9/36 和 H 的 2/36 的绝对差。Gemini 双边全过，重配增量为零。OpenAI 的实际同过率比独立乘积低 1/72。差距扩大本身不能证明存在正配对效应。

同 13 目标中 B 与 B_crop 各同过 10 对，A* 同过 9 对。B_crop 与 A* 的边际均值持平，H 排名却与 PSR 相反。另一次 H 反转出现在计划 38 对的 B 布局，受基础设施计零影响。双口径重复出现的反转只代表同一对比。

## 口径与边界

Q08 和 T4 各 64 槽只取 32 个 U/H 槽。输入与提示摘要逐槽相同。T4 实际核验为 gemini-4-neon-medium，不能归作 high。Tier-2 T9A2 才是 high。OpenAI 按 gpt-6-luna medium 配置列示，历史身份未核实。T8B 两种交付协议各 16 对。原批 38 对对照保留 OpenAI 原分，Gemini 三个异常 U/H 槽逐槽计零，36 对则双方整对剔除。保守集排除 B7_016 和 B7_026。裁剪版空交按失败。

Tier-2 实测使用冻结 Strict 与 FloatTol 1e-12。Tier-1 使用 Q08、T8B 的 strict_main 和 T4 的 New_K4。离线基线使用 seed 0 的 passed。后两类缺少冻结 FloatTol 逐槽复评，记为不可用，不复制主分。基线直接读冻结 JSON，原批 B4/B5 逐槽数据来自 T5 的 agnostic_tier2_b0_b5.csv，B6 来自 P0B scores.json。来源与校验前缀见 JSON。

四格按双过、仅 U、仅 H、双败排列。固定边际后，随机重配的期望双过数为 nU×nH/N，率为 U×H。双侧 Fisher 累加概率不高于观测表的全部表。族内期望率为各族期望数之和除以 N。总增量等于族内增量加上族内期望率与全层期望率之差。All 层按目标×布局计对，族内可跨布局重配，单布局行固定布局。相关观测、重复子集与多次比较使 p 仅供描述。

单题或任一边际恒定时无法从配对获得额外区分，标为退化。其余层也可能恰好零增量，如 Q08 B 的 3/8。族内全部固定时另标 within_degenerate。汇总行与子集重叠，以下占比按表行计算，不代表独立样本占比。

|分组|层数|退化|退化占比|可变|零增量|族内零增量|族内固定|
|---|---:|---:|---:|---:|---:|---:|---:|
|all|123|87|70.73%|36|88|107|105|
|system=B4|21|21|100.00%|0|21|21|21|
|system=B5|21|21|100.00%|0|21|21|21|
|system=B6|21|19|90.48%|2|19|21|21|
|system=gemini-4-neon-high|12|8|66.67%|4|8|8|8|
|system=gemini-4-neon-medium|3|3|100.00%|0|3|3|3|
|system=gpt-6-luna medium|45|15|33.33%|30|16|33|31|
|score=FloatTol|24|11|45.83%|13|11|16|16|
|score=Strict|99|76|76.77%|23|77|91|89|
|layout=A*|41|28|68.29%|13|28|41|41|
|layout=All|39|23|58.97%|16|23|27|25|
|layout=B|41|36|87.80%|5|37|39|39|
|layout=B_crop|2|0|0.00%|2|0|0|0|

## 同题排名

差值按左减右，正数为左胜。末列依次比较 PSR 相对 U、H、均值的排序与绝对差。仅三布局对照允许布局不同，逐一匹配族与目标。

|左 / 右|口径|N|ΔU|ΔH|Δ均值|ΔPSR|排序与差距|
|---|---|---:|---:|---:|---:|---:|---|
|gpt-6-luna medium original64 All / gemini-4-neon-medium original64 All|Strict|16|-3/16|-3/8|-9/32|-1/2|same/wider · same/wider · same/wider|
|gpt-6-luna medium T8B-Strict All / gpt-6-luna medium T8B-Auto-KEEP All|Strict|16|1/4|1/8|3/16|1/4|same/equal · same/wider · same/wider|
|gpt-6-luna medium common36 All / gemini-4-neon-high common36 All|Strict|36|-1/4|-1/18|-11/72|-11/36|same/wider · same/wider · same/wider|
|gpt-6-luna medium old8 All / gemini-4-neon-high planned38 All|Strict|38|-4/19|0|-2/19|-9/38|same/wider · tie_broken/wider · same/wider|
|gpt-6-luna medium common36 All / gemini-4-neon-high common36 All|FloatTol|36|-1/4|-1/18|-11/72|-11/36|same/wider · same/wider · same/wider|
|gpt-6-luna medium old8 All / gemini-4-neon-high planned38 All|FloatTol|38|-4/19|0|-2/19|-9/38|same/wider · tie_broken/wider · same/wider|
|gpt-6-luna medium original64 A* / gemini-4-neon-medium original64 A*|Strict|8|-1/8|-1/4|-3/16|-3/8|same/wider · same/wider · same/wider|
|gpt-6-luna medium T8B-Strict A* / gpt-6-luna medium T8B-Auto-KEEP A*|Strict|8|1/2|1/8|5/16|1/2|same/equal · same/wider · same/wider|
|gpt-6-luna medium common36 A* / gemini-4-neon-high common36 A*|Strict|18|-2/9|-1/9|-1/6|-1/3|same/wider · same/wider · same/wider|
|gpt-6-luna medium old8 A* / gemini-4-neon-high planned38 A*|Strict|19|-4/19|-1/19|-5/38|-5/19|same/wider · same/wider · same/wider|
|gpt-6-luna medium common36 A* / gemini-4-neon-high common36 A*|FloatTol|18|-2/9|-1/9|-1/6|-1/3|same/wider · same/wider · same/wider|
|gpt-6-luna medium old8 A* / gemini-4-neon-high planned38 A*|FloatTol|19|-4/19|-1/19|-5/38|-5/19|same/wider · same/wider · same/wider|
|gpt-6-luna medium original64 B / gemini-4-neon-medium original64 B|Strict|8|-1/4|-1/2|-3/8|-5/8|same/wider · same/wider · same/wider|
|gpt-6-luna medium T8B-Strict B / gpt-6-luna medium T8B-Auto-KEEP B|Strict|8|0|1/8|1/16|0|same/equal · tie_created/narrower · tie_created/narrower|
|gpt-6-luna medium common36 B / gemini-4-neon-high common36 B|Strict|18|-5/18|0|-5/36|-5/18|same/equal · tie_broken/wider · same/wider|
|gpt-6-luna medium old8 B / gemini-4-neon-high planned38 B|Strict|19|-4/19|1/19|-3/38|-4/19|same/equal · reversal/wider · same/wider|
|gpt-6-luna medium common36 B / gemini-4-neon-high common36 B|FloatTol|18|-5/18|0|-5/36|-5/18|same/equal · tie_broken/wider · same/wider|
|gpt-6-luna medium old8 B / gemini-4-neon-high planned38 B|FloatTol|19|-4/19|1/19|-3/38|-4/19|same/equal · reversal/wider · same/wider|
|gpt-6-luna medium crop13 B / gpt-6-luna medium crop13 B_crop|Strict|13|-1/13|2/13|1/26|0|tie_created/narrower · tie_created/narrower · tie_created/narrower|
|gpt-6-luna medium crop13 B / gpt-6-luna medium crop13 A*|Strict|13|1/13|0|1/26|1/13|same/equal · tie_broken/wider · same/wider|
|gpt-6-luna medium crop13 B_crop / gpt-6-luna medium crop13 A*|Strict|13|2/13|-2/13|0|1/13|same/narrower · reversal/narrower · tie_broken/wider|
|gpt-6-luna medium crop13 B / gpt-6-luna medium crop13 B_crop|FloatTol|13|-1/13|2/13|1/26|0|tie_created/narrower · tie_created/narrower · tie_created/narrower|
|gpt-6-luna medium crop13 B / gpt-6-luna medium crop13 A*|FloatTol|13|1/13|0|1/26|1/13|same/equal · tie_broken/wider · same/wider|
|gpt-6-luna medium crop13 B_crop / gpt-6-luna medium crop13 A*|FloatTol|13|2/13|-2/13|0|1/13|same/narrower · reversal/narrower · tie_broken/wider|

## 各层精确结果

率和 p 以最简分数表示。CSV 另存边际、期望数、差值及分解。

|系统|层|批次|评分|布局|N|四格|PSR|随机期望|增量|族内期望|族内增量|p|退化原因或可变|
|---|---|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|
|B4|2|Batch10|Strict|A*|1|0 0 1 0|0|0|0|0|0|1|singleton,U=0,H=1|
|B4|2|Batch10|Strict|All|2|0 0 2 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch10|Strict|B|1|0 0 1 0|0|0|0|0|0|1|singleton,U=0,H=1|
|B4|2|Batch7|Strict|A*|9|0 0 9 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch7|Strict|All|18|0 0 18 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch7|Strict|B|9|0 0 9 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch8|Strict|A*|5|0 0 5 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch8|Strict|All|10|0 0 10 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch8|Strict|B|5|0 0 5 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9|Strict|A*|2|0 0 2 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9|Strict|All|4|0 0 4 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9|Strict|B|2|0 0 2 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9+10|Strict|A*|3|0 0 3 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9+10|Strict|All|6|0 0 6 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|Batch9+10|Strict|B|3|0 0 3 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|new5|Strict|A*|14|0 0 14 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|new5|Strict|All|28|0 0 28 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|new5|Strict|B|14|0 0 14 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|old8|Strict|A*|19|0 0 19 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|old8|Strict|All|38|0 0 38 0|0|0|0|0|0|1|U=0,H=1|
|B4|2|old8|Strict|B|19|0 0 19 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|Batch10|Strict|A*|1|1 0 0 0|1|1|0|1|0|1|singleton,U=1,H=1|
|B5|2|Batch10|Strict|All|2|2 0 0 0|1|1|0|1|0|1|U=1,H=1|
|B5|2|Batch10|Strict|B|1|1 0 0 0|1|1|0|1|0|1|singleton,U=1,H=1|
|B5|2|Batch7|Strict|A*|9|1 0 8 0|1/9|1/9|0|1/9|0|1|H=1|
|B5|2|Batch7|Strict|All|18|2 0 16 0|1/9|1/9|0|1/9|0|1|H=1|
|B5|2|Batch7|Strict|B|9|1 0 8 0|1/9|1/9|0|1/9|0|1|H=1|
|B5|2|Batch8|Strict|A*|5|0 0 5 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|Batch8|Strict|All|10|0 0 10 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|Batch8|Strict|B|5|0 0 5 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|Batch9|Strict|A*|2|1 0 1 0|1/2|1/2|0|1/2|0|1|H=1|
|B5|2|Batch9|Strict|All|4|1 0 3 0|1/4|1/4|0|1/4|0|1|H=1|
|B5|2|Batch9|Strict|B|2|0 0 2 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|Batch9+10|Strict|A*|3|2 0 1 0|2/3|2/3|0|2/3|0|1|H=1|
|B5|2|Batch9+10|Strict|All|6|3 0 3 0|1/2|1/2|0|1/2|0|1|H=1|
|B5|2|Batch9+10|Strict|B|3|1 0 2 0|1/3|1/3|0|1/3|0|1|H=1|
|B5|2|new5|Strict|A*|14|1 0 13 0|1/14|1/14|0|1/14|0|1|H=1|
|B5|2|new5|Strict|All|28|2 0 26 0|1/14|1/14|0|1/14|0|1|H=1|
|B5|2|new5|Strict|B|14|1 0 13 0|1/14|1/14|0|1/14|0|1|H=1|
|B5|2|old8|Strict|A*|19|0 0 19 0|0|0|0|0|0|1|U=0,H=1|
|B5|2|old8|Strict|All|38|0 0 36 2|0|0|0|0|0|1|U=0|
|B5|2|old8|Strict|B|19|0 0 17 2|0|0|0|0|0|1|U=0|
|B6|2|Batch10|Strict|A*|1|1 0 0 0|1|1|0|1|0|1|singleton,U=1,H=1|
|B6|2|Batch10|Strict|All|2|1 0 1 0|1/2|1/2|0|1/2|0|1|H=1|
|B6|2|Batch10|Strict|B|1|0 0 1 0|0|0|0|0|0|1|singleton,U=0,H=1|
|B6|2|Batch7|Strict|A*|9|1 0 8 0|1/9|1/9|0|1/9|0|1|H=1|
|B6|2|Batch7|Strict|All|18|1 0 17 0|1/18|1/18|0|1/18|0|1|H=1|
|B6|2|Batch7|Strict|B|9|0 0 9 0|0|0|0|0|0|1|U=0,H=1|
|B6|2|Batch8|Strict|A*|5|0 0 2 3|0|0|0|0|0|1|U=0|
|B6|2|Batch8|Strict|All|10|0 0 7 3|0|0|0|0|0|1|U=0|
|B6|2|Batch8|Strict|B|5|0 0 5 0|0|0|0|0|0|1|U=0,H=1|
|B6|2|Batch9|Strict|A*|2|1 0 1 0|1/2|1/2|0|1/2|0|1|H=1|
|B6|2|Batch9|Strict|All|4|1 0 3 0|1/4|1/4|0|1/4|0|1|H=1|
|B6|2|Batch9|Strict|B|2|0 0 2 0|0|0|0|0|0|1|U=0,H=1|
|B6|2|Batch9+10|Strict|A*|3|2 0 1 0|2/3|2/3|0|2/3|0|1|H=1|
|B6|2|Batch9+10|Strict|All|6|2 0 4 0|1/3|1/3|0|1/3|0|1|H=1|
|B6|2|Batch9+10|Strict|B|3|0 0 3 0|0|0|0|0|0|1|U=0,H=1|
|B6|2|new5|Strict|A*|14|1 0 10 3|1/14|11/196|3/196|1/14|0|1|可变|
|B6|2|new5|Strict|All|28|1 0 24 3|1/28|25/784|3/784|1/28|0|1|可变|
|B6|2|new5|Strict|B|14|0 0 14 0|0|0|0|0|0|1|U=0,H=1|
|B6|2|old8|Strict|A*|19|0 0 13 6|0|0|0|0|0|1|U=0|
|B6|2|old8|Strict|All|38|0 0 23 15|0|0|0|0|0|1|U=0|
|B6|2|old8|Strict|B|19|0 0 10 9|0|0|0|0|0|1|U=0|
|gemini-4-neon-high|2|common36|FloatTol|A*|18|18 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|common36|FloatTol|All|36|36 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|common36|FloatTol|B|18|18 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|common36|Strict|A*|18|18 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|common36|Strict|All|36|36 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|common36|Strict|B|18|18 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-high|2|planned38|FloatTol|A*|19|18 1 0 0|18/19|18/19|0|18/19|0|1|U=1|
|gemini-4-neon-high|2|planned38|FloatTol|All|38|36 1 0 1|18/19|333/361|9/361|71/76|1/76|1/19|可变|
|gemini-4-neon-high|2|planned38|FloatTol|B|19|18 0 0 1|18/19|324/361|18/361|35/38|1/38|1/19|可变|
|gemini-4-neon-high|2|planned38|Strict|A*|19|18 1 0 0|18/19|18/19|0|18/19|0|1|U=1|
|gemini-4-neon-high|2|planned38|Strict|All|38|36 1 0 1|18/19|333/361|9/361|71/76|1/76|1/19|可变|
|gemini-4-neon-high|2|planned38|Strict|B|19|18 0 0 1|18/19|324/361|18/361|35/38|1/38|1/19|可变|
|gemini-4-neon-medium|1|original64|Strict|A*|8|8 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-medium|1|original64|Strict|All|16|16 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gemini-4-neon-medium|1|original64|Strict|B|8|8 0 0 0|1|1|0|1|0|1|U=1,H=1|
|gpt-6-luna medium|1|T8B-Auto-KEEP|Strict|A*|8|2 2 3 1|1/4|5/16|-1/16|1/4|0|1|可变|
|gpt-6-luna medium|1|T8B-Auto-KEEP|Strict|All|16|4 5 4 3|1/4|9/32|-1/32|1/4|0|1|可变|
|gpt-6-luna medium|1|T8B-Auto-KEEP|Strict|B|8|2 3 1 2|1/4|15/64|1/64|1/4|0|1|可变|
|gpt-6-luna medium|1|T8B-Strict|Strict|A*|8|6 2 0 0|3/4|3/4|0|3/4|0|1|U=1|
|gpt-6-luna medium|1|T8B-Strict|Strict|All|16|8 5 2 1|1/2|65/128|-1/128|1/2|0|1|可变|
|gpt-6-luna medium|1|T8B-Strict|Strict|B|8|2 3 2 1|1/4|5/16|-1/16|1/4|0|1|可变|
|gpt-6-luna medium|1|original64|Strict|A*|8|5 2 1 0|5/8|21/32|-1/32|5/8|0|1|可变|
|gpt-6-luna medium|1|original64|Strict|All|16|8 5 2 1|1/2|65/128|-1/128|1/2|0|1|可变|
|gpt-6-luna medium|1|original64|Strict|B|8|3 3 1 1|3/8|3/8|0|3/8|0|1|可变|
|gpt-6-luna medium|2|common36|FloatTol|A*|18|12 2 4 0|2/3|56/81|-2/81|2/3|0|1|可变|
|gpt-6-luna medium|2|common36|FloatTol|All|36|25 2 9 0|25/36|17/24|-1/72|17/24|-1/72|1|可变|
|gpt-6-luna medium|2|common36|FloatTol|B|18|13 0 5 0|13/18|13/18|0|13/18|0|1|H=1|
|gpt-6-luna medium|2|common36|Strict|A*|18|12 2 4 0|2/3|56/81|-2/81|2/3|0|1|可变|
|gpt-6-luna medium|2|common36|Strict|All|36|25 2 9 0|25/36|17/24|-1/72|17/24|-1/72|1|可变|
|gpt-6-luna medium|2|common36|Strict|B|18|13 0 5 0|13/18|13/18|0|13/18|0|1|H=1|
|gpt-6-luna medium|2|conservative11|FloatTol|A*|27|18 3 6 0|2/3|56/81|-2/81|2/3|0|1|可变|
|gpt-6-luna medium|2|conservative11|FloatTol|All|54|37 3 14 0|37/54|170/243|-7/486|113/162|-1/81|89/159|可变|
|gpt-6-luna medium|2|conservative11|FloatTol|B|27|19 0 8 0|19/27|19/27|0|19/27|0|1|H=1|
|gpt-6-luna medium|2|conservative11|Strict|A*|27|18 3 6 0|2/3|56/81|-2/81|2/3|0|1|可变|
|gpt-6-luna medium|2|conservative11|Strict|All|54|37 3 14 0|37/54|170/243|-7/486|113/162|-1/81|89/159|可变|
|gpt-6-luna medium|2|conservative11|Strict|B|27|19 0 8 0|19/27|19/27|0|19/27|0|1|H=1|
|gpt-6-luna medium|2|crop13|FloatTol|A*|13|9 0 4 0|9/13|9/13|0|9/13|0|1|H=1|
|gpt-6-luna medium|2|crop13|FloatTol|B|13|10 0 3 0|10/13|10/13|0|10/13|0|1|H=1|
|gpt-6-luna medium|2|crop13|FloatTol|B_crop|13|10 1 1 1|10/13|121/169|9/169|29/39|1/39|23/78|可变|
|gpt-6-luna medium|2|crop13|Strict|A*|13|9 0 4 0|9/13|9/13|0|9/13|0|1|H=1|
|gpt-6-luna medium|2|crop13|Strict|B|13|10 0 3 0|10/13|10/13|0|10/13|0|1|H=1|
|gpt-6-luna medium|2|crop13|Strict|B_crop|13|10 1 1 1|10/13|121/169|9/169|29/39|1/39|23/78|可变|
|gpt-6-luna medium|2|merged13|FloatTol|A*|33|22 4 7 0|2/3|754/1089|-28/1089|2/3|0|568/1023|可变|
|gpt-6-luna medium|2|merged13|FloatTol|All|66|46 4 16 0|23/33|775/1089|-16/1089|70/99|-1/99|727/1287|可变|
|gpt-6-luna medium|2|merged13|FloatTol|B|33|24 0 9 0|8/11|8/11|0|8/11|0|1|H=1|
|gpt-6-luna medium|2|merged13|Strict|A*|33|22 4 7 0|2/3|754/1089|-28/1089|2/3|0|568/1023|可变|
|gpt-6-luna medium|2|merged13|Strict|All|66|43 4 19 0|43/66|1457/2178|-19/1089|265/396|-7/396|9491/30030|可变|
|gpt-6-luna medium|2|merged13|Strict|B|33|21 0 12 0|7/11|7/11|0|7/11|0|1|H=1|
|gpt-6-luna medium|2|new5|FloatTol|A*|14|9 2 3 0|9/14|33/49|-3/98|9/14|0|1|可变|
|gpt-6-luna medium|2|new5|FloatTol|All|28|19 2 7 0|19/28|39/56|-1/56|115/168|-1/168|1|可变|
|gpt-6-luna medium|2|new5|FloatTol|B|14|10 0 4 0|5/7|5/7|0|5/7|0|1|H=1|
|gpt-6-luna medium|2|new5|Strict|A*|14|9 2 3 0|9/14|33/49|-3/98|9/14|0|1|可变|
|gpt-6-luna medium|2|new5|Strict|All|28|16 2 10 0|4/7|117/196|-5/196|25/42|-1/42|11/21|可变|
|gpt-6-luna medium|2|new5|Strict|B|14|7 0 7 0|1/2|1/2|0|1/2|0|1|H=1|
|gpt-6-luna medium|2|old8|FloatTol|A*|19|13 2 4 0|13/19|255/361|-8/361|13/19|0|1|可变|
|gpt-6-luna medium|2|old8|FloatTol|All|38|27 2 9 0|27/38|261/361|-9/722|55/76|-1/76|1|可变|
|gpt-6-luna medium|2|old8|FloatTol|B|19|14 0 5 0|14/19|14/19|0|14/19|0|1|H=1|
|gpt-6-luna medium|2|old8|Strict|A*|19|13 2 4 0|13/19|255/361|-8/361|13/19|0|1|可变|
|gpt-6-luna medium|2|old8|Strict|All|38|27 2 9 0|27/38|261/361|-9/722|55/76|-1/76|1|可变|
|gpt-6-luna medium|2|old8|Strict|B|19|14 0 5 0|14/19|14/19|0|14/19|0|1|H=1|
