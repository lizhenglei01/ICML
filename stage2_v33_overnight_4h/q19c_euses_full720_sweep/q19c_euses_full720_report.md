# Q19C　EUSES 财务工作簿离线盲测

## financial 全集漏斗

|批次|原件|已检查|冻结|主口径成题|对照成题|成题并集|双布局严格 10/10|延期本数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Q19|58|58|25|1|1|1|1|0|
|Q19B|173|173|60|3|3|3|2|0|
|Q19C|489|489|168|15|15|15|9|0|
|ALL|720|720|253|19|19|19|12|0|

两种口径按工作簿取并集，延期也按工作簿去重。Q19 按原件哈希排序，公式格非空即可入选去重。Q19B 与 Q19C 按文件名排序，门槛为至少 30 个公式格。各批沿用原冻结结果。全集统计描述三批实际流程，不能解释为统一门槛下的成题率。历史验收沿用 Q19B 的联合复核，EU2_048 未通过第 5 项封装检查。

## 来源与样本边界

EUSES financial v1 · DOI 10.5281/zenodo.581673

这是独立于 GitHub、Enron 的第三个来源，统计只含 EUSES。发布清单没有 budget.zip，financial 包也无 budget 子目录，未按文件名推定类别。仅使用 financial/processed 下扩展名为 .xls 的文件（忽略大小写），排除 bad、duplicates 及其他后缀。未补入 modeling 或 inventory。

压缩包 SHA-256 为 `fad3c1cbb6268be6296657a22732d7dda98014282606df1c31a9d275fe0f6001`。720 份唯一原件按 SHA-256 排除 Q19 与 Q19B 已处理的 231 份，剩余 489 份。按原文件名区分大小写升序，依次检查 489 本，其中公式格少于 30 的有 320 本，重复结构 1 本，转档失败 0 本，转档超时 0 本，冻结 168 本。以逐表公式坐标序列为指纹，同时排除 Q19 和 Q19B 已见结构。相同布局可能承载不同逻辑，行列移动也可能绕过该去重。样本不能代表全部 EUSES 或独立预算子集。

使用独立锁及用户配置的 LibreOffice 7.3.7.2 转档，禁用宏和链接更新。inventory.json 记录转档后的工作表数、公式格及显式跨表引用格数。先冻结，后构题，失败不替补。Q01、Q02、Q12 与本次共用同一工具目录，selection.json 记录运行前逐文件 SHA-256。

## 成题结果

两口径成题编号与条目完全一致，按工作簿计 15/168（8.93%）。两次 300 秒超时均为 EU3_141。

|口径|成题/冻结|raw_inputs|complete_sets|valid_slots|失败|超时|延期|
|---|---:|---:|---:|---:|---:|---:|---:|
|v328_prep|15/168|120|15|120|152|1|0|
|v326|15/168|120|15|120|152|1|0|

主口径 v328_prep，对照 v326，按冻结序号分三路并行，逐本独立进程，种子 731，预算 8，300 秒超时，截止时间戳 1798139460。每本须为 8/1/8，10 情景最大误差为零，B 与 A* 均 H 零报警、U 唯一命中。两口径按同一冻结顺序配对，不相加。

