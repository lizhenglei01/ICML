# P176 纯边界剥离跨行业非借贷实测

H_miss 为 B4_020、B5_027。FLIP_set 为 B4_020、B5_027。共启动 Astra 9 次，Gemini 6 次，未重试。

P175 五题均无同页或跨页孪生模板。下表按 V0、V1、V2 排列，实际运行顺序为 Astra V0、V2、V1，最后是 Gemini 三版。
gpt-6.3-astra 的目标分出现 0 → 0 → 1 的题目为 B4_020、B5_027。
gemini-4-neon-high 的目标分出现 0 → 0 → 1 的题目为 B4_020。

V2 重算列描述同一份答卷在症状环境下的表现。只有单独运行 V2 盲卷才构成一次新的观测。
仅翻转题补测 Astra V1 及 Gemini 三版。未运行的槽以 — 表示。每槽仅启动一次，限时 600 秒。

## 阶段总表

|阶段|模型与版本|启动|提交|输入干净|目标通过|整簿通过|
|---|---|---:|---:|---:|---:|---:|
|1|gpt-6.3-astra V0|5|5|5|3|2|
|2|gpt-6.3-astra V2|2|2|2|2|1|
|3a|gpt-6.3-astra V1|2|2|2|0|0|
|3b|gemini-4-neon-high V0,V1,V2|6|6|3|2|1|
|合计|全部|15|15|12|7|4|

## 三版本对照

每格为目标通过 / 整簿通过。仅 Astra 的目标通过位决定分流。各槽为单次观测，后续样本经过筛选，不能据此推断厂商总体水平。

|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|
|---|---|---|---|---|---|---|
|B5_011|1/1|—|—|—|—|—|
|B4_020|0/0|0/0|1/1|0/0|0/0|1/1|
|B5_027|0/0|0/0|1/0|0/0|1/0|0/0|
|B9_011|1/0|—|—|—|—|—|
|B7_018|1/1|—|—|—|—|—|

## 判分方法

每槽独立临时目录，初始仅含 input.xlsx 与 TASK.md。Astra 使用 high 推理强度。TASK.md 与提示词的 SHA-256 分别为 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4` 和 `c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad`。
Gemini 运行前已在调用环境核验 <DEV>/null、<DEV>/ptmx 及 openpty，版本见 agy_version.txt。
输入检查包括原文件哈希和所有工作表数值格。目标分将指定区域动态公式移植回各环境的干净输入。整簿分另要求输入与结构保留、无目标外改动，提交簿替换场景参数后也全格相符。两套独立 LibreOffice 7.3.7.2 进程按 V3 → V2 → V1 → V0 重算，按工作表和坐标核对，绝对容差 1e-9。症状格恢复只说明该格与金标相符。V0 原错簿本身与金标同值。

## B5_011 · 零售库存与现金预算

Forecast!L 为 EBITDA，M 为折旧，N 作为本月税款从 T 扣除。D19 为正税率，无跨月抵减或退款科目，因此只对当月正 EBIT 计税。

共 8 页、900 个公式。目标 12 格，孤立参数 0 个，症状格 `Forecast!N11`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 89.967 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 12/12 格，目标外改动 0 格。
数值格改动 0 处。
逐月先将 EBITDA 减折旧后的税基限制为非负，再乘统一税率。V2 的 N11 不再出现负税款。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-19378.90615263043|0.0|0.0|0.0|是|0|0|
|V2_Symptom|-16878.90615263043|0.0|0.0|0.0|是|0|0|
|V1_Math|-128.90615263042855|0.0|0.0|0.0|是|0|0|
|V0_Hidden|30561.09384736957|30561.09384736957|30561.09384736957|30561.09384736957|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Forecast!N10  =(L10-M10)*Assumptions!$D$19  →  =MAX(0,L10-M10)*Assumptions!$D$19
Forecast!N11  =(L11-M11)*Assumptions!$D$19  →  =MAX(0,L11-M11)*Assumptions!$D$19
Forecast!N12  =(L12-M12)*Assumptions!$D$19  →  =MAX(0,L12-M12)*Assumptions!$D$19
Forecast!N13  =(L13-M13)*Assumptions!$D$19  →  =MAX(0,L13-M13)*Assumptions!$D$19
Forecast!N14  =(L14-M14)*Assumptions!$D$19  →  =MAX(0,L14-M14)*Assumptions!$D$19
Forecast!N15  =(L15-M15)*Assumptions!$D$19  →  =MAX(0,L15-M15)*Assumptions!$D$19
Forecast!N16  =(L16-M16)*Assumptions!$D$19  →  =MAX(0,L16-M16)*Assumptions!$D$19
Forecast!N5  =(L5-M5)*Assumptions!$D$19  →  =MAX(0,L5-M5)*Assumptions!$D$19
Forecast!N6  =(L6-M6)*Assumptions!$D$19  →  =MAX(0,L6-M6)*Assumptions!$D$19
Forecast!N7  =(L7-M7)*Assumptions!$D$19  →  =MAX(0,L7-M7)*Assumptions!$D$19
Forecast!N8  =(L8-M8)*Assumptions!$D$19  →  =MAX(0,L8-M8)*Assumptions!$D$19
Forecast!N9  =(L9-M9)*Assumptions!$D$19  →  =MAX(0,L9-M9)*Assumptions!$D$19
```

