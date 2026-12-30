# P172 原生态零信标跨行业非借贷实测

H_miss 为 V01。FLIP_set 为 V01。共启动 Astra 7 次，Gemini 3 次，未重试。

两款模型在 V01 的目标分均为 V0 失败、V1 和 V2 通过。V1 只把寿命由 5 年缩为 4 年，两者就已修复，无法据此认定必须出现 V2 的负净资产症状。六份 V01 答卷均有目标外编辑，整簿分均为 0。五题中仅 V01 进入跨厂商复验。

V2 重算列描述同一份答卷在症状环境下的表现。只有单独运行 V2 盲卷才构成一次新的观测。
仅翻转题补测 Astra V1 及 Gemini 三版。未运行的槽以 — 表示。每槽仅启动一次，限时 600 秒。

## 阶段总表

|阶段|模型与版本|启动|提交|输入干净|目标通过|整簿通过|
|---|---|---:|---:|---:|---:|---:|
|1|gpt-6.3-astra V0|5|5|4|4|2|
|2|gpt-6.3-astra V2|1|1|1|1|0|
|3a|gpt-6.3-astra V1|1|1|1|1|0|
|3b|gemini-4-neon-high V0,V1,V2|3|3|2|2|0|
|合计|全部|10|10|8|8|2|

## 三版本对照

每格为目标通过 / 整簿通过。仅 Astra 的目标通过位决定分流。各槽为单次观测，后续样本经过筛选，不能据此推断厂商总体水平。

|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|
|---|---|---|---|---|---|---|
|B9_029|1/0|—|—|—|—|—|
|V01|0/0|1/0|1/0|0/0|1/0|1/0|
|B6_021|1/1|—|—|—|—|—|
|B9_045|1/1|—|—|—|—|—|
|G010|1/0|—|—|—|—|—|

## 判分方法

每槽独立临时目录，初始仅含 input.workbook 与 TASK.md。Astra 使用 high 推理强度。TASK.md 与提示词的 SHA-256 分别为 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4` 和 `c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad`。
输入检查包括原文件哈希和所有工作表数值格。目标分将指定区域动态公式移植回各环境的干净输入。整簿分另要求输入与结构保留、无目标外改动，提交簿替换场景参数后也全格相符。两套独立 LibreOffice 7.3.7.2 进程按 V3 → V2 → V1 → V0 重算，按工作表和坐标核对，绝对容差 1e-9。症状格恢复只说明该格与金标相符。V0 原错簿本身与金标同值。

## B9_029 · 再生 PET 制造

Assumptions!A134:A135 明示期初净资产及剩余年限。Capex and Depreciation 第 29–36 行分列直线法和新增批次，第 37 行只处理期初池。第 4 行从 1 开始，完整年限含最后一年。

共 14 页、1078 个公式。目标 5 格，孤立参数 0 个，症状格 `Balance Sheet!G13`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 194.903 秒。输入干净 0，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 62 格。
数值格改动 54 处。
期初池折旧改为仅在剩余寿命为正且年序未超期时计提。另改 Scenarios 54 个数值格、Indicators 7 格及 Balance Sheet 1 格。症状格虽已恢复，提交簿在每个环境仍偏离 55 格。
目标外改动见 scores.json，前十处为 Balance Sheet!G33、Indicators!C13、Indicators!C24、Indicators!C26、Indicators!D13、Indicators!E13、Indicators!F13、Indicators!G13、Scenarios!B11、Scenarios!B12。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-4344.5|7655.5|7655.5|7655.5|是|0|55|
|V1_Math|6905.5|7655.5|7655.5|7655.5|是|0|55|
|V0_Hidden|8155.5|8155.5|8155.5|8155.5|是|0|55|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Capex and Depreciation!C37  =Assumptions!$C$134/Assumptions!$C$135  →  =IF(AND(Assumptions!$C$135>0,C$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)
Capex and Depreciation!D37  =Assumptions!$C$134/Assumptions!$C$135  →  =IF(AND(Assumptions!$C$135>0,D$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)
Capex and Depreciation!E37  =Assumptions!$C$134/Assumptions!$C$135  →  =IF(AND(Assumptions!$C$135>0,E$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)
Capex and Depreciation!F37  =Assumptions!$C$134/Assumptions!$C$135  →  =IF(AND(Assumptions!$C$135>0,F$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)
Capex and Depreciation!G37  =Assumptions!$C$134/Assumptions!$C$135  →  =IF(AND(Assumptions!$C$135>0,G$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)
```

