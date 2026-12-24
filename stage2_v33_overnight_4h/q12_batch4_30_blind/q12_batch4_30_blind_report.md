# Q12 第四批 30 家冻结盲测

按 Q04 登记顺序，固定提交、无替补。README 与 LICENSE 对照登记摘要并筛查限制和终端来源，MIT 仅作为内部筛查依据。教育、分析用途声明不授权再发布。模型调用 0，外部输入与公开发布均为 hold。

已校验字节数和 Git blob SHA-1 的工作簿共 30 本。inventory.json 记录 SHA-256、工作表总数、公式单元格数及含显式跨表引用的公式格数（共享公式按格计）。大小分界为 80,000 字节，分母含全部冻结样本。

|口径|成题|compact|large|raw_inputs|complete_sets|valid_slots|失败|超时|权利暂缓|延期|
|---|---|---|---|---|---|---|---|---|---|---|
|v328_prep|12/30 (40.0%)|10/20 (50.0%)|2/10 (20.0%)|96|12|96|18|0|0|0|
|v326|12/30 (40.0%)|10/20 (50.0%)|2/10 (20.0%)|96|12|96|18|0|0|0|

每本每口径独立进程，种子 731，预算 8。成题须满足 8/1/8、10 情景最大误差为 0、B 和 Astar 各 H 零报警且 U 唯一命中。两口径独立计数，主口径作为每族最终归宿。600 秒超时记 external_runtime_timeout_600s，属外部未决，截止未完成记延期。

## 逐族转移

|家族|字节|v326|v328_prep|
|---|---:|---|---|
|B4_001|317319|external or active content|unsafe/volatile|
|B4_002|39015|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|B4_003|184408|external or active content|unsafe/volatile|
|B4_004|147258|unsafe/volatile|unsafe/volatile|
|B4_005|227893|unsafe/volatile|unsafe/volatile|
|B4_006|9282|no eligible candidate|no eligible candidate|
|B4_007|22132|成题|成题|
|B4_008|48771|成题|成题|
|B4_009|596661|external or active content|active element|
|B4_010|22286|no eligible candidate|no eligible candidate|
|B4_011|26394|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|B4_012|46097|no eligible candidate|no eligible candidate|
|B4_013|477112|unsafe/volatile|unsafe/volatile|
|B4_014|22482|no eligible candidate|no eligible candidate|
|B4_015|12837|成题|成题|
|B4_016|33136|unsafe/volatile|unsafe/volatile|
|B4_017|70036|external or active content|external formula|
|B4_018|18861|成题|成题|
|B4_019|32304|成题|成题|
|B4_020|40191|成题|成题|
|B4_021|2478233|成题|成题|
|B4_022|14551|成题|成题|
|B4_023|36156|成题|成题|
|B4_024|41938|unsafe/volatile|unsafe/volatile|
|B4_025|17205|unsafe/volatile|unsafe/volatile|
|B4_026|26908|成题|成题|
|B4_027|41568|成题|成题|
|B4_028|116229|no passing interior candidate within budget / joint or exact parity failed|no passing interior candidate within budget / joint or exact parity failed|
|B4_029|938914|成题|成题|
|B4_030|1035453|external or active content|active element|

## 各口径前三大算法失败原因

按冻结工具返回原因计数，每族每口径一次。下载、权利、外部运行时限及延期均单列。

- v328_prep　unsafe/volatile（8 家），no eligible candidate（4 家），no passing interior candidate within budget / shared rebuild: rebuild ValueError（2 家）
- v326　unsafe/volatile（6 家），external or active content（5 家），no eligible candidate（4 家）

入库状态为 verified 30。逐项门禁和时间见 funnel_batch4.json。ready_batch4_*.json 的 root 相对 Q12，按 id 读取 input.xlsx 和 prompt.txt，仅供本地使用。