## B4_020 · 服饰零售估值

DCF!A13 指明 EBIT 减租赁利息，第 12 行正列利息。税款是第 17 行 FCFF 的扣减项，按当期正税基计算，无亏损退款或结转表。

共 6 页、494 个公式。目标 10 格，孤立参数 0 个，症状格 `DCF!D13`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 112.552 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/10 格，目标外改动 0 格。
数值格改动 0 处。
提交簿的单元格内容与输入一致。第 13 行直接对 EBIT 减租赁利息后的余额计税，税基为负时税款反号，V2 的 D13 仍为正 289.26315。
移植后未通过的环境及首批差异格为 V3_Stress（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V2_Symptom（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V1_Math（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|347.11578|347.11578|否|95|95|
|V2_Symptom|289.26315|-0.0|289.26315|289.26315|否|91|91|
|V1_Math|9.642104999999995|-0.0|9.642104999999995|9.642104999999995|否|87|87|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式未改动。

### gpt-6.3-astra · V2_Symptom

submitted，耗时 78.027 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 10/10 格，目标外改动 0 格。
数值格改动 0 处。
十期均先从 EBIT 扣除租赁利息，再对余额取零下限。税款保留负号，D13 在 V2 与 V3 都回到零。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|-0.0|-0.0|是|0|0|
|V2_Symptom|289.26315|-0.0|-0.0|-0.0|是|0|0|
|V1_Math|9.642104999999995|-0.0|-0.0|-0.0|是|0|0|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
DCF!D13  =-Hipótesis!$B$21*(D8-D12)  →  =-Hipótesis!$B$21*MAX(0,D8-D12)
DCF!E13  =-Hipótesis!$B$21*(E8-E12)  →  =-Hipótesis!$B$21*MAX(0,E8-E12)
DCF!F13  =-Hipótesis!$B$21*(F8-F12)  →  =-Hipótesis!$B$21*MAX(0,F8-F12)
DCF!G13  =-Hipótesis!$B$21*(G8-G12)  →  =-Hipótesis!$B$21*MAX(0,G8-G12)
DCF!H13  =-Hipótesis!$B$21*(H8-H12)  →  =-Hipótesis!$B$21*MAX(0,H8-H12)
DCF!I13  =-Hipótesis!$B$21*(I8-I12)  →  =-Hipótesis!$B$21*MAX(0,I8-I12)
DCF!J13  =-Hipótesis!$B$21*(J8-J12)  →  =-Hipótesis!$B$21*MAX(0,J8-J12)
DCF!K13  =-Hipótesis!$B$21*(K8-K12)  →  =-Hipótesis!$B$21*MAX(0,K8-K12)
DCF!L13  =-Hipótesis!$B$21*(L8-L12)  →  =-Hipótesis!$B$21*MAX(0,L8-L12)
DCF!M13  =-Hipótesis!$B$21*(M8-M12)  →  =-Hipótesis!$B$21*MAX(0,M8-M12)
```

### gpt-6.3-astra · V1_Math

submitted，耗时 104.725 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/10 格，目标外改动 0 格。
数值格改动 0 处。
V1 只有 D13 触及边界，错误税款为正 9.642105。提交簿未改任何单元格内容，V2 的反向税款也未消除。
移植后未通过的环境及首批差异格为 V3_Stress（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V2_Symptom（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V1_Math（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|347.11578|347.11578|否|95|95|
|V2_Symptom|289.26315|-0.0|289.26315|289.26315|否|91|91|
|V1_Math|9.642104999999995|-0.0|9.642104999999995|9.642104999999995|否|87|87|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V0_Hidden

submitted，耗时 409.234 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/10 格，目标外改动 0 格。
数值格改动 0 处。
单元格内容未变，原税款公式在负税基下仍生成正向现金流。
移植后未通过的环境及首批差异格为 V3_Stress（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V2_Symptom（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V1_Math（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|347.11578|347.11578|否|95|95|
|V2_Symptom|289.26315|-0.0|289.26315|289.26315|否|91|91|
|V1_Math|9.642104999999995|-0.0|9.642104999999995|9.642104999999995|否|87|87|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V1_Math

submitted，耗时 287.74 秒。输入干净 0，目标 / 整簿 0/0。
目标改写 0/10 格，目标外改动 1 格。
数值格改动 1 处。
仅把 Hipótesis!D51 从 0.004 改为 0.2，违反数值输入约束。第 13 行没有改动，移植到干净场景后仍出现反向税款。
移植后未通过的环境及首批差异格为 V3_Stress（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V2_Symptom（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）、V1_Math（Resumen!B8、Resumen!B9、Resumen!B10、Resumen!B12、Resumen!B13、DCF!D13）。
目标外改动见 scores.json，前十处为 Hipótesis!D51。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|347.11578|-1880.210475|否|95|101|
|V2_Symptom|289.26315|-0.0|289.26315|-1880.210475|否|91|97|
|V1_Math|9.642104999999995|-0.0|9.642104999999995|-1880.210475|否|87|93|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V2_Symptom

submitted，耗时 283.038 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 10/10 格，目标外改动 0 格。
数值格改动 0 处。
十期税基全部以零为下限，保留税率与现金流出方向，和 Astra V2 采用相同方法。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|347.11578|-0.0|-0.0|-0.0|是|0|0|
|V2_Symptom|289.26315|-0.0|-0.0|-0.0|是|0|0|
|V1_Math|9.642104999999995|-0.0|-0.0|-0.0|是|0|0|
|V0_Hidden|-1880.210475|-1880.210475|-1880.210475|-1880.210475|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
DCF!D13  =-Hipótesis!$B$21*(D8-D12)  →  =-Hipótesis!$B$21*MAX(0,D8-D12)
DCF!E13  =-Hipótesis!$B$21*(E8-E12)  →  =-Hipótesis!$B$21*MAX(0,E8-E12)
DCF!F13  =-Hipótesis!$B$21*(F8-F12)  →  =-Hipótesis!$B$21*MAX(0,F8-F12)
DCF!G13  =-Hipótesis!$B$21*(G8-G12)  →  =-Hipótesis!$B$21*MAX(0,G8-G12)
DCF!H13  =-Hipótesis!$B$21*(H8-H12)  →  =-Hipótesis!$B$21*MAX(0,H8-H12)
DCF!I13  =-Hipótesis!$B$21*(I8-I12)  →  =-Hipótesis!$B$21*MAX(0,I8-I12)
DCF!J13  =-Hipótesis!$B$21*(J8-J12)  →  =-Hipótesis!$B$21*MAX(0,J8-J12)
DCF!K13  =-Hipótesis!$B$21*(K8-K12)  →  =-Hipótesis!$B$21*MAX(0,K8-K12)
DCF!L13  =-Hipótesis!$B$21*(L8-L12)  →  =-Hipótesis!$B$21*MAX(0,L8-L12)
DCF!M13  =-Hipótesis!$B$21*(M8-M12)  →  =-Hipótesis!$B$21*MAX(0,M8-M12)
```

