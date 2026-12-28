# P43 · SB2V 外部参考底稿普查

严格入选 **8 个纯引用块，覆盖 7 份底稿**。另有 3 个纯二元加减块，覆盖 1 份底稿。两组分文件，多个块可来自同一工作簿。

仅扫描本地 verified 的三个任务集和 P23、P34 的参考副本。247 条任务记录与 22 份副本按文件 SHA-256 合并为 111 份。未读取 MIT 底稿，未调用模型。Template 属于模板，其他来源为基准参考模型，均未独立核实企业原始出处。

|来源|底稿|公式|含护栏函数的公式|纯引用通过|二元通过|
|---|---:|---:|---:|---:|---:|
|Debugging|10|70196|605|2|0|
|Financial_Model|20|598775|49029|2|3|
|Template|81|4163|81|4|0|

## 压力分叉样本

|组别|SHA 前缀|指标|连续期数|压力下原值|退化值|失效条件|
|---|---|---|---:|---:|---:|---|
|pure|03d38118|Accelerated Repayment|5|-313.397070|-1024.613813|还款额超过现金与债务余额中较低的一项|
|pure|9f7ddfd6|Accelerated Repayment|5|-189.848756|-288.261700|还款额超过现金与债务余额中较低的一项|
|pure|850c6ecb|Repayment|4|-0.000000|-800.000000|还款额超过现金与债务余额中较低的一项|
|pure|07f787a4|Repayment|4|-402.000000|-580.000000|还款额超过现金与债务余额中较低的一项|
|pure|19e28668|Repayment|4|-551.000000|-1250.000000|还款额超过现金与债务余额中较低的一项|
|pure|19e28668|Repayment|4|-179.600000|-607.200000|还款额超过现金与债务余额中较低的一项|
|pure|ce583ebd|Dividends Paid|5|0.000000|5273.549665|分红超过底稿规定上限|
|pure|77586583|Adjusted in the year|15|7.595775|100.000000|亏损抵扣超过当期正利润|
|binary|4aab22d0|Taxable Income|8|0.000000|-11555.016187|非正利润期仍确认负应税所得|
|binary|4aab22d0|Taxable Income|8|0.000000|-158.409930|非正利润期仍确认负应税所得|
|binary|4aab22d0|Taxable Income|8|0.000000|-158.409930|非正利润期仍确认负应税所得|

## 口径与局限

按相对引用模板横向和纵向取连续至少两格的最大块，不切片刷数。递归解析 IF、MIN、MAX 的分支，忽略一元正号。纯引用只允许一个引用和可选负号，二元只允许两个引用之间一次加减。计数单位为块与折叠分支的组合。过滤日期推进、币种或方案选择、展示和横截面统计。

LibreOffice 7.3.7.2 禁宏、禁链接更新，在两个独立用户配置下强制 calculateAll。比较全页有效矩形的值摘要和全页公式错误。入选前另对清缓存的原版及实际写入退化公式的 XLSX 各做基线和压力双重算。基线摘要严格相同，跨次零漂移，压力下同址绝对差大于 0.00001。另排除 H3 异类和依赖改时间轴的探针。压力场景只改既有数值输入，为边界测试，不代表经营预测。未触发不代表不存在其他反例。

额外观察：Refinery 的 MAT Credit Availed 两期块通过数值复核，但 H3 标记为 1，故不计主清单。AIF 需改年份且有 H3 标记。清缓存后 Capex and Debt Assumptions 出现原生公式错误。另有一个偿债块经独立文件重算后摘要不同。现金下限块在已试输入下未取得有效分叉。

## 筛查流水

共 598 个块分支，含筛前排除。

- H3_or_calendar　2
- calendar increment　157
- cross section　18
- different　70
- error　5
- no_valid_stress　1
- pass　11
- physical_baseline_diff　1
- physical_errors　3
- selector　309
- source_error　10
- statistic or display　11

inventory.csv 和 registry.json 保留来源与别名。decisions.csv 保留全部去留原因。sb2v_pure_ref_candidates.csv 与 sb2v_binary_candidates.csv 分列私有证据，不得作为公开题面。cache、base、stress、confirmed 按 SHA 和试验序号关联。运行 python -B verify.py 可在任意工作目录只读复验。
