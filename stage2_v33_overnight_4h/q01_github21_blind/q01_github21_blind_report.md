# Q01 GitHub 21 家冻结盲测

F063 加冻结顺序 G001–G020，未使用第 21 个新候选。固定提交核验通过 21/21，零替补。种子 731，每族候选预算 8。模型调用 0，外部模型输入与公开发布均为 hold。

|口径|全池|<80KB|≥80KB|raw_inputs|complete_sets|valid_slots|
|---|---|---|---|---|---|---|
|v326|2/21（9.5%）|2/9（22.2%）|0/12（0.0%）|16|2|16|
|v328_prep|2/21（9.5%）|2/9（22.2%）|0/12（0.0%）|16|2|16|

分界为 80,000 字节，分母按事前登记，含未决项。inventory.json 记录页数、公式单元格数、含显式跨表引用的公式单元格数（共享公式按单元格展开）和摘要。

## 逐族转移

成功格内为 B 布局去重可达下游数（排除目标自身）。每套须满足三列 8/1/8、10 情景最大误差 0、B 与 Astar 各 H 零报警及 U 唯一命中。逐项指标见 funnel_21.json。

|家族|字节|v326|v328_prep|
|---|---:|---|---|
|F063|27658|成题 2|成题 2|
|G001|11311|R1|R1|
|G002|5297089|未决|未决|
|G003|553359|R2|R6|
|G004|51366|R3|R3|
|G005|265010|R2|R2|
|G006|194588|R4|R7|
|G007|94470|R5|R5|
|G008|40226|R1|R1|
|G009|85063|R2|R2|
|G010|46834|R5|R5|
|G011|1418022|R4|R6|
|G012|109836|R1|R1|
|G013|14204|R5|R5|
|G014|792115|R2|R2|
|G015|27992|成题 1|成题 1|
|G016|32417|R2|R2|
|G017|168449|R2|R6|
|G018|81204|R4|R8|
|G019|43637|R2|R2|
|G020|172312|R2|R2|

## 算法未成题原因（不含外部未决）

每族每口径计一次。预算内无通过项时沿用冻结工具给出的末次拒绝原因。

|代号|阶段、类别及原因|v326|v328_prep|
|---|---|---:|---:|
|R1|build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError|3|3|
|R2|normalize / ValueError / unsafe/volatile|8|6|
|R3|build / NoPassingCandidate / no passing interior candidate within budget / joint or exact parity failed|1|1|
|R4|normalize / ValueError / external or active content|3|0|
|R5|build / NoPassingCandidate / no eligible candidate|3|3|
|R6|normalize / ValueError / external formula|0|3|
|R7|normalize / ValueError / unsafe relationship|0|1|
|R8|build / NoPassingCandidate / no passing interior candidate within budget / endpoint|0|1|

含未决的配对另列。已决配对中两套均成题、仅主口径、仅对照、均未成题依次为 2、0、0、18 家。

ready_families_*.json 的 root 相对本目录，按 items 中的 id 定位 input.xlsx 和 prompt.txt。所有工作簿与提示均留在本机。

## 外部运行时限未决

统一单族单口径上限 600 秒，编码 external_runtime_timeout_600s。未决不归入算法失败，未重试。G002 按协调指令立即中止，前一族落盘至中止约 539 秒（23:16:20–23:25:19），属人工提前中止，并非自动计时到期。G003 起逐族由外部计时器执行。

初批中断前 CLI 已写出 F063、G001 的漏斗，未写出整批 JSON。保留 first_batch.csv，从 F063 既有 8 槽文件与提示摘要恢复清单，并用原判定器复核双布局。后续逐族 CLI 结果按冻结顺序合并。
- v326 未决 1 家，G002。
- v328_prep 未决 1 家，G002。