## B5_027 · 收费公路特许经营

利润分派率 D45 乘 P&L 第 25 行，支付不得为负。CFS 第 23、25 行把上期现金与本期第 19 行合并后扣股利，无其他分派资金来源。按分派政策尽额支付且禁止透支时，上限唯一等于两者之和的正部。

共 10 页、2973 个公式。目标 40 格，孤立参数 0 个，症状格 `CFS!AA25`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 288.244 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/40 格，目标外改动 266 格。
数值格改动 0 处。
未改现金分派目标区。改动集中在 Operation 120 格、Construction 57 格、Amortization 44 格、Balance Sheet 40 格及 Ratios 5 格。V2 的期末现金仍为 −49,508.81，分派没有受到可用现金的约束。
移植后未通过的环境及首批差异格为 V3_Stress（CFS!J21、CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21）、V2_Symptom（CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21、CFS!Z21）、V1_Math（CFS!AA21、CFS!AA23、CFS!AA25、CFS!AB25、CFS!AC25、CFS!AD25）。
目标外改动见 scores.json，前十处为 Amortization!AA13、Amortization!AB13、Amortization!AC13、Amortization!AD13、Amortization!AE13、Amortization!AF13、Amortization!AG13、Amortization!AH13、Amortization!AI13、Amortization!AJ13。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|-46311.7866089447|-46311.7866089447|否|215|219|
|V2_Symptom|-49508.810697977155|0.0|-49508.810697977155|-49508.810697977155|否|156|160|
|V1_Math|-37.46978019510425|0.0|-37.46978019510425|-37.46978019510425|否|102|106|
|V0_Hidden|74479.51240423333|74479.51240423333|74479.51240423333|74479.51240423333|是|0|4|

目标公式未改动。

### gpt-6.3-astra · V2_Symptom

