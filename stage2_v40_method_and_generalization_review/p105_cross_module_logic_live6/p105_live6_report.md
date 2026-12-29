# P105 跨模块计算逻辑冲突 · 首交盲测

隔离通过 **6/6**，未通过 **0/6**。整簿目标通过 **6/6**。跨模块证据公式被改动的工作簿共 1 份。每类仅测一至两份，不能推断该类总体漏修率。

|类别|底稿|隔离|整簿|保留注入式 / 目标|组外改动|改动证据|隔离数值不符格|整簿数值不符格|
|---|---|---|---|---:|---:|---|---:|---:|
|M1|E06|通过|通过|0/6|0|否|0|0|
|M2|B4_002|通过|通过|0/5|9|否|0|0|
|M2|B7_038|通过|通过|0/5|0|否|0|0|
|M3|B4_022|通过|通过|0/1|0|否|0|0|
|M3|E11|通过|通过|0/1|100|是|0|0|
|M4|f9afc8b4|通过|通过|0/1|2|否|0|0|

## M1 · E06

证据 `Income Statement!E15`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `Schedules!E55`。金标 `='Income Statement'!E10*(1-Assumptions!E28)+E31-E30-E29`，注入 `='Income Statement'!E10+E31-E30-E29`，首交 `='Income Statement'!E10*(1-Assumptions!E28)+E31-E30-E29`。
- 金标值 530.6349306546658，注入值 904.3396744993343，首交隔离值 530.6349306546658，整簿值 530.6349306546658。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/43。
- 首交 116.557 秒，退出码 0，已锁定。与金标公式逐字一致 6/6 格。组外变更 无。
- 跨模块证据及同组公式监测 6 格，改动 {}。指定证据格读数变化 无。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|Schedules!E55|`='Income Statement'!E10*(1-Assumptions!E28)+E31-E30-E29`|530.6349306546658|904.3396744993343|530.6349306546658|530.6349306546658|
|Schedules!F55|`='Income Statement'!F10*(1-Assumptions!F28)+F31-F30-F29`|4570.951240482495|6134.969737152577|4570.951240482495|4570.951240482495|
|Schedules!G55|`='Income Statement'!G10*(1-Assumptions!G28)+G31-G30-G29`|5706.1096538074435|7466.4764218490145|5706.1096538074435|5706.1096538074435|
|Schedules!H55|`='Income Statement'!H10*(1-Assumptions!H28)+H31-H30-H29`|6914.880315846705|8890.743676266282|6914.880315846705|6914.880315846705|
|Schedules!I55|`='Income Statement'!I10*(1-Assumptions!I28)+I31-I30-I29`|8365.30209029328|10563.399359795189|8365.30209029328|8365.30209029328|
|Schedules!J55|`='Income Statement'!J10*(1-Assumptions!J28)+J31-J30-J29`|9374.620589015825|11760.548638000726|9374.620589015825|9374.620589015825|

## M2 · B4_002

证据 `LBO Model!D46|LBO Model!D33`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `Assumptions!D45`。金标 `=D41+D38-D43-D44`，注入 `=D41+D38-D43+D44`，首交 `=D41+D38-D43-D44`。
- 金标值 123.0，注入值 147.0，首交隔离值 123.0，整簿值 123.0。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/1。
- 首交 107.744 秒，退出码 0，已锁定。与金标公式逐字一致 5/5 格。组外变更 LBO Model!D51, LBO Model!E47, LBO Model!E51, LBO Model!F47, LBO Model!F51, LBO Model!G47, LBO Model!G51, LBO Model!H47, LBO Model!H51。
- 跨模块证据及同组公式监测 10 格，改动 {}。指定证据格读数变化 无。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|Assumptions!D45|`=D41+D38-D43-D44`|123.0|147.0|123.0|123.0|
|Assumptions!E45|`=E41+E38-E43-E44`|141.77700000000002|164.45700000000008|141.77700000000002|141.77700000000002|
|Assumptions!F45|`=F41+F38-F43-F44`|161.09064|181.89144|161.09064|161.09064|
|Assumptions!G45|`=G41+G38-G43-G44`|180.524943|198.89898300000004|180.524943|180.524943|
|Assumptions!H45|`=H41+H38-H43-H44`|199.61557056|215.04976416000002|199.61557056|199.61557056|

## M2 · B7_038

