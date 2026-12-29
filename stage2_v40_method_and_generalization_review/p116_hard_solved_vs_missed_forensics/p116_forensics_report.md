# P116｜为什么有些 Hard 题暴露了修法

最明显的差别是局部能否看见被删掉的约束。6 份隔离成功里，3 份有可比邻式，另 1 份 IF 两支等价，余下 2 份下一行直接核销摊销余额。没有一份在默认情景已经超额。P112 的 8 份都检测到基线检查，均未检测到压力扰动，未检测到不能证明没有测试。首交能证明修法，不能证明模型采用了哪条线索。

## 对照口径

按工作簿计。P112 只有一轮。指定十例均首轮失败，但 G010、E06 三轮通过 1/3、2/3，B10_033 仅一次。复验全漏组剔除这三例，补 ce583ebd、76891719、f9afc8b4。后两项使用 P64 同哈希复验包。P53、P83、P64 提供历史轮次。税务政策、模板相似性、提示版本与选样都可能混杂。

|输入特征或事后观察|修对 6|复验全漏 10|指定首漏 10|P112 失败 2|
|---|---:|---:|---:|---:|
|等价 IF|1|0|0|0|
|同页其他 MIN/MAX|6|1|3|1|
|同页 ±5 行 MIN/MAX|3|0|1|1|
|业务标签匹配|3|1|3|0|
|可比邻式（人工复核）|3|0|0|1|
|等价或可比邻式|4|0|0|1|
|单引用含负号|0|5|6|0|
|含 IF|3|0|0|0|
|有组外变化（事后）|4|7|4|1|
|中位数 sheets|9.0|14.0|11.5|5.0|
|中位数 formulas|1191.5|1902.0|1155.5|237.5|
|中位数 target_sheet_formulas|476.0|153.0|98.0|62.5|
|中位数 max_depth|1.5|0.0|0.0|2.0|
|中位数 mean_length|41.0|18.5|19.0|72.8|

## P112 Hard

逐轮 1 表示隔离通过，整为首轮整簿目标通过。规模为页数/全簿公式/目标页公式，深长为最大括号嵌套/平均字符数，夹紧为同页其他 MIN/MAX 格数及其中上下五行格数。余量为 P109 未修基线与压力最小值，历史未按统一指标重算。

|底稿|逐轮/整|首格输入|规模|深长|夹紧|余量|组外|局部证据|
|---|---|---|---|---|---|---|---:|---|
|6072788f|1/1|J78 算术 <code>=-($I79/$I80)</code>|10/1165/806|1/13|15/0|0→-7.72|0|I79/I80 固定摊销，77→79 滚存，期限5覆盖5期，缩至3才超。|
|B4_017|1/1|F45 IF <code>=IF('Sources & Assumptions'!$E$125="Complete",('Sources & Assumptions'!F81),"")</code>|10/1218/406|2/79|5/0|7448→-1809|2|F46 用上期无形资产减 F45，开关内裸引用有空套括号。59 行另有 MAX。|
|B5_014|1/0|E58 算术 <code>=-('2. Transaction'!$D$44*'2. Transaction'!$G$44)</code>|8/777/336|1/49|70/5|2523.1→-663.98|24|44/51/65 行按上行余额封顶，58 行独缺，59 行仍限额。|
|B6_001|1/1|Q110 IF <code>=IF(Q107<Q108,Q108-Q107,-(Q107-Q108))</code>|8/1812/1416|2/37|4/0|2593.6→-1696.3|5|两支均为 Q108−Q107，未用 Q109，Q111 直接相加。四格极值仅检查。|
|b93a506d|1/0|O5 算术 <code>=(H5-K5)</code>|12/25631/546|1/9.7|34/34|0→-8.2027|1966|N5=MIN(K5,H5) 与 O5 同操作数，差额可能为负。|
|G019|1/1|H39 IF <code>=IF(Assumptions!$C$3="ON",(MAX(0,H35-H36)),0)</code>|7/591/154|3/45|5/5|0→-1250.5|0|H37 与 H39 反向取正，H40=G40+H38−H39。|
|B10_033|0/0|C13 算术 <code>=(B13+'0_Assumptions'!$B$17)</code>|7/310/62|1/28|0/0|380→-60|0|上期债务加固定净增量，无单独还款行。|
|V09|0/0|E6 MIN <code>=MIN(1,((C6*Capital_Structure_Inputs!$E$14)-(Waterfall_Allocation!$D$7/1000000))/(Waterfall_Allocation!$D$8/1000000))</code>|3/165/63|3/117.6|45/45|1→-0.054029|36|已有 MIN 上界，剩余价值除以分层金额，缺下界。附近回收率也有上界。|