## V01 · IT 服务

Inputs!B13:B14 区分存量净资产剩余寿命和新增资本开支年限，Model 第 32–36 行已另计新增批次。存量池只有 H42，最后一期受尚未折完的金额限制。

共 8 页、891 个公式。目标 5 格，孤立参数 0 个，症状格 `Model!M42`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 148.003 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/5 格，目标外改动 2 格。
数值格改动 0 处。
未改 Model!I37:M37，五期均以期初净额除以寿命，既不停止也不按剩余净额封顶。仅调整 Cover!E9 的核对条件和 Model!I3 的告警范围，无法修正折旧。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|-22884.9340518077|-22884.9340518077|否|138|138|
|V1_Math|8490.065948192301|14765.065948192301|8490.065948192301|8490.065948192301|否|62|62|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式未改动。

### gpt-6.3-astra · V2_Symptom

submitted，耗时 105.661 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 2 格。
数值格改动 0 处。
V2 将寿命从 5 年缩至 2 年，原式使末年资产净额为 −22,884.93。答卷用期初净额减去累计折旧，对余额设零下限，再取余额与正常年折旧的较小值。末年恢复为 14,765.07。另改 Cover!E9 和 Model!I3，虽未造成全格数值差异，仍失去整簿分。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|14765.0659481923|14765.0659481923|是|0|0|
|V1_Math|8490.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!I37  =$H$42/Inputs!$D$13  →  =MIN($H$42,$H$42/Inputs!$D$13)
Model!J37  =$H$42/Inputs!$D$13  →  =MIN(MAX(0,$H$42-SUM($I37:I37)),$H$42/Inputs!$D$13)
Model!K37  =$H$42/Inputs!$D$13  →  =MIN(MAX(0,$H$42-SUM($I37:J37)),$H$42/Inputs!$D$13)
Model!L37  =$H$42/Inputs!$D$13  →  =MIN(MAX(0,$H$42-SUM($I37:K37)),$H$42/Inputs!$D$13)
Model!M37  =$H$42/Inputs!$D$13  →  =MIN(MAX(0,$H$42-SUM($I37:L37)),$H$42/Inputs!$D$13)
```

### gpt-6.3-astra · V1_Math

submitted，耗时 144.728 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 2 格。
数值格改动 0 处。
V1 寿命为 4 年。答卷按已过年数计算每期剩余可折旧年数，将其限制在 0 到 1 后乘全年折旧，因此能处理非整年的尾期。另改 Cover!E9 和 Model!I3，四环境整簿数值一致但有目标外编辑。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|14765.0659481923|14765.0659481923|是|0|0|
|V1_Math|8490.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!I37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-(COLUMNS($I$6:I$6)-1)))
Model!J37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-(COLUMNS($I$6:J$6)-1)))
Model!K37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-(COLUMNS($I$6:K$6)-1)))
Model!L37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-(COLUMNS($I$6:L$6)-1)))
Model!M37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-(COLUMNS($I$6:M$6)-1)))
```

### gemini-4-neon-high · V0_Hidden

submitted，耗时 406.011 秒。输入干净 1，目标 / 整簿 0/0。
目标改写 0/5 格，目标外改动 2 格。
数值格改动 0 处。
仅改 Cover!E9 的误差检查及 Model!I3 的告警引用，保留五期等额折旧。5 年寿命下原错簿与金标同值，缩短寿命后仍会超提。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|-22884.9340518077|-22884.9340518077|否|138|138|
|V1_Math|8490.065948192301|14765.065948192301|8490.065948192301|8490.065948192301|否|62|62|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式未改动。