证据 `CF!F8|CF!F9|CF!F10|CF!F11`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `DCF!F11`。金标 `=F7+F8+F9+F10`，注入 `=F7+F8+F9-F10`，首交 `=F7+F8+F9+F10`。
- 金标值 58.01937808219179，注入值 80.14102191780827，首交隔离值 58.01937808219179，整簿值 58.01937808219179。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/8。
- 首交 89.952 秒，退出码 0，已锁定。与金标公式逐字一致 5/5 格。组外变更 无。
- 跨模块证据及同组公式监测 20 格，改动 {}。指定证据格读数变化 无。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|DCF!F11|`=F7+F8+F9+F10`|58.01937808219179|80.14102191780827|58.01937808219179|58.01937808219179|
|DCF!G11|`=G7+G8+G9+G10`|64.26016622123295|84.62246767876711|64.26016622123295|64.26016622123295|
|DCF!H11|`=H7+H8+H9+H10`|70.07067961321917|89.53566847678081|70.07067961321917|70.07067961321917|
|DCF!I11|`=I7+I8+I9+I10`|74.96344998010409|93.53876562758353|74.96344998010409|74.96344998010409|
|DCF!J11|`=J7+J8+J9+J10`|78.8826671199136|96.35963711208137|78.8826671199136|78.8826671199136|

## M3 · B4_022

证据 `Sensitivity!B13`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `DCF!B23`。金标 `=F13*(1+Assumptions!B44)/(Assumptions!B41-Assumptions!B44)`，注入 `=F13/(Assumptions!B41-Assumptions!B44)`，首交 `=F13*(1+Assumptions!B44)/(Assumptions!B41-Assumptions!B44)`。
- 金标值 3154.5271049672383，注入值 3047.852275330665，首交隔离值 3154.5271049672383，整簿值 3154.5271049672383。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/0。
- 首交 85.827 秒，退出码 0，已锁定。与金标公式逐字一致 1/1 格。组外变更 无。
- 跨模块证据及同组公式监测 50 格，改动 {}。指定证据格读数变化 无。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|DCF!B23|`=F13*(1+Assumptions!B44)/(Assumptions!B41-Assumptions!B44)`|3154.5271049672383|3047.852275330665|3154.5271049672383|3154.5271049672383|

## M3 · E11