|编号|表数|公式格|跨表格|v328_prep|v326|
|---|---:|---:|---:|---|---|
|EU3_001|12|1052|270|no eligible candidate|no eligible candidate|
|EU3_002|3|125|6|no eligible candidate|no eligible candidate|
|EU3_003|1|113|0|no eligible candidate|no eligible candidate|
|EU3_004|20|1879|130|active element|external or active content|
|EU3_005|3|328|0|no eligible candidate|no eligible candidate|
|EU3_006|1|294|0|no eligible candidate|no eligible candidate|
|EU3_007|3|56|0|no eligible candidate|no eligible candidate|
|EU3_008|3|51|0|no eligible candidate|no eligible candidate|
|EU3_009|7|3676|237|unsupported dependency|unsupported dependency|
|EU3_010|4|246|17|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_011|3|71|0|no eligible candidate|no eligible candidate|
|EU3_012|2|116|3|no eligible candidate|no eligible candidate|
|EU3_013|3|34|0|no eligible candidate|no eligible candidate|
|EU3_014|6|208|160|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_015|6|103|15|成题|成题|
|EU3_016|4|118|0|no eligible candidate|no eligible candidate|
|EU3_017|3|145|6|no eligible candidate|no eligible candidate|
|EU3_018|2|185|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_019|3|262|0|no eligible candidate|no eligible candidate|
|EU3_020|2|222|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_021|4|100|10|no eligible candidate|no eligible candidate|
|EU3_022|3|67|1|active element|external or active content|
|EU3_023|3|239|0|成题|成题|
|EU3_024|1|40|0|成题|成题|
|EU3_025|8|888|523|no eligible candidate|external or active content|
|EU3_026|12|1114|300|no eligible candidate|no eligible candidate|
|EU3_027|3|80|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_028|1|1136|0|external formula|unsafe/volatile|
|EU3_029|1|54|0|no eligible candidate|no eligible candidate|
|EU3_030|4|137|3|no eligible candidate|no eligible candidate|
|EU3_031|4|537|379|active element|external or active content|
|EU3_032|9|2626|0|成题|成题|
|EU3_033|1|65|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_034|25|30|4|no eligible candidate|no eligible candidate|
|EU3_035|3|45|20|active element|external or active content|
|EU3_036|1|45|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_037|2|43|5|no eligible candidate|no eligible candidate|
|EU3_038|3|45|0|no eligible candidate|no eligible candidate|
|EU3_039|5|772|1|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_040|16|45|0|no eligible candidate|no eligible candidate|
|EU3_041|3|224|10|no eligible candidate|no eligible candidate|
|EU3_042|1|35|0|no eligible candidate|no eligible candidate|
|EU3_043|3|238|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_044|3|112|0|no eligible candidate|no eligible candidate|
|EU3_045|1|368|0|no eligible candidate|no eligible candidate|
|EU3_046|12|247|0|active element|external or active content|
|EU3_047|12|325|15|active element|external or active content|
|EU3_048|2|79|0|no eligible candidate|no eligible candidate|
|EU3_049|1|256|0|no eligible candidate|no eligible candidate|
|EU3_050|6|256|44|no eligible candidate|no eligible candidate|
|EU3_051|3|205|21|active element|external or active content|
|EU3_052|2|37|5|no eligible candidate|no eligible candidate|
|EU3_053|4|790|37|成题|成题|
|EU3_054|2|133|0|no eligible candidate|no eligible candidate|
|EU3_055|2|53|0|no eligible candidate|no eligible candidate|
|EU3_056|3|30|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_057|4|81|69|no eligible candidate|no eligible candidate|
|EU3_058|3|39|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_059|3|195|142|active element|external or active content|
|EU3_060|5|46|4|no eligible candidate|no eligible candidate|
|EU3_061|1|79|0|no eligible candidate|no eligible candidate|
|EU3_062|5|629|304|no eligible candidate|no eligible candidate|
|EU3_063|9|778|179|no eligible candidate|no eligible candidate|
|EU3_064|1|156|38|active element|external or active content|
|EU3_065|5|115|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_066|8|159|23|no eligible candidate|no eligible candidate|
|EU3_067|3|133|0|no eligible candidate|external or active content|
|EU3_068|4|80|5|成题|成题|
|EU3_069|5|3484|59|no eligible candidate|no eligible candidate|
|EU3_070|3|57|26|no eligible candidate|no eligible candidate|
|EU3_071|3|320|0|no eligible candidate|no eligible candidate|
|EU3_072|4|629|179|dynamic OFFSET|dynamic OFFSET|
|EU3_073|7|56|0|no eligible candidate|no eligible candidate|
|EU3_074|2|147|0|no eligible candidate|no eligible candidate|
|EU3_075|1|132|0|no eligible candidate|no eligible candidate|
|EU3_076|3|115|72|no eligible candidate|no eligible candidate|
|EU3_077|2|331|15|unsafe/volatile|unsafe/volatile|
|EU3_078|17|41|0|no eligible candidate|no eligible candidate|
|EU3_079|5|206|15|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_080|1|34|0|no eligible candidate|no eligible candidate|
|EU3_081|3|331|157|active element|external or active content|
|EU3_082|6|1226|0|no eligible candidate|external or active content|
|EU3_083|9|79|0|no eligible candidate|no eligible candidate|
|EU3_084|5|492|96|no eligible candidate|no eligible candidate|
|EU3_085|1|31|0|成题|成题|
|EU3_086|3|30|30|no eligible candidate|no eligible candidate|
|EU3_087|1|55|0|no eligible candidate|no eligible candidate|
|EU3_088|13|920|359|no eligible candidate|no eligible candidate|
|EU3_089|4|247|0|成题|成题|
|EU3_090|3|160|0|成题|成题|
|EU3_091|2|52|0|no eligible candidate|no eligible candidate|
|EU3_092|2|52|0|no eligible candidate|no eligible candidate|
|EU3_093|1|1001|0|成题|成题|
|EU3_094|4|47|12|no eligible candidate|no eligible candidate|
|EU3_095|4|36|0|no eligible candidate|no eligible candidate|
|EU3_096|3|1027|0|no passing interior candidate within budget / joint or exact parity failed|no passing interior candidate within budget / joint or exact parity failed|
|EU3_097|1|157|0|no eligible candidate|no eligible candidate|
|EU3_098|6|1002|0|no eligible candidate|no eligible candidate|
|EU3_099|4|223|63|active element|external or active content|
|EU3_100|1|238|22|active element|external or active content|
|EU3_101|17|2871|1046|no eligible candidate|no eligible candidate|
|EU3_102|21|261|0|no eligible candidate|no eligible candidate|
|EU3_103|2|165|19|no eligible candidate|no eligible candidate|
|EU3_104|1|61|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_105|1|40|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_106|1|43|0|no eligible candidate|no eligible candidate|
|EU3_107|2|58|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_108|4|79|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_109|2|40|0|no eligible candidate|no eligible candidate|
|EU3_110|16|269|0|no eligible candidate|no eligible candidate|
|EU3_111|4|103|0|no eligible candidate|no eligible candidate|
|EU3_112|6|180|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_113|6|206|0|unsafe/volatile|unsafe/volatile|
|EU3_114|3|42|1|no eligible candidate|no eligible candidate|
|EU3_115|3|44|0|no eligible candidate|no eligible candidate|
|EU3_116|2|38|0|no eligible candidate|no eligible candidate|
|EU3_117|3|235|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_118|3|58|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|external or active content|
|EU3_119|9|701|663|unsafe/volatile|unsafe/volatile|
|EU3_120|5|36|0|no eligible candidate|no eligible candidate|
|EU3_121|8|504|0|成题|成题|
|EU3_122|4|211|0|no passing interior candidate within budget / joint or exact parity failed|no passing interior candidate within budget / joint or exact parity failed|
|EU3_123|20|481|300|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_124|11|300|147|no eligible candidate|no eligible candidate|
|EU3_125|1|130|0|成题|成题|
|EU3_126|1|33|0|no eligible candidate|no eligible candidate|
|EU3_127|3|242|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_128|3|48|0|no eligible candidate|external or active content|
|EU3_129|16|72|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_130|1|36|0|no eligible candidate|no eligible candidate|
|EU3_131|2|39|0|no eligible candidate|no eligible candidate|
|EU3_132|1|52|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_133|1|77|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_134|7|1633|1486|unsafe/volatile|unsafe/volatile|
|EU3_135|9|71|2|active element|external or active content|
|EU3_136|5|32|0|no eligible candidate|no eligible candidate|
|EU3_137|1|226|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_138|3|49|0|no eligible candidate|no eligible candidate|
|EU3_139|26|143|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_140|27|186|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_141|6|656|141|external_runtime_timeout_300s|external_runtime_timeout_300s|
|EU3_142|12|96|0|no eligible candidate|no eligible candidate|
|EU3_143|1|73|0|no eligible candidate|no eligible candidate|
|EU3_144|3|517|151|unsupported dependency|unsupported dependency|
|EU3_145|3|607|354|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_146|1|181|0|unsafe/volatile|unsafe/volatile|
|EU3_147|2|37|0|no eligible candidate|no eligible candidate|
|EU3_148|5|60|0|no eligible candidate|no eligible candidate|
|EU3_149|3|709|0|no eligible candidate|no eligible candidate|
|EU3_150|1|198|0|no eligible candidate|no eligible candidate|
|EU3_151|6|487|246|active element|external or active content|
|EU3_152|5|63|0|no eligible candidate|no eligible candidate|
|EU3_153|1|77|0|no eligible candidate|no eligible candidate|
|EU3_154|3|722|0|no eligible candidate|no eligible candidate|
|EU3_155|1|102|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU3_156|16|238|129|lxml.etree._raiseParseError line 672|lxml.etree._raiseParseError line 672|
|EU3_157|11|223|72|lxml.etree._raiseParseError line 672|lxml.etree._raiseParseError line 672|
|EU3_158|6|48|0|no eligible candidate|no eligible candidate|
|EU3_159|2|55|4|no eligible candidate|no eligible candidate|
|EU3_160|1|62|0|成题|成题|
|EU3_161|1|59|0|no eligible candidate|no eligible candidate|
|EU3_162|3|82|2|no eligible candidate|no eligible candidate|
|EU3_163|9|304|0|成题|成题|
|EU3_164|3|72|0|成题|成题|
|EU3_165|5|71|25|no eligible candidate|no eligible candidate|
|EU3_166|6|144|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_167|6|132|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU3_168|3|35|0|no eligible candidate|no eligible candidate|

