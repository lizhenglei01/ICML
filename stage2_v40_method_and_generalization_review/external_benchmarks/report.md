# 外部迁移的统一重评

slots.csv 按锁保留，空白表示不可比。以下均按 AutoCleanDynamic-Full 计数。Official、历史严格轨和人工清洁轨各有独立口径。

|基准|接口|锁|可比|通过|通过率|
|---|---|---:|---:|---:|---:|
|SpreadsheetBench 2 Verified|Luna|60|60|18|30.0%|
|同上|DeepSeek Flash|60|54|43|79.6%|
|同上|Astra High|60|60|55|91.7%|
|同上|Gemini 空锁|2|0|0|不适用|
|Microsoft WTM-Bench|DeepSeek Flash|40|40|34|85.0%|
|同上|Astra High|40|40|30|75.0%|

SB2V 的 15 任务共享 3 张底表，WTM 的 10 参考簇各有四态。槽间相关，描述性比例不能推出跨总体排名。SB2V 的 Astra High 人工清洁轨为 56/60，零值分歧另减一槽。WTM 两家均因同一底表的截断偏差各减一槽。
