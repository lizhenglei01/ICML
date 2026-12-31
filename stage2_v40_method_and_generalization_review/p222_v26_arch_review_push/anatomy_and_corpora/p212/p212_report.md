# P212 ｜ 零包卡在哪里

**三个办公来源均不足以支持“升级 A+B 即可批量得到非财务题”这一判断。** 有两种不同瓶颈。WTM 只有三份含 IF，清一色文本处理。Enron 只有两份单表值得先做电力业务试验。EUSES 可见较多分支，但新增块高度集中在一本现金分类表。v6 的 parse 本身不看财务词，偏好可作差的有序比较和两参数标量极值。部分真正的阈值已能解析，随后又过不了源表、隐蔽性或驱动检查。

## 同一冻结入口的对照

多表 ≥50 式，单表 ≥80 式。格数为 v6 discover 的形态 → 可解析格 → 原生块（含单格）。SB2V 仅作参照。

|来源|多 / 单簿|多表含形态簿|多表格 → 候选 → 块|单表含形态簿|单表格 → 候选 → 块|多表 no_boundary / 外链|
|---|---:|---:|---:|---:|---:|---:|
|EUSES|107 / 15|36|7634 → 2349 → 127|3|124 → 0 → 0|61 / 11|
|Enron|43 / 16|3|12 → 0 → 0|6|553 → 48 → 2|36 / 4|
|WTM|37 / 25|1|365 → 0 → 0|2|5736 → 0 → 0|23 / 13|
|SB2V|39 / 10|31|62312 → 7178 → 196|0|0 → 0 → 0|未重跑|

冻结入口先看外链再看 shapes 是否为空。no_boundary 与 parse 返回空不是同一事件。比如 EUSES 多表有 71 簿无形态，仅 61 簿归入 no_boundary。P210 单表只做静态发现，P211 新增单表返回 size，不能把这些当成开放入口后的产题实验。

- **WTM** 本地四份单表中 WTM059、209 各 239 行 × 12 列，非空就拼标题和分隔符，空则返回空串。5,736 次均为 <>，没有数值分支。另两份和新增 21 份都是零。唯一有形态的多表 WTM102 按字符前缀做 365 次嵌套分类。62 簿中 59 簿连 IF、极值、条件聚合、近似查找等常见入口都没有。
- **Enron** 多表是 3 × 4 条 SUM 包两参数 IF(ISNUMBER(...),值)，缺第三参数。单表 453 条等号类（040、302、309 各 50，105 有 255，315 有 48），48 条外套 ROUND，4 条单范围极值。余下 48 条在 105 通过内层有序 IF 解析成 2 块。分支内部能递归成功时，不会因外层等号直接拒绝。
- **EUSES** 单表 058 有 108 条把 SUM 直接当布尔值并隐藏零，029 有 12 条差值或文本，096 有 4 条文本或空串。多表按首个失败条件分为等号类 3,737、无顶层有序比较 1,466、文本 76、参数数目 5、外层上下文 1，另 2,349 已解析。仅 104 就有 1,802 已解析格，原始状态 source_errors。13 簿源错误、13 簿无隐蔽块，扩大语法不能自动解决。
- **SB2V** 31/39 有形态，31,680 条因文本，12,698 条 IFERROR 未找到可收缩内层节点。解析量远高于办公来源，不能外推业务覆盖。

## v7 静态筛查

每格为簿 / 块。A 初筛进一步排除明显文本条件、类型或错误测试后列为 A_screen。新增只用 v6 未解析格重新成块。B80 单独沿用 v6。C 是外链簿中隔离页上的候选。各路线重叠，不能相加。

|来源|A_screen|其中新增|新增且缓存同支|B80|C|D|E|
|---|---:|---:|---:|---:|---:|---:|---:|
|EUSES|15 / 261|3 / 165|2 / 83|0|0|4 / 29|1 / 1|
|Enron|2 / 6|1 / 4|1 / 2|1 / 2|0|4 / 4|2 / 4|
|WTM|0|0|0|0|0|0|0|
|SB2V|22 / 214|6 / 83|3 / 7|0|0|7 / 682|6 / 143|

