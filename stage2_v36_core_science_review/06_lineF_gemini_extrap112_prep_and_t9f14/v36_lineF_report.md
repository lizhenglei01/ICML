# V3.6 F 线离线预注册与验收

截至 2026-12-25T07:22:20.736750+00:00，T9A2 锁盘 16/152。F 线尚未获批。model_calls=0，approved=false，public_release=hold，external_model_input=hold。

## 首槽对账

同一冻结槽 B4_007_B_Astar_C，T9A、T9A2 请求时间分别为 2026-12-25T06:35:46.944706+00:00、2026-12-25T06:40:57.573043+00:00。槽退出码均为 0，双件有效，输入、题面与交付指令三项一致。前两项核对原锁，指令由两次 started 共同绑定的清单及冻结题面复算。工作簿摘要相同，决策文件摘要不同。

旧 adapters_v34.identity() 漏读 agy 的 init.model，原始 stdout 未落盘，无法回补身份。T9A 为 null / unverified，触发一次技术熔断，永久独立归档。仅纳入修复后 T9A2 的 gemini-4-neon-high / verified，不混拼、不择优、不增样本。

原计划 152 + 112 + 39 = 303 唯一槽，另有归档实派 1 次，完成后预计 304 次。若另批 F 线且无其他重派，预计累计 416 次。528 是含历史样本的分析矩阵，B_crop 39 槽单列。

## 冻结与执行边界

仅按冻结 Plan B 排序切片，未读取 OpenAI 外推运行结果。5 族 14 目标，336/336 文件摘要、112/112 指令通过，GitHub MIT 112，其他受限来源 0。首波每态两槽，双布局各四槽，五族 2/2/2/1/1，余 104 槽互斥。分析计划另表预注册 Gemini 新五族 K−U，双侧最小 p=0.0625。

仅在 T9A2 完成 152 槽、队列空闲且独立获批后方可使用 T9F_gemini_neon_high_extrap112_live。默认单路，最多两路，冷却 30 秒，首波技术复核后再继续。连续两错或一次身份冲突、未验证即停，人工复核后方可续跑。原运行器未修改，离线通过 execute 传入冻结切片，通用 CLI 不自动执行分波和前置门禁。Mock 仅在临时目录关闭冷却。

## Mock 验收记录

{"conflict": {"dispatched": 1, "skipped": 0, "tripped": true}, "errors": {"dispatched": 2, "skipped": 0, "tripped": true}, "resume": {"dispatched": 0, "skipped": 112, "tripped": false}, "wave1_8": {"dispatched": 8, "skipped": 0, "tripped": false}, "wave2_104": {"dispatched": 104, "skipped": 0, "tripped": false}}
