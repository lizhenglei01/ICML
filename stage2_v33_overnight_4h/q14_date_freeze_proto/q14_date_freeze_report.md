# Q14 日期冻结开发回放

**dev_replay_v33_date_freeze** 使用已见样本。历史 v328_prep 盲测中 Q01 有 6/18、Q12 有 8/18 失败归入 unsafe/volatile，合计 14/36（38.9%）。这 14 家历史 normalize 为 0/14。本轮数据单独统计，不更新历史结果，也不作未见仓库泛化估计。

## 回放结果

分层 | 家数 | normalize 通过 | 进入 M2+ | 成题
---|---:|---:|---:|---:
全体 | 14 | 1 | 1 | 0
大表 ≥80,000 字节 | 9 | 1 | 1 | 0
小表 <80,000 字节 | 5 | 0 | 0 | 0

失败分布为 normalize / unsafe/volatile × 13，build / no eligible candidate × 1。

## 函数与公式对象分布

按 openpyxl 展开共享公式后逐格计函数调用，含数组公式正文，忽略引号内文本。数组与模拟运算表按公式对象计，超链接关系与 HYPERLINK 函数分列。首次命中按历史门卫遍历顺序记录，其他命中可重叠。

族 | 字节 | 函数调用 | 数组 | 模拟运算表 | 超链接关系 | 首次命中 | 本轮结果
---|---:|---|---:|---:|---:|---|---
G005 | 265010 | HYPERLINK × 5 | 52 | 1 | 0 | HYPERLINK | normalize unsafe/volatile
G009 | 85063 | — | 0 | 3 | 0 | DataTableFormula | normalize unsafe/volatile
G014 | 792115 | OFFSET × 6 | 28 | 0 | 0 | ArrayFormula | normalize unsafe/volatile
G016 | 32417 | INDIRECT × 16 | 16 | 0 | 0 | ArrayFormula | normalize unsafe/volatile
G019 | 43637 | — | 1 | 0 | 0 | ArrayFormula | normalize unsafe/volatile
G020 | 172312 | TODAY × 72 | 0 | 0 | 0 | TODAY | build no eligible candidate
B4_001 | 317319 | — | 6 | 2 | 11 | DataTableFormula | normalize unsafe/volatile
B4_003 | 184408 | — | 16 | 0 | 7 | ArrayFormula | normalize unsafe/volatile
B4_004 | 147258 | TODAY × 1 | 60 | 0 | 0 | TODAY | normalize unsafe/volatile
B4_005 | 227893 | INDIRECT × 112, OFFSET × 48 | 10 | 6 | 0 | DataTableFormula | normalize unsafe/volatile
B4_013 | 477112 | — | 1606 | 0 | 0 | ArrayFormula | normalize unsafe/volatile
B4_016 | 33136 | — | 0 | 2 | 0 | DataTableFormula | normalize unsafe/volatile
B4_024 | 41938 | — | 25 | 0 | 0 | ArrayFormula | normalize unsafe/volatile
B4_025 | 17205 | — | 29 | 0 | 0 | ArrayFormula | normalize unsafe/volatile

11 家含数组公式（1,849 个），5 家含模拟运算表公式（14 个），并集 13 家。历史首次拦截为数组 7 家、模拟运算表 4 家、TODAY 2 家、HYPERLINK 1 家。INDIRECT 2 家 128 次，OFFSET 2 家 54 次，HYPERLINK 1 家 5 次，TODAY 2 家 73 次。NOW、RAND 系列、CELL、INFO、WEBSERVICE、RTD、外部工作簿引用均为 0。两家合计 18 条普通网页超链接关系由历史预处理移除。

8 家只检出特殊公式对象，4 家同时含危险函数，B4_004 同时含 TODAY 和数组公式。G020 是唯一仅含日期触发的候选，8 处共享或独立公式源对应展开后的 72 次 TODAY。B4_004 替换 1 处后仍被数组门禁拦截，未送入 LO。G020 原始与冻结后基线错误均为 0，两次独立重算漂移 0。严格候选数为 0，终端回退后仍无候选，尝试 0 次，另记录 13 个 H 告警。后续宜先独立评估数组公式读写和依赖保真性。

## 验证边界

零参数 TODAY 和 NOW 统一改为 DATE(2025,1,1)，因此丢弃真实时刻和日内时间。保留字符串、引用名称和共享公式结构。v328 包检查先行，危险调用包括所有 OFFSET 均拒绝。只有通过其余规范化检查的日期工作簿才进行原日期对照与冻结后两次独立 LO 重算，比较单元格值、类型与错误码。

合成 6/6。TODAY、NOW 均成题，分别 10 情景最大误差 0，新增错误与重算漂移均为 0。RAND、INDIRECT、OFFSET 均拒绝。公式中的字符串字面量原样保留，历史正则仍会保守拒绝该公式。

历史规范化开发输入的构题器回归 4/4，四本规范化哈希与 32 个槽位记录逐项相同，每族 10 情景最大误差 0。**严格入口仅 3/4**。dev_04 含 18 个旧引擎特许的有界 OFFSET，严格入口拒绝。其构题器对照单独使用哈希核验后的历史规范化输入，不计作严格入口成功。

LibreOffice 7.3.7.2，独立 out/.lo.lock，seed 731，budget 8，单族上限 600 秒，每本启动前检查 Unix 1798139460。离线运行，model_calls = 0，public_release = hold，external_model_input = hold。

依次执行 python3 -B scan.py、python3 -B run.py、python3 -B summarize.py 重建证据。python3 -B test_q14_date_freeze.py 可从任意目录使用脚本路径验证已存证据与词法规则。
