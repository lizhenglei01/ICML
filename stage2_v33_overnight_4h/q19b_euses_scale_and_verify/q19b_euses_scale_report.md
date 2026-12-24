# Q19B　EUSES 财务工作簿离线盲测

## 来源与样本边界

EUSES financial v1 · DOI 10.5281/zenodo.581673

这是独立于 GitHub、Enron 的第三个来源，统计只含 EUSES。发布清单没有 budget.zip，financial 包也无 budget 子目录，未按文件名推定类别。仅使用 financial/processed 下扩展名为 .xls 的文件（忽略大小写），排除 bad、duplicates 及其他后缀。未补入 modeling 或 inventory。

压缩包 SHA-256 为 `fad3c1cbb6268be6296657a22732d7dda98014282606df1c31a9d275fe0f6001`。720 份唯一原件按 SHA-256 排除 Q19 已处理的 58 份，剩余 662 份。按原文件名区分大小写升序，依次检查 173 本，其中公式格少于 30 的有 113 本，重复结构 0 本，转档失败 0 本，转档超时 0 本，冻结 60 本。以逐表公式坐标序列为指纹，同时排除 Q19 已见结构。相同布局可能承载不同逻辑，行列移动也可能绕过该去重。样本不能代表全部 EUSES 或独立预算子集。

使用独立锁及用户配置的 LibreOffice 7.3.7.2 转档，禁用宏和链接更新。inventory.json 记录转档后的工作表数、公式格及显式跨表引用格数。先冻结，后构题，失败不替补。Q01、Q02、Q12 与本次共用同一工具目录，selection.json 记录运行前逐文件 SHA-256。

## 成题结果

|口径|成题/冻结|raw_inputs|complete_sets|valid_slots|失败|超时|延期|
|---|---:|---:|---:|---:|---:|---:|---:|
|v328_prep|3/60|24|3|24|57|0|0|
|v326|3/60|24|3|24|57|0|0|

主口径 v328_prep，对照 v326，逐本独立进程，种子 731，预算 8，300 秒超时，截止时间戳 1798139460。每本须为 8/1/8，10 情景最大误差为零，B 与 A* 均 H 零报警、U 唯一命中。两口径按同一冻结顺序配对，不相加。

|编号|表数|公式格|跨表格|v328_prep|v326|
|---|---:|---:|---:|---|---|
|EU2_001|4|10316|0|成题|成题|
|EU2_002|11|626|27|active part|external or active content|
|EU2_003|2|172|42|active element|external or active content|
|EU2_004|2|64|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_005|16|91|0|no eligible candidate|no eligible candidate|
|EU2_006|3|231|0|no eligible candidate|no eligible candidate|
|EU2_007|1|80|0|no passing interior candidate within budget / joint or exact parity failed|no passing interior candidate within budget / joint or exact parity failed|
|EU2_008|4|13300|0|no eligible candidate|no eligible candidate|
|EU2_009|4|120|0|成题|成题|
|EU2_010|5|44|0|no eligible candidate|no eligible candidate|
|EU2_011|19|957|191|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU2_012|20|958|190|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU2_013|6|265|16|external target|external or active content|
|EU2_014|5|768|0|no eligible candidate|no eligible candidate|
|EU2_015|1|41|0|no eligible candidate|no eligible candidate|
|EU2_016|1|200|0|active element|external or active content|
|EU2_017|3|103|48|no eligible candidate|no eligible candidate|
|EU2_018|6|981|381|active element|external or active content|
|EU2_019|3|59|1|no eligible candidate|no eligible candidate|
|EU2_020|5|457|7|no eligible candidate|no eligible candidate|
|EU2_021|8|462|13|no eligible candidate|no eligible candidate|
|EU2_022|12|1022|64|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_023|1|82|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_024|3|212|0|no eligible candidate|no eligible candidate|
|EU2_025|4|1485|377|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_026|4|329|56|no eligible candidate|no eligible candidate|
|EU2_027|1|31|0|no eligible candidate|no eligible candidate|
|EU2_028|4|342|0|no eligible candidate|no eligible candidate|
|EU2_029|2|294|97|active element|external or active content|
|EU2_030|4|214|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_031|1|106|0|no eligible candidate|no eligible candidate|
|EU2_032|4|52|0|no eligible candidate|no eligible candidate|
|EU2_033|3|58|0|no eligible candidate|external or active content|
|EU2_034|4|50|0|no eligible candidate|no eligible candidate|
|EU2_035|3|30|0|no eligible candidate|no eligible candidate|
|EU2_036|3|30|0|no eligible candidate|no eligible candidate|
|EU2_037|3|35|0|unsafe/volatile|unsafe/volatile|
|EU2_038|17|179|56|no eligible candidate|no eligible candidate|
|EU2_039|6|59|0|no eligible candidate|no eligible candidate|
|EU2_040|6|300|0|active part|external or active content|
|EU2_041|2|41|0|no eligible candidate|no eligible candidate|
|EU2_042|9|97|14|no eligible candidate|no eligible candidate|
|EU2_043|2|35|5|no eligible candidate|no eligible candidate|
|EU2_044|7|713|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_045|1|101|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU2_046|1|153|0|no eligible candidate|no eligible candidate|
|EU2_047|29|463|0|unsafe/volatile|unsafe/volatile|
|EU2_048|3|342|324|成题|成题|
|EU2_049|7|4170|2953|no passing interior candidate within budget / shared rebuild: rebuild ValueError|external or active content|
|EU2_050|7|281|29|external target|external or active content|
|EU2_051|2|64|0|_parse_error line 164|_parse_error line 164|
|EU2_052|1|59|0|active element|external or active content|
|EU2_053|6|371|1|active element|external or active content|
|EU2_054|12|30|0|active element|external or active content|
|EU2_055|1|81|0|no eligible candidate|no eligible candidate|
|EU2_056|2|86|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU2_057|5|409|121|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU2_058|3|64|0|no passing interior candidate within budget / joint or exact parity failed|no passing interior candidate within budget / joint or exact parity failed|
|EU2_059|3|315|0|no eligible candidate|no eligible candidate|
|EU2_060|3|721|0|read line 309|read line 309|