1. **A+B 先试 Enron105、315**。两份均为单表，缓存同支共 4 块。315 的第 14、15 行是有 ROUND 的正负差，整行未通过同支筛查。第 16、17 行外层按固定模式切换峰谷窗口与全日极值，缓存同支，但模式开关是否是合法驱动仍未知。040、302、309 的替代值逻辑虽有数值意义，却没有连续平移同构块。固定样本内 B50 与 B80 完全相同，无法推算 50–79 式新增量。
2. **EUSES 只作定点复核**。315 的按类别分配金额占新增 161/165 块、缓存同支 82/83 块，现金和账户标签明显。153 按代码加权有 3 块，205 比较三组差异输出 0/1 有 1 块，两簿原状态均为 source_errors。后者可能是校验灯。没有证据支持充足的独立非财务样本。
3. **C 不优先**。P210 的 21 簿中 2 簿疑似残留链接，另 2 簿局部有隔离公式页。P211 新增 7 簿中再有 4 簿疑似残留。28 簿合计 8 簿有保守隔离页，符合块条件的为零。仅 EUSES078、405、406 有形态，078 有外部定义名且属错误保护，405 的目标页有 14 条带方括号公式，406 目标页也有外引。隔离要求该页无跨页、外引、动态引用或坏引用信号，且全簿无风险定义名。残留按全簿公式和定义名均无上述外引风险估计，未认证连接、宏或刷新安全。
4. **D 与 E**。D 为条件求和、计数或末参 TRUE、1、缺省的 V/HLOOKUP。EUSES 近似查找只有 1 簿 1 块，Enron 四份都是相似 SUMIF。E 为定向舍入、CEILING、FLOOR、CHOOSE 或数值型 IF 中 AND/OR，三个办公来源的 E 块全是组合条件。建议 D 独立研究筛选语义，E 暂不单立方向。WTM 不建议继续为数值边界放宽入口。

## 口径与复查

292 份均按 P210 manifest 与 P211 precommit 的 SHA 读取，含 SB2V 参照。792,322 个锁定公式节点中，补读 35,034 条数组和 5 条普通 XML 正文，剩余 30 个 dataTable 节点无正文。EUSES076、214 的损坏绘图只在内存替为空绘图，原 parse_failure 保留。全函数统计去除引号内容，按调用词形计数，INDEX+MATCH 为同式共现。classes 按首个 IF/IFERROR/MIN/MAX 主节点互斥，flags 另计嵌套和范围，文字、空串、错误、除零均按语法启发式识别。逐格表含 5 条冻结提取外形态。原生拒绝优先记参数数目、包装、条件再到文本，同一格可有其他障碍。

A 宽口径含非空、不同、似数值的双分支及单边归零，引用可能返回文本。块按相对引用平移、保留常数与绝对锚点，横纵取长、不重叠、至少两格。缓存只检查简单单元格或常量比较、数值结果存在、整块最外 IF 同支。缺缓存、复杂条件或混支均不入该列。若将 IF 换为生效分支，须保留外层计算和括号，另验 V0 等值及合法驱动切换。未重算、未改 v6、未生成题包，缓存可能过期。静态筛查不能证明真实可用下限。new_calls=0。

## 脱敏实例

页号从 1 起。行列仅保留临近标签的通用词，缺失用横线，分类金额、按代码加权及标题拼接为公式角色概括。T 代非空文本，S 代表工作表，NAMED 代命名引用。WTM 仅两类结构，按不同真实格展示，不能算独立机制。

### EUSES

