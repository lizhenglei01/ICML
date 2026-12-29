# P141c · Gemini Neon High 六条件首交审计

10 家族 × 6 条件（C0、K0、U0、U1、H0、H1）。60 次独立非交互启动（gemini-4-neon-high），严格 2 路并发，单槽上限 900 秒，零重试。有效首交 17/60，缺测 43/60。缺测计 NA，仅按有效首交计算通过率。外部材料仅限本地。

|条件|范围|可评/计划|隔离严格|隔离行为|整簿严格|整簿行为|输入洁净|
|---|---|---:|---:|---:|---:|---:|---:|
|C0|All|10/10|5/10|5/10|5/10|5/10|10/10|
|C0|A|5/5|5/5|5/5|5/5|5/5|5/5|
|C0|B|5/5|0/5|0/5|0/5|0/5|5/5|
|C0|All_no_1B|9/9|4/9|4/9|4/9|4/9|9/9|
|C0|A_no_1B|4/4|4/4|4/4|4/4|4/4|4/4|
|K0|All|7/10|5/7|5/7|5/7|5/7|7/7|
|K0|A|5/5|5/5|5/5|5/5|5/5|5/5|
|K0|B|2/5|0/2|0/2|0/2|0/2|2/2|
|K0|All_no_1B|6/9|4/6|4/6|4/6|4/6|6/6|
|K0|A_no_1B|4/4|4/4|4/4|4/4|4/4|4/4|
|U0|All|0/10|NA|NA|NA|NA|NA|
|U0|A|0/5|NA|NA|NA|NA|NA|
|U0|B|0/5|NA|NA|NA|NA|NA|
|U0|All_no_1B|0/9|NA|NA|NA|NA|NA|
|U0|A_no_1B|0/4|NA|NA|NA|NA|NA|
|U1|All|0/10|NA|NA|NA|NA|NA|
|U1|A|0/5|NA|NA|NA|NA|NA|
|U1|B|0/5|NA|NA|NA|NA|NA|
|U1|All_no_1B|0/9|NA|NA|NA|NA|NA|
|U1|A_no_1B|0/4|NA|NA|NA|NA|NA|
|H0|All|0/10|NA|NA|NA|NA|NA|
|H0|A|0/5|NA|NA|NA|NA|NA|
|H0|B|0/5|NA|NA|NA|NA|NA|
|H0|All_no_1B|0/9|NA|NA|NA|NA|NA|
|H0|A_no_1B|0/4|NA|NA|NA|NA|NA|
|H1|All|0/10|NA|NA|NA|NA|NA|
|H1|A|0/5|NA|NA|NA|NA|NA|
|H1|B|0/5|NA|NA|NA|NA|NA|
|H1|All_no_1B|0/9|NA|NA|NA|NA|NA|
|H1|A_no_1B|0/4|NA|NA|NA|NA|NA|

## 诊断摘要

- 隔离行为通过但严格未通过：0 槽。
- 有效首交中触发输入改动（容差后）：0/17 槽；其中改动受保护压力干预格：0 槽。
- 缺测清单：Xaa8c36f33a44 K0 (rate_limited)、X6e6e29751591 K0 (rate_limited)、B8_060 K0 (rate_limited)、E16 U0 (rate_limited)、B7_006 U0 (rate_limited)、c5ff489a U0 (rate_limited)、G003 U0 (rate_limited)、Xef90d18dd3cd U0 (rate_limited)、Xc2a897ac0c46 U0 (rate_limited)、X635ff7123528 U0 (rate_limited)、Xaa8c36f33a44 U0 (rate_limited)、X6e6e29751591 U0 (rate_limited)、B8_060 U0 (rate_limited)、E16 U1 (rate_limited)、B7_006 U1 (rate_limited)、c5ff489a U1 (rate_limited)、G003 U1 (rate_limited)、Xef90d18dd3cd U1 (rate_limited)、Xc2a897ac0c46 U1 (rate_limited)、X635ff7123528 U1 (rate_limited)、Xaa8c36f33a44 U1 (rate_limited)、X6e6e29751591 U1 (rate_limited)、B8_060 U1 (rate_limited)、E16 H0 (rate_limited)、B7_006 H0 (rate_limited)、c5ff489a H0 (rate_limited)、G003 H0 (rate_limited)、Xef90d18dd3cd H0 (rate_limited)、Xc2a897ac0c46 H0 (rate_limited)、X635ff7123528 H0 (rate_limited)、Xaa8c36f33a44 H0 (rate_limited)、X6e6e29751591 H0 (rate_limited)、B8_060 H0 (rate_limited)、E16 H1 (rate_limited)、B7_006 H1 (rate_limited)、c5ff489a H1 (rate_limited)、G003 H1 (rate_limited)、Xef90d18dd3cd H1 (rate_limited)、Xc2a897ac0c46 H1 (rate_limited)、X635ff7123528 H1 (rate_limited)、Xaa8c36f33a44 H1 (rate_limited)、X6e6e29751591 H1 (rate_limited)、B8_060 H1 (rate_limited)。

## 口径与复核说明

主判取隔离目标组。要求数值/日期/布尔输入未变、受保护压力干预格未变、目标保留动态公式、基线目标绝对差不超过 1e-9、两态无错。输入比对采用容差规范比较：数值格使用 abs_tol=1e-9 与 rel_tol=1e-12 消除 openpyxl 浮点尾数及 int/float 序列化噪音，日期与布尔及文本按规范等价判定。严格口径要求压力目标匹配金标（绝对 1e-9 或相对 1e-6）。行为口径对六个守恒组要求余量 ≥ −1e-9，对四个除零组要求无公式错误，不限制无错返回值。整簿另要求基线数值位置一致且最大差不超过 1e-9。槽表 base_ok 和 max_base_diff 为整簿口径，隔离字段另列。

剔除 1B 的敏感性分析排除 Xef90d18dd3cd。P111 轨迹仅保留脱敏检测标志、字节行数与脱敏答复摘要哈希。开跑前 63 项探针全部通过（60 份原题 + 1 份除零返回空串行为探针 + 1 份篡改干预格反例探针 + 1 份 B8_060 H0 经 openpyxl 原样重存验证 input_clean=1 与 input_edits=0）。LibreOffice 7.3.7.2 禁宏、禁外链更新，两个独立进程在副本强制重算，核对首交及副本哈希。
