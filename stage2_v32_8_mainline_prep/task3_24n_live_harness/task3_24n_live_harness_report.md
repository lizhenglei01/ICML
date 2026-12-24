# V3.2.8 Task 3 冷启动评测流水线

本次仅用 C061 冻结的 8 份输入和提示，在本机生成三组模拟交件。真实模型调用为 0。结果只验证流水线，不代表三个模型的能力。

| 模拟系统 | 严格主分 | 另存敏感性 | K4 | K6 | 严格 PSR | 敏感性 PSR |
|---|---:|---:|---:|---:|---:|---:|
| mock_gemini | 8/8 | 8/8 | 8/8 | 8/8 | 2/2 | 2/2 |
| mock_openai | 6/8 | 7/8 | 6/8 | 6/8 | 0/2 | 1/2 |
| mock_deepseek | 6/8 | 6/8 | 6/8 | 6/8 | 0/2 | 0/2 |

20 份 gold 交件全部通过。OpenAI 模拟组的 A*-H 实质错改未获分。B-H 经 openpyxl 无编辑另存后没有自然尾差，故在零值数值格注入 5e-17，标记为 synthetic_tail。仅该离线对照的无编辑基准同步注入同一尾差，严格列仍判失败。正式评分按 Track C 要求核对 H 决策、变更集合、无编辑另存结果、逐格绝对差不超过 1e-10 及数值复位后完整性。DeepSeek 模拟组 B-H 为 turn_limit 缺交，A*-U 为错式，两项均计零。

## 复跑

在本目录执行以下命令。第一条完成派发、评分和出表，第二条只重算评分，第三条为独立验收。

```sh
python3 -B run_24n_coldstart_eval.py --manifest frozen_families_manifest.json --mode dryrun --concurrency 9
python3 -B grade_and_report_24n.py --manifest frozen_families_manifest.json --mode dryrun
python3 -B test_task3_24n_harness.py
```

清单的 families 数组每族一条，package 为相对清单的 V3.2.6 成题 JSON 路径，sha256 为该文件摘要。相邻 anonymous_inputs 目录按 items 的 id 提供 input.xlsx 和 prompt.txt。仅接收通过 joint 的完整双布局族，校验题包、工作簿和提示摘要，按清单顺序生成匿名族号。每族需具备两条驱动、四条参考扰动及跨布局映射。

live 入口要求显式传入 --confirm-live-approval 指定审批 JSON，approved 必须为布尔真，manifest_sha256 必须匹配清单原始字节，slots 必须等于 24N，models 必须与脚本的三模型映射相同。未提供和不匹配均拒绝。此检查用于防误触，审批文件真实性由调用方管理。未生成审批文件，未验证真实服务连通性。

复用历史隔离适配器，OpenAI 使用 codex 和 gpt-6-luna medium，DeepSeek 使用 HTTPS 和 deepseek-v4-pro，Gemini 使用 agy -p 和 gemini-4-neon-medium，沿用受限的密钥环代理。工具在 bwrap 内执行。每家最多 3 路，总计最多 9 路，适配器时限 900 秒。首交前独占创建槽目录，中断且缺锁时停止待查，缺交也封存，不按得分重试。复跑检查首交摘要，完整报告及代码摘要一致时复用结果。

## 复算与交付边界

严格主分调用历史评分器的 StaticStrict + R_CF，绝对容差 1e-10。参考来自同布局 H、冻结驱动和下游映射。K4、K6 复用已核验摘要的 V3.2.1 选择器。LibreOffice 7.3.7.2 通过 V3.2.6 judge 的已加锁入口调用，未嵌套加锁。指定的临时脚本缺失，取本地 V3.2.1 独立复核压缩包中的原版 main24n.py，其 SHA-256 与 V3.2.3 锁定值一致。

第二次运行跳过 24/24，首交汇总 SHA-256 两次均为 `57b5af9d3476f3a49828e8143765e5351dc50459a6b4595f17da8476c9f2f0e4`。四列分别调用 main24n.summary，独立打乱清单与评分行后全量统计一致。

公开结果位于 dryrun_c061_24slots 下的 deidentified_24n_slots.jsonl、main24n_summary.csv 及 stats.json。仅发布匿名记录和统计。private 中的首交原件、输入定位清单和审批材料留在本地。

独立自测退出码 0。四列各用 5 组随机种子重排，20/20 一致。自测还在临时目录重新派发 24 个 mock 槽，确认复跑零重交、篡改能被拒绝。公开结果扫描未发现凭据、宿主路径、原族号或所查公司真名。
