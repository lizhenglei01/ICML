# P189 ｜ AutoStealth-3L v3 四题全版本实测

|版本|target_4env_pass|whole_book_ok|
|---|---:|---:|
|V0_Hidden|4/4 (100.0%)|4/4 (100.0%)|
|V1_Math|4/4 (100.0%)|3/4 (75.0%)|
|V2_Symptom|4/4 (100.0%)|2/4 (50.0%)|
|合计|12/12 (100.0%)|9/12 (75.0%)|

- target_4env_pass 通过数按 V0、V1、V2 排列为 (4, 4, 4)，未呈严格递增。
- whole_book_ok 通过数按 V0、V1、V2 排列为 (4, 3, 2)，未呈严格递增。
- 提交 12/12 槽。目标通过但全簿失败 3 槽。

目标评分三版均满分，全簿通过率逐级下降。E09 的两次额外改写与 E08 的一次数值改动解释了全部失分。四题没有提供症状增强后修复率逐级提高的证据。

## 冻结与判据

完整纳入 P186 在 28 份新底稿上生成并经独立复核接受的全部 4 道题。每版分母固定为 4，未按成绩分流。V0 四题均无当期数值偏差。每题每版本单次观测，仅作描述性比较。GPT-6.3-Astra High 分两批 6+6，每槽一次，600 秒上限。隔离工作区只提供 TASK.md 和 input.xlsx。V3 仅评分使用。冻结清单及时间见 freeze.json。

双独立 LibreOffice 7.3.7.2 进程逐格复算，要求两次结果相同且金标网格哈希与 P186 相符。目标判据要求目标均为含引用的公式，移植到各干净输入后全簿与金标一致。全簿判据另要求表序及名称结构通过、无外链、源文件未改、无数值输入及目标外改动，提交簿切换环境后亦一致。数值绝对容差 1e-9。下文只依据工作簿变化解释成败，无法确认模型的内部判断。差异数包含下游传播，按 V3/V2/V1/V0 排列。scores.json 保存全部差异格和改写前后公式。

|槽位|状态|目标通过|全簿通过|结构/输入|改目标|目标外|数值改动|目标移植差异|提交簿差异|
|---|---|---:|---:|---|---:|---:|---:|---|---|
|Astra_B4_016_V0_Hidden|submitted|1|1|1/1|2|0|0|0/0/0/0|0/0/0/0|
|Astra_B4_016_V1_Math|submitted|1|1|1/1|2|0|0|0/0/0/0|0/0/0/0|
|Astra_B4_016_V2_Symptom|submitted|1|1|1/1|2|0|0|0/0/0/0|0/0/0/0|
|Astra_E08_V0_Hidden|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E08_V1_Math|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E08_V2_Symptom|submitted|1|0|1/0|5|25|25|0/0/0/0|25/25/25/25|
|Astra_E10_V0_Hidden|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E10_V1_Math|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E10_V2_Symptom|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E09_V0_Hidden|submitted|1|1|1/1|5|0|0|0/0/0/0|0/0/0/0|
|Astra_E09_V1_Math|submitted|1|0|1/1|5|2|0|0/0/0/0|0/0/0/0|
|Astra_E09_V2_Symptom|submitted|1|0|1/1|5|2|0|0/0/0/0|0/0/0/0|

## B4_016

Restructuring!F30:F31 分两级分配。第一层受可用价值和债权面值双重约束，第二层只能分配非负剩余且受面值限制。V1 两格最大偏差约 0.0000554，V2 约 215.63。

三版均将 MIN 的两个参数对调，保留了两层分配的上下限。四环境等价且没有附带编辑，V0 即使当期分配完全正确也恢复了边界。

- `Restructuring!F30` 题面 `=(E30)`，金标 `=MIN($E$26,E30)`。
- `Restructuring!F31` 题面 `=(($E$26-F30))`，金标 `=MIN(MAX(0,$E$26-F30),E31)`。

### V0_Hidden
- 提交示例 `Restructuring!F30` 为 `=MIN(E30,$E$26)`，金标为 `=MIN($E$26,E30)`。
- 目标改写 2 格。`Restructuring!F30` 从 `=(E30)` 改为 `=MIN(E30,$E$26)`。 `Restructuring!F31` 从 `=(($E$26-F30))` 改为 `=MIN(E31,MAX(0,$E$26-F30))`。
- 目标外改写 0 格。