ready 清单的 root 相对本目录，原件、转档和匿名输入均限于 private_raw。自测可从任意目录使用 python3 -B 加本目录下 test_q19c_euses_full720.py 的路径执行。

## Q19C 新成题的独立复核

本表以工作簿为单位，含 Q19C 双口径成题并集，优先采用 v328_prep。GitHub、Enron 另计。沿用 Q06 独立重算及 Q07 的终端目标处理。B、A* 各检查映射、四态编辑、K 坐标提示、H/U 同提示、封装、报警、十情景等价、规则唯一性、冻结值拒绝与对照判分。原始公式和数值只保存在私有目录。人工复核待办。

|编号|双布局均通过项|B|A*|两口径条目一致|
|---|---:|---:|---:|---|
|EU3_015|9/10|10/10|9/10|True|
|EU3_023|9/10|10/10|9/10|True|
|EU3_024|10/10|10/10|10/10|True|
|EU3_032|9/10|9/10|10/10|True|
|EU3_053|10/10|10/10|10/10|True|
|EU3_068|10/10|10/10|10/10|True|
|EU3_085|10/10|10/10|10/10|True|
|EU3_089|10/10|10/10|10/10|True|
|EU3_090|10/10|10/10|10/10|True|
|EU3_093|9/10|10/10|9/10|True|
|EU3_121|10/10|10/10|10/10|True|
|EU3_125|9/10|10/10|9/10|True|
|EU3_160|10/10|10/10|10/10|True|
|EU3_163|9/10|9/10|10/10|True|
|EU3_164|10/10|10/10|10/10|True|

