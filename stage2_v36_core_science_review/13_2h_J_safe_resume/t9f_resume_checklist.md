# T9F 负责人复核单

model_calls=0 · approved=false · public_release=hold · external_model_input=hold · auto_dispatch=false · approved_for_auto_run=false

本清单仅供人工审查。任一项未确认即保持停机。

- [ ] 核对冻结 112 槽版本 `059a584270563d4e125b8b3a5bf08b6b973612198d407263a84295680296ec1f`、F 清单 `3c666888e10e259e0d10470122a9da2ab9a2a1b6bf373b5873d451762739514e` 和原熔断文件 `fa0e61b662caaa88e30dcd3149e56be3eb1ef98632facc026f2fd4a0e80c1134`。保留原文件及所有锁。
- [ ] 复查 14 个 ID、started、首交锁、输入和提示哈希、双件、退出码及 gemini-4-neon-high 身份。核查熔断两事件及随后排空的 4 槽。6 槽均为 exit 3、quota error，HTTP 状态缺失，不推定 HTTP 429。
- [ ] 逐项核对 98 个候选仍无目录、启动、锁或并行任务，与 14 锁交集为空。按 ID 升序每行一个、末行带 LF、UTF-8 的 SHA-256 为 `e81f1f1dc666d95381a96f0dc7bd2e69fdaa4c0d2e7f7e99d6fdeaf24137e4e4`。发现新增记录、孤立 started 或版本变化即冻结并重新审计。
- [ ] 由负责人从管理记录确认账户、项目、模型权限、日余量、重置时间、每分钟请求与令牌限制、预算和其他占用。禁止探活。
- [ ] 留存负责人、时间、证据及单独授权范围。核对互斥、排空标志和人工复核门槛。不得手删熔断或绕过 --resume-after-review，本文不授权续跑。
- [ ] 如未来另获批准，仅限候选集，建议 1 路、30 秒冷却，最多 2 路、20–30 秒冷却。首个配额错误暂停补位，连续两错或身份异常立即熔断，在飞自然排空，逐锁复核，零重试。

## 原 14 锁一律不可重试

### 8 个已交付
- B7_016_A_B_C
- B7_016_B_Astar_K
- B7_026_A_B_K
- B7_026_B_Astar_U
- B7_038_A_B_U
- B7_038_B_Astar_H
- B8_003_A_B_H
- B8_007_A_Astar_C

### 6 个配额异常，保持封存
- B7_016_A_Astar_C
- B7_016_A_Astar_H
- B7_016_A_Astar_K
- B7_016_A_Astar_U
- B7_016_A_B_H
- B7_016_A_B_K
