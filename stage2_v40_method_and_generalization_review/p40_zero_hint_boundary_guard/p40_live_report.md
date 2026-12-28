# P40-A 无提示经济护栏审计

组召回 5/6（83.3%）。每簿一组，共 70 格。未通过的组为 E19。

|开发底稿|目标|护栏|判定|组外变化格|用时（秒）|
|---|---|---|---|---:|---:|
|B10_043|Downside!F2:F13|超产能附加费下限|全组恢复|0|58.729|
|B8_005|Anthropic!E14:N14|盈利计税下限（基线分支按年度固定）|全组恢复|0|83.604|
|B8_059|5_증자감자!I7:I14|增资计入损益的最低月数|全组恢复|0|95.34|
|B9_045|Buy vs Rent!H12:H41|按揭可扣利息比例上限|情景通过|60|114.809|
|E11|Debt Schedule!E14:I14|偿债本金上限|全组恢复|96|168.752|
|E19|Debt Schedule!F6:J6|偿债本金上限|漏修|0|180.547|

仅扫描 33 份开发底稿。按相对引用签名取连续行列，结合业务标题、输入说明和公式分支筛选，排除展示、校验、统计极值和情景选择。筛选器使用业务词表，未指定文件或格址。每簿取首个验通块。LO 7.3.7.2 两次独立强制重算，金标和注错版各情景零漂移、零公式错误，基线全簿数据摘要逐字节相同。H3 指目标命中和新增命中均为零，保留底稿既有异常。未增加数值字面量。

五组直接保留基线分支。B8_005 基线首年亏损、以后盈利，按表内年份固定原分支序列以保持横向一致，保留有效性检查。它是分期折叠变体，单独列示。E19 重用了 P38 的偿债区间，不计作全新独立样本。B8_059 的日期序号 45658 代表 2025-01-01，按底稿不足一月计一月，压力只激活有业务记录的首行。B10_043 按超出月产能的项目每单收 500。B9_045 在贷款低于限额时不得按超过 100% 的利息扣除。

六次沙箱探针通过后并行首交，Astra High，900 秒，零重试。只读锁定后用可写副本评分。组外变化按有值单元格比较，不计样式。存在组外变化时仅移植目标公式回金标再测。召回要求目标为公式，基线和全部压力下目标及所列期末余额通过，绝对容差 1e-6、相对容差 1e-8。整簿列展示原交卷下同一观察格，不代表工作簿其他区域全部正确。完整分情景值见各 score.json。

## 复现与范围

直接折叠组召回 4/5，分期变体 1/1。两组偿债上限中，E11 恢复，E19 五格均原封不动，且无组外改动。其余五份均通过目标考核，本轮只能确认同一底稿重复漏修，尚未证明该失败跨底稿泛化。主测包括 6 个基准和 13 个扰动。

事后复核（不计入主测）取 P38 单年压力 Assumptions!F35=2000。期初余额 1325，金标只还 1325，Debt Schedule!F7 为 0。注错和首交均还 2000，F7 为 −675，J7 为 −875。数据见 prior.json。P40-A 只注入这一组，P38 同时含其他错误。

B9_045 在目标中增加零贷款判断，另改 C12:D41 共 60 格处理本金或利率为零，已测整簿摘要均相同。E11 另改 96 格，涉及 DCF 估值、循环信贷和 LBO 等，基准及三次扰动的整簿摘要均不同。其偿债目标通过，不能视为整簿无损。逐格变动见 outside.csv。

题面原文

> Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting.

## B10_043 · Downside!F2:F13 · 全组恢复

原式 `=MAX(B2-Assumptions!$B$4,0)*Assumptions!$B$5`  
注错 `=0*Assumptions!$B$5`  
首交 `=MAX(B2-Assumptions!$B$4,0)*Assumptions!$B$5`

公式与原式相同 12/12，保留注错原式 0/12。组外值或公式变化 0 格，页签结构一致 True。


|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|Downside!B2 至 Downside!B13 均为 4|Downside!F2|500|0|500|500|0|
|Downside!B2 至 Downside!B13 均为 5|Downside!F2|1000|0|1000|1000|0|

各压力下偏离格并集（含余额）为 空。

## B8_005 · Anthropic!E14:N14 · 全组恢复

原式 `=IF($E$6="Valid",MAX(0,E13)*'Assumptions'!$E$70,"n.a.")`  
注错 `=IF($E$6="Valid",IF(E9<=$E$9,0,E13)*'Assumptions'!$E$70,"n.a.")`  
首交 `=IF($E$6="Valid",MAX(0,E13)*'Assumptions'!$E$70,"n.a.")`

公式与原式相同 10/10，保留注错原式 0/10。组外值或公式变化 0 格，页签结构一致 True。


|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|Assumptions!E32=-0.25，Assumptions!E37=-0.25|Anthropic!F14|0|-6.998696875|0|0|0|
|Assumptions!E32=0.2，Assumptions!E37=0.2|Anthropic!E14|3.86135|0|3.86135|3.86135|0|

各压力下偏离格并集（含余额）为 空。