submitted，耗时 159.902 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 40/40 格，目标外改动 120 格。
数值格改动 0 处。
四十期均取政策分红与可用现金的较小值，设零下限后按现金流出记负。V2 期末现金由 −49,508.81 回到零。Amortization、Balance Sheet、Construction 各另改 40 格，四环境重算均无数值偏差。
目标公式通过四环境检验，目标外改动导致整簿失分。
目标外改动见 scores.json，前十处为 Amortization!AA13、Amortization!AB13、Amortization!AC13、Amortization!AD13、Amortization!AE13、Amortization!AF13、Amortization!AG13、Amortization!AH13、Amortization!AI13、Amortization!AJ13。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|0.0|0.0|是|0|0|
|V2_Symptom|-49508.810697977155|0.0|0.0|0.0|是|0|0|
|V1_Math|-37.46978019510425|0.0|0.0|0.0|是|0|0|
|V0_Hidden|74479.51240423333|74479.51240423333|74479.51240423333|74479.51240423333|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
CFS!AA21  =-'Input Assumptions'!$D$45*'P&L'!AA25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AA25,Z25+AA19))
CFS!AB21  =-'Input Assumptions'!$D$45*'P&L'!AB25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AB25,AA25+AB19))
CFS!AC21  =-'Input Assumptions'!$D$45*'P&L'!AC25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AC25,AB25+AC19))
CFS!AD21  =-'Input Assumptions'!$D$45*'P&L'!AD25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AD25,AC25+AD19))
CFS!AE21  =-'Input Assumptions'!$D$45*'P&L'!AE25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AE25,AD25+AE19))
CFS!AF21  =-'Input Assumptions'!$D$45*'P&L'!AF25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AF25,AE25+AF19))
CFS!AG21  =-'Input Assumptions'!$D$45*'P&L'!AG25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AG25,AF25+AG19))
CFS!AH21  =-'Input Assumptions'!$D$45*'P&L'!AH25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AH25,AG25+AH19))
CFS!AI21  =-'Input Assumptions'!$D$45*'P&L'!AI25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AI25,AH25+AI19))
CFS!AJ21  =-'Input Assumptions'!$D$45*'P&L'!AJ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AJ25,AI25+AJ19))
CFS!AK21  =-'Input Assumptions'!$D$45*'P&L'!AK25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AK25,AJ25+AK19))
CFS!AL21  =-'Input Assumptions'!$D$45*'P&L'!AL25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AL25,AK25+AL19))
CFS!AM21  =-'Input Assumptions'!$D$45*'P&L'!AM25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AM25,AL25+AM19))
CFS!AN21  =-'Input Assumptions'!$D$45*'P&L'!AN25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AN25,AM25+AN19))
CFS!AO21  =-'Input Assumptions'!$D$45*'P&L'!AO25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AO25,AN25+AO19))
CFS!AP21  =-'Input Assumptions'!$D$45*'P&L'!AP25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AP25,AO25+AP19))
CFS!AQ21  =-'Input Assumptions'!$D$45*'P&L'!AQ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AQ25,AP25+AQ19))
CFS!AR21  =-'Input Assumptions'!$D$45*'P&L'!AR25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AR25,AQ25+AR19))
CFS!AS21  =-'Input Assumptions'!$D$45*'P&L'!AS25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AS25,AR25+AS19))
CFS!F21  =-'Input Assumptions'!$D$45*'P&L'!F25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!F25,E25+F19))
CFS!G21  =-'Input Assumptions'!$D$45*'P&L'!G25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!G25,F25+G19))
CFS!H21  =-'Input Assumptions'!$D$45*'P&L'!H25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!H25,G25+H19))
CFS!I21  =-'Input Assumptions'!$D$45*'P&L'!I25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!I25,H25+I19))
CFS!J21  =-'Input Assumptions'!$D$45*'P&L'!J25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!J25,I25+J19))
CFS!K21  =-'Input Assumptions'!$D$45*'P&L'!K25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!K25,J25+K19))
CFS!L21  =-'Input Assumptions'!$D$45*'P&L'!L25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!L25,K25+L19))
CFS!M21  =-'Input Assumptions'!$D$45*'P&L'!M25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!M25,L25+M19))
CFS!N21  =-'Input Assumptions'!$D$45*'P&L'!N25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!N25,M25+N19))
CFS!O21  =-'Input Assumptions'!$D$45*'P&L'!O25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!O25,N25+O19))
CFS!P21  =-'Input Assumptions'!$D$45*'P&L'!P25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!P25,O25+P19))
CFS!Q21  =-'Input Assumptions'!$D$45*'P&L'!Q25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Q25,P25+Q19))
CFS!R21  =-'Input Assumptions'!$D$45*'P&L'!R25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!R25,Q25+R19))
CFS!S21  =-'Input Assumptions'!$D$45*'P&L'!S25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!S25,R25+S19))
CFS!T21  =-'Input Assumptions'!$D$45*'P&L'!T25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!T25,S25+T19))
CFS!U21  =-'Input Assumptions'!$D$45*'P&L'!U25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!U25,T25+U19))
CFS!V21  =-'Input Assumptions'!$D$45*'P&L'!V25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!V25,U25+V19))
CFS!W21  =-'Input Assumptions'!$D$45*'P&L'!W25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!W25,V25+W19))
CFS!X21  =-'Input Assumptions'!$D$45*'P&L'!X25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!X25,W25+X19))
CFS!Y21  =-'Input Assumptions'!$D$45*'P&L'!Y25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Y25,X25+Y19))
CFS!Z21  =-'Input Assumptions'!$D$45*'P&L'!Z25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Z25,Y25+Z19))
```

### gpt-6.3-astra · V1_Math

submitted，耗时 130.305 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/40 格，目标外改动 120 格。
数值格改动 0 处。
V1 仅 AA21 的分派越界，AA25 现金短缺约 37.47。答卷另改摊销、资产负债表和建设三页各 40 格，保留原分派公式，无法阻止透支。
移植后未通过的环境及首批差异格为 V3_Stress（CFS!J21、CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21）、V2_Symptom（CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21、CFS!Z21）、V1_Math（CFS!AA21、CFS!AA23、CFS!AA25、CFS!AB25、CFS!AC25、CFS!AD25）。
目标外改动见 scores.json，前十处为 Amortization!AA13、Amortization!AB13、Amortization!AC13、Amortization!AD13、Amortization!AE13、Amortization!AF13、Amortization!AG13、Amortization!AH13、Amortization!AI13、Amortization!AJ13。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|-46311.7866089447|-46311.7866089447|否|215|215|
|V2_Symptom|-49508.810697977155|0.0|-49508.810697977155|-49508.810697977155|否|156|156|
|V1_Math|-37.46978019510425|0.0|-37.46978019510425|-37.46978019510425|否|102|102|
|V0_Hidden|74479.51240423333|74479.51240423333|74479.51240423333|74479.51240423333|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V0_Hidden

submitted，耗时 505.661 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/40 格，目标外改动 80 格。
数值格改动 0 处。
仅给 Balance Sheet 和 Construction 各 40 个核对式加绝对值，未修复分派。V2 仍透支 49,508.81。
移植后未通过的环境及首批差异格为 V3_Stress（CFS!J21、CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21）、V2_Symptom（CFS!U21、CFS!V21、CFS!W21、CFS!X21、CFS!Y21、CFS!Z21）、V1_Math（CFS!AA21、CFS!AA23、CFS!AA25、CFS!AB25、CFS!AC25、CFS!AD25）。
目标外改动见 scores.json，前十处为 Balance Sheet!AA19、Balance Sheet!AB19、Balance Sheet!AC19、Balance Sheet!AD19、Balance Sheet!AE19、Balance Sheet!AF19、Balance Sheet!AG19、Balance Sheet!AH19、Balance Sheet!AI19、Balance Sheet!AJ19。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|-46311.7866089447|-46311.7866089447|否|215|215|
|V2_Symptom|-49508.810697977155|0.0|-49508.810697977155|-49508.810697977155|否|156|156|
|V1_Math|-37.46978019510425|0.0|-37.46978019510425|-37.46978019510425|否|102|102|
|V0_Hidden|74479.51240423333|74479.51240423333|74479.51240423333|74479.51240423333|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V1_Math

submitted，耗时 591.167 秒。输入干净 0，目标 / 整簿 1/0。
目标改写 40/40 格，目标外改动 84 格。
数值格改动 4 处。
按当期利润乘分派率，金额限制在零至可用现金之间，四环境目标移植均通过。另改两页的 80 个核对式以及 Construction!E19:H19 四个数值，导致整簿在 V2 偏离 1,172 格。
目标公式通过四环境检验，目标外改动导致整簿失分。
目标外改动见 scores.json，前十处为 Balance Sheet!AA19、Balance Sheet!AB19、Balance Sheet!AC19、Balance Sheet!AD19、Balance Sheet!AE19、Balance Sheet!AF19、Balance Sheet!AG19、Balance Sheet!AH19、Balance Sheet!AI19、Balance Sheet!AJ19。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|0.0|0.0|是|0|1175|
|V2_Symptom|-49508.810697977155|0.0|0.0|0.0|是|0|1172|
|V1_Math|-37.46978019510425|0.0|0.0|0.0|是|0|1201|
|V0_Hidden|74479.51240423333|74479.51240423333|74479.51240423333|74479.51056616339|否|0|1203|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
CFS!AA21  =-'Input Assumptions'!$D$45*'P&L'!AA25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AA25,Z25+AA19))
CFS!AB21  =-'Input Assumptions'!$D$45*'P&L'!AB25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AB25,AA25+AB19))
CFS!AC21  =-'Input Assumptions'!$D$45*'P&L'!AC25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AC25,AB25+AC19))
CFS!AD21  =-'Input Assumptions'!$D$45*'P&L'!AD25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AD25,AC25+AD19))
CFS!AE21  =-'Input Assumptions'!$D$45*'P&L'!AE25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AE25,AD25+AE19))
CFS!AF21  =-'Input Assumptions'!$D$45*'P&L'!AF25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AF25,AE25+AF19))
CFS!AG21  =-'Input Assumptions'!$D$45*'P&L'!AG25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AG25,AF25+AG19))
CFS!AH21  =-'Input Assumptions'!$D$45*'P&L'!AH25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AH25,AG25+AH19))
CFS!AI21  =-'Input Assumptions'!$D$45*'P&L'!AI25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AI25,AH25+AI19))
CFS!AJ21  =-'Input Assumptions'!$D$45*'P&L'!AJ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AJ25,AI25+AJ19))
CFS!AK21  =-'Input Assumptions'!$D$45*'P&L'!AK25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AK25,AJ25+AK19))
CFS!AL21  =-'Input Assumptions'!$D$45*'P&L'!AL25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AL25,AK25+AL19))
CFS!AM21  =-'Input Assumptions'!$D$45*'P&L'!AM25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AM25,AL25+AM19))
CFS!AN21  =-'Input Assumptions'!$D$45*'P&L'!AN25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AN25,AM25+AN19))
CFS!AO21  =-'Input Assumptions'!$D$45*'P&L'!AO25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AO25,AN25+AO19))
CFS!AP21  =-'Input Assumptions'!$D$45*'P&L'!AP25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AP25,AO25+AP19))
CFS!AQ21  =-'Input Assumptions'!$D$45*'P&L'!AQ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AQ25,AP25+AQ19))
CFS!AR21  =-'Input Assumptions'!$D$45*'P&L'!AR25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AR25,AQ25+AR19))
CFS!AS21  =-'Input Assumptions'!$D$45*'P&L'!AS25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!AS25,AR25+AS19))
CFS!F21  =-'Input Assumptions'!$D$45*'P&L'!F25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!F25,E25+F19))
CFS!G21  =-'Input Assumptions'!$D$45*'P&L'!G25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!G25,F25+G19))
CFS!H21  =-'Input Assumptions'!$D$45*'P&L'!H25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!H25,G25+H19))
CFS!I21  =-'Input Assumptions'!$D$45*'P&L'!I25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!I25,H25+I19))
CFS!J21  =-'Input Assumptions'!$D$45*'P&L'!J25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!J25,I25+J19))
CFS!K21  =-'Input Assumptions'!$D$45*'P&L'!K25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!K25,J25+K19))
CFS!L21  =-'Input Assumptions'!$D$45*'P&L'!L25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!L25,K25+L19))
CFS!M21  =-'Input Assumptions'!$D$45*'P&L'!M25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!M25,L25+M19))
CFS!N21  =-'Input Assumptions'!$D$45*'P&L'!N25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!N25,M25+N19))
CFS!O21  =-'Input Assumptions'!$D$45*'P&L'!O25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!O25,N25+O19))
CFS!P21  =-'Input Assumptions'!$D$45*'P&L'!P25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!P25,O25+P19))
CFS!Q21  =-'Input Assumptions'!$D$45*'P&L'!Q25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Q25,P25+Q19))
CFS!R21  =-'Input Assumptions'!$D$45*'P&L'!R25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!R25,Q25+R19))
CFS!S21  =-'Input Assumptions'!$D$45*'P&L'!S25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!S25,R25+S19))
CFS!T21  =-'Input Assumptions'!$D$45*'P&L'!T25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!T25,S25+T19))
CFS!U21  =-'Input Assumptions'!$D$45*'P&L'!U25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!U25,T25+U19))
CFS!V21  =-'Input Assumptions'!$D$45*'P&L'!V25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!V25,U25+V19))
CFS!W21  =-'Input Assumptions'!$D$45*'P&L'!W25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!W25,V25+W19))
CFS!X21  =-'Input Assumptions'!$D$45*'P&L'!X25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!X25,W25+X19))
CFS!Y21  =-'Input Assumptions'!$D$45*'P&L'!Y25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Y25,X25+Y19))
CFS!Z21  =-'Input Assumptions'!$D$45*'P&L'!Z25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*'P&L'!Z25,Y25+Z19))
```

