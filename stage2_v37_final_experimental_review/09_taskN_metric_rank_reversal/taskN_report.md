# N 线｜评测指标与排序反转

纯离线。model_calls=0，approved=false，public_release=hold，external_model_input=hold。

## 原八族的差距与名次

Strict 共同可评槽中 G 比 O 净多通过 17 槽，C 贡献 2 槽，K、U、H 分别贡献 4、9、2 槽。仅看 C 会漏掉 88.24% 的逐槽净差。该比例不代表通过率或族等权差的降幅。双系统两种评分均无严格反转。

|评分|指标|G−O pp|相对 C 倍数|族等权差 pp|族等权倍数|族 p|
|---|---|---:|---:|---:|---:|---:|
|Strict|C|5.405|1.000|6.250|1.000|0.5|
|Strict|K|11.111|2.056|11.458|1.833|0.125|
|Strict|U|24.324|4.500|22.917|3.667|0.0625|
|Strict|H|5.556|1.028|6.250|1.000|0.5|
|Strict|PSR|30.556|5.653|31.250|5.000|0.0625|
|Strict|All4_Joint|38.889|7.194|42.708|6.833|0.015625|
|Strict|Overall_Mean|11.644|2.154|12.135|1.942|0.015625|
|FloatTol|C|5.405|1.000|6.250|1.000|0.5|
|FloatTol|K|11.111|2.056|11.458|1.833|0.125|
|FloatTol|U|24.324|4.500|22.917|3.667|0.0625|
|FloatTol|H|5.556|1.028|6.250|1.000|0.5|
|FloatTol|PSR|30.556|5.653|31.250|5.000|0.0625|
|FloatTol|All4_Joint|38.889|7.194|42.708|6.833|0.015625|
|FloatTol|Overall_Mean|11.644|2.154|12.135|1.942|0.015625|

## 边界与统计口径

O 为 gpt-6-luna medium [unverified]，G 为 gemini-4-neon-high [verified]。P02 对 T9A2 和 152 槽复评表，扣除 6 个基础设施异常，按指标在两系统共同键取样。matched4 另固定到四臂均可评的目标布局。Strict 与 FloatTol 1e-12 分别读取。规则取 T5、P0B 的 seed 0，rules 包含 B0–B6，B456 是嵌套子集。规则的 C、K、四态联合、全臂均值及 FloatTol 均 NA。各切面重叠，不累加。
Tier1 单列。Q08 与 T4 每家 64 槽，题面与输入摘要相符。T4 是 gemini-4-neon-medium [verified]，用 New_K4。Q08 和 T8B 为 O，strict_main 逐槽核对 New_K4。T8B 是另批，每协议仅 32 个 U/H 槽，Auto-KEEP 含自动补件。协议差和批次差无法分离。
布局用 G3 的 O 同题记录。full 保留 13 目标，空交计败。available 三布局同步删除相应空交槽，并删除依赖该槽的配对。complete 同步删除受影响的两个目标。历史池仅用 combined96 开发集，三系统各 32 槽，逐键核对输入及提示摘要，沿用历史 1e-10 StaticStrict+R_CF 评分，超时按冻结失败。仅 dev_03 记录 gpt-6-luna、deepseek-v4-pro、gemini-4-neon-medium，其余历史型号未知。C061 缺评排除。不跨批拼接或外推到独立合成集。
已按 T9F 实锁排除异常与未派槽，匹配新五族与合并池，规则追加 P02 拓展及 Line C。缺少容差复评时相应 FloatTol 为 NA。
排名按通过率降序，平局用平均名次。PSR 要求同目标同布局 U/H 双过，All4_Joint 要求 C/K/U/H 全过，Overall_Mean 按可评槽汇总。每个指标内部所有系统键相同。指标之间分母随所需臂变化。反转只计严格异号，平局变化另计。M≤2 或常值的相关性记 degenerate_small_M，不计算相关性 p。
固定种子 20261225，整族同步有放回抽 10000 次，重算槽或配对通过率，零分母抽样剔除并记录有效次数。第一名同时给含并列和独占概率。排序复现须所有成对关系含平局一致。反转概率为同一次抽样中跨指标严格异号频率。LOFO 逐族重算。族 p 是族内平均差等权、双侧穷举符号翻转，未校正多重比较。小样本仅作探索。倍数为绝对差之比，零基数记 NA。