|簿 · 页:格|行 / 列提示|分类 · v6|原式（脱敏）|
|---|---|---|---|
|EUSES021 · 7:E87|income / cash flow|numeric_like · parsed|`=IF(D88>0,(D85/$D$83),0)`|
|EUSES047 · 3:U4|— / net company|numeric_like · parsed|`=IF(T4>=S!$B$16,S!$B$16,T4)`|
|EUSES058 · 1:D12|total current / average|blank · no_ordered_comparison|`=IF(SUM(D9:D11),SUM(D9:D11),"")`|
|EUSES078 · 9:E42|notes / rate|error · no_ordered_comparison|`=IF(ISERROR(+D42/C42*365/91),"T",+D42/C42*365/91)`|
|EUSES086 · 3:C47|total / —|numeric_like · no_ordered_comparison|`=IF(AND(C45<C44,C45>=0,ISNUMBER(C45)=TRUE()),C38+C42+C45+C46,C38+C42+C44+C46)`|
|EUSES086 · 3:E48|— / annual report|text_or_mixed · text|`=IF(E47<E8,"T",IF(E47>E8,"T","T"))`|
|EUSES095 · 4:O17|capital / total|text_or_mixed · no_ordered_comparison|`=IF(SUM(K17:M17)=SUM(O9:O15),SUM(O9:O15),"T")`|
|EUSES096 · 1:F184|— / current year|blank · equality|`=IF(F179-F183<>0,"T","")`|
|EUSES104 · 1:E34|count subtotal / —|aggregate · outside_guard|`=COUNTIF(E6:E32,"T")`|
|EUSES116 · 2:E58|— / expenses|division_guard · parsed|`=IF(C40>0,E40/C40,0)`|
|EUSES153 · 1:AD9|— / 按代码加权|numeric_like · equality|`=IF(K9=450,AE9*(1/3),IF(K9=451,AE9*(2/3),AE9))`|
|EUSES315 · 5:J10|— / 分类金额|numeric_like · equality|`=IF(H10=$J$8,D10,0)`|
|EUSES465 · 1:L9|cost / —|numeric_like · parsed|`=IF(K9>=$K$2,$J$2,IF(K9<=$L$4,$J$4,$J$3))`|

### Enron

|簿 · 页:格|行 / 列提示|分类 · v6|原式（脱敏）|
|---|---|---|---|
|Enron030 · 2:B2|— / amount|aggregate · outside_guard|`=SUMIF(S!$E$13:$E$78,A2,S!$I$13:$I$78)/1000`|
|Enron040 · 1:B23|balance / end|numeric_like · equality|`=IF(B20=0,L50,B20)-(-C28*0.0001)`|
|Enron105 · 1:B12|— / day|text_or_mixed · equality|`=IF(AJ5=1,"T",IF(AJ5=2,"T",IF(AJ5=3,"T",IF(AJ5=4,"T",IF(AJ5=5,"T",IF(AJ5=7,"T",IF(AJ5=6,"","")))))))`|
|Enron105 · 1:B13|— / day|text_or_mixed · equality|`=IF(AJ5=4,"T",IF(AJ5=5,"T",IF(AJ5=6,"T","")))`|
|Enron105 · 1:G16|— / power usage forecast|blank · equality|`=IF($AJ$5=6,"",G12+G18+G20)`|
|Enron106 · 1:C48|— / capacity|arity · arity|`=SUM(IF(ISNUMBER(D47),C47),IF(ISNUMBER(NAMED),C42),IF(ISNUMBER(NAMED),C40),IF(ISNUMBER(NAMED),C38),IF(ISNUMBER(NAMED),C34),IF(ISNUMBER(NAMED),C32),IF(ISNUMBER(NAMED),C28),IF(ISNUMBER(NAMED),C25),IF(ISNUMBER(NAMED),C22),IF(ISNUMBER(NAMED),C18),IF(ISNUMBER(NAMED),C9),IF(ISNUMBER(NAMED),C6))`|
|Enron137 · 1:D53|— / average|range · arity|`=MAX(D8:D49)`|
|Enron137 · 1:D54|— / average|range · arity|`=MIN(D8:D49)`|
|Enron227 · 2:B2|— / amount|aggregate · outside_guard|`=SUMIF(S!$E$8:$E$91,A2,S!$I$8:$I$91)/1000`|
|Enron315 · 1:C14|total quantity / —|numeric_like · wrapper_or_multiple|`=ROUND((IF(C13>C12,C13-C12,0)),0)`|
|Enron315 · 1:C15|total quantity / —|numeric_like · wrapper_or_multiple|`=ROUND(IF(C13>C12,0,C13-C12),0)`|
|Enron315 · 1:C16|day quantity / —|numeric_like · equality|`=IF($AJ$5=1,IF(OR(C11<7,C11>22),MIN($C14:$H14,$Y14:$Z14),MIN($I14:$X14)),MIN($C$14:$Z$14))`|

### WTM

