# Q12C 第六批 30 家冻结盲测

按 Batch-6 冻结顺序，固定提交、无替补。README 与 LICENSE 对照登记摘要并筛查限制和终端来源，MIT 仅作为内部筛查依据。教育、分析用途声明不授权再发布。模型调用 0，外部输入与公开发布均为 hold。

GitHub 公开 API 检索后按财务模型相关性、文档和大小人工选样。30 家均为 MIT，仓库全名和 owner 按大小写折叠比对，工作簿按 Git blob SHA-1 比对。历史排除集覆盖 192 条合并记录、前 70 份封存文件（含 F063）、新增登记及第四、五批。第五批原排除集 555 个仓库、522 个 owner、245 个 blob 加上其冻结的 30 家后为 585、552、275，再扩展至第五批已检索仓库及已筛查工作簿。没有原件或 blob 的远端记录按已知仓库、owner 和可用 SHA-256 排除。

排除集含 1879 个仓库名、1768 个 owner、418 个 blob。三项历史交集均为 0，批内各 30 个唯一值。公开顺序文件 SHA-256 为 `081df9535d6ea79ecfc2cf65ad1850467f7a00c67a9bfe35e198707d484c9448`，完整仓库、提交与路径映射保存在 REDACTED，公开顺序文件以摘要绑定。

冻结时间为 2026-12-25T00:22:45+08:00。大表 11 本，中小表 19 本。冻结前按 Git 树获取路径和 blob，按 HTTP 响应头取大小，逐份核对 MIT 授权正文。冻结文件以 path_sha256 绑定私有路径，下载后复验原文摘要和工作簿完整性。未以公式数量或构题表现筛选或替补。

已校验字节数和 Git blob SHA-1 的工作簿共 30 本。inventory.json 记录 SHA-256、工作表总数、公式单元格数及含显式跨表引用的公式格数（共享公式按格计）。大小分界为 80,000 字节，分母含全部冻结样本。

|口径|成题|compact|large|raw_inputs|complete_sets|valid_slots|失败|超时|权利暂缓|延期|
|---|---|---|---|---|---|---|---|---|---|---|
|v328_prep|0/30 (0.0%)|0/19 (0.0%)|0/11 (0.0%)|0|0|0|30|0|0|0|
|v326|0/30 (0.0%)|0/19 (0.0%)|0/11 (0.0%)|0|0|0|30|0|0|0|

两口径均成题 0 家，仅主口径成题 0 家（无），仅对照成题 0 家（无）。主口径减对照相差 +0.0 个百分点，仅描述本批。

冻结样本中有 27 本含公式，18 本含跨表公式。未含公式的原件仍计入分母。失败列沿用第五批口径，包含工具返回的 unsupported，逐族列给出原始原因。

按冻结顺序逐本启动，每次下载和构题前检查 Unix 时间小于 1798139460。每本每口径独立进程，seccomp 限制网络套接字，种子 731，预算 8。成题须满足 8/1/8、10 情景最大误差为 0、B 和 Astar 各 H 零报警且 U 唯一命中。两口径独立计数，主口径作为每族最终归宿。600 秒超时记 external_runtime_timeout_600s，属外部未决，截止未完成记延期。

## 冻结工具原始状态

|口径|success|unsupported|failed|
|---|---:|---:|---:|
|v328_prep|0|17|13|
|v326|0|14|16|

两份 ready 清单均为空，未产生可投放题目。两口径原始状态不同，零成题率相同不足以说明两种预处理效果等价。

## 逐族转移

|家族|字节|v326|v328_prep|
|---|---:|---|---|
|B6_001|91299|unsafe/volatile|unsafe/volatile|
|B6_002|27064|unsafe/volatile|unsafe/volatile|
|B6_003|15050|no eligible candidate|no eligible candidate|
|B6_004|160647|no eligible candidate|no eligible candidate|
|B6_005|35146|external or active content|active element|
|B6_006|17569|no eligible candidate|no eligible candidate|
|B6_007|11612|no eligible candidate|no eligible candidate|
|B6_008|20230|no eligible candidate|no eligible candidate|
|B6_009|41758|no eligible candidate|no eligible candidate|
|B6_010|5289|no eligible candidate|no eligible candidate|
|B6_011|11777|normalization round-trip mismatch|no eligible candidate|
|B6_012|18942|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B6_013|69745|no eligible candidate|no eligible candidate|
|B6_014|76407|unsafe/volatile|external formula|
|B6_015|195495|no passing interior candidate within budget / endpoint|no passing interior candidate within budget / endpoint|
|B6_016|1134354|external or active content|external formula|
|B6_017|27492|external or active content|no eligible candidate|
|B6_018|21902|external or active content|unsafe/volatile|
|B6_019|89943|unsafe/volatile|unsafe/volatile|
|B6_020|1571602|external or active content|external target|
|B6_021|24095|no eligible candidate|no eligible candidate|
|B6_022|63424|external or active content|no eligible candidate|
|B6_023|379792|external or active content|external formula|
|B6_024|108943|unsafe/volatile|external formula|
|B6_025|15274|no eligible candidate|no eligible candidate|
|B6_026|56855|unsafe/volatile|external formula|
|B6_027|93963|no eligible candidate|no eligible candidate|
|B6_028|52807|unsafe/volatile|external formula|
|B6_029|92015|unsafe/volatile|unsafe/volatile|
|B6_030|82902|no eligible candidate|no eligible candidate|

## 各口径前三大算法失败原因

按冻结工具返回原因计数，每族每口径一次。下载、权利、外部运行时限及延期均单列。

- v328_prep　no eligible candidate（15 家），external formula（6 家），unsafe/volatile（5 家）
- v326　no eligible candidate（12 家），unsafe/volatile（8 家），external or active content（7 家）

入库状态为 verified 30。逐项门禁和时间见 funnel_batch6.json。ready_batch6_*.json 的 root 相对 Q12C，按 id 读取 input.xlsx 和 prompt.txt，仅供本地使用。
