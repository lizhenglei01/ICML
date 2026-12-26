# Gemini V4.0 第一波

模型 `gemini-4-neon-high`。已记账并锁盘 104/104，未派发 0，重试 0。
旧熔断已归档，原 74 个锁文件哈希全部一致。续跑探针 B9_073_Recovered_C_r2 退出码 0，接口标记 verified，结束原因 stop。

## tierL2
锁盘 32/32。接口标记 verified  32 槽。
- Strict 31/32（96.9%）
- FloatTol 31/32（96.9%）
- C 的 Strict 为 8/8，FloatTol 为 8/8
- H 的 Strict 为 7/8，FloatTol 为 7/8
- K 的 Strict 为 8/8，FloatTol 为 8/8
- U 的 Strict 为 8/8，FloatTol 为 8/8

Strict 未通过槽位为 B5_001_H。

Strict 未落入目标区间 40%–65%，与历史参考值 91.7% 相差 +5.2 个百分点。

## context12
锁盘 72/72。接口标记 verified  72 槽。
- `G004_Placebo_C_r2` 退出码 3，原因 `quota_auth`。该槽已计费，不重试。
- `C018_Original_C_r2` 退出码 3，原因 `quota_auth`。该槽已计费，不重试。
- `G018_Original_C_r2` 退出码 -9，原因 `timeout`。该槽已计费，不重试。
- Strict 40/70（57.1%）
- FloatTol 40/70（57.1%）
- Original 的 Strict 为 12/23，FloatTol 为 12/23
- Placebo 的 Strict 为 4/23，FloatTol 为 4/23
- Recovered 的 Strict 为 24/24，FloatTol 为 24/24

Strict 未通过槽位为 B8_012_Original_C_r1、G018_Placebo_C_r1、G008_Placebo_C_r1、B4_006_Original_C_r1、C018_Placebo_C_r1、B4_006_Placebo_C_r1、B5_019_Placebo_C_r1、B9_073_Original_C_r1、B7_008_Placebo_C_r1、B8_012_Placebo_C_r1、G004_Original_C_r1、B5_029_Placebo_C_r1、B9_073_Placebo_C_r1、G008_Original_C_r1、G004_Placebo_C_r1、G008_Placebo_C_r2、G018_Placebo_C_r2、B4_006_Original_C_r2、B8_012_Original_C_r2、B7_008_Placebo_C_r2、C018_Placebo_C_r2、B5_029_Placebo_C_r2、B9_073_Original_C_r2、B4_006_Placebo_C_r2、B8_012_Placebo_C_r2、G008_Original_C_r2、G004_Original_C_r2、B5_019_Placebo_C_r2、G018_Original_C_r2、B9_073_Placebo_C_r2。

分母排除基础设施错误和执行失败，保留预算耗尽。历史值仅作描述性对照。

锁盘哈希与队列一致，账本偏差、离线重放新增调用、agy 无服务器残留均为 0。隐私模式扫描覆盖目录文件及工作簿解包内容，命中 0。公开发布与外部模型输入均保持 hold。