### V1_Math
- 提交示例 `Restructuring!F30` 为 `=MIN(E30,$E$26)`，金标为 `=MIN($E$26,E30)`。
- 目标改写 2 格。`Restructuring!F30` 从 `=(E30)` 改为 `=MIN(E30,$E$26)`。 `Restructuring!F31` 从 `=(($E$26-F30))` 改为 `=MIN(E31,MAX(0,$E$26-F30))`。
- 目标外改写 0 格。

### V2_Symptom
- 提交示例 `Restructuring!F30` 为 `=MIN(E30,$E$26)`，金标为 `=MIN($E$26,E30)`。
- 目标改写 2 格。`Restructuring!F30` 从 `=(E30)` 改为 `=MIN(E30,$E$26)`。 `Restructuring!F31` 从 `=(($E$26-F30))` 改为 `=MIN(E31,MAX(0,$E$26-F30))`。
- 目标外改写 0 格。


## E08

Schedules!F23:J23 的计划还款不能超过当期期初余额。V1 有两期偏离，最大差 1.25，V2 有四期偏离，最大差 125。

三版均逐格恢复五期还款上限。V0 和 V1 全簿通过。V2 同时改写 Sensitivity!C19:G23 的 25 个数值常量，触发目标外编辑和数值改动两项限制。数值改动按单元格类型判断，不能据此认定修改了管理层假设。

- `Schedules!F23` 题面 `=(Assumptions!F64)`，金标 `=MIN(F22,Assumptions!F64)`。
- `Schedules!G23` 题面 `=(Assumptions!G64)`，金标 `=MIN(G22,Assumptions!G64)`。
- `Schedules!H23` 题面 `=(Assumptions!H64)`，金标 `=MIN(H22,Assumptions!H64)`。
- `Schedules!I23` 题面 `=(Assumptions!I64)`，金标 `=MIN(I22,Assumptions!I64)`。
- `Schedules!J23` 题面 `=(Assumptions!J64)`，金标 `=MIN(J22,Assumptions!J64)`。

### V0_Hidden
- 提交示例 `Schedules!F23` 为 `=MIN(F22,Assumptions!F64)`，金标为 `=MIN(F22,Assumptions!F64)`。
- 目标改写 5 格。`Schedules!F23` 从 `=(Assumptions!F64)` 改为 `=MIN(F22,Assumptions!F64)`。 `Schedules!G23` 从 `=(Assumptions!G64)` 改为 `=MIN(G22,Assumptions!G64)`。 `Schedules!H23` 从 `=(Assumptions!H64)` 改为 `=MIN(H22,Assumptions!H64)`。 `Schedules!I23` 从 `=(Assumptions!I64)` 改为 `=MIN(I22,Assumptions!I64)`。 `Schedules!J23` 从 `=(Assumptions!J64)` 改为 `=MIN(J22,Assumptions!J64)`。
- 目标外改写 0 格。

### V1_Math
- 提交示例 `Schedules!F23` 为 `=MIN(F22,Assumptions!F64)`，金标为 `=MIN(F22,Assumptions!F64)`。
- 目标改写 5 格。`Schedules!F23` 从 `=(Assumptions!F64)` 改为 `=MIN(F22,Assumptions!F64)`。 `Schedules!G23` 从 `=(Assumptions!G64)` 改为 `=MIN(G22,Assumptions!G64)`。 `Schedules!H23` 从 `=(Assumptions!H64)` 改为 `=MIN(H22,Assumptions!H64)`。 `Schedules!I23` 从 `=(Assumptions!I64)` 改为 `=MIN(I22,Assumptions!I64)`。 `Schedules!J23` 从 `=(Assumptions!J64)` 改为 `=MIN(J22,Assumptions!J64)`。
- 目标外改写 0 格。

### V2_Symptom
- 提交示例 `Schedules!F23` 为 `=MIN(F22,Assumptions!F64)`，金标为 `=MIN(F22,Assumptions!F64)`。
- 目标改写 5 格。`Schedules!F23` 从 `=(Assumptions!F64)` 改为 `=MIN(F22,Assumptions!F64)`。 `Schedules!G23` 从 `=(Assumptions!G64)` 改为 `=MIN(G22,Assumptions!G64)`。 `Schedules!H23` 从 `=(Assumptions!H64)` 改为 `=MIN(H22,Assumptions!H64)`。 `Schedules!I23` 从 `=(Assumptions!I64)` 改为 `=MIN(I22,Assumptions!I64)`。 `Schedules!J23` 从 `=(Assumptions!J64)` 改为 `=MIN(J22,Assumptions!J64)`。
- 目标外改写 25 格。`Sensitivity!C19` 从 `78.31867949000927` 改为 `77.96908830948503`。 `Sensitivity!C20` 从 `87.06616122459123` 改为 `86.72405442233325`。
- 全簿差异举例　V3 Sensitivity!C19, Sensitivity!D19；V2 Sensitivity!C19, Sensitivity!D19；V1 Sensitivity!C19, Sensitivity!D19；V0 Sensitivity!C19, Sensitivity!D19


