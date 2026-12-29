# P81B · 三厂商四模型首轮对照

**Path B 没有可评分的 DeepSeek 首交。** B6_004 两臂在 900 秒超时。B4_003 Easy 第 34 次、Hard 第 35 次请求返回 HTTP 402，B4_011 两臂首次请求即返回 HTTP 402。六槽已结束，无重试。无法据此判断 DeepSeek 在 Path B 的修复能力。

Path A 有 6 份有效 DeepSeek 首交，Hard 0/3、Easy 0/3。仅 B7_038 和 G010 两簿有完整双臂。另 4 槽沿用 P81 超时记录。

按 P89 的 16 个工作簿与实验臂组合对齐。OpenAI Astra High、OpenAI Luna High 和 Google Gemini Neon High 均取历史首轮。DeepSeek V4 Pro 在 Path A 只读复用 P81（含 P56 的 G010 Hard），Path B 单独运行 6 槽，启用思考，强度 high，两路并发，单槽 900 秒，无重试。P81 的留出表网络失败未并入本轮。

## 隔离修复通过数 / 有效首交数

NA 表示没有有效首交，超时和其他异常均不计入分母。样本有缺失时，各模型的分母与底稿构成可能不同。Path B 为已探索的留出样本，非盲测。

|路径与臂|OpenAI Astra High|OpenAI Luna High|Google Gemini Neon High|DeepSeek V4 Pro|
|---|---:|---:|---:|---:|
|Path A hard|0/5|0/5|0/5|0/3|
|Path A easy|5/5|2/5|5/5|0/3|
|Path B hard|0/3|0/3|0/3|NA|
|Path B easy|3/3|0/3|1/3|NA|

## Path A · 原有护栏移除

前四列模型结果为隔离判定，1 表示通过，0 表示未通过。末四列仅列 DeepSeek。

|底稿|臂|Astra|Luna|Gemini|DeepSeek|整簿观测|组外格|未改/目标|状态|
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|B7_038|hard|0|0|0|0|0|10|5/5|漏修|
|B7_038|easy|1|1|1|0|0|1|5/5|漏修|
|E06|hard|0|0|0|NA|NA|NA|NA/12|TimeoutError|
|E06|easy|1|0|1|0|0|2|12/12|漏修|
|E09|hard|0|0|0|NA|NA|NA|NA/5|TimeoutError|
|E09|easy|1|0|1|NA|NA|NA|NA/5|TimeoutError|
|E19|hard|0|0|0|0|0|0|5/5|漏修|
|E19|easy|1|0|1|NA|NA|NA|NA/5|TimeoutError|
|G010|hard|0|0|0|0|0|30|10/10|漏修|
|G010|easy|1|1|1|0|0|8|10/10|漏修|

## Path B · 原生未封顶

前四列模型结果为隔离判定，1 表示通过，0 表示未通过。末四列仅列 DeepSeek。

|底稿|臂|Astra|Luna|Gemini|DeepSeek|整簿观测|组外格|未改/目标|状态|
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|B4_003|hard|0|0|0|NA|NA|NA|NA/4|HTTP 402|
|B4_003|easy|1|0|0|NA|NA|NA|NA/4|HTTP 402|
|B4_011|hard|0|0|0|NA|NA|NA|NA/5|HTTP 402|
|B4_011|easy|1|0|0|NA|NA|NA|NA/5|HTTP 402|
|B6_004|hard|0|0|0|NA|NA|NA|NA/36|TimeoutError|
|B6_004|easy|1|0|1|NA|NA|NA|NA/36|TimeoutError|

## 干预输入与评分核查

Path B 没有首交文件，未执行首交锁定、双重算评分或干预输入核查。B4_003 的 3 个干预格与 B4_011 的 5 个干预格均无法判断是否改动。以下为有效首交的评分规则。隔离评分仅向金标移植目标公式，整簿观测保留全部组外改动并按情景设置输入。LibreOffice 7.3.7.2 禁用宏和外部更新，在独立可写副本上双强制重算。首交只读，评分前后均复核 SHA-256。

- B4_003 Easy NA，未取得首交
- B4_011 Easy NA，未取得首交
- B6_004 Easy NA，未取得首交
