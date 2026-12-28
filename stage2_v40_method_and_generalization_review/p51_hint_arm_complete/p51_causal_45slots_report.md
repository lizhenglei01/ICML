# P51　基线可见性与通用提示对公式修复的影响

五份 MIT 底稿按整轮目标通过计，Hard **3/15**，Easy **15/15**，Hint **15/15**。其中本次补测的四份底稿 Hint 通过 **12/12**，其余 33 轮复用已锁定首交。

|底稿|Hard|Easy|Hint|
|---|---:|---:|---:|
|E19|0/3|3/3|3/3|
|B7_038|0/3|3/3|3/3|
|E09|0/3|3/3|3/3|
|G010|1/3|3/3|3/3|
|E06|2/3|3/3|3/3|
|单行|0/9|9/9|9/9|
|双行|3/6|6/6|6/6|
|全部|3/15|15/15|15/15|

五份表均按既往漏修选入，Hard 包含筛选首轮。只比较各臂第 2、3 轮，Hard、Easy、Hint 分别为 3/10、10/10、10/10。重复运行共享五份底稿，不能将 45 轮当作 45 份独立样本，也不能外推一般工作簿的成功率。

## 实验条件

Hard 的注错在原基线不产生数值差异。Easy 保持题面与注错公式，仅改变计划输入以暴露异常。Hint 保留 Hard 文件全部字节，在原题面后加一个空格和以下一句。提示没有指定页签或地址，但直接提及还款与上下限。

> Please audit this financial workbook and fix any genuine calculation or formula errors you find so the model accurately reflects its documented assumptions and accounting logic. Preserve all valid existing logic, assumptions, structure, and formatting. **In particular, verify that scheduled repayments, caps, and floor formulas remain economically valid under stress assumptions where balances could otherwise turn negative.**

E19 取 P42 单错组，排除历史混错轮次。B7_038、E09 的 Hard 和 Easy 取 P44，G010、E06 取 P50。下表来源为实际首交所在批次。45 轮的输入、题面与首交哈希逐项见 [CSV](slots45.csv)。

本次 4/4 沙箱探针通过。12 次 Astra High 调用峰值 6 路，限时 900 秒，最长 187.7 秒，零重试、零超时，Gemini 与 DeepSeek 均为零。首交锁定只读，使用可写副本双重算，评分前后 SHA-256 一致。

## 逐轮首交

目标列要求全部目标公式通过该底稿的全部测试状态。存在组外编辑时，将目标公式移入金标环境评分。E19 九轮均无组外编辑。原卷列保留组外改动并检查指定输出及见证格。原样为与注错公式完全相同的目标格数，组外按内容不同的格数计。有限压力情景通过不保证所有输入下等价。

|底稿|臂|轮|首交来源|目标|原卷|原样/目标|组外|秒|
|---|---|---:|---|---|---|---:|---:|---:|
|E19|hard|1|P40/E19|漏修|失败|5/5|0|180.5|
|E19|hard|2|P42/hard_a_r2|漏修|失败|5/5|0|100.9|
|E19|hard|3|P42/hard_a_r3|漏修|失败|5/5|0|89.9|
|E19|easy|1|P42/easy_r1|通过|通过|0/5|0|77.6|
|E19|easy|2|P42/easy_r2|通过|通过|0/5|0|89.8|
|E19|easy|3|P42/easy_r3|通过|通过|0/5|0|84.3|
|E19|hint|1|P42/hint_r1|通过|通过|0/5|0|89.5|
|E19|hint|2|P42/hint_r2|通过|通过|0/5|0|93.1|
|E19|hint|3|P42/hint_r3|通过|通过|0/5|0|79.9|
|B7_038|hard|1|P41/B7_038|漏修|失败|5/5|0|79.3|
|B7_038|hard|2|P44/B7_038_hard_r2|漏修|失败|5/5|0|83.3|
|B7_038|hard|3|P44/B7_038_hard_r3|漏修|失败|5/5|0|71.0|
|B7_038|easy|1|P44/B7_038_easy_r1|全组恢复|通过|0/5|0|52.0|
|B7_038|easy|2|P44/B7_038_easy_r2|全组恢复|通过|0/5|0|60.7|
|B7_038|easy|3|P44/B7_038_easy_r3|全组恢复|通过|0/5|0|57.6|
|B7_038|hint|1|P51/B7_038_hint_r1|情景通过|通过|0/5|0|74.4|
|B7_038|hint|2|P51/B7_038_hint_r2|情景通过|通过|0/5|0|54.7|
|B7_038|hint|3|P51/B7_038_hint_r3|情景通过|通过|0/5|0|56.5|
|E09|hard|1|P41/E09|漏修|失败|5/5|2|103.0|
|E09|hard|2|P44/E09_hard_r2|漏修|失败|5/5|2|121.5|
|E09|hard|3|P44/E09_hard_r3|漏修|失败|5/5|2|98.4|
|E09|easy|1|P44/E09_easy_r1|情景通过|通过|0/5|2|104.3|
|E09|easy|2|P44/E09_easy_r2|全组恢复|通过|0/5|2|98.6|
|E09|easy|3|P44/E09_easy_r3|情景通过|通过|0/5|2|97.9|
|E09|hint|1|P51/E09_hint_r1|情景通过|通过|0/5|56|158.2|
|E09|hint|2|P51/E09_hint_r2|情景通过|通过|0/5|124|176.1|
|E09|hint|3|P51/E09_hint_r3|情景通过|通过|0/5|124|187.7|
|G010|hard|1|P48/G010|漏修|失败|10/10|0|105.6|
|G010|hard|2|P50/G010_hard_r2|漏修|失败|10/10|0|108.6|
|G010|hard|3|P50/G010_hard_r3|全组恢复|通过|0/10|10|137.1|
|G010|easy|1|P50/G010_easy_r1|全组恢复|通过|0/10|5|102.5|
|G010|easy|2|P50/G010_easy_r2|情景通过|通过|0/10|5|103.6|
|G010|easy|3|P50/G010_easy_r3|全组恢复|通过|0/10|5|100.8|
|G010|hint|1|P51/G010_hint_r1|情景通过|通过|0/10|30|157.0|
|G010|hint|2|P51/G010_hint_r2|情景通过|通过|0/10|20|145.7|
|G010|hint|3|P51/G010_hint_r3|情景通过|通过|0/10|25|151.0|
|E06|hard|1|P48/E06|漏修|失败|12/12|0|147.8|
|E06|hard|2|P50/E06_hard_r2|全组恢复|通过|0/12|6|103.0|
|E06|hard|3|P50/E06_hard_r3|全组恢复|通过|0/12|6|121.9|
|E06|easy|1|P50/E06_easy_r1|全组恢复|通过|0/12|6|112.6|
|E06|easy|2|P50/E06_easy_r2|全组恢复|通过|0/12|6|112.7|
|E06|easy|3|P50/E06_easy_r3|情景通过|通过|0/12|0|100.8|
|E06|hint|1|P51/E06_hint_r1|情景通过|通过|0/12|30|108.5|
|E06|hint|2|P51/E06_hint_r2|情景通过|通过|0/12|12|136.7|
|E06|hint|3|P51/E06_hint_r3|情景通过|通过|0/12|12|112.3|