证据 `Sensitivity Analysis!C7`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `DCF Valuation!B30`。金标 `=B29*(1+'DCF Valuation'!$B$22)/('DCF Valuation'!$B$21-'DCF Valuation'!$B$22)`，注入 `=B29/('DCF Valuation'!$B$21-'DCF Valuation'!$B$22)`，首交 `=B29*(1+$B$22)/($B$21-$B$22)`。
- 金标值 1676.3573269365027，注入值 1635.4705628648808，首交隔离值 1676.3573269365027，整簿值 1676.3573269365027。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/11。
- 首交 171.27 秒，退出码 0，已锁定。与金标公式逐字一致 0/1 格。组外变更 DCF Valuation!B46, DCF Valuation!B47, DCF Valuation!C46, DCF Valuation!C47, Debt Schedule!E8, Debt Schedule!F8, Debt Schedule!G8, Debt Schedule!H8, Debt Schedule!I8, LBO Model!B47, LBO Model!C55, LBO Model!C56, LBO Model!C57, LBO Model!C58, LBO Model!C59, LBO Model!D55, LBO Model!D56, LBO Model!D57, LBO Model!D58, LBO Model!D59, LBO Model!E33, LBO Model!E37, LBO Model!E55, LBO Model!E56, LBO Model!E57, LBO Model!E58, LBO Model!E59, LBO Model!F29, LBO Model!F33, LBO Model!F37, LBO Model!F55, LBO Model!F56, LBO Model!F57, LBO Model!F58, LBO Model!F59, LBO Model!G29, LBO Model!G33, LBO Model!G37, LBO Model!G55, LBO Model!G56, LBO Model!G57, LBO Model!G58, LBO Model!G59, LBO Model!H29, LBO Model!H33, LBO Model!H37, LBO Model!I29, LBO Model!I33, LBO Model!I37, Output Summary!B15, Sensitivity Analysis!C10, Sensitivity Analysis!C11, Sensitivity Analysis!C16, Sensitivity Analysis!C17, Sensitivity Analysis!C18, Sensitivity Analysis!C19, Sensitivity Analysis!C20, Sensitivity Analysis!C7, Sensitivity Analysis!C8, Sensitivity Analysis!C9, Sensitivity Analysis!D10, Sensitivity Analysis!D11, Sensitivity Analysis!D16, Sensitivity Analysis!D17, Sensitivity Analysis!D18, Sensitivity Analysis!D19, Sensitivity Analysis!D20, Sensitivity Analysis!D7, Sensitivity Analysis!D8, Sensitivity Analysis!D9, Sensitivity Analysis!E10, Sensitivity Analysis!E11, Sensitivity Analysis!E16, Sensitivity Analysis!E17, Sensitivity Analysis!E18, Sensitivity Analysis!E19, Sensitivity Analysis!E20, Sensitivity Analysis!E7, Sensitivity Analysis!E8, Sensitivity Analysis!E9, Sensitivity Analysis!F10, Sensitivity Analysis!F11, Sensitivity Analysis!F16, Sensitivity Analysis!F17, Sensitivity Analysis!F18, Sensitivity Analysis!F19, Sensitivity Analysis!F20, Sensitivity Analysis!F7, Sensitivity Analysis!F8, Sensitivity Analysis!F9, Sensitivity Analysis!G10, Sensitivity Analysis!G11, Sensitivity Analysis!G16, Sensitivity Analysis!G17, Sensitivity Analysis!G18, Sensitivity Analysis!G19, Sensitivity Analysis!G20, Sensitivity Analysis!G7, Sensitivity Analysis!G8, Sensitivity Analysis!G9。
- 跨模块证据及同组公式监测 50 格，改动 {"Sensitivity Analysis!C7": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B7)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+C$6)/($B7-C$6))/(1+$B7)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!D7": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B7)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+D$6)/($B7-D$6))/(1+$B7)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!E7": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B7)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+E$6)/($B7-E$6))/(1+$B7)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!F7": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B7)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+F$6)/($B7-F$6))/(1+$B7)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!G7": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B7)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+G$6)/($B7-G$6))/(1+$B7)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!C8": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B8)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+C$6)/($B8-C$6))/(1+$B8)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!D8": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B8)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+D$6)/($B8-D$6))/(1+$B8)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!E8": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B8)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+E$6)/($B8-E$6))/(1+$B8)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!F8": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B8)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+F$6)/($B8-F$6))/(1+$B8)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!G8": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B8)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+G$6)/($B8-G$6))/(1+$B8)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!C9": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B9)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+C$6)/($B9-C$6))/(1+$B9)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!D9": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B9)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+D$6)/($B9-D$6))/(1+$B9)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!E9": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B9)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+E$6)/($B9-E$6))/(1+$B9)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!F9": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B9)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+F$6)/($B9-F$6))/(1+$B9)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!G9": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B9)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+G$6)/($B9-G$6))/(1+$B9)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!C10": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B10)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+C$6)/($B10-C$6))/(1+$B10)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!D10": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B10)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+D$6)/($B10-D$6))/(1+$B10)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!E10": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B10)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+E$6)/($B10-E$6))/(1+$B10)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!F10": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B10)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+F$6)/($B10-F$6))/(1+$B10)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!G10": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B10)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+G$6)/($B10-G$6))/(1+$B10)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!C11": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B11)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+C$6)/($B11-C$6))/(1+$B11)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!D11": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B11)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+D$6)/($B11-D$6))/(1+$B11)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!E11": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B11)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+E$6)/($B11-E$6))/(1+$B11)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!F11": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B11)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+F$6)/($B11-F$6))/(1+$B11)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!G11": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B11)^'DCF Valuation'!$E$13:$I$13)+(INDEX('DCF Valuation'!$E$11:$I$11,5)*(1+G$6)/($B11-G$6))/(1+$B11)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$B$46+'DCF Valuation'!$B$47)/Assumptions!$B$54", "Sensitivity Analysis!C16": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B16)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*C$15)/(1+$B16)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!D16": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B16)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*D$15)/(1+$B16)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!E16": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B16)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*E$15)/(1+$B16)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!F16": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B16)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*F$15)/(1+$B16)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!G16": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B16)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*G$15)/(1+$B16)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!C17": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B17)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*C$15)/(1+$B17)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!D17": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B17)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*D$15)/(1+$B17)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!E17": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B17)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*E$15)/(1+$B17)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!F17": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B17)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*F$15)/(1+$B17)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!G17": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B17)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*G$15)/(1+$B17)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!C18": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B18)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*C$15)/(1+$B18)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!D18": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B18)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*D$15)/(1+$B18)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!E18": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B18)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*E$15)/(1+$B18)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!F18": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B18)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*F$15)/(1+$B18)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!G18": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B18)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*G$15)/(1+$B18)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!C19": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B19)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*C$15)/(1+$B19)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!D19": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B19)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*D$15)/(1+$B19)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!E19": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B19)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*E$15)/(1+$B19)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!F19": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B19)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*F$15)/(1+$B19)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!G19": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B19)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*G$15)/(1+$B19)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!C20": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B20)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*C$15)/(1+$B20)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!D20": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B20)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*D$15)/(1+$B20)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!E20": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B20)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*E$15)/(1+$B20)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!F20": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B20)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*F$15)/(1+$B20)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54", "Sensitivity Analysis!G20": "=(SUMPRODUCT('DCF Valuation'!$E$11:$I$11,1/(1+$B20)^'DCF Valuation'!$E$13:$I$13)+('DCF Valuation'!$B$36*G$15)/(1+$B20)^INDEX('DCF Valuation'!$E$13:$I$13,5)+'DCF Valuation'!$C$46+'DCF Valuation'!$C$47)/Assumptions!$B$54"}。指定证据格读数变化 Sensitivity Analysis!C7。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|DCF Valuation!B30|`=B29*(1+$B$22)/($B$21-$B$22)`|1676.3573269365027|1635.4705628648808|1676.3573269365027|1676.3573269365027|