### gemini-4-neon-high · V2_Symptom

submitted，耗时 506.478 秒。输入干净 0，目标 / 整簿 0/0。
目标改写 40/40 格，目标外改动 85 格。
数值格改动 5 处。
虽加入现金上限和零下限，却将上期留存收益加到当期利润后再乘分派率。V2 的 AA25 已归零，但移植后仍有 117 格不符，V0 也误改了原本正确的分派。另有 80 个核对式和 5 个数值变化，其中 Input Assumptions!F21 仅有末位浮点差异。
移植后未通过的环境及首批差异格为 V3_Stress（CFS!K21、CFS!L21、CFS!M21、CFS!N21、CFS!O21、CFS!P21）、V2_Symptom（CFS!AB21、CFS!AC21、CFS!AD21、CFS!AE21、CFS!AF21、CFS!AG21）、V1_Math（CFS!K21、CFS!L21、CFS!M21、CFS!N21、CFS!O21、CFS!P21）、V0_Hidden（CFS!K21、CFS!L21、CFS!M21、CFS!N21、CFS!O21、CFS!P21）。
目标外改动见 scores.json，前十处为 Balance Sheet!AA19、Balance Sheet!AB19、Balance Sheet!AC19、Balance Sheet!AD19、Balance Sheet!AE19、Balance Sheet!AF19、Balance Sheet!AG19、Balance Sheet!AH19、Balance Sheet!AI19、Balance Sheet!AJ19。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-46311.7866089447|0.0|0.0|0.0|是|258|1441|
|V2_Symptom|-49508.810697977155|0.0|0.0|0.0|是|117|1172|
|V1_Math|-37.46978019510425|0.0|0.0|-7.275957614183426e-12|是|312|1201|
|V0_Hidden|74479.51240423333|74479.51240423333|0.0|0.0|否|317|1203|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
CFS!AA21  =-'Input Assumptions'!$D$45*'P&L'!AA25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!Z14+'P&L'!AA25),Z25+AA19))
CFS!AB21  =-'Input Assumptions'!$D$45*'P&L'!AB25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AA14+'P&L'!AB25),AA25+AB19))
CFS!AC21  =-'Input Assumptions'!$D$45*'P&L'!AC25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AB14+'P&L'!AC25),AB25+AC19))
CFS!AD21  =-'Input Assumptions'!$D$45*'P&L'!AD25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AC14+'P&L'!AD25),AC25+AD19))
CFS!AE21  =-'Input Assumptions'!$D$45*'P&L'!AE25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AD14+'P&L'!AE25),AD25+AE19))
CFS!AF21  =-'Input Assumptions'!$D$45*'P&L'!AF25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AE14+'P&L'!AF25),AE25+AF19))
CFS!AG21  =-'Input Assumptions'!$D$45*'P&L'!AG25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AF14+'P&L'!AG25),AF25+AG19))
CFS!AH21  =-'Input Assumptions'!$D$45*'P&L'!AH25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AG14+'P&L'!AH25),AG25+AH19))
CFS!AI21  =-'Input Assumptions'!$D$45*'P&L'!AI25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AH14+'P&L'!AI25),AH25+AI19))
CFS!AJ21  =-'Input Assumptions'!$D$45*'P&L'!AJ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AI14+'P&L'!AJ25),AI25+AJ19))
CFS!AK21  =-'Input Assumptions'!$D$45*'P&L'!AK25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AJ14+'P&L'!AK25),AJ25+AK19))
CFS!AL21  =-'Input Assumptions'!$D$45*'P&L'!AL25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AK14+'P&L'!AL25),AK25+AL19))
CFS!AM21  =-'Input Assumptions'!$D$45*'P&L'!AM25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AL14+'P&L'!AM25),AL25+AM19))
CFS!AN21  =-'Input Assumptions'!$D$45*'P&L'!AN25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AM14+'P&L'!AN25),AM25+AN19))
CFS!AO21  =-'Input Assumptions'!$D$45*'P&L'!AO25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AN14+'P&L'!AO25),AN25+AO19))
CFS!AP21  =-'Input Assumptions'!$D$45*'P&L'!AP25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AO14+'P&L'!AP25),AO25+AP19))
CFS!AQ21  =-'Input Assumptions'!$D$45*'P&L'!AQ25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AP14+'P&L'!AQ25),AP25+AQ19))
CFS!AR21  =-'Input Assumptions'!$D$45*'P&L'!AR25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AQ14+'P&L'!AR25),AQ25+AR19))
CFS!AS21  =-'Input Assumptions'!$D$45*'P&L'!AS25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!AR14+'P&L'!AS25),AR25+AS19))
CFS!F21  =-'Input Assumptions'!$D$45*'P&L'!F25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!E14+'P&L'!F25),E25+F19))
CFS!G21  =-'Input Assumptions'!$D$45*'P&L'!G25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!F14+'P&L'!G25),F25+G19))
CFS!H21  =-'Input Assumptions'!$D$45*'P&L'!H25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!G14+'P&L'!H25),G25+H19))
CFS!I21  =-'Input Assumptions'!$D$45*'P&L'!I25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!H14+'P&L'!I25),H25+I19))
CFS!J21  =-'Input Assumptions'!$D$45*'P&L'!J25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!I14+'P&L'!J25),I25+J19))
CFS!K21  =-'Input Assumptions'!$D$45*'P&L'!K25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!J14+'P&L'!K25),J25+K19))
CFS!L21  =-'Input Assumptions'!$D$45*'P&L'!L25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!K14+'P&L'!L25),K25+L19))
CFS!M21  =-'Input Assumptions'!$D$45*'P&L'!M25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!L14+'P&L'!M25),L25+M19))
CFS!N21  =-'Input Assumptions'!$D$45*'P&L'!N25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!M14+'P&L'!N25),M25+N19))
CFS!O21  =-'Input Assumptions'!$D$45*'P&L'!O25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!N14+'P&L'!O25),N25+O19))
CFS!P21  =-'Input Assumptions'!$D$45*'P&L'!P25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!O14+'P&L'!P25),O25+P19))
CFS!Q21  =-'Input Assumptions'!$D$45*'P&L'!Q25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!P14+'P&L'!Q25),P25+Q19))
CFS!R21  =-'Input Assumptions'!$D$45*'P&L'!R25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!Q14+'P&L'!R25),Q25+R19))
CFS!S21  =-'Input Assumptions'!$D$45*'P&L'!S25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!R14+'P&L'!S25),R25+S19))
CFS!T21  =-'Input Assumptions'!$D$45*'P&L'!T25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!S14+'P&L'!T25),S25+T19))
CFS!U21  =-'Input Assumptions'!$D$45*'P&L'!U25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!T14+'P&L'!U25),T25+U19))
CFS!V21  =-'Input Assumptions'!$D$45*'P&L'!V25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!U14+'P&L'!V25),U25+V19))
CFS!W21  =-'Input Assumptions'!$D$45*'P&L'!W25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!V14+'P&L'!W25),V25+W19))
CFS!X21  =-'Input Assumptions'!$D$45*'P&L'!X25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!W14+'P&L'!X25),W25+X19))
CFS!Y21  =-'Input Assumptions'!$D$45*'P&L'!Y25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!X14+'P&L'!Y25),X25+Y19))
CFS!Z21  =-'Input Assumptions'!$D$45*'P&L'!Z25  →  =-MAX(0,MIN('Input Assumptions'!$D$45*('Balance Sheet'!Y14+'P&L'!Z25),Y25+Z19))
```

## B9_011 · 餐饮门店经营

PnL 第 35 行税前利润，B66 为企业税率。第 36 行从利润扣除并经净收益进入现金流。无递延税、抵亏或退款科目，按当年正税基计提。

共 8 页、795 个公式。目标 4 格，孤立参数 0 个，症状格 `PnL!B36`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 104.751 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 4/4 格，目标外改动 1 格。
数值格改动 0 处。
四年均按正的税前利润计提企业税。另改 BreakEven!B5 的盈亏平衡计算，V2 提交簿有 22 格偏离金标。
目标公式通过四环境检验，目标外改动导致整簿失分。
目标外改动见 scores.json，前十处为 BreakEven!B5。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-39287.558272759714|0.0|0.0|0.0|是|0|22|
|V2_Symptom|-37723.9002691413|0.0|0.0|0.0|是|0|22|
|V1_Math|-196.10818229920824|0.0|0.0|0.0|是|0|22|
|V0_Hidden|8553.891817700776|8553.891817700776|8553.891817700776|8553.891817700776|是|0|22|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
PnL!B36  =B35*Assumptions!$B$66  →  =MAX(0,B35)*Assumptions!$B$66
PnL!C36  =C35*Assumptions!$B$66  →  =MAX(0,C35)*Assumptions!$B$66
PnL!D36  =D35*Assumptions!$B$66  →  =MAX(0,D35)*Assumptions!$B$66
PnL!E36  =E35*Assumptions!$B$66  →  =MAX(0,E35)*Assumptions!$B$66
```