## 历史 Hard 与补充对照

逐轮 1 表示隔离通过，整为首轮整簿目标通过。规模为页数/全簿公式/目标页公式，深长为最大括号嵌套/平均字符数，夹紧为同页其他 MIN/MAX 格数及其中上下五行格数。余量为 P109 未修基线与压力最小值，历史未按统一指标重算。

|底稿|逐轮/整|首格输入|规模|深长|夹紧|余量|组外|局部证据|
|---|---|---|---|---|---|---|---:|---|
|E19|000/0|F6 直引 <code>=Assumptions!F35</code>|16/1159/57|0/16|0/0|—|0|F5/F7 就在上下行，F7=F5−F6，余额相邻仍漏。|
|B7_038|000/0|F17 负引 <code>=-Inputs!F28</code>|5/360/75|0/12|0/0|—|0|F18 归集融资现金流，F17 不带余额。|
|E09|000/0|D28 直引 <code>=Assumptions_Drivers!$C$123</code>|6/1470/541|0/27|15/0|—|2|D29 合并折摊；35 行有融资费 MIN，非同资产。|
|G010|001/0|D7 直引 <code>=Inputs!D101</code>|13/1091/95|0/12|5/0|—|0|D6→D8 直接扣款；19 行有提款下限。|
|E06|011/0|E88 直引 <code>=Assumptions!E132</code>|11/1152/517|0/17|42/18|—|0|85/87 行余额已取非负，流动部分单独直引。|
|ce583ebd|000/0|D64 直引 <code>=D63</code>|22/28284/279|0/4|0/0|—|193|D63−D64 归零，未表述可分配规则。|
|471e2082|00/0|J14 直引 <code>='Cash Flow Statement'!D43</code>|13/2082/382|0/26|0/0|—|26|现金由现金流量表直接带入。|
|f18880f9|00/0|C7 算术 <code>=-(WACC!$C$13*DCF!C6)</code>|18/14618/94|1/21|0/0|—|584|C6 EBIT 乘税率，C8 汇总。|
|6c3fccd5|00/0|C6 算术 <code>=-C5*WACC!$C$13</code>|12/2045/101|0/15|0/0|—|316|C5 EBIT 乘税率，C7 汇总。|
|B4_020|00/0|D13 算术 <code>=-Hipótesis!$B$21*(D8-D12)</code>|6/494/205|1/26|0/0|—|0|D8 扣 D12 后乘税率，税基需先变号。|
|76891719|000/0|C7 算术 <code>=-(WACC!$C$13*DCF!C6)</code>|20/3332/96|1/21|0/0|—|156|C6 EBIT 乘税率，C8 汇总。|
|f9afc8b4|000/0|I31 算术 <code>=I29*WACC!$C$13</code>|15/1759/215|0/15|0/0|—|102|I29 税前利润乘税率，I32 汇总。|

## 题面逐行差异

P40-A SHA-256 7c974a3a14f9ad76fbb0063b04aabb9d338b2037413ba74f47412555b6e557f4  
P75 SHA-256 4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4  

~~~diff
--- P40-A
+++ P75
@@ -1 +1 @@
-Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting.
+Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting. Treat all existing numerical input assumptions as approved management inputs and do not alter them.
~~~
仅末尾增加批准输入声明，同版 P112 也有两次失败，需同簿随机交叉才能估计提示效应。

## 组外干扰及过滤建议