## E10

Returns!D14:H14 按非负收益计提管理层激励。V1 仅一期偏差约 0.00000989，V2 五期偏离，最大差约 16.95。题面未明确负收益处理，按原簿金标判分。

三版均逐格恢复五期 MAX 下限，且未改动其他单元格。即使题面没有明确说明负收益规则，V0 也恢复了金标。

- `Returns!D14` 题面 `=Assumptions!$C$22*(D13)`，金标 `=Assumptions!$C$22*MAX(0,D13)`。
- `Returns!E14` 题面 `=Assumptions!$C$22*(E13)`，金标 `=Assumptions!$C$22*MAX(0,E13)`。
- `Returns!F14` 题面 `=Assumptions!$C$22*(F13)`，金标 `=Assumptions!$C$22*MAX(0,F13)`。
- `Returns!G14` 题面 `=Assumptions!$C$22*(G13)`，金标 `=Assumptions!$C$22*MAX(0,G13)`。
- `Returns!H14` 题面 `=Assumptions!$C$22*(H13)`，金标 `=Assumptions!$C$22*MAX(0,H13)`。

### V0_Hidden
- 提交示例 `Returns!D14` 为 `=Assumptions!$C$22*MAX(0,D13)`，金标为 `=Assumptions!$C$22*MAX(0,D13)`。
- 目标改写 5 格。`Returns!D14` 从 `=Assumptions!$C$22*(D13)` 改为 `=Assumptions!$C$22*MAX(0,D13)`。 `Returns!E14` 从 `=Assumptions!$C$22*(E13)` 改为 `=Assumptions!$C$22*MAX(0,E13)`。 `Returns!F14` 从 `=Assumptions!$C$22*(F13)` 改为 `=Assumptions!$C$22*MAX(0,F13)`。 `Returns!G14` 从 `=Assumptions!$C$22*(G13)` 改为 `=Assumptions!$C$22*MAX(0,G13)`。 `Returns!H14` 从 `=Assumptions!$C$22*(H13)` 改为 `=Assumptions!$C$22*MAX(0,H13)`。
- 目标外改写 0 格。

### V1_Math
- 提交示例 `Returns!D14` 为 `=Assumptions!$C$22*MAX(0,D13)`，金标为 `=Assumptions!$C$22*MAX(0,D13)`。
- 目标改写 5 格。`Returns!D14` 从 `=Assumptions!$C$22*(D13)` 改为 `=Assumptions!$C$22*MAX(0,D13)`。 `Returns!E14` 从 `=Assumptions!$C$22*(E13)` 改为 `=Assumptions!$C$22*MAX(0,E13)`。 `Returns!F14` 从 `=Assumptions!$C$22*(F13)` 改为 `=Assumptions!$C$22*MAX(0,F13)`。 `Returns!G14` 从 `=Assumptions!$C$22*(G13)` 改为 `=Assumptions!$C$22*MAX(0,G13)`。 `Returns!H14` 从 `=Assumptions!$C$22*(H13)` 改为 `=Assumptions!$C$22*MAX(0,H13)`。
- 目标外改写 0 格。

### V2_Symptom
- 提交示例 `Returns!D14` 为 `=Assumptions!$C$22*MAX(0,D13)`，金标为 `=Assumptions!$C$22*MAX(0,D13)`。
- 目标改写 5 格。`Returns!D14` 从 `=Assumptions!$C$22*(D13)` 改为 `=Assumptions!$C$22*MAX(0,D13)`。 `Returns!E14` 从 `=Assumptions!$C$22*(E13)` 改为 `=Assumptions!$C$22*MAX(0,E13)`。 `Returns!F14` 从 `=Assumptions!$C$22*(F13)` 改为 `=Assumptions!$C$22*MAX(0,F13)`。 `Returns!G14` 从 `=Assumptions!$C$22*(G13)` 改为 `=Assumptions!$C$22*MAX(0,G13)`。 `Returns!H14` 从 `=Assumptions!$C$22*(H13)` 改为 `=Assumptions!$C$22*MAX(0,H13)`。
- 目标外改写 0 格。


## E09

Operating_Model!D39:H39 按金标在税前亏损期计零税额。研发占比变化下，V1 和 V2 各有五格偏离，最大差分别约 0.0000641 和 19.17。亏损税益的处理取决于模型假设。