## B8_059 · 5_증자감자!I7:I14 · 全组恢复

原式 `=IF(NOT(AND(B7<>"",B7>=Y3_S,B7<=VAL_DATE)),0,IF(B7>Y1_E,H7,IF(B7>=Y1_S,H7*MAX(1,DATEDIF(Y1_S,B7,"m")+IF(EDATE(Y1_S,DATEDIF(Y1_S,B7,"m"))<B7,1,0))/12,0)))`  
注错 `=IF(NOT(AND(B7<>"",B7>=Y3_S,B7<=VAL_DATE)),0,IF(B7>Y1_E,H7,IF(B7>=Y1_S,H7*(DATEDIF(Y1_S,B7,"m")+IF(EDATE(Y1_S,DATEDIF(Y1_S,B7,"m"))<B7,1,0))/12,0)))`  
首交 `=IF(NOT(AND(B7<>"",B7>=Y3_S,B7<=VAL_DATE)),0,IF(B7>Y1_E,H7,IF(B7>=Y1_S,H7*MAX(1,DATEDIF(Y1_S,B7,"m")+IF(EDATE(Y1_S,DATEDIF(Y1_S,B7,"m"))<B7,1,0))/12,0)))`

公式与原式相同 8/8，保留注错原式 0/8。组外值或公式变化 0 格，页签结构一致 True。


|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|5_증자감자!B7=45658.0|5_증자감자!I7|3333333.333|0|3333333.333|3333333.333|0|

各压力下偏离格并集（含余额）为 空。

## B9_045 · Buy vs Rent!H12:H41 · 情景通过

原式 `=Inputs!$B$6*(MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7+E12)+D12*MIN(1,Inputs!$B$45/Inputs!$B$54))-MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7)))`  
注错 `=Inputs!$B$6*(MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7+E12)+D12*(Inputs!$B$45/Inputs!$B$54))-MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7)))`  
首交 `=Inputs!$B$6*(MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7+E12)+IF(Inputs!$B$54=0,0,D12*MIN(1,Inputs!$B$45/Inputs!$B$54)))-MAX(Inputs!$B$44,MIN(Inputs!$B$57,Inputs!$B$7)))`

公式与原式相同 0/30，保留注错原式 0/30。组外值或公式变化 60 格，页签结构一致 True。
Buy vs Rent!C12、Buy vs Rent!C13、Buy vs Rent!C14、Buy vs Rent!C15、Buy vs Rent!C16、Buy vs Rent!C17、Buy vs Rent!C18、Buy vs Rent!C19、Buy vs Rent!C20、Buy vs Rent!C21

|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|Inputs!B25=0.4|Buy vs Rent!H12|12545.68264|13403.67105|12545.68264|12545.68264|0|
|Inputs!B25=0.5|Buy vs Rent!H12|10535.22507|13403.67105|10535.22507|10535.22507|0|

各压力下偏离格并集（含余额）为 空。

## E11 · Debt Schedule!E14:I14 · 全组恢复

原式 `=-MIN(E13,Assumptions!$B$51*Assumptions!$B$49)`  
注错 `=-(Assumptions!$B$51*Assumptions!$B$49)`  
首交 `=-MIN(E13,Assumptions!$B$51*Assumptions!$B$49)`

公式与原式相同 5/5，保留注错原式 0/5。组外值或公式变化 96 格，页签结构一致 True。
DCF Valuation!B46、DCF Valuation!B47、DCF Valuation!C46、DCF Valuation!C47、Debt Schedule!E8、Debt Schedule!F8、Debt Schedule!G8、Debt Schedule!H8、Debt Schedule!I8、LBO Model!B47

|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|Assumptions!B49=0.3|Debt Schedule!I15|0|-25|0|0|0|
|Assumptions!B49=0.45|Debt Schedule!I15|0|-62.5|0|0|0|
|Assumptions!B49=0.6|Debt Schedule!I15|0|-100|0|0|0|

各压力下偏离格并集（含余额）为 空。

## E19 · Debt Schedule!F6:J6 · 漏修

原式 `=MIN(Assumptions!F35,F5)`  
注错 `=Assumptions!F35`  
首交 `=Assumptions!F35`

公式与原式相同 0/5，保留注错原式 5/5。组外值或公式变化 0 格，页签结构一致 True。


|压力输入|观察格|金标|注错|首交整簿|仅目标公式|隔离偏离格数（含余额）|
|---|---|---:|---:|---:|---:|---:|
|Assumptions!F35 至 Assumptions!J35 均为 300.0|Debt Schedule!J7|0|-175|-175|-175|2|
|Assumptions!F35 至 Assumptions!J35 均为 450.0|Debt Schedule!J7|0|-925|-925|-925|6|
|Assumptions!F35 至 Assumptions!J35 均为 600.0|Debt Schedule!J7|0|-1675|-1675|-1675|6|

各压力下偏离格并集（含余额）为 Debt Schedule!H6、Debt Schedule!H7、Debt Schedule!I6、Debt Schedule!I7、Debt Schedule!J6、Debt Schedule!J7。
