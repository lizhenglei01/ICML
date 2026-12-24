# Q12B 第五批 30 家冻结盲测

按 Batch-5 冻结顺序，固定提交、无替补。README 与 LICENSE 对照登记摘要并筛查限制和终端来源，MIT 仅作为内部筛查依据。教育、分析用途声明不授权再发布。模型调用 0，外部输入与公开发布均为 hold。

GitHub 公开 API 检索后按财务模型相关性、文档和大小人工选样。30 家均为 MIT，仓库全名和 owner 按大小写折叠比对，工作簿按 Git blob SHA-1 比对。历史排除集覆盖 192 条合并记录、前 70 份封存文件（含 F063）、新增登记及第四批，并扩展到既往搜索候选。没有原件或 blob 的远端记录按已知仓库、owner 和可用 SHA-256 排除。

排除集含 555 个仓库名、522 个 owner、245 个 blob。三项历史交集均为 0，批内各 30 个唯一值。公开顺序文件 SHA-256 为 `6c80c283ff4c43e6815b3a968cf4d8f3cbe335921a555d2402c2c67369b18cc7`，完整仓库、提交与路径映射保存在 REDACTED，公开顺序文件以摘要绑定。

已校验字节数和 Git blob SHA-1 的工作簿共 30 本。inventory.json 记录 SHA-256、工作表总数、公式单元格数及含显式跨表引用的公式格数（共享公式按格计）。大小分界为 80,000 字节，分母含全部冻结样本。

|口径|成题|compact|large|raw_inputs|complete_sets|valid_slots|失败|超时|权利暂缓|延期|
|---|---|---|---|---|---|---|---|---|---|---|
|v328_prep|4/30 (13.3%)|2/17 (11.8%)|2/13 (15.4%)|32|4|32|26|0|0|0|
|v326|3/30 (10.0%)|2/17 (11.8%)|1/13 (7.7%)|24|3|24|27|0|0|0|

两口径均成题 3 家，仅主口径成题 1 家（B5_001），仅对照成题 0 家（无）。主口径减对照相差 +3.3 个百分点，仅描述本批。

冻结样本中有 26 本含公式，23 本含跨表公式。未含公式的原件仍计入分母。失败列沿用第四批口径，包含工具返回的 unsupported，逐族列给出原始原因。

每本每口径独立进程，种子 731，预算 8。成题须满足 8/1/8、10 情景最大误差为 0、B 和 Astar 各 H 零报警且 U 唯一命中。两口径独立计数，主口径作为每族最终归宿。600 秒超时记 external_runtime_timeout_600s，属外部未决，截止未完成记延期。

## 逐族转移

|家族|字节|v326|v328_prep|
|---|---:|---|---|
|B5_001|272338|external or active content|成题|
|B5_002|269515|unsafe/volatile|unsafe/volatile|
|B5_003|42865|成题|成题|
|B5_004|169316|external or active content|unsafe relationship|
|B5_005|15642|no eligible candidate|no eligible candidate|
|B5_006|80753|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B5_007|328249|unsafe/volatile|external formula|
|B5_008|54680|unsafe/volatile|unsafe/volatile|
|B5_009|71568|成题|成题|
|B5_010|22311|unsupported dependency|unsupported dependency|
|B5_011|75748|no passing interior candidate within budget / shared rebuild: rebuild ValueError|no passing interior candidate within budget / shared rebuild: rebuild ValueError|
|B5_012|9878|no eligible candidate|no eligible candidate|
|B5_013|10218|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B5_014|29815|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B5_015|157120|成题|成题|
|B5_016|83598|no eligible candidate|no eligible candidate|
|B5_017|9620|no eligible candidate|no eligible candidate|
|B5_018|7800|no eligible candidate|no eligible candidate|
|B5_019|70180|normalization round-trip mismatch|no passing interior candidate within budget / joint or exact parity failed|
|B5_020|185920|external or active content|unsafe relationship|
|B5_021|259554|unsafe/volatile|unsafe/volatile|
|B5_022|46439|unsafe/volatile|unsafe/volatile|
|B5_023|650899|no eligible candidate|no eligible candidate|
|B5_024|31867|no eligible candidate|no eligible candidate|
|B5_025|30532|external or active content|unsafe relationship|
|B5_026|116254|unstable baseline recalculation|unstable baseline recalculation|
|B5_027|100504|no eligible candidate|no eligible candidate|
|B5_028|34719|no eligible candidate|no eligible candidate|
|B5_029|45315|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B5_030|88073|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|

## 各口径前三大算法失败原因

按冻结工具返回原因计数，每族每口径一次。下载、权利、外部运行时限及延期均单列。

- v328_prep　no eligible candidate（9 家），no passing interior candidate within budget / endpoint（5 家），unsafe/volatile（4 家）
- v326　no eligible candidate（9 家），unsafe/volatile（5 家），no passing interior candidate within budget / endpoint（5 家）

入库状态为 verified 30。逐项门禁和时间见 funnel_batch5.json。ready_batch5_*.json 的 root 相对 Q12B，按 id 读取 input.xlsx 和 prompt.txt，仅供本地使用。