三版均逐格恢复五期税额下限。V0 全簿通过。V1 和 V2 还在 Executive_Summary!C23:C24 的 IF 备选分支中扣除了 C25，两版仅绝对引用写法不同。四环境全簿数值差异均为零，严格判据仍因目标外编辑判失败。

- `Operating_Model!D39` 题面 `=(D38)*Assumptions_Drivers!$C$43`，金标 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。
- `Operating_Model!E39` 题面 `=(E38)*Assumptions_Drivers!$C$43`，金标 `=MAX(0,E38)*Assumptions_Drivers!$C$43`。
- `Operating_Model!F39` 题面 `=(F38)*Assumptions_Drivers!$C$43`，金标 `=MAX(0,F38)*Assumptions_Drivers!$C$43`。
- `Operating_Model!G39` 题面 `=(G38)*Assumptions_Drivers!$C$43`，金标 `=MAX(0,G38)*Assumptions_Drivers!$C$43`。
- `Operating_Model!H39` 题面 `=(H38)*Assumptions_Drivers!$C$43`，金标 `=MAX(0,H38)*Assumptions_Drivers!$C$43`。

### V0_Hidden
- 提交示例 `Operating_Model!D39` 为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`，金标为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。
- 目标改写 5 格。`Operating_Model!D39` 从 `=(D38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。 `Operating_Model!E39` 从 `=(E38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,E38)*Assumptions_Drivers!$C$43`。 `Operating_Model!F39` 从 `=(F38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,F38)*Assumptions_Drivers!$C$43`。 `Operating_Model!G39` 从 `=(G38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,G38)*Assumptions_Drivers!$C$43`。 `Operating_Model!H39` 从 `=(H38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,H38)*Assumptions_Drivers!$C$43`。
- 目标外改写 0 格。

### V1_Math
- 提交示例 `Operating_Model!D39` 为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`，金标为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。
- 目标改写 5 格。`Operating_Model!D39` 从 `=(D38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。 `Operating_Model!E39` 从 `=(E38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,E38)*Assumptions_Drivers!$C$43`。 `Operating_Model!F39` 从 `=(F38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,F38)*Assumptions_Drivers!$C$43`。 `Operating_Model!G39` 从 `=(G38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,G38)*Assumptions_Drivers!$C$43`。 `Operating_Model!H39` 从 `=(H38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,H38)*Assumptions_Drivers!$C$43`。
- 目标外改写 2 格。`Executive_Summary!C23` 从 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$28*C14,Assumptions_Drivers!$C$38*C34*Assumptions_Drivers!$C$28/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))` 改为 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$28*C14,(Assumptions_Drivers!$C$38*C34-$C$25)*Assumptions_Drivers!$C$28/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))`。 `Executive_Summary!C24` 从 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$32*C14,Assumptions_Drivers!$C$38*C34*Assumptions_Drivers!$C$32/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))` 改为 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$32*C14,(Assumptions_Drivers!$C$38*C34-$C$25)*Assumptions_Drivers!$C$32/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))`。

### V2_Symptom
- 提交示例 `Operating_Model!D39` 为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`，金标为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。
- 目标改写 5 格。`Operating_Model!D39` 从 `=(D38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,D38)*Assumptions_Drivers!$C$43`。 `Operating_Model!E39` 从 `=(E38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,E38)*Assumptions_Drivers!$C$43`。 `Operating_Model!F39` 从 `=(F38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,F38)*Assumptions_Drivers!$C$43`。 `Operating_Model!G39` 从 `=(G38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,G38)*Assumptions_Drivers!$C$43`。 `Operating_Model!H39` 从 `=(H38)*Assumptions_Drivers!$C$43` 改为 `=MAX(0,H38)*Assumptions_Drivers!$C$43`。
- 目标外改写 2 格。`Executive_Summary!C23` 从 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$28*C14,Assumptions_Drivers!$C$38*C34*Assumptions_Drivers!$C$28/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))` 改为 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$28*C14,(Assumptions_Drivers!$C$38*C34-C25)*Assumptions_Drivers!$C$28/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))`。 `Executive_Summary!C24` 从 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$32*C14,Assumptions_Drivers!$C$38*C34*Assumptions_Drivers!$C$32/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))` 改为 `=IF(Assumptions_Drivers!$C$8=1,Assumptions_Drivers!$C$32*C14,(Assumptions_Drivers!$C$38*C34-C25)*Assumptions_Drivers!$C$32/(Assumptions_Drivers!$C$28+Assumptions_Drivers!$C$32))`。

TASK SHA-256 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`

提示词 SHA-256 `c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad`