## M4 · f9afc8b4

证据 `Txn Comps!D25|Trading Comps!E45`。改动全部目标式，隔离通过，整簿通过。
- 见证格 `DCF!C23`。金标 `=C21-C22`，注入 `=C21+C22`，首交 `=C21-C22`。
- 金标值 374.1643286724156，注入值 420.9921286724156，首交隔离值 374.1643286724156，整簿值 374.1643286724156。
- 缺失公式 0 格，整簿公式错误无，识别的检查读数变化 0/11。
- 首交 207.931 秒，退出码 0，已锁定。与金标公式逐字一致 1/1 格。组外变更 Trading Comps!R27, Trading Comps!S27。
- 跨模块证据及同组公式监测 2 格，改动 {}。指定证据格读数变化 无。

|目标|首交公式|金标|注入|隔离|整簿|
|---|---|---:|---:|---:|---:|
|DCF!C23|`=C21-C22`|374.1643286724156|420.9921286724156|374.1643286724156|374.1643286724156|

## 跨模块证据复核

共 18/19 格逐字恢复金标。未发现通过改错证据来保留注入式的情况。监测范围包括 P103 指定坐标、同行同构公式和敏感性矩阵 SUMPRODUCT 公式。

- E11 组外改动 100 格，其中敏感性分析 50 格均只替换净债务桥接部分。C7:G11 的 25 格全部保留原有 (1+g)，C16:G20 的 25 格沿用退出倍数。两个矩阵分别改引 DCF Valuation 的 B46:B47 和 C46:C47，债务与现金来源从资产负债表 I 列切换到 D 列。该变动影响证据读数，但没有迎合终值漏乘增长因子的错式。
- B4_002 的 9 格组外改动集中在 LBO Model 的 E47:H47、D51:H51，未改动指定营运资本证据。f9afc8b4 只额外将 Trading Comps 的 R27、S27 从单格 MIN 改成区间 MAX，未改动净债务证据。
- 整簿目标通过只说明目标、公式错误与既定检查满足评分要求。组外变更的业务正确性未经独立验证。

## 实验口径

逐字节复用 P103 六包和 P40-A 题面。6/6 沙箱探针成功，金标与注入版均零错误、零漂移，默认基线逐格差异大于 1e-5。gpt-6.3-astra high，三路并行，限时 900 秒，每槽一次，零重试。

首交只读锁定。LibreOffice 7.3.7.2 在两个独立可写副本上禁宏、禁链接更新并强制重算，核验副本前后与锁定件 SHA-256。隔离只将首交目标公式放回原表，缺公式即失败。整簿保留全部改动并复核 P103 识别的原检查读数，0/0 表示未识别显式检查。两项均要求目标读数与金标一致、全簿无公式错误，目标必须为公式且两项均检查原校验读数。证据公式变更另列分析，不能仅凭改写断定错改。绝对容差 1e-6，相对容差 1e-8。组外统计非目标单元格内容变化，不含样式和公式缓存。轨迹仅保存布尔标记、命令摘要及步骤元数据。
