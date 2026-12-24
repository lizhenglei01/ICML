# Q19　EUSES 财务工作簿离线盲测

两种口径逐本结论一致，成题率均为 4.0%。共同成题编号为 EU_009，合并计数时只计一次。

## 来源与样本边界

EUSES financial v1 · DOI 10.5281/zenodo.581673

这是独立于 GitHub、Enron 的第三个来源，统计只含 EUSES。发布清单没有 budget.zip，financial 包也无 budget 子目录，未按文件名推定类别。仅使用 financial/processed 下扩展名为 .xls 的文件（忽略大小写），排除 bad、duplicates 及其他后缀。未补入 modeling 或 inventory。

压缩包 SHA-256 为 `fad3c1cbb6268be6296657a22732d7dda98014282606df1c31a9d275fe0f6001`。候选 720，按原件 SHA-256 去重后 720，依哈希升序逐本转档，直至选满。实际检查 58 本，无公式 32 本，重复模板 1 本，冻结 25 本。仅保留含公式且各表公式格坐标序列未出现过的工作簿。相同布局可能承载不同逻辑，行列移动也可能绕过该去重。样本不能代表全部 EUSES 或独立预算子集。

使用独立锁及用户配置的 LibreOffice 7.3.7.2 转档，禁用宏和链接更新。inventory.json 记录转档后的工作表数、公式格及显式跨表引用格数。先冻结，后构题，失败不替补。Q01、Q02、Q12 与本次共用同一工具目录，selection.json 记录运行前逐文件 SHA-256。

## 成题结果

|口径|成题/冻结|raw_inputs|complete_sets|valid_slots|失败|超时|延期|
|---|---:|---:|---:|---:|---:|---:|---:|
|v328_prep|1/25|8|1|8|24|0|0|
|v326|1/25|8|1|8|24|0|0|

主口径 v328_prep，对照 v326，逐本独立进程，种子 731，预算 8，600 秒超时，截止时间戳 1798139460。每本须为 8/1/8，10 情景最大误差为零，B 与 A* 均 H 零报警、U 唯一命中。两口径按同一冻结顺序配对，不相加。

|编号|表数|公式格|跨表格|v328_prep|v326|
|---|---:|---:|---:|---|---|
|EU_001|1|1|0|no eligible candidate|no eligible candidate|
|EU_002|1|8|0|no eligible candidate|no eligible candidate|
|EU_003|1|1|0|no eligible candidate|no eligible candidate|
|EU_004|1|4|0|no eligible candidate|no eligible candidate|
|EU_005|1|3|0|no eligible candidate|no eligible candidate|
|EU_006|2|89|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU_007|11|177|0|no eligible candidate|no eligible candidate|
|EU_008|5|53|6|no eligible candidate|no eligible candidate|
|EU_009|3|336|0|成题|成题|
|EU_010|1|70|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU_011|1|5|0|no eligible candidate|no eligible candidate|
|EU_012|2|51|0|no eligible candidate|no eligible candidate|
|EU_013|3|9|0|no eligible candidate|no eligible candidate|
|EU_014|2|88|0|no eligible candidate|no eligible candidate|
|EU_015|1|11|0|no eligible candidate|no eligible candidate|
|EU_016|9|2487|35|no eligible candidate|no eligible candidate|
|EU_017|3|77|26|no eligible candidate|no eligible candidate|
|EU_018|8|52|6|no eligible candidate|no eligible candidate|
|EU_019|6|341|11|unsafe/volatile|unsafe/volatile|
|EU_020|1|6|0|no eligible candidate|no eligible candidate|
|EU_021|1|7|0|no eligible candidate|no eligible candidate|
|EU_022|1|83|0|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|EU_023|3|30|0|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|EU_024|2|1|0|unsafe/volatile|unsafe/volatile|
|EU_025|3|6|0|no eligible candidate|no eligible candidate|

## 每种口径的未成题原因

- 没有合格候选（18 本）
- 预算内未通过，最后一次共享重建出现 ValueError（3 本）
- 触发不安全或易变公式检查（2 本）
- 预算内未通过，最后一次在端点检查被拒（1 本）

ready 清单的 root 相对本目录，原件、转档和匿名输入均限于 private_raw。自测可从任意目录使用 python3 -B 加本目录下 test_q19_euses_blind.py 的路径执行。