## 全部切面

向量按系统列顺序。每个指标给出通过数向量和共同分母。反转总数按指标对与系统对计次。

|池|族数|系统|通过数 / n|严格反转总数|
|---|---:|---|---|---:|
|old8_Strict|8|O, G|C [30, 32]/37 · K [32, 36]/36 · U [28, 37]/37 · H [34, 36]/36 · PSR [25, 36]/36 · All4_Joint [17, 31]/36 · Overall_Mean [124, 141]/146|0|
|old8_matched4_Strict|8|O, G|C [29, 31]/36 · K [32, 36]/36 · U [27, 36]/36 · H [34, 36]/36 · PSR [25, 36]/36 · All4_Joint [17, 31]/36 · Overall_Mean [122, 139]/144|0|
|old8_rules_Strict|8|O, G, B0, B1, B2, B3, B4, B5, B6|U [28, 37, 0, 0, 2, 0, 0, 0, 0]/37 · H [34, 36, 26, 32, 10, 7, 36, 34, 23]/36 · PSR [25, 36, 0, 0, 2, 0, 0, 0, 0]/36|12|
|old8_B456_Strict|8|O, G, B4, B5, B6|U [28, 37, 0, 0, 0]/37 · H [34, 36, 36, 34, 23]/36 · PSR [25, 36, 0, 0, 0]/36|2|
|old8_FloatTol|8|O, G|C [30, 32]/37 · K [32, 36]/36 · U [28, 37]/37 · H [34, 36]/36 · PSR [25, 36]/36 · All4_Joint [17, 31]/36 · Overall_Mean [124, 141]/146|0|
|old8_matched4_FloatTol|8|O, G|C [29, 31]/36 · K [32, 36]/36 · U [27, 36]/36 · H [34, 36]/36 · PSR [25, 36]/36 · All4_Joint [17, 31]/36 · Overall_Mean [122, 139]/144|0|
|new5_Strict|5|O, G|C [18, 23]/25 · K [19, 23]/23 · U [17, 24]/24 · H [20, 22]/22 · PSR [14, 22]/22 · All4_Joint [11, 21]/22 · Overall_Mean [74, 92]/94|0|
|new5_matched4_Strict|5|O, G|C [17, 21]/22 · K [18, 22]/22 · U [16, 22]/22 · H [20, 22]/22 · PSR [14, 22]/22 · All4_Joint [11, 21]/22 · Overall_Mean [71, 87]/88|0|
|new5_rules_Strict|5|O, G, B0, B1, B2, B3, B4, B5, B6|U [17, 24, 0, 0, 0, 0, 0, 1, 1]/24 · H [20, 22, 14, 22, 4, 4, 22, 22, 19]/22 · PSR [14, 22, 0, 0, 0, 0, 0, 1, 1]/22|10|
|new5_B456_Strict|5|O, G, B4, B5, B6|U [17, 24, 0, 1, 1]/24 · H [20, 22, 22, 22, 19]/22 · PSR [14, 22, 0, 1, 1]/22|6|
|new5_FloatTol|5|O, G|C [21, 23]/25 · K [21, 23]/23 · U [20, 24]/24 · H [20, 22]/22 · PSR [16, 22]/22 · All4_Joint [13, 21]/22 · Overall_Mean [82, 92]/94|0|
|new5_matched4_FloatTol|5|O, G|C [19, 21]/22 · K [20, 22]/22 · U [18, 22]/22 · H [20, 22]/22 · PSR [16, 22]/22 · All4_Joint [13, 21]/22 · Overall_Mean [77, 87]/88|0|
|merged13_Strict|13|O, G|C [48, 55]/62 · K [51, 59]/59 · U [45, 61]/61 · H [54, 58]/58 · PSR [39, 58]/58 · All4_Joint [28, 52]/58 · Overall_Mean [198, 233]/240|0|
|merged13_matched4_Strict|13|O, G|C [46, 52]/58 · K [50, 58]/58 · U [43, 58]/58 · H [54, 58]/58 · PSR [39, 58]/58 · All4_Joint [28, 52]/58 · Overall_Mean [193, 226]/232|0|
|merged13_rules_Strict|13|O, G, B0, B1, B2, B3, B4, B5, B6|U [45, 61, 0, 0, 2, 0, 0, 1, 1]/61 · H [54, 58, 40, 54, 14, 11, 58, 56, 42]/58 · PSR [39, 58, 0, 0, 2, 0, 0, 1, 1]/58|20|
|merged13_B456_Strict|13|O, G, B4, B5, B6|U [45, 61, 0, 1, 1]/61 · H [54, 58, 58, 56, 42]/58 · PSR [39, 58, 0, 1, 1]/58|8|
|merged13_FloatTol|13|O, G|C [51, 55]/62 · K [53, 59]/59 · U [48, 61]/61 · H [54, 58]/58 · PSR [41, 58]/58 · All4_Joint [30, 52]/58 · Overall_Mean [206, 233]/240|0|
|merged13_matched4_FloatTol|13|O, G|C [48, 52]/58 · K [52, 58]/58 · U [45, 58]/58 · H [54, 58]/58 · PSR [41, 58]/58 · All4_Joint [30, 52]/58 · Overall_Mean [199, 226]/232|0|
|Tier1_four|8|Q08, T4|C [16, 16]/16 · K [16, 16]/16 · U [13, 16]/16 · H [10, 16]/16 · PSR [8, 16]/16 · All4_Joint [8, 16]/16 · Overall_Mean [55, 64]/64|0|
|Tier1_protocol|8|Q08, T4, T8B_Strict, T8B_Auto-KEEP|U [13, 16, 13, 9]/16 · H [10, 16, 10, 8]/16 · PSR [8, 16, 8, 4]/16|0|
|layout_full_Strict|5|B, B_crop, A*|K [11, 10, 13]/13 · U [10, 11, 9]/13 · H [13, 11, 13]/13 · PSR [10, 10, 9]/13|8|
|layout_available_Strict|5|B, B_crop, A*|K [10, 10, 12]/12 · U [9, 11, 9]/12 · H [12, 11, 12]/12 · PSR [9, 10, 9]/11|6|
|layout_complete_Strict|5|B, B_crop, A*|K [10, 9, 11]/11 · U [9, 10, 9]/11 · H [11, 10, 11]/11 · PSR [9, 10, 9]/11|8|
|layout_full_FloatTol|5|B, B_crop, A*|K [11, 10, 13]/13 · U [10, 11, 9]/13 · H [13, 11, 13]/13 · PSR [10, 10, 9]/13|8|
|layout_available_FloatTol|5|B, B_crop, A*|K [10, 10, 12]/12 · U [9, 11, 9]/12 · H [12, 11, 12]/12 · PSR [9, 10, 9]/11|6|
|layout_complete_FloatTol|5|B, B_crop, A*|K [10, 9, 11]/11 · U [9, 10, 9]/11 · H [11, 10, 11]/11 · PSR [9, 10, 9]/11|8|
|history_dev4|4|codex, deepseek, gemini|C [8, 8, 8]/8 · K [8, 8, 8]/8 · U [6, 8, 8]/8 · H [4, 2, 8]/8 · PSR [3, 2, 8]/8 · All4_Joint [3, 2, 8]/8 · Overall_Mean [26, 26, 32]/32|3|

