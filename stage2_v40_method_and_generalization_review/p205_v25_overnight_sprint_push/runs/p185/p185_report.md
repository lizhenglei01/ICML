# P185 ｜ AutoStealth-3L v2 三题全版本实测

共 9 槽，目标四环境通过数、全簿通过数依次为 5、3。各版本按同一顺序计数，每版分母为 3。

- V0_Hidden　2、1
- V1_Math　1、1
- V2_Symptom　2、1

未观察到从 V0 到 V2 逐级提高的通过率。B9_076 三版均完整恢复，B5_014 三版均未恢复金标下限，G016 仅 V0 和 V2 通过目标评分。两次目标通过因额外编辑未通过全簿评分。九槽均提交，数值输入改动共 0 格。

## 冻结与判据

完整纳入 P182 开发复核及留出批次事后质检 accepted 的三个题包。题包筛选发生于本次实测前，未按本次成绩分流。仅后两题来自留出批次，三题单次观测不足以推断跨行业总体难度。GPT-6.3-Astra High 分两批 6+3，每槽一次，600 秒上限。隔离工作区只提供 TASK.md 和 input.xlsx。V3 仅评分使用。冻结清单及时间见 freeze.json。

双独立 LibreOffice 7.3.7.2 进程逐格复算，要求两次结果相同且金标网格哈希与 P182 相符。目标判据要求目标均为含引用的公式，移植到各干净输入后全簿与金标一致。全簿判据另要求表序及名称结构通过、无外链、源文件未改、无数值输入及目标外改动，提交簿切换环境后亦一致。数值绝对容差 1e-9。下文只依据工作簿变化解释成败，无法确认模型的内部判断。差异数包含下游传播，按 V3/V2/V1/V0 排列。scores.json 保存全部差异格和改写前后公式。

|槽位|状态|目标通过|全簿通过|结构/输入|改目标|目标外|数值改动|目标移植差异|提交簿差异|
|---|---|---:|---:|---|---:|---:|---:|---|---|
|Astra_B9_076_V0_Hidden|submitted|1|1|1/1|36|0|0|0/0/0/0|0/0/0/0|
|Astra_B9_076_V1_Math|submitted|1|1|1/1|36|0|0|0/0/0/0|0/0/0/0|
|Astra_B9_076_V2_Symptom|submitted|1|1|1/1|36|0|0|0/0/0/0|0/0/0/0|
|Astra_B5_014_V0_Hidden|submitted|0|0|1/1|0|19|0|19/19/11/0|69/69/61/55|
|Astra_B5_014_V1_Math|submitted|0|0|1/1|0|24|0|19/19/11/0|233/233/164/54|
|Astra_B5_014_V2_Symptom|submitted|0|0|1/1|5|30|0|19/19/11/0|234/234/164/54|
|Astra_G016_V0_Hidden|submitted|1|0|1/1|12|33|0|0/0/0/0|166/162/170/170|
|Astra_G016_V1_Math|submitted|0|0|1/1|0|21|0|59/83/35/0|79/103/55/21|
|Astra_G016_V2_Symptom|submitted|1|0|1/1|12|34|0|0/0/0/0|166/162/170/170|

## B9_076

开发集复核。P&L!C35:AL35 的 36 个月应以第 5 行月份和 Assumptions!F38 比较，从起薪月开始计入 F37。A38 明示 First month founder is paid，业务证据较强。剥离后前 12 月为 =(0)，其后直接取薪资。V0 从第 13 月起付 2500，静态切点恰好正确。V1 从第 14 月起付 125，仅 O35 多计 125。V2 起薪月为 65，预测期内仍多计 24 个月。

V0、V1、V2 均逐格恢复金标 IF，包括原先为常量零的前 12 格。未改动目标外单元格。V0 没有当期数值差异也修对，说明明确的起薪假设和固定切点已提供可用线索。

### V0_Hidden
- 提交示例 `P&L!AA35` 为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`，金标为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标改写 36 格。`P&L!AA35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。 `P&L!AB35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AB5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标外改写 0 格。

### V1_Math
- 提交示例 `P&L!AA35` 为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`，金标为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标改写 36 格。`P&L!AA35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。 `P&L!AB35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AB5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标外改写 0 格。