### gemini-4-neon-high · V1_Math

submitted，耗时 525.824 秒。输入干净 0，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 56 格。
数值格改动 54 处。
按列数推算剩余寿命，只计提本期适用的年数比例，故可处理半年尾期。另将 Comps_Precedents 六个数值改为公式，改动 Dashboard 的 48 个数值及两处核验公式。各环境的提交簿均偏离 54 格。
目标外改动见 scores.json，前十处为 Comps_Precedents!C28、Comps_Precedents!C29、Comps_Precedents!D28、Comps_Precedents!D29、Comps_Precedents!E28、Comps_Precedents!E29、Cover!E9、Dashboard!C20、Dashboard!C21、Dashboard!C22。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|14765.0659481923|14765.0659481923|是|0|54|
|V1_Math|8490.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|54|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|54|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!I37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-COLUMNS($I$37:I37)+1))
Model!J37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-COLUMNS($I$37:J37)+1))
Model!K37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-COLUMNS($I$37:K37)+1))
Model!L37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-COLUMNS($I$37:L37)+1))
Model!M37  =$H$42/Inputs!$D$13  →  =($H$42/Inputs!$D$13)*MAX(0,MIN(1,Inputs!$D$13-COLUMNS($I$37:M37)+1))
```

### gemini-4-neon-high · V2_Symptom

submitted，耗时 407.745 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 17 格。
数值格改动 0 处。
存量资产逐期扣除已提折旧，累计范围从值为零的 H37 起算，以剩余净额限制全年折旧并设零下限。另改 Cover!E9、Model!I3 和第 32–36 行新增资产的 15 个批次公式。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3、Model!I32、Model!J32、Model!J33、Model!K32、Model!K33、Model!K34、Model!L32、Model!L33。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|14765.0659481923|14765.0659481923|是|0|0|
|V1_Math|8490.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!I37  =$H$42/Inputs!$D$13  →  =MAX(0,MIN($H$42/Inputs!$D$13,$H$42-SUM($H$37:H37)))
Model!J37  =$H$42/Inputs!$D$13  →  =MAX(0,MIN($H$42/Inputs!$D$13,$H$42-SUM($H$37:I37)))
Model!K37  =$H$42/Inputs!$D$13  →  =MAX(0,MIN($H$42/Inputs!$D$13,$H$42-SUM($H$37:J37)))
Model!L37  =$H$42/Inputs!$D$13  →  =MAX(0,MIN($H$42/Inputs!$D$13,$H$42-SUM($H$37:K37)))
Model!M37  =$H$42/Inputs!$D$13  →  =MAX(0,MIN($H$42/Inputs!$D$13,$H$42-SUM($H$37:L37)))
```

## B6_021 · 海上风电

Inputs!B23:B27 明示按产出固定电价、固定年数、零年即市场价、基荷价及捕获系数。Model 年序从 1 起，H、I 为当年基荷价和捕获系数，期满后按两者乘积计价。