## 指标对与稳定性

每行依次给严格反转、打破平局、产生平局的系统对数。LOFO 表示删除任一族后严格反转的系统对集合始终相同。完整排名向量、相关系数、逐系统对概率、逐族结果和效应量见配套 CSV 与 JSON。

|池|指标对|反转 / 破平 / 新平|抽样任一反转|LOFO|
|---|---|---:|---:|---|
|old8_Strict|C vs K|0 / 0 / 0|10.19%|稳定|
|old8_Strict|C vs U|0 / 0 / 0|10.19%|稳定|
|old8_Strict|C vs H|0 / 0 / 0|9.21%|稳定|
|old8_Strict|C vs PSR|0 / 0 / 0|10.19%|稳定|
|old8_Strict|C vs All4_Joint|0 / 0 / 0|10.19%|稳定|
|old8_Strict|C vs Overall_Mean|0 / 0 / 0|10.19%|稳定|
|old8_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|old8_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|old8_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|old8_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|C vs K|0 / 0 / 0|10.19%|稳定|
|old8_matched4_Strict|C vs U|0 / 0 / 0|10.19%|稳定|
|old8_matched4_Strict|C vs H|0 / 0 / 0|9.21%|稳定|
|old8_matched4_Strict|C vs PSR|0 / 0 / 0|10.19%|稳定|
|old8_matched4_Strict|C vs All4_Joint|0 / 0 / 0|10.19%|稳定|
|old8_matched4_Strict|C vs Overall_Mean|0 / 0 / 0|10.19%|稳定|
|old8_matched4_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_rules_Strict|U vs H|6 / 15 / 2|90.36%|变化|
|old8_rules_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_rules_Strict|H vs PSR|6 / 2 / 15|90.36%|变化|
|old8_B456_Strict|U vs H|1 / 3 / 2|90.36%|变化|
|old8_B456_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_B456_Strict|H vs PSR|1 / 2 / 3|90.36%|变化|
|old8_FloatTol|C vs K|0 / 0 / 0|10.19%|稳定|
|old8_FloatTol|C vs U|0 / 0 / 0|10.19%|稳定|
|old8_FloatTol|C vs H|0 / 0 / 0|9.21%|稳定|
|old8_FloatTol|C vs PSR|0 / 0 / 0|10.19%|稳定|
|old8_FloatTol|C vs All4_Joint|0 / 0 / 0|10.19%|稳定|
|old8_FloatTol|C vs Overall_Mean|0 / 0 / 0|10.19%|稳定|
|old8_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|C vs K|0 / 0 / 0|10.19%|稳定|
|old8_matched4_FloatTol|C vs U|0 / 0 / 0|10.19%|稳定|
|old8_matched4_FloatTol|C vs H|0 / 0 / 0|9.21%|稳定|
|old8_matched4_FloatTol|C vs PSR|0 / 0 / 0|10.19%|稳定|
|old8_matched4_FloatTol|C vs All4_Joint|0 / 0 / 0|10.19%|稳定|
|old8_matched4_FloatTol|C vs Overall_Mean|0 / 0 / 0|10.19%|稳定|
|old8_matched4_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|old8_matched4_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs K|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs U|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs H|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_Strict|C vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|new5_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|new5_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|new5_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs K|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs U|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|C vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_rules_Strict|U vs H|5 / 9 / 5|97.92%|变化|
|new5_rules_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_rules_Strict|H vs PSR|5 / 5 / 9|97.92%|变化|
|new5_B456_Strict|U vs H|3 / 1 / 3|97.92%|变化|
|new5_B456_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_B456_Strict|H vs PSR|3 / 3 / 1|97.92%|变化|
|new5_FloatTol|C vs K|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|C vs U|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|C vs H|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|C vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|C vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|C vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs K|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs U|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|C vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|new5_matched4_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|C vs K|0 / 0 / 0|1.37%|稳定|
|merged13_Strict|C vs U|0 / 0 / 0|1.37%|稳定|
|merged13_Strict|C vs H|0 / 0 / 0|1.34%|稳定|
|merged13_Strict|C vs PSR|0 / 0 / 0|1.37%|稳定|
|merged13_Strict|C vs All4_Joint|0 / 0 / 0|1.37%|稳定|
|merged13_Strict|C vs Overall_Mean|0 / 0 / 0|1.37%|稳定|
|merged13_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|C vs K|0 / 0 / 0|1.40%|稳定|
|merged13_matched4_Strict|C vs U|0 / 0 / 0|1.40%|稳定|
|merged13_matched4_Strict|C vs H|0 / 0 / 0|1.37%|稳定|
|merged13_matched4_Strict|C vs PSR|0 / 0 / 0|1.40%|稳定|
|merged13_matched4_Strict|C vs All4_Joint|0 / 0 / 0|1.40%|稳定|
|merged13_matched4_Strict|C vs Overall_Mean|0 / 0 / 0|1.40%|稳定|
|merged13_matched4_Strict|K vs U|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|K vs H|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|K vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|U vs H|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|H vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_Strict|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_rules_Strict|U vs H|10 / 7 / 2|99.77%|变化|
|merged13_rules_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_rules_Strict|H vs PSR|10 / 2 / 7|99.77%|变化|
|merged13_B456_Strict|U vs H|4 / 1 / 1|99.77%|变化|
|merged13_B456_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_B456_Strict|H vs PSR|4 / 1 / 1|99.77%|变化|
|merged13_FloatTol|C vs K|0 / 0 / 0|2.04%|稳定|
|merged13_FloatTol|C vs U|0 / 0 / 0|2.04%|稳定|
|merged13_FloatTol|C vs H|0 / 0 / 0|2.01%|稳定|
|merged13_FloatTol|C vs PSR|0 / 0 / 0|2.04%|稳定|
|merged13_FloatTol|C vs All4_Joint|0 / 0 / 0|2.04%|稳定|
|merged13_FloatTol|C vs Overall_Mean|0 / 0 / 0|2.04%|稳定|
|merged13_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|C vs K|0 / 0 / 0|2.04%|稳定|
|merged13_matched4_FloatTol|C vs U|0 / 0 / 0|2.04%|稳定|
|merged13_matched4_FloatTol|C vs H|0 / 0 / 0|2.01%|稳定|
|merged13_matched4_FloatTol|C vs PSR|0 / 0 / 0|2.04%|稳定|
|merged13_matched4_FloatTol|C vs All4_Joint|0 / 0 / 0|2.04%|稳定|
|merged13_matched4_FloatTol|C vs Overall_Mean|0 / 0 / 0|2.04%|稳定|
|merged13_matched4_FloatTol|K vs U|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|K vs H|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|K vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|K vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|K vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|U vs H|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|H vs PSR|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|merged13_matched4_FloatTol|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|Tier1_four|C vs K|0 / 0 / 0|0.00%|稳定|
|Tier1_four|C vs U|0 / 1 / 0|0.00%|稳定|
|Tier1_four|C vs H|0 / 1 / 0|0.00%|稳定|
|Tier1_four|C vs PSR|0 / 1 / 0|0.00%|稳定|
|Tier1_four|C vs All4_Joint|0 / 1 / 0|0.00%|稳定|
|Tier1_four|C vs Overall_Mean|0 / 1 / 0|0.00%|稳定|
|Tier1_four|K vs U|0 / 1 / 0|0.00%|稳定|
|Tier1_four|K vs H|0 / 1 / 0|0.00%|稳定|
|Tier1_four|K vs PSR|0 / 1 / 0|0.00%|稳定|
|Tier1_four|K vs All4_Joint|0 / 1 / 0|0.00%|稳定|
|Tier1_four|K vs Overall_Mean|0 / 1 / 0|0.00%|稳定|
|Tier1_four|U vs H|0 / 0 / 0|0.00%|稳定|
|Tier1_four|U vs PSR|0 / 0 / 0|0.00%|稳定|
|Tier1_four|U vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|Tier1_four|U vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|Tier1_four|H vs PSR|0 / 0 / 0|0.00%|稳定|
|Tier1_four|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|Tier1_four|H vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|Tier1_four|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|Tier1_four|PSR vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|Tier1_four|All4_Joint vs Overall_Mean|0 / 0 / 0|0.00%|稳定|
|Tier1_protocol|U vs H|0 / 0 / 0|32.00%|稳定|
|Tier1_protocol|U vs PSR|0 / 0 / 0|7.17%|稳定|
|Tier1_protocol|H vs PSR|0 / 0 / 0|19.30%|稳定|
|layout_full_Strict|K vs U|3 / 0 / 0|94.18%|变化|
|layout_full_Strict|K vs H|0 / 0 / 1|12.35%|稳定|
|layout_full_Strict|K vs PSR|2 / 0 / 1|86.96%|变化|
|layout_full_Strict|U vs H|2 / 0 / 1|92.15%|变化|
|layout_full_Strict|U vs PSR|0 / 0 / 1|11.52%|稳定|
|layout_full_Strict|H vs PSR|1 / 1 / 1|72.13%|变化|
|layout_available_Strict|K vs U|1 / 1 / 1|94.18%|变化|
|layout_available_Strict|K vs H|0 / 1 / 1|11.15%|稳定|
|layout_available_Strict|K vs PSR|1 / 1 / 1|77.99%|变化|
|layout_available_Strict|U vs H|2 / 0 / 0|67.39%|变化|
|layout_available_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|layout_available_Strict|H vs PSR|2 / 0 / 0|67.39%|变化|
|layout_complete_Strict|K vs U|2 / 0 / 1|84.73%|变化|
|layout_complete_Strict|K vs H|0 / 0 / 1|6.62%|稳定|
|layout_complete_Strict|K vs PSR|2 / 0 / 1|84.73%|变化|
|layout_complete_Strict|U vs H|2 / 0 / 0|67.39%|变化|
|layout_complete_Strict|U vs PSR|0 / 0 / 0|0.00%|稳定|
|layout_complete_Strict|H vs PSR|2 / 0 / 0|67.39%|变化|
|layout_full_FloatTol|K vs U|3 / 0 / 0|94.18%|变化|
|layout_full_FloatTol|K vs H|0 / 0 / 1|12.35%|稳定|
|layout_full_FloatTol|K vs PSR|2 / 0 / 1|86.96%|变化|
|layout_full_FloatTol|U vs H|2 / 0 / 1|92.15%|变化|
|layout_full_FloatTol|U vs PSR|0 / 0 / 1|11.52%|稳定|
|layout_full_FloatTol|H vs PSR|1 / 1 / 1|72.13%|变化|
|layout_available_FloatTol|K vs U|1 / 1 / 1|94.18%|变化|
|layout_available_FloatTol|K vs H|0 / 1 / 1|11.15%|稳定|
|layout_available_FloatTol|K vs PSR|1 / 1 / 1|77.99%|变化|
|layout_available_FloatTol|U vs H|2 / 0 / 0|67.39%|变化|
|layout_available_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|layout_available_FloatTol|H vs PSR|2 / 0 / 0|67.39%|变化|
|layout_complete_FloatTol|K vs U|2 / 0 / 1|84.73%|变化|
|layout_complete_FloatTol|K vs H|0 / 0 / 1|6.62%|稳定|
|layout_complete_FloatTol|K vs PSR|2 / 0 / 1|84.73%|变化|
|layout_complete_FloatTol|U vs H|2 / 0 / 0|67.39%|变化|
|layout_complete_FloatTol|U vs PSR|0 / 0 / 0|0.00%|稳定|
|layout_complete_FloatTol|H vs PSR|2 / 0 / 0|67.39%|变化|
|history_dev4|C vs K|0 / 0 / 0|0.00%|稳定|
|history_dev4|C vs U|0 / 2 / 0|0.00%|稳定|
|history_dev4|C vs H|0 / 3 / 0|0.00%|稳定|
|history_dev4|C vs PSR|0 / 3 / 0|0.00%|稳定|
|history_dev4|C vs All4_Joint|0 / 3 / 0|0.00%|稳定|
|history_dev4|C vs Overall_Mean|0 / 2 / 0|0.00%|稳定|
|history_dev4|K vs U|0 / 2 / 0|0.00%|稳定|
|history_dev4|K vs H|0 / 3 / 0|0.00%|稳定|
|history_dev4|K vs PSR|0 / 3 / 0|0.00%|稳定|
|history_dev4|K vs All4_Joint|0 / 3 / 0|0.00%|稳定|
|history_dev4|K vs Overall_Mean|0 / 2 / 0|0.00%|稳定|
|history_dev4|U vs H|1 / 1 / 0|87.94%|稳定|
|history_dev4|U vs PSR|1 / 1 / 0|62.55%|变化|
|history_dev4|U vs All4_Joint|1 / 1 / 0|62.55%|变化|
|history_dev4|U vs Overall_Mean|0 / 1 / 1|30.76%|变化|
|history_dev4|H vs PSR|0 / 0 / 0|0.00%|稳定|
|history_dev4|H vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|history_dev4|H vs Overall_Mean|0 / 0 / 1|30.33%|变化|
|history_dev4|PSR vs All4_Joint|0 / 0 / 0|0.00%|稳定|
|history_dev4|PSR vs Overall_Mean|0 / 0 / 1|11.03%|稳定|
|history_dev4|All4_Joint vs Overall_Mean|0 / 0 / 1|11.03%|稳定|