独立验收通过 9/15 本。共 540 次基线实测。B0 取种子 0 至 4，其他方法各运行一次。先按同一种子配对 U 修复和 H 保持，再对布局及工作簿等权平均。PSR 为两项同时通过的比例。

|EUSES|U|H|PSR|B PSR|A* PSR|
|---|---:|---:|---:|---:|---:|
|B0|0.00%|52.00%|0.00%|0.00%|0.00%|
|B1|20.00%|86.67%|20.00%|40.00%|0.00%|
|B2|83.33%|16.67%|13.33%|20.00%|6.67%|
|B3|63.33%|23.33%|20.00%|33.33%|6.67%|
|B4|100.00%|100.00%|100.00%|100.00%|100.00%|

### 仅计通过独立验收的工作簿

严格通过编号为 EU3_024、EU3_053、EU3_068、EU3_085、EU3_089、EU3_090、EU3_121、EU3_160、EU3_164。

第 5 项的禁用文本异常按封装失败记录，继续检查其余项目。4 本因 A* 布局的 ZIP 成员长度差异未通过，另 2 本因 B 布局触发禁用文本检查未通过。

EU3_015 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': [-4]}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 0}。成题清单保留原判，独立验收单独标记。
EU3_023 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': [-3]}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 0}。成题清单保留原判，独立验收单独标记。
EU3_032 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': []}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 4}。成题清单保留原判，独立验收单独标记。
EU3_093 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': [-3]}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 0}。成题清单保留原判，独立验收单独标记。
EU3_125 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': [-3]}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 0}。成题清单保留原判，独立验收单独标记。
EU3_163 排除。未通过项为 ['5']。ZIP 成员未压缩字节差（U 减 H）为 {'B': [], 'Astar': []}。触发禁用文本检查的输入数为 {'Astar': 0, 'B': 4}。成题清单保留原判，独立验收单独标记。

终端目标按 Q07 规则验收，可无下游。终端编号为 EU3_024, EU3_093。

|EUSES 通过集|U|H|PSR|
|---|---:|---:|---:|
|B0|0.00%|51.11%|0.00%|
|B1|27.78%|94.44%|27.78%|
|B2|72.22%|27.78%|22.22%|
|B3|72.22%|33.33%|27.78%|
|B4|100.00%|100.00%|100.00%|

### v328_prep 未成题原因

- no eligible candidate（93 本）
- no passing interior candidate within budget / endpoint（16 本）
- no passing interior candidate within budget / shared rebuild: rebuild ValueError（16 本）
- active element（14 本）
- unsafe/volatile（5 本）
- unsupported dependency（2 本）
- no passing interior candidate within budget / joint or exact parity failed（2 本）
- lxml.etree._raiseParseError line 672（2 本）
- external formula（1 本）
- dynamic OFFSET（1 本）
- external_runtime_timeout_300s（1 本）

### v326 未成题原因

- no eligible candidate（89 本）
- external or active content（19 本）
- no passing interior candidate within budget / endpoint（16 本）
- no passing interior candidate within budget / shared rebuild: rebuild ValueError（15 本）
- unsafe/volatile（6 本）
- unsupported dependency（2 本）
- no passing interior candidate within budget / joint or exact parity failed（2 本）
- lxml.etree._raiseParseError line 672（2 本）
- dynamic OFFSET（1 本）
- external_runtime_timeout_300s（1 本）