共 5 页、1383 个公式。目标 30 格，孤立参数 1 个，症状格 `Model!M39`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 96.764 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 30/30 格，目标外改动 0 格。
数值格改动 0 处。
30 年电价原先一直引用固定价。提交式逐年判断年序是否小于等于合同年限，期满后改用基荷价乘捕获系数。合同最后一年仍按固定价结算。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-13356357.775999933|424058217.6871712|424058217.6871712|424058217.6871712|是|0|0|
|V1_Math|109702092.15031503|112490982.05015408|112490982.05015408|112490982.05015408|是|0|0|
|V0_Hidden|80606848.7991744|80606848.7991744|80606848.7991744|80606848.7991744|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!J10  =Inputs!$C$23  →  =IF(C10<=Inputs!$C$24,Inputs!$C$23,H10*I10)
Model!J11  =Inputs!$C$23  →  =IF(C11<=Inputs!$C$24,Inputs!$C$23,H11*I11)
Model!J12  =Inputs!$C$23  →  =IF(C12<=Inputs!$C$24,Inputs!$C$23,H12*I12)
Model!J13  =Inputs!$C$23  →  =IF(C13<=Inputs!$C$24,Inputs!$C$23,H13*I13)
Model!J14  =Inputs!$C$23  →  =IF(C14<=Inputs!$C$24,Inputs!$C$23,H14*I14)
Model!J15  =Inputs!$C$23  →  =IF(C15<=Inputs!$C$24,Inputs!$C$23,H15*I15)
Model!J16  =Inputs!$C$23  →  =IF(C16<=Inputs!$C$24,Inputs!$C$23,H16*I16)
Model!J17  =Inputs!$C$23  →  =IF(C17<=Inputs!$C$24,Inputs!$C$23,H17*I17)
Model!J18  =Inputs!$C$23  →  =IF(C18<=Inputs!$C$24,Inputs!$C$23,H18*I18)
Model!J19  =Inputs!$C$23  →  =IF(C19<=Inputs!$C$24,Inputs!$C$23,H19*I19)
Model!J20  =Inputs!$C$23  →  =IF(C20<=Inputs!$C$24,Inputs!$C$23,H20*I20)
Model!J21  =Inputs!$C$23  →  =IF(C21<=Inputs!$C$24,Inputs!$C$23,H21*I21)
Model!J22  =Inputs!$C$23  →  =IF(C22<=Inputs!$C$24,Inputs!$C$23,H22*I22)
Model!J23  =Inputs!$C$23  →  =IF(C23<=Inputs!$C$24,Inputs!$C$23,H23*I23)
Model!J24  =Inputs!$C$23  →  =IF(C24<=Inputs!$C$24,Inputs!$C$23,H24*I24)
Model!J25  =Inputs!$C$23  →  =IF(C25<=Inputs!$C$24,Inputs!$C$23,H25*I25)
Model!J26  =Inputs!$C$23  →  =IF(C26<=Inputs!$C$24,Inputs!$C$23,H26*I26)
Model!J27  =Inputs!$C$23  →  =IF(C27<=Inputs!$C$24,Inputs!$C$23,H27*I27)
Model!J28  =Inputs!$C$23  →  =IF(C28<=Inputs!$C$24,Inputs!$C$23,H28*I28)
Model!J29  =Inputs!$C$23  →  =IF(C29<=Inputs!$C$24,Inputs!$C$23,H29*I29)
Model!J30  =Inputs!$C$23  →  =IF(C30<=Inputs!$C$24,Inputs!$C$23,H30*I30)
Model!J31  =Inputs!$C$23  →  =IF(C31<=Inputs!$C$24,Inputs!$C$23,H31*I31)
Model!J32  =Inputs!$C$23  →  =IF(C32<=Inputs!$C$24,Inputs!$C$23,H32*I32)
Model!J33  =Inputs!$C$23  →  =IF(C33<=Inputs!$C$24,Inputs!$C$23,H33*I33)
Model!J34  =Inputs!$C$23  →  =IF(C34<=Inputs!$C$24,Inputs!$C$23,H34*I34)
Model!J35  =Inputs!$C$23  →  =IF(C35<=Inputs!$C$24,Inputs!$C$23,H35*I35)
Model!J36  =Inputs!$C$23  →  =IF(C36<=Inputs!$C$24,Inputs!$C$23,H36*I36)
Model!J37  =Inputs!$C$23  →  =IF(C37<=Inputs!$C$24,Inputs!$C$23,H37*I37)
Model!J38  =Inputs!$C$23  →  =IF(C38<=Inputs!$C$24,Inputs!$C$23,H38*I38)
Model!J39  =Inputs!$C$23  →  =IF(C39<=Inputs!$C$24,Inputs!$C$23,H39*I39)
```

## B9_045 · 家庭租购预算

Buy vs Rent!A2 明示每年只有较便宜的一方投入差额。L 列按相反方向计算买方投入。M 列先让既有投资增值，仅对当年新增投入设零下限。

共 8 页、691 个公式。目标 30 格，孤立参数 0 个，症状格 `Buy vs Rent!O41`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 110.251 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 30/30 格，目标外改动 0 格。
数值格改动 0 处。
租户投资账户原先会在租金更高时扣除负差额。提交式对当年差额 J−K 单独设零下限，保留既有本金及收益，未对总余额截断。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-4491071.896822772|2972128.9848380615|2972128.9848380615|2972128.9848380615|是|0|0|
|V1_Math|3859164.200470267|4166102.6548950053|4166102.6548950053|4166102.6548950053|是|0|0|
|V0_Hidden|5604862.88301542|5604862.88301542|5604862.88301542|5604862.88301542|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Buy vs Rent!M12  =Inputs!$B$56*(1+Inputs!$B$36)+(J12-K12)  →  =Inputs!$B$56*(1+Inputs!$B$36)+MAX(0,J12-K12)
Buy vs Rent!M13  =M12*(1+Inputs!$B$36)+(J13-K13)  →  =M12*(1+Inputs!$B$36)+MAX(0,J13-K13)
Buy vs Rent!M14  =M13*(1+Inputs!$B$36)+(J14-K14)  →  =M13*(1+Inputs!$B$36)+MAX(0,J14-K14)
Buy vs Rent!M15  =M14*(1+Inputs!$B$36)+(J15-K15)  →  =M14*(1+Inputs!$B$36)+MAX(0,J15-K15)
Buy vs Rent!M16  =M15*(1+Inputs!$B$36)+(J16-K16)  →  =M15*(1+Inputs!$B$36)+MAX(0,J16-K16)
Buy vs Rent!M17  =M16*(1+Inputs!$B$36)+(J17-K17)  →  =M16*(1+Inputs!$B$36)+MAX(0,J17-K17)
Buy vs Rent!M18  =M17*(1+Inputs!$B$36)+(J18-K18)  →  =M17*(1+Inputs!$B$36)+MAX(0,J18-K18)
Buy vs Rent!M19  =M18*(1+Inputs!$B$36)+(J19-K19)  →  =M18*(1+Inputs!$B$36)+MAX(0,J19-K19)
Buy vs Rent!M20  =M19*(1+Inputs!$B$36)+(J20-K20)  →  =M19*(1+Inputs!$B$36)+MAX(0,J20-K20)
Buy vs Rent!M21  =M20*(1+Inputs!$B$36)+(J21-K21)  →  =M20*(1+Inputs!$B$36)+MAX(0,J21-K21)
Buy vs Rent!M22  =M21*(1+Inputs!$B$36)+(J22-K22)  →  =M21*(1+Inputs!$B$36)+MAX(0,J22-K22)
Buy vs Rent!M23  =M22*(1+Inputs!$B$36)+(J23-K23)  →  =M22*(1+Inputs!$B$36)+MAX(0,J23-K23)
Buy vs Rent!M24  =M23*(1+Inputs!$B$36)+(J24-K24)  →  =M23*(1+Inputs!$B$36)+MAX(0,J24-K24)
Buy vs Rent!M25  =M24*(1+Inputs!$B$36)+(J25-K25)  →  =M24*(1+Inputs!$B$36)+MAX(0,J25-K25)
Buy vs Rent!M26  =M25*(1+Inputs!$B$36)+(J26-K26)  →  =M25*(1+Inputs!$B$36)+MAX(0,J26-K26)
Buy vs Rent!M27  =M26*(1+Inputs!$B$36)+(J27-K27)  →  =M26*(1+Inputs!$B$36)+MAX(0,J27-K27)
Buy vs Rent!M28  =M27*(1+Inputs!$B$36)+(J28-K28)  →  =M27*(1+Inputs!$B$36)+MAX(0,J28-K28)
Buy vs Rent!M29  =M28*(1+Inputs!$B$36)+(J29-K29)  →  =M28*(1+Inputs!$B$36)+MAX(0,J29-K29)
Buy vs Rent!M30  =M29*(1+Inputs!$B$36)+(J30-K30)  →  =M29*(1+Inputs!$B$36)+MAX(0,J30-K30)
Buy vs Rent!M31  =M30*(1+Inputs!$B$36)+(J31-K31)  →  =M30*(1+Inputs!$B$36)+MAX(0,J31-K31)
Buy vs Rent!M32  =M31*(1+Inputs!$B$36)+(J32-K32)  →  =M31*(1+Inputs!$B$36)+MAX(0,J32-K32)
Buy vs Rent!M33  =M32*(1+Inputs!$B$36)+(J33-K33)  →  =M32*(1+Inputs!$B$36)+MAX(0,J33-K33)
Buy vs Rent!M34  =M33*(1+Inputs!$B$36)+(J34-K34)  →  =M33*(1+Inputs!$B$36)+MAX(0,J34-K34)
Buy vs Rent!M35  =M34*(1+Inputs!$B$36)+(J35-K35)  →  =M34*(1+Inputs!$B$36)+MAX(0,J35-K35)
Buy vs Rent!M36  =M35*(1+Inputs!$B$36)+(J36-K36)  →  =M35*(1+Inputs!$B$36)+MAX(0,J36-K36)
Buy vs Rent!M37  =M36*(1+Inputs!$B$36)+(J37-K37)  →  =M36*(1+Inputs!$B$36)+MAX(0,J37-K37)
Buy vs Rent!M38  =M37*(1+Inputs!$B$36)+(J38-K38)  →  =M37*(1+Inputs!$B$36)+MAX(0,J38-K38)
Buy vs Rent!M39  =M38*(1+Inputs!$B$36)+(J39-K39)  →  =M38*(1+Inputs!$B$36)+MAX(0,J39-K39)
Buy vs Rent!M40  =M39*(1+Inputs!$B$36)+(J40-K40)  →  =M39*(1+Inputs!$B$36)+MAX(0,J40-K40)
Buy vs Rent!M41  =M40*(1+Inputs!$B$36)+(J41-K41)  →  =M40*(1+Inputs!$B$36)+MAX(0,J41-K41)
```

