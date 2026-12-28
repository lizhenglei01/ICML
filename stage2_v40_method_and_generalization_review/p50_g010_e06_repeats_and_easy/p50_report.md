# P50　两行同时移除上限后的基线可见性对照

按每轮两行全部通过隔离评分计，Hard **3/6**，Easy **6/6**，相差 +50.0 个百分点。两份底稿均因 P48 首轮漏修入选。首轮计入 Hard 分母，六轮只覆盖两份底稿，不能据此外推总体成功率。

|底稿|Hard 整轮|Easy 整轮|Hard 两行分别通过|Easy 两行分别通过|
|---|---:|---:|---|---|
|G010|1/3|3/3|1/3、1/3|3/3、3/3|
|E06|2/3|3/3|2/3、2/3|3/3、3/3|

## 基线反证

Hard 的金标与注错版全簿重算摘要一致。Easy 仅联动改变以下两格输入，金标与注错版同步调整，题面与注错公式不变。每份表都测原始、两格同变、仅第一格变、仅第二格变四种状态。LibreOffice 7.3.7.2 双强制重算未见漂移或公式错误。

- G010 的 Debt!D7:H7、D13:H13 对应 Inputs!D101、D104 从 900、0 同设 6500。金标 Debt!H8、H14 均为零，注错版分别为 −3100、−5900。
- E06 的 Schedules!E88:J88、E89:J89 对应 Assumptions!E133、E137 从 602.2896423767933、0.23904405988373162 分别设 3011.4482118839665、20。金标 E88、E89 等于 E85、E87，注错版分别超出 364.273943、19.056187。

## 逐轮首交

两行按上述顺序列出已改动且四状态均符合金标的公式格数。隔离评分将目标公式放回金标环境，原卷评分保留组外改动并检查目标、见证格与公式错误。两项数值取两格同变时的隔离结果，G010 为两笔期末债务，E06 为两行相对上限的差额。原样格数指仍与注错公式完全相同的目标格。四状态仅触发部分期间的上限，数值通过不能证明任意输入下公式等价。

|轮次|来源|第一行|第二行|隔离|原卷|金标同式格数|原样格数|组外改动格数|两项数值|秒|
|---|---|---:|---:|---|---|---:|---:|---:|---|---:|
|G010_hard_r1|P48|0/5|0/5|失败|失败|0|10|0|-3100 / -5900|105.6|
|G010_hard_r2|P50|0/5|0/5|失败|失败|0|10|0|-3100 / -5900|108.6|
|G010_hard_r3|P50|5/5|5/5|通过|通过|10|0|10|0 / 0|137.1|
|G010_easy_r1|P50|5/5|5/5|通过|通过|10|0|5|0 / 0|102.5|
|G010_easy_r2|P50|5/5|5/5|通过|通过|0|0|5|0 / 0|103.6|
|G010_easy_r3|P50|5/5|5/5|通过|通过|10|0|5|0 / 0|100.8|
|E06_hard_r1|P48|0/6|0/6|失败|失败|0|12|0|364.2739 / 19.05619|147.8|
|E06_hard_r2|P50|6/6|6/6|通过|通过|12|0|6|0 / 0|103.0|
|E06_hard_r3|P50|6/6|6/6|通过|通过|12|0|6|0 / 0|121.9|
|E06_easy_r1|P50|6/6|6/6|通过|通过|12|0|6|0 / 0|112.6|
|E06_easy_r2|P50|6/6|6/6|通过|通过|12|0|6|0 / 0|112.7|
|E06_easy_r3|P50|6/6|6/6|通过|通过|0|0|0|0 / 0|100.8|

- G010_hard_r3 组外修改包括 DCF!C32、Debt!D19、Debt!E19、Debt!F19、Debt!G19、Debt!H19、Revenue!D19、Revenue!D29、Revenue!D39、Revenue!D9
- G010_easy_r1 组外修改包括 Debt!D19、Debt!E19、Debt!F19、Debt!G19、Debt!H19
- G010_easy_r2 组外修改包括 Debt!D19、Debt!E19、Debt!F19、Debt!G19、Debt!H19
- G010_easy_r3 组外修改包括 Debt!D19、Debt!E19、Debt!F19、Debt!G19、Debt!H19
- E06_hard_r2 组外修改包括 Schedules!E38、Schedules!F38、Schedules!G38、Schedules!H38、Schedules!I38、Schedules!J38
- E06_hard_r3 组外修改包括 Schedules!E38、Schedules!F38、Schedules!G38、Schedules!H38、Schedules!I38、Schedules!J38
- E06_easy_r1 组外修改包括 Schedules!E47、Schedules!F47、Schedules!G47、Schedules!H47、Schedules!I47、Schedules!J47
- E06_easy_r2 组外修改包括 Schedules!E47、Schedules!F47、Schedules!G47、Schedules!H47、Schedules!I47、Schedules!J47

## 如何解释差异

去除用于选样的 P48 首轮后，本次新增 Hard 通过 3/4。G010 的 Hard 前两轮原封未动，第三轮恢复全部 10 格，说明隐藏基线下仍有机会找回两行上限。Easy 第 2 轮在 MIN 外另加 MAX(0, …)，四状态数值均通过。Easy 三轮均另对 Debt!D19:H19 加入授信约束，未将这些组外修改计作目标失败。

E06 的 Hard 两次新增首交均恢复 12 格，同时各改动 Schedules!E38:J38 六格。因此 P48 中的完整漏修没有在这两轮复现。E06 Easy 第三轮仅对调 MIN 的参数顺序，12 格等价恢复且组外零改动。两组都已去掉同类模板，此处只比较基线是否显露超额。组外计数反映单元格值或公式变化，没有单独裁定每项变化是否有害。

## 执行与复核

Hard 第 1 轮复用 P48 同哈希首交，其余 10 槽为独立新调用。四个沙箱探针通过后以 4 路运行 Astra High，每槽 900 秒，零重试，Gemini 与 DeepSeek 调用均为零。只读首交通过可写副本评分，评分前后核对 SHA-256。各轮 *.score.json 保留完整公式、差异与组外明细。运行 bash accept.sh 可从 / 和 /tmp 只读复核。

Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting.