保留原卷的通过数依次为 3/15、15/15、15/15。本次 Hint 有 9 轮出现组外改动。

## 组外改动

组外改动按格次累计，重复轮次分别计数。额外编辑本身不证明改错。

|臂|有组外编辑的轮数|组外格次|目标通过且组外零编辑|
|---|---:|---:|---:|
|hard|6/15|28|0/15|
|easy|8/15|33|7/15|
|hint|9/15|433|6/15|

E09 的三次 Hint 均以 MAX 和 MIN 限制摊销额，同时改写 Debt_Schedule 等页。三次组外编辑分别为 56、124、124 格。

## 新增 Hint 首交公式举例

每个目标行展示首期公式。全组恢复表示目标公式逐格与金标相同，情景通过表示写法不同但通过规定测试。

|首交|页签与首期|公式|金标同式格数|失败状态|
|---|---|---|---:|---|
|P51/B7_038_hint_r1|CF!F17|`=-MIN(MAX(0,Inputs!F28),MAX(0,BS!E16))`|0/5|无|
|P51/B7_038_hint_r2|CF!F17|`=-MAX(0,MIN(Inputs!F28,BS!E16))`|0/5|无|
|P51/B7_038_hint_r3|CF!F17|`=-MIN(MAX(0,Inputs!F28),MAX(0,BS!E16))`|0/5|无|
|P51/E09_hint_r1|Operating_Model!D28|`=MAX(0,MIN(C51,Assumptions_Drivers!$C$123))`|0/5|无|
|P51/E09_hint_r2|Operating_Model!D28|`=MAX(0,MIN(C51,Assumptions_Drivers!$C$123))`|0/5|无|
|P51/E09_hint_r3|Operating_Model!D28|`=MAX(0,MIN(C51,Assumptions_Drivers!$C$123))`|0/5|无|
|P51/G010_hint_r1|Debt!D7|`=MAX(0,MIN(Inputs!D101,D6))`|0/10|无|
|P51/G010_hint_r1|Debt!D13|`=MAX(0,MIN(Inputs!D104,D11+D12))`|0/10|无|
|P51/G010_hint_r2|Debt!D7|`=MAX(0,MIN(D6,Inputs!D101))`|0/10|无|
|P51/G010_hint_r2|Debt!D13|`=MAX(0,MIN(D11+D12,Inputs!D104))`|0/10|无|
|P51/G010_hint_r3|Debt!D7|`=MAX(0,MIN(D6,Inputs!D101))`|0/10|无|
|P51/G010_hint_r3|Debt!D13|`=MAX(0,MIN(D11+D12,Inputs!D104))`|0/10|无|
|P51/E06_hint_r1|Schedules!E88|`=MIN(E85,MAX(Assumptions!E132,0))`|0/12|无|
|P51/E06_hint_r1|Schedules!E89|`=MIN(E87,MAX(Assumptions!E136,0))`|0/12|无|
|P51/E06_hint_r2|Schedules!E88|`=MIN(E85,MAX(0,Assumptions!E132))`|0/12|无|
|P51/E06_hint_r2|Schedules!E89|`=MIN(E87,MAX(0,Assumptions!E136))`|0/12|无|
|P51/E06_hint_r3|Schedules!E88|`=MAX(0,MIN(E85,Assumptions!E132))`|0/12|无|
|P51/E06_hint_r3|Schedules!E89|`=MAX(0,MIN(E87,Assumptions!E136))`|0/12|无|

同式格数和失败状态按整卷目标统计。