ready 清单的 root 相对本目录，原件、转档和匿名输入均限于 private_raw。自测可从任意目录使用 python3 -B 加本目录下 test_q19b_euses_scale.py 的路径执行。

## EUSES 全部成题的独立复核

本表以工作簿为单位，含 Q19 的 EU_009 和 Q19B 双口径成题并集，优先采用 v328_prep。GitHub、Enron 另计。沿用 Q06 独立重算及 Q07 的终端目标处理。B、A* 各检查映射、四态编辑、K 坐标提示、H/U 同提示、封装、报警、十情景等价、规则唯一性、冻结值拒绝与对照判分。原始公式和数值只保存在私有目录。人工复核待办。

|编号|双布局均通过项|B|A*|两口径条目一致|
|---|---:|---:|---:|---|
|EU_009|10/10|10/10|10/10|True|
|EU2_001|10/10|10/10|10/10|True|
|EU2_009|10/10|10/10|10/10|True|
|EU2_048|9/10|9/10|9/10|True|

独立验收通过 3/4 本。共 144 次基线实测。B0 取种子 0 至 4，其他方法各运行一次。先按同一种子配对 U 修复和 H 保持，再对布局及工作簿等权平均。PSR 为两项同时通过的比例。

|EUSES|U|H|PSR|B PSR|A* PSR|
|---|---:|---:|---:|---:|---:|
|B0|0.00%|47.50%|0.00%|0.00%|0.00%|
|B1|12.50%|75.00%|12.50%|25.00%|0.00%|
|B2|100.00%|25.00%|25.00%|25.00%|25.00%|
|B3|100.00%|37.50%|37.50%|50.00%|25.00%|
|B4|100.00%|100.00%|100.00%|100.00%|100.00%|

### 仅计通过独立验收的工作簿

EU2_048 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [10], 'Astar': [12]}。成题清单保留原判，独立验收单独标记。

终端目标按 Q07 规则验收，可无下游。终端编号为 EU2_001, EU2_048。

|EUSES 通过集|U|H|PSR|
|---|---:|---:|---:|
|B0|0.00%|50.00%|0.00%|
|B1|0.00%|66.67%|0.00%|
|B2|100.00%|0.00%|0.00%|
|B3|100.00%|16.67%|16.67%|
|B4|100.00%|100.00%|100.00%|

### v328_prep 未成题原因

- no eligible candidate（28 本）
- active element（7 本）
- no passing interior candidate within budget / endpoint（7 本）
- no passing interior candidate within budget / shared rebuild: rebuild ValueError（5 本）
- active part（2 本）
- no passing interior candidate within budget / joint or exact parity failed（2 本）
- external target（2 本）
- unsafe/volatile（2 本）
- _parse_error line 164（1 本）
- read line 309（1 本）

### v326 未成题原因

- no eligible candidate（27 本）
- external or active content（13 本）
- no passing interior candidate within budget / endpoint（7 本）
- no passing interior candidate within budget / shared rebuild: rebuild ValueError（4 本）
- no passing interior candidate within budget / joint or exact parity failed（2 本）
- unsafe/volatile（2 本）
- _parse_error line 164（1 本）
- read line 309（1 本）