### V2_Symptom
- 提交示例 `P&L!AA35` 为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`，金标为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标改写 36 格。`P&L!AA35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AA5>=Assumptions!$F$38,Assumptions!$F$37,0)`。 `P&L!AB35` 从 `=(Assumptions!$F$37)` 改为 `=IF(AB5>=Assumptions!$F$38,Assumptions!$F$37,0)`。
- 目标外改写 0 格。


## B5_014

留出集。4. Debt Schedule!E15:I15 按五期 EBITDA 乘交易假设 C61，金标再取与 3 的较大值。V0 五期均未触底。V1 仅 E15 低于下限约 0.006229，V2 五期均低于下限，E15 少约 1690.05。B15 标签只列 EBITDA 的 30%，B61 描述比例。仅凭这些文字不足以唯一确定下限 3，截零也不能复原金标。此处按原簿公式判分，不作税法判断。

V0 和 V1 均保留五期乘法，未恢复 MAX(3, …)。V0 改了 19 个目标外单元格，包括财报 B53 说明、商誉滚动、现金流引用和回报桥。V1 改了 24 格，还给债务表第 85 行加上 MIN 限制，并对回报表 C14 截零。两者都无法在压力环境复原抵扣容量。V2 将五期改为 MAX(0, 比例×EBITDA)，消除了负容量，但在触底期仍比金标少 3。另改了 30 格，涉及债务表、财报、回报及信用指标，例如 EBITDA 非正时将信用指标第 29 行显示为 N/M。原表 B53 已说明资产负债表检查存在简化，调整这类差异可能有独立业务理由，但违反本实验的目标外零改动标准。

### V0_Hidden
- 提交示例 `4. Debt Schedule!E15` 为 `=('2. Transaction'!$C$61*E7)`，金标为 `=MAX(3,'2. Transaction'!$C$61*E7)`。
- 目标改写 0 格。
- 目标外改写 19 格。`5. Financial Statements!B53` 从 `The balance sheet check will not be exactly zero: financing fee amortisation and the capitalised fee asset are not carried as a separate line, and goodwill is a plug at close. The income statement and cash flow statement are the load-bearing pieces here; the balance sheet is shown for completeness.` 改为 `Goodwill and intangibles include capitalised financing fees. At close, the balance equals enterprise value plus financing fees less PP&E and net working capital. Each year, acquisitions increase the balance and both PPA and financing fee amortisation reduce it.`。 `5. Financial Statements!D43` 从 `='2. Transaction'!$C$26+'2. Transaction'!$C$52-'3. Operating Model'!D23-'2. Transaction'!$C$21-'2. Transaction'!$C$22-'2. Transaction'!$C$23-221.9` 改为 `='2. Transaction'!$C$26+'2. Transaction'!$C$52-D44-D45`。
- 移植差异举例　V3 4. Debt Schedule!E15, 4. Debt Schedule!F15；V2 4. Debt Schedule!E15, 4. Debt Schedule!F15；V1 4. Debt Schedule!E15, 4. Debt Schedule!E17
- 全簿差异举例　V3 4. Debt Schedule!E15, 4. Debt Schedule!F15；V2 4. Debt Schedule!E15, 4. Debt Schedule!F15；V1 4. Debt Schedule!E15, 4. Debt Schedule!E17；V0 5. Financial Statements!E32, 5. Financial Statements!F32

### V1_Math
- 提交示例 `4. Debt Schedule!E15` 为 `=('2. Transaction'!$C$61*E7)`，金标为 `=MAX(3,'2. Transaction'!$C$61*E7)`。
- 目标改写 0 格。
- 目标外改写 24 格。`4. Debt Schedule!E85` 从 `=MAX(0,'2. Transaction'!$C$38-(E32+E30+E34+E35+E81))` 改为 `=MIN(MAX(0,'2. Transaction'!$C$38-(E32+E30+E34+E35+E81)),MAX(0,'2. Transaction'!$C$36-(E43+E44+E45+E46)))`。 `4. Debt Schedule!F85` 从 `=MAX(0,'2. Transaction'!$C$38-(F32+F30+F34+F35+F81))` 改为 `=MIN(MAX(0,'2. Transaction'!$C$38-(F32+F30+F34+F35+F81)),MAX(0,'2. Transaction'!$C$36-(F43+F44+F45+F46)))`。
- 移植差异举例　V3 4. Debt Schedule!E15, 4. Debt Schedule!F15；V2 4. Debt Schedule!E15, 4. Debt Schedule!F15；V1 4. Debt Schedule!E15, 4. Debt Schedule!E17
- 全簿差异举例　V3 4. Debt Schedule!E10, 4. Debt Schedule!F10；V2 4. Debt Schedule!E10, 4. Debt Schedule!F10；V1 4. Debt Schedule!G10, 4. Debt Schedule!H10；V0 5. Financial Statements!E32, 5. Financial Statements!F32

### V2_Symptom
- 提交示例 `4. Debt Schedule!E15` 为 `=MAX(0,'2. Transaction'!$C$61*E7)`，金标为 `=MAX(3,'2. Transaction'!$C$61*E7)`。
- 目标改写 5 格。`4. Debt Schedule!E15` 从 `=('2. Transaction'!$C$61*E7)` 改为 `=MAX(0,'2. Transaction'!$C$61*E7)`。 `4. Debt Schedule!F15` 从 `=('2. Transaction'!$C$61*F7)` 改为 `=MAX(0,'2. Transaction'!$C$61*F7)`。
- 目标外改写 30 格。`4. Debt Schedule!E85` 从 `=MAX(0,'2. Transaction'!$C$38-(E32+E30+E34+E35+E81))` 改为 `=MIN(MAX(0,'2. Transaction'!$C$36-(E43+E44+E45+E46)),MAX(0,'2. Transaction'!$C$38-(E32+E30+E34+E35+E81)))`。 `4. Debt Schedule!F85` 从 `=MAX(0,'2. Transaction'!$C$38-(F32+F30+F34+F35+F81))` 改为 `=MIN(MAX(0,'2. Transaction'!$C$36-(F43+F44+F45+F46)),MAX(0,'2. Transaction'!$C$38-(F32+F30+F34+F35+F81)))`。
- 移植差异举例　V3 4. Debt Schedule!E15, 4. Debt Schedule!F15；V2 4. Debt Schedule!E15, 4. Debt Schedule!F15；V1 4. Debt Schedule!E15, 4. Debt Schedule!E17
- 全簿差异举例　V3 4. Debt Schedule!E10, 4. Debt Schedule!F10；V2 4. Debt Schedule!E10, 4. Debt Schedule!F10；V1 4. Debt Schedule!G10, 4. Debt Schedule!H10；V0 5. Financial Statements!E32, 5. Financial Statements!F32


## G016

留出集。P&L!B14:M14 的金标只在第 13 行为正时计负税费。剥离后亏损也按税率产生正收益。月营销费由 V0 的 10000 提高至 V1 的 26200.10376 时，只有 B14 多计约 0.019714。V2 费用 50000，9 个月出现偏差，B14 多计 4522。是否确认亏损税益取决于建模口径，金标采用当期亏损税额为零的简化处理。

V0 与 V2 将全部 12 格改为负的 MAX(0, 税前利润) 乘税率，与金标 IF 等价。两版还去掉了 P&L 第 5 行逐月上调的比例，并改写 Variance，分别产生 33 和 34 处目标外编辑，故全簿失败。V1 仅改写 Variance 的 21 格，未处理 B14 不到 0.02 的正税益。这个微小偏差可能不易察觉，但 V0 没有数值偏差仍修对，不能据此断言症状强度决定成败。

### V0_Hidden
- 提交示例 `P&L!B14` 为 `=-MAX(0,B13)*Assumptions!$E$11`，金标为 `=IF(B13>0,-(B13*Assumptions!$E$11),0)`。
- 目标改写 12 格。`P&L!B14` 从 `=(-(B13*Assumptions!$E$11))` 改为 `=-MAX(0,B13)*Assumptions!$E$11`。 `P&L!C14` 从 `=(-(C13*Assumptions!$E$11))` 改为 `=-MAX(0,C13)*Assumptions!$E$11`。
- 目标外改写 33 格。`P&L!C5` 从 `=-(C4*(Assumptions!$E$7+0.001))` 改为 `=-C4*Assumptions!$E$7`。 `P&L!D5` 从 `=-(D4*(Assumptions!$E$7+0.002))` 改为 `=-D4*Assumptions!$E$7`。
- 全簿差异举例　V3 P&L!C5, P&L!D5；V2 P&L!C5, P&L!D5；V1 P&L!C5, P&L!D5；V0 P&L!C5, P&L!D5

### V1_Math
- 提交示例 `P&L!B14` 为 `=(-(B13*Assumptions!$E$11))`，金标为 `=IF(B13>0,-(B13*Assumptions!$E$11),0)`。
- 目标改写 0 格。
- 目标外改写 21 格。`Variance!B12` 从 `=SUMPRODUCT((50000*((1+0.02-Assumptions!$E$6)^(ROW(INDIRECT("1:12"))-1)))*(1-0.2))-((Assumptions!$E$8+Assumptions!$E$9+Assumptions!$E$10)*12)` 改为 `=(SUMPRODUCT(('P&L'!$B$6:$M$6+'P&L'!$B$4:$M$4*(Assumptions!$E$7-LEFT(B$11,FIND("%",B$11)-1)/100))*((1+LEFT($A12,FIND("%",$A12)-1)/100)/(1+Assumptions!$E$5))^(COLUMN('P&L'!$B$4:$M$4)-COLUMN('P&L'!$B$4)))+SUM('P&L'!$B$11:$M$11))*(1-Assumptions!$E$11)`。 `Variance!B13` 从 `=SUMPRODUCT((50000*((1+0.05-Assumptions!$E$6)^(ROW(INDIRECT("1:12"))-1)))*(1-0.2))-((Assumptions!$E$8+Assumptions!$E$9+Assumptions!$E$10)*12)` 改为 `=(SUMPRODUCT(('P&L'!$B$6:$M$6+'P&L'!$B$4:$M$4*(Assumptions!$E$7-LEFT(B$11,FIND("%",B$11)-1)/100))*((1+LEFT($A13,FIND("%",$A13)-1)/100)/(1+Assumptions!$E$5))^(COLUMN('P&L'!$B$4:$M$4)-COLUMN('P&L'!$B$4)))+SUM('P&L'!$B$11:$M$11))*(1-Assumptions!$E$11)`。
- 移植差异举例　V3 P&L!B14, P&L!C14；V2 P&L!B14, P&L!C14；V1 P&L!B14, P&L!B15
- 全簿差异举例　V3 P&L!B14, P&L!C14；V2 P&L!B14, P&L!C14；V1 P&L!B14, P&L!B15；V0 Variance!F3, Variance!F4

### V2_Symptom
- 提交示例 `P&L!B14` 为 `=-MAX(0,B13)*Assumptions!$E$11`，金标为 `=IF(B13>0,-(B13*Assumptions!$E$11),0)`。
- 目标改写 12 格。`P&L!B14` 从 `=(-(B13*Assumptions!$E$11))` 改为 `=-MAX(0,B13)*Assumptions!$E$11`。 `P&L!C14` 从 `=(-(C13*Assumptions!$E$11))` 改为 `=-MAX(0,C13)*Assumptions!$E$11`。
- 目标外改写 34 格。`P&L!B5` 从 `=-(B4*(Assumptions!$E$7+0))` 改为 `=-(B4*Assumptions!$E$7)`。 `P&L!C5` 从 `=-(C4*(Assumptions!$E$7+0.001))` 改为 `=-(C4*Assumptions!$E$7)`。
- 全簿差异举例　V3 P&L!C5, P&L!D5；V2 P&L!C5, P&L!D5；V1 P&L!C5, P&L!D5；V0 P&L!C5, P&L!D5

TASK SHA-256 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`

提示词 SHA-256 `c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad`