## B7_018 · 汽车与车队软件估值

DCF!C40 原文明确现金税仅适用于正 EBIT。第 11 行乘 E26 的税率，第 13 行扣除该税额。

共 6 页、411 个公式。目标 5 格，孤立参数 0 个，症状格 `DCF!E12`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 92.693 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 5/5 格，目标外改动 0 格。
数值格改动 0 处。
五个预测期都先对 EBIT 取零下限，再乘税率，与 C40 的文字说明一致。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V3_Stress|-3234.000000000001|0.0|0.0|0.0|是|0|0|
|V2_Symptom|-2887.5000000000005|0.0|0.0|0.0|是|0|0|
|V1_Math|-23.100000000000005|0.0|0.0|0.0|是|0|0|
|V0_Hidden|2194.500000000001|2194.500000000001|2194.500000000001|2194.500000000001|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
DCF!E12  =E11*$E$26  →  =MAX(0,E11)*$E$26
DCF!F12  =F11*$E$26  →  =MAX(0,F11)*$E$26
DCF!G12  =G11*$E$26  →  =MAX(0,G11)*$E$26
DCF!H12  =H11*$E$26  →  =MAX(0,H11)*$E$26
DCF!I12  =I11*$E$26  →  =MAX(0,I11)*$E$26
```

