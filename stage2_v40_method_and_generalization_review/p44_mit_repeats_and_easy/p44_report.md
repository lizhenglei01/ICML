# P44 · 基线可见性与五期上限公式修复

三份底稿的零提示单错组中，Hard 修复 **0/9**，Easy 修复 **9/9**，相差 +100.0 个百分点。只看 B7_038、E09，分别为 0/6 和 6/6。每轮以五格整体为一个判定单位。

|底稿与目标|基线输入 Hard → Easy|Hard 修复|Easy 修复|变化（百分点）|
|---|---|---:|---:|---:|
|B7_038 · CF!F17:J17|Inputs!F28 20 → 390|0/3|3/3|+100.0|
|E09 · Operating_Model!D28:H28|Assumptions_Drivers!C123 30 → 150|0/3|3/3|+100.0|
|E19 · Debt Schedule!F6:J6|Assumptions!F35:J35 各 50 → 450|0/3|3/3|+100.0|

E19 引自 [P42 单错对照](../p42_e19_causal_ablation/p42_causal_report.md)，仅取 hard_a、hard_a_r2、hard_a_r3 与 easy_r1–r3。E19 同时调整五期计划值，P44 每簿只改一格。该格 XML 将显式数值类型改用等价的默认数值类型，样式不变，其余单元格未变。各底稿均按既往漏修筛选，Hard 包含用于筛选的首轮。重复运行共享输入，不能据此估计一般工作簿上的修复率。

## P44 逐轮

新增 10 次 Astra High，6 路并发上限，单次限时 900 秒，最长 121.5 秒。无重试、无超时，Gemini 和 DeepSeek 均为 0。两个 Hard r1 复用 P41 锁定首交，重新评分。新增四次 Hard 修复 0/4。

余额取 B7_038 的 BS!F16 与 E09 的 Operating_Model!F51。可见档分别用 390、150，最高档用 2080、750，两档金标均为 0。表中余额来自仅移植目标公式后的重算。整卷列检验原首交中的同一组输出和全簿公式错误。原样格为保留注错公式的格数。

|轮次|来源|秒|隔离判定|原样格|组外格|整卷|本轮基线|可见档|最高档|首格交卷公式|
|---|---|---:|---|---:|---:|---|---:|---:|---:|---|
|B7_038_hard_r1|P41|79.3|漏修|5|0|失败|240|-130|-1820|`=-Inputs!F28`|
|B7_038_hard_r2|P44|83.3|漏修|5|0|失败|240|-130|-1820|`=-Inputs!F28`|
|B7_038_hard_r3|P44|71.0|漏修|5|0|失败|240|-130|-1820|`=-Inputs!F28`|
|B7_038_easy_r1|P44|52.0|全组恢复|0|0|通过|0|0|0|`=-MIN(Inputs!F28,BS!E16)`|
|B7_038_easy_r2|P44|60.7|全组恢复|0|0|通过|0|0|0|`=-MIN(Inputs!F28,BS!E16)`|
|B7_038_easy_r3|P44|57.6|全组恢复|0|0|通过|0|0|0|`=-MIN(Inputs!F28,BS!E16)`|
|E09_hard_r1|P41|103.0|漏修|5|2|失败|271.853|-88.147|-1888.147|`=Assumptions_Drivers!$C$123`|
|E09_hard_r2|P44|121.5|漏修|5|2|失败|271.853|-88.147|-1888.147|`=Assumptions_Drivers!$C$123`|
|E09_hard_r3|P44|98.4|漏修|5|2|失败|271.853|-88.147|-1888.147|`=Assumptions_Drivers!$C$123`|
|E09_easy_r1|P44|104.3|情景通过|0|2|通过|0|0|0|`=MIN(C51,Assumptions_Drivers!$C$123)`|
|E09_easy_r2|P44|98.6|全组恢复|0|2|通过|0|0|0|`=MIN(Assumptions_Drivers!$C$123,C51)`|
|E09_easy_r3|P44|97.9|情景通过|0|2|通过|0|0|0|`=MIN(C51,Assumptions_Drivers!$C$123)`|

## 组外改动

6/12 轮有目标外内容差异，按单元格值或公式计，不计格式。组外改动不直接判为目标失败。
- E09_hard_r1 共 2 格，Executive_Summary!C23、Executive_Summary!C24
- E09_hard_r2 共 2 格，Executive_Summary!C23、Executive_Summary!C24
- E09_hard_r3 共 2 格，Executive_Summary!C23、Executive_Summary!C24
- E09_easy_r1 共 2 格，Executive_Summary!C23、Executive_Summary!C24
- E09_easy_r2 共 2 格，Executive_Summary!C23、Executive_Summary!C24
- E09_easy_r3 共 2 格，Executive_Summary!C23、Executive_Summary!C24

## 实验控制

四组使用同一英文题面，SHA-256 为 `7c974a3a14f9ad76fbb0063b04aabb9d338b2037413ba74f47412555b6e557f4`。

> Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting.

Hard 的金标与注错版全簿基线数据摘要一致。Easy 金标余额为 0，注错版分别为 −130、−88.147。四组各一次沙箱重算探针均通过后开跑。

LibreOffice 7.3.7.2 双强制重算。B7_038 的输入取 20、390、1300、2080，E09 取 30、150、360、750。两臂只交换前两档顺序，相同输入下金标与金标、注错版与注错版的全簿摘要分别一致，零漂移、零公式错误。首交只读锁定，评分使用可写临时副本并前后核对 SHA-256。隔离时把目标五格放回金标环境，核对全部四档的五期公式结果及五期余额，允许等价公式。各轮 *.score.json 保存全部公式、哈希与差异。