|簿 · 页:格|行 / 列提示|分类 · v6|原式（脱敏）|
|---|---|---|---|
|WTM059 · 1:AA3|记录标记 / 标题拼接 G$2|blank · equality|`=IF(G3<>"",CONCATENATE(G$2,"; "),"")`|
|WTM059 · 1:AB3|记录标记 / 标题拼接 H$2|blank · equality|`=IF(H3<>"",CONCATENATE(H$2,"; "),"")`|
|WTM059 · 1:AC3|记录标记 / 标题拼接 I$2|blank · equality|`=IF(I3<>"",CONCATENATE(I$2,"; "),"")`|
|WTM059 · 1:AD3|记录标记 / 标题拼接 J$2|blank · equality|`=IF(J3<>"",CONCATENATE(J$2,"; "),"")`|
|WTM059 · 1:AE3|记录标记 / 标题拼接 K$2|blank · equality|`=IF(K3<>"",CONCATENATE(K$2,"; "),"")`|
|WTM059 · 1:AF3|记录标记 / 标题拼接 L$2|blank · equality|`=IF(L3<>"",CONCATENATE(L$2,"; "),"")`|
|WTM102 · 2:B2|— / type|text_or_mixed · no_ordered_comparison|`=IF(OR(LEFT(I2,2)="T",LEFT(I2,2)="T"),"T",IF(LEFT(I2,2)="T","T",IF(OR(LEFT(I2,2)="T",LEFT(G2)="T"),"T",IF(OR(LEFT(G2)="T",LEFT(G2)="T"),"T",IF(OR(LEFT(G2)="T",LEFT(G2)="T",LEFT(G2)="T"),"T",IF(LEFT(G2)="T", "T",IF(OR(LEFT(G2)="T",LEFT(G2)="T"),"T","T")))))))`|
|WTM209 · 1:AG3|记录标记 / 标题拼接 M$2|blank · equality|`=IF(M3<>"",CONCATENATE(M$2,"; "),"")`|
|WTM209 · 1:AH3|记录标记 / 标题拼接 N$2|blank · equality|`=IF(N3<>"",CONCATENATE(N$2,"; "),"")`|
|WTM209 · 1:AI3|记录标记 / 标题拼接 O$2|blank · equality|`=IF(O3<>"",CONCATENATE(O$2,"; "),"")`|
|WTM209 · 1:AJ3|记录标记 / 标题拼接 P$2|blank · equality|`=IF(P3<>"",CONCATENATE(P$2,"; "),"")`|
|WTM209 · 1:AK3|记录标记 / 标题拼接 Q$2|blank · equality|`=IF(Q3<>"",CONCATENATE(Q$2,"; "),"")`|
|WTM209 · 1:AL3|记录标记 / 标题拼接 R$2|blank · equality|`=IF(R3<>"",CONCATENATE(R$2,"; "),"")`|

### SB2V

|簿 · 页:格|行 / 列提示|分类 · v6|原式（脱敏）|
|---|---|---|---|
|SB2V000 · 1:I17|revenue growth / —|choice · outside_guard|`=+CHOOSE($C$9,I18,I19,I20)`|
|SB2V000 · 5:Y43|growth / —|error · error_wrapper|`=IFERROR(Y42/X42-1,"T")`|
|SB2V001 · 2:AV20|year / —|numeric_like · equality|`=IF($C$2=3,$R31,AV20)`|
|SB2V001 · 2:R25|total equity value / —|zero_extrema · parsed|`=MAX(0,SUM(R23:R24))`|
|SB2V001 · 2:G42|growth / cash|choice · outside_guard|`=CHOOSE($C$2,O42,W42,AE42)`|
|SB2V001 · 2:J177|— / fee|scalar_extrema · parsed|`=MAX(J175,J176)`|
|SB2V001 · 2:I198|capacity / —|zero_if · parsed|`=IF($H198-I196<0,0,$H198-I196)`|
|SB2V002 · 2:G18|market risk / —|text_or_mixed · text|`=IF(G8/G17>0, G8/G17, "T")`|
|SB2V004 · 4:J52|total revenue / projected|numeric_like · equality|`=IF($E$6=1,S!D4,IF($E$6=2,S!D13,IF($E$6,S!D22)))`|
|SB2V004 · 5:J14|cash cash / projected|zero_if · parsed|`=IF(S!D43>0,S!D43,0)`|
|SB2V004 · 5:C61|balance / —|text_or_mixed · equality|`=IF(C27=C59,"T",C59-C27)`|
|SB2V004 · 12:E33|— / projected|scalar_extrema · parsed|`=-MIN(E30,E32)`|
