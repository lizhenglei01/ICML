# Q02B · Enron 企业档案扩容盲测

主口径从 40 份冻结模板中成题 **6 份（15.0%）**，其中 5 份通过双布局全部 10 项机器验收。Enron 单企业来源累计模板数为 **Q02 的 4 份代表 + Q02B 的 5 份通过项 = 9 份**。Q02 近似复核不计入。全部仅计 **1 个企业档案来源（Enron Corporate Archive）**。人工审核待办。

## 冻结样本与适用范围

经协调方批准使用本地 rsheets GitLab 固定提交 b26c7bcad107f247f6bc4f4ca5808131a8745ac0 的 320 份原生 .xlsx。Q02 的 18 份来自 SheetJS .xls，两批镜像、文件格式、筛选顺序均不同，不能据此归因或推断全档案成题率。全程未联网取件。原件仅在历史缓存中只读访问。

沿用历史隐私或活动内容标记排除 52 份，公式少于 30 排除 206 份，另排除历史盲测 15 份。按水平连续三个同构公式的窗口数降序、公式模式数降序、历史秩升序排序。与 Q02 全部 18 份核对原件及转档 SHA-256、非公式单元格坐标与内容摘要、公式结构指纹。指纹取全簿去重排序的公式令牌序列集合，引用转相对位移，保留绝对引用，跨表名和字面量归一化。Q02 结构和内容从其 LO 转档件提取。去重排除 5 份，冻结前 40 份，余 2 份不替补。精确指纹不排除全部近似模板。排序偏向可横向平移的底稿。

冻结清单 SHA-256 为 `cc11877c69772ad16a610c5e895e032655d4d783670ca316ea0084ab7d4b6f0e`。LibreOffice 7.3.7.2 禁宏、禁更新链接、独立配置重存，40/40 成功。重存前后公式数变化 0 份。seccomp 禁 IPv4 和 IPv6，逐本逐口径独立进程，核对冻结 CLI 摘要，种子 731，预算 8，每次上限 300 秒。转档、构题、验收逐本检查 Unix 1798139460 截止。

## 双口径结果

|口径|raw_inputs|complete_sets|valid_slots|成题率|
|---|---:|---:|---:|---:|
|v328_prep|48|6|48|15.0%|
|v326|48|6|48|15.0%|

两口径共有 6 套逐槽哈希相同，按模板验收一次。以下失败原因取 CLI 最终记录。

- v328_prep · build / NoPassingCandidate / no eligible candidate，26 份。
- v328_prep · build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，5 份。
- v328_prep · normalize / ValueError / unsafe/volatile，3 份。
- v326 · build / NoPassingCandidate / no eligible candidate，24 份。
- v326 · build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，5 份。
- v326 · normalize / ValueError / unsafe/volatile，3 份。
- v326 · normalize / ValueError / external or active content，2 份。

## Q07 独立验收

从重存件复算规范摘要与 H 内容，逐槽核对哈希。在 B 和 Astar 分别检查同源、四态、仅坐标提示、U/H 同题、匿名与 ZIP/XML、防误报和定位、情景一致、邻格规则唯一、固定值反例及原样／正确／误伤控制。规则唯一性只针对公开邻格规则。

|模板|B 通过项|Astar 通过项|双布局情景|最大误差|下游数|
|---|---:|---:|---:|---:|---:|
|EN2_001|10/10|10/10|10|0|9|
|EN2_003|10/10|10/10|10|0|9|
|EN2_005|10/10|10/10|10|0|9|
|EN2_007|10/10|9/10|10|0|2|
|EN2_018|10/10|10/10|10|0|0|
|EN2_019|10/10|10/10|10|0|0|

若按全部构题成功计，Q02 代表加本批共 10 份。严格合格累计仅计 9 份。两份 ready 清单保留所有构题记录，accepted_families 单列通过的 5 份（40 槽），未通过项隔离。

- EN2_007 的 Astar 未通过 shortcut。H 减 U 的 ZIP 条目未压缩长度差（字节）为 [4]，保持原件不变。
- EN2_007 的 B, Astar 在辅助探针回写检查失败后沿用 Q07 的 15 位有效数字兼容处理，仅作用于辅助探针。四个主扰动及绝对容差 1e-10 保持不变。

## B0–B4 离线基线

B0 随机编辑或保留，使用 0 至 4 五个种子。B1 保守邻格复制、B2 公式共识、B3 ExceLint 风格启发式、B4 题面范围规则各一次。先在每个模板、布局内按种子配对 U 和 H，PSR 要求两者均通过，再对布局和模板等权平均。下表包含全部新成题。

|基线|提交数|U|H|PSR|B PSR|Astar PSR|越界改动数|
|---|---:|---:|---:|---:|---:|---:|---:|
|B0|120|0.00%|58.33%|0.00%|0.00%|0.00%|49|
|B1|24|33.33%|91.67%|33.33%|66.67%|0.00%|1|
|B2|24|50.00%|8.33%|8.33%|16.67%|0.00%|17|
|B3|24|91.67%|41.67%|41.67%|83.33%|0.00%|8|
|B4|24|100.00%|100.00%|100.00%|100.00%|100.00%|0|

仅验收通过模板的 PSR 为 B0 0.00%、B1 40.00%、B2 0.00%、B3 50.00%、B4 100.00%。

model_calls = 0，public_release = hold，external_model_input = hold_requires_separate_owner_approval。所有工作簿和评分明细仅限本机。