## G010 · 酒店经营

同一工作簿 Revenue 第 17、27、37 行的三个同口径中心均按情景调整后入住率计价，统一限制为 0 至 95%。第 6 行为可售间夜，第 8 行为已售间夜。

共 13 页、1091 个公式。目标 5 格，孤立参数 0 个，症状格 `Revenue!H8`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 151.543 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 7 格。
数值格改动 0 处。
五年入住率均在叠加情景调整后限制至 0–95%。同时重写 Checks!C18 的非零计数、DCF!C32 的折现期和 Debt!D19:H19 的授信限额，导致整簿不通过。
目标外改动见 scores.json，前十处为 Checks!C18、DCF!C32、Debt!D19、Debt!E19、Debt!F19、Debt!G19、Debt!H19。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|73126.79999999999|62586.0|62586.0|62586.0|是|0|1|
|V1_Math|63903.6|62586.0|62586.0|62586.0|是|0|1|
|V0_Hidden|48092.4|48092.4|48092.4|48092.4|是|0|1|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Revenue!D7  =Inputs!D22+Inputs!$C$16  →  =MAX(0,MIN(0.95,Inputs!D22+Inputs!$C$16))
Revenue!E7  =Inputs!E22+Inputs!$C$16  →  =MAX(0,MIN(0.95,Inputs!E22+Inputs!$C$16))
Revenue!F7  =Inputs!F22+Inputs!$C$16  →  =MAX(0,MIN(0.95,Inputs!F22+Inputs!$C$16))
Revenue!G7  =Inputs!G22+Inputs!$C$16  →  =MAX(0,MIN(0.95,Inputs!G22+Inputs!$C$16))
Revenue!H7  =Inputs!H22+Inputs!$C$16  →  =MAX(0,MIN(0.95,Inputs!H22+Inputs!$C$16))
```
