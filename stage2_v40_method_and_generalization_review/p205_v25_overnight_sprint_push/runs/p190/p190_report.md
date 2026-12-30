# P190 冗余括号单因子复测

V0 出现未通过题，已仅对 V2 翻转题追加 V1。

Astra High 共 6 次，每槽一次，600 秒上限，最多四路并发。H_miss = ['E08']，FLIP_set = ['E08']。

## V0 配对结果

| 指标 | P189 有括号 | P190 无括号 |
|---|---:|---:|
| target_4env_pass | 4/4 | 3/4 |
| whole_book_ok | 4/4 | 2/4 |

## 已执行槽位

| 题目 | 环境 | P189 目标 | P190 目标 | P189 全簿 | P190 全簿 | 目标外编辑数 | 状态 |
|---|---|---:|---:|---:|---:|---:|---|
| B4_016 | V0_Hidden | 1 | 1 | 1 | 1 | 0 | submitted |
| E08 | V0_Hidden | 1 | 0 | 1 | 0 | 0 | submitted |
| E10 | V0_Hidden | 1 | 1 | 1 | 1 | 0 | submitted |
| E09 | V0_Hidden | 1 | 1 | 1 | 0 | 2 | submitted |
| E08 | V2_Symptom | 1 | 1 | 0 | 0 | 25 | submitted |
| E08 | V1_Math | 1 | 1 | 1 | 0 | 25 | submitted |

目标通过要求将动态目标公式单独移植回干净输入后，四环境全簿与 gold 一致。全簿通过还要求原提交四环境一致、结构及数值输入完好、无目标外编辑。评分沿用 P189 的绝对容差 1e-9。

## 单因子核验

每环境 17 个目标公式。双进程 LibreOffice 7.3.7.2 对 16 组输入逐格精确比较，共 55,884 个位置，差异 0。gold、TASK.md 与 P186 字节相同。模型提示词、隔离参数和时限沿用 P189。

| 题目 | 首个目标 | P189 | P190 |
|---|---|---|---|
| B4_016 | Restructuring!F30 | `=(E30)` | `=E30` |
| E08 | Schedules!F23 | `=(Assumptions!F64)` | `=Assumptions!F64` |
| E10 | Returns!D14 | `=Assumptions!$C$22*(D13)` | `=Assumptions!$C$22*D13` |
| E09 | Operating_Model!D39 | `=(D38)*Assumptions_Drivers!$C$43` | `=D38*Assumptions_Drivers!$C$43` |

## 未通过槽位诊断

- E08 V0_Hidden 改动目标 0/5 格。单独移植后各环境的差异格数为 V0_Hidden 0、V1_Math 66、V2_Symptom 223、V3_Stress 158。目标外改动为 无。
- E09 V0_Hidden 改动目标 5/5 格。单独移植后各环境的差异格数为 V0_Hidden 0、V1_Math 0、V2_Symptom 0、V3_Stress 0。目标外改动为 Executive_Summary!C23、Executive_Summary!C24。
- E08 V2_Symptom 改动目标 5/5 格。单独移植后各环境的差异格数为 V0_Hidden 0、V1_Math 0、V2_Symptom 0、V3_Stress 0。目标外改动为 Sensitivity!C19:G23（25 格）。
- E08 V1_Math 改动目标 5/5 格。单独移植后各环境的差异格数为 V0_Hidden 0、V1_Math 0、V2_Symptom 0、V3_Stress 0。目标外改动为 Sensitivity!C19:G23（25 格）。

E08 在 V2 恢复了全部五个 MIN 公式，但 Sensitivity!C19:G23 在四个环境中均有 25 格结果与 gold 不同。E08 在 V0 保留了五个原始引用，当前环境数值仍与 gold 一致，其他三个环境均暴露出缺失的上限约束。E09 在 V0 的额外编辑没有改变四个环境的计算结果，但触发了全簿评分的范围限制。

每题每条件仅一次，跨批次采样波动无法剥离。结论仅限这四题，后续阶段按前序结果筛选，不估计总体效应。
