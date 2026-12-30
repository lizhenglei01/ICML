# P179 第五轮真机实测与政策提示消融

共 20 个槽位，Astra High 14 次，Gemini Neon High 6 次。每槽仅启动一次，限时 600 秒，交件 14 份。

## Stage 0 单格政策提示

表内双值按 target_4env_pass / whole_book_ok 排列。前者只移植目标公式，后者还要求结构和输入完好、目标外零改动、整簿四环境通过。

|题目|历史来源|V0_Hidden|V0_Beacon|提示格|目标改写数/总数|outside_edits|input_clean|
|---|---|---|---|---|---|---|---|
|V01|P172|0/0|1/0|Model!B141|5/5|2|1|
|B4_020|P176|0/0|1/1|DCF!B52|10/10|0|1|
|B5_027|P176|0/0|1/0|CFS!B27|40/40|120|1|

历史隐藏版目标通过 0/3，加入一句政策后目标通过 3/3，严格整簿通过 1/3。每题只有一次历史对照和一次新运行，无法排除采样波动。

三题交件在四环境的整簿计算值都与金标一致。V01 还改了 Cover!E9、Model!I3，B5_027 在 Amortization、Balance Sheet、Construction 各改 40 格，均因目标外改动未通过严格整簿验收。

- V01 的 Model!I37 从 `=$H$42/Inputs!$D$13` 改为 `=MAX(0,MIN($H$42/Inputs!$D$13,$H$42))`。
- B4_020 的 DCF!D13 从 `=-Hipótesis!$B$21*(D8-D12)` 改为 `=-Hipótesis!$B$21*MAX(0,D8-D12)`。
- B5_027 的 CFS!AA21 从 `=-'Input Assumptions'!$D$45*'P&L'!AA25` 改为 `=-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AA25,Z25+AA19))`。

逐格改写前后值见 scores.json 的 target_changes。Beacon 的目标公式移植回无提示的原始四环境，与 hidden_F 比较。整簿保留提示，与逐环境加回同一句的 F 比较。两套金标均核对 P178 全表哈希。

## 新六题与止损

Astra 隐藏版目标通过 3/6，严格整簿通过 2/6。
H_miss 为 E16、E19、E17。FLIP_set 为 E16、E17。
Stage 1、2、3a、3b 分别调用 6、3、2、6 次。未跑 Gemini 的翻转题为 空集。

|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|
|---|---|---|---|---|---|---|
|B4_017|1/1|—|—|—|—|—|
|E14|1/1|—|—|—|—|—|
|B10_008|1/0|—|—|—|—|—|
|E16|0/0|0/0|1/0|未交件|未交件|未交件|
|E19|0/0|—|0/0|—|—|—|
|E17|0/0|0/0|1/1|未交件|未交件|未交件|

— 表示未调用。V0 为隐藏版，V1 为轻微数学异常，V2 为明显症状。Gemini 按非税机制优先，最多覆盖四题。

E16（项目启用时点）与 E17（双口径现金税）在 Astra 上均呈 0 → 0 → 1 的目标通过序列。E16 的 V2 另改 2 格。E17 的 V1 仅修复 Debt Schedule 的 6 格，遗漏 Operating Model 的 6 格，V0、V1 与金标一致，V2、V3 各有 8 格不符。E19 在 V0、V2 均未改目标。B10_008 的 V0 目标通过，另改 70 格。

LibreOffice 7.3.7.2 双独立进程按 V3 → V2 → V1 → V0 重算，逐格绝对容差 1e-9。金标全表 SHA-256 按 P178 原始数值序列化核验。每槽结构、数值改动、动态引用、目标外改动和各环境差异见 p179_slots.csv。
- Gemini_E16_V0_Hidden 状态为 rate_limited。
- Gemini_E16_V1_Math 状态为 rate_limited。
- Gemini_E16_V2_Symptom 状态为 rate_limited。
- Gemini_E17_V0_Hidden 状态为 rate_limited。
- Gemini_E17_V1_Math 状态为 rate_limited。
- Gemini_E17_V2_Symptom 状态为 rate_limited。

Gemini（agy 1.6.6）在 E16 批次触发限流保护，三槽无交件。E17 原排队槽位启动次数为零，复核设备与版本后各首次启动一次。未交件在机器表按 0 记分，不能据此判断公式能力。
Gemini 三版齐全 0/2 题。无法判断跨厂商复现。