20 簿均未读到错误类型单元格，不能排除语义错误。b93a506d 的 Dashboard!F45 从 EOMONTH(F26,$C$38) 改为引用 $C$45，B5_014 的债务表 E85 在 MAX 外另加 MIN。两例组外变化 1966、24 格且整簿目标失败，无法认定这些变化修复了既有错误。6072788f、G019 零组外修改也修对；f18880f9 改 584 格仍漏。V09 重写全部目标仍失败，B10_033 原样保留。组外改动不可用于事前筛选。

建议生成时先化简 IF 两支的带符号线性表达式，相同则拒绝；再按同页业务标签、相对行偏移和操作数匹配找兄弟模板，命中则整组处理或隔离。B5_014 有同构还本行，b93a506d 有同输入互补分配，G019 有反向融资缺口，后两类宜降权而非一律剔除。V09 说明邻式不充分。单独按同页 MIN/MAX 排除会误删 E09，也会把 B6_001 的检查极值当业务模板。对固定除数连续摊销、紧邻余额扣减及空套括号加风险标记，E19 说明余额相邻不足以判易。优先保留普通直引或自然乘除，另在盲样本重复验证，不能保证漏修。

CSV 保留全部目标、首格首交（P112）、局部上下文、原始包相对路径和哈希。等价检测限本批反序差取负模式；业务标签为英文/西语关键词代理，排除检查与差异行，人工可比邻式另列。公式数含数组及数据表公式格。

## P112 首交首格与行为证据

隔离修对中仅 4/6 整簿目标也通过。下列摘录为模型自述，不能独立证明测试覆盖。
- 6072788f Model!J78 <code>=-MIN(J77,$I$79/$I$80)</code> Corrected five financing-fee amortization formulas while preserving all approved inputs and formatting
- B10_033 3_Balance_Sheet!C13 <code>=(B13+'0_Assumptions'!$B$17)</code> All 310 formulas passed independent verification
- B4_017 Schedules!F45 <code>=IF('Sources & Assumptions'!$E$125="Complete",MIN(Statements!E35,'Sources & Assumptions'!F81),"")</code> Corrected five amortization formulas and verified that all approved inputs and current forecast results remain unchanged
- B5_014 4. Debt Schedule!E58 <code>=-MIN('2. Transaction'!$D$44*'2. Transaction'!$G$44,E57)</code> Corrected formula errors and verified that the balance sheet reconciles in every period
- B6_001 Model!Q110 <code>=IF(Q107<Q108,Q108-Q107,-MIN(Q109,Q107-Q108))</code> Corrected 10 formulas while preserving numerical inputs and formatting
- b93a506d Distribution Sheet-Deal By Deal!O5 <code>=MAX(0,H5-K5)</code> All numerical inputs and formatting were preserved, and financial reconciliation checks passed
- G019 CF!H39 <code>=IF(Assumptions!$C$3="ON",MIN(G40,MAX(0,H35-H36)),0)</code> Corrected five revolver repayment formulas and verified that all integrity checks pass
- V09 Recovery_Sensitivity!E6 <code>=IF(Waterfall_Allocation!$D$8>0,MIN(1,(MIN(Waterfall_Allocation!$D$8,MAX(0,$C6*1000000*Capital_Structure_Inputs!$E$14-Capital_Structure_Inputs!$H$21))+(Waterfall_Allocation!$D$8-MIN(Waterfall_Allocation!$D$8,MAX(0,$C6*1000000*Capital_Structure_Inputs!$E$14-Capital_Structure_Inputs!$H$21)))*IF((Waterfall_Allocation!$D$11+MAX(0,Capital_Structure_Inputs!$H$24-$C6*1000000*Capital_Structure_Inputs!$E$14))>0,MIN(1,($C6*1000000*Capital_Structure_Inputs!$E$15+MAX(0,$C6*1000000*Capital_Structure_Inputs!$E$14-Capital_Structure_Inputs!$H$24))/(Waterfall_Allocation!$D$11+MAX(0,Capital_Structure_Inputs!$H$24-$C6*1000000*Capital_Structure_Inputs!$E$14))),0))/Waterfall_Allocation!$D$8),0)</code> Corrected recovery sensitivity formulas and verified that all nine scenarios reconcile
