# Task A 三家系统开发先导与统一重判

冻结名册 `d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269`。本报告纳入 48 个真机首交槽和 108 个传统算法槽。Gemini 在隔离环境的合成探针中报告鉴权失败，未收到可验证的模型版本，正式调用为零。结果仅描述三个开发族，不外推到留出企业。

两家主评均通过 19/24，配对表现有差异。OpenAI 的 U 通过 4/6，H 通过 3/6，PSR 为 2/6。DeepSeek 的 U 通过 6/6，H 通过 1/6，PSR 为 1/6。DeepSeek 的 5 个未通过槽均为健康表未交件，其中 4 个达到交互上限，1 个超时，不能视作健康表误改。传统算法合计通过 46/108，包含 B0 的五组重复种子，题型仅 U/H，总通过率与真机全题型不能直接比较。


## 冻结与考场

原版 gate24、check_xml 及 guard 均通过。55 个清单对象逐一匹配，6 组 K/U 工作簿逐字节相同，K 只多坐标行，U/H 题面相同。XML 结构匹配 6/6，单一签名定位 0/6，健康表报警 0/6。公开输入扫描未命中公司名或凭据。guard 实际脚本同时读取运行器与构建器两个位置。

每份 H/U 从不可变输入生成基线和两个驱动各 ±1 的独立工作簿，使用共享排他锁批量执行 LibreOffice 7.3.7.2。按冻结映射核验驱动、重置、目标和全部声明下游，字符串逐字匹配，数值绝对容差 1e-10。健康与错表各 15/15 配对一致。dev_01、dev_02 均在 5 个情景有共同偏差，dev_04 的冻结常数仅在 4 个扰动情景暴露。原始值见 paired_healthy_check.csv、paired_fault_check.csv。

三家均以只读 workbook.xlsx、prompt.txt 和独立 /work 目录为边界，要求 output.xlsx、decision.json，单槽 900 秒。沙箱不挂载宿主项目、其他槽或历史运行，禁用沙箱内的 LibreOffice。离线 24 槽模拟和续跑全过，中断槽禁止自动重试。只比较端到端智能体系统，工具和上下文差异见 systems.json。

|系统|版本和档位|交互和工具|并发|
|---|---|---|---:|
|OpenAI|codex 0.179.0，gpt-6-luna medium|单轮 CLI，内部请求数未设上限，观测上下文窗口 258400，workspace-write 命令行与 Python，可用 rg|5|
|DeepSeek|HTTPS chat/completions，deepseek-v4-pro，默认推理|至多 24 次请求，隔离 Python 函数，断网，单次 30 秒，输出截取 12000 字节|4|
|Gemini|agy 1.6.3，指定 gemini-4-neon-medium，medium|单轮 -p，accept-edits，未通过隔离鉴权|0|

DeepSeek 鉴权接口列出 deepseek-flash 和 deepseek-v4-pro，采用后者，合成请求核实模型 ID。OpenAI 按会话内不同 response_id 统计可确认响应，不含不可见的底层重试。DeepSeek 记录客户端请求次数。费用无可确认账单，空值不代表免费。工具调用、模型用量和首交哈希见 deidentified_live_slots.jsonl。

## 统一主评

主评使用 StaticStrict+R_CF，每条动态分支预算 4 次，静态失败可提前停止。Dual_CF 独立列示，未覆盖主评。主表为绝对容差 1e-10 的交付通过率，须同时满足决策和工作簿门槛。PSR 在同一系统、族、版本、种子内对 U 与 H 取交集。B0 汇总 5 个种子，其余无重复试验。G 只有 U/H，空缺不计零。

|系统|版本|C|K|U|H|C−U|K−U|交互|双过/仅U/仅H/均败|PSR|U定位|
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| B0_Random | B | — | — | 0.000 | 0.733 | — | — | — | 0/0/11/4 | 0.000 | 0.000 |
| B0_Random | Astar | — | — | 0.000 | 0.600 | — | — | — | 0/0/9/6 | 0.000 | 0.000 |
| B1_NeighborCopy | B | — | — | 0.000 | 1.000 | — | — | — | 0/0/3/0 | 0.000 | 0.000 |
| B1_NeighborCopy | Astar | — | — | 0.000 | 1.000 | — | — | — | 0/0/3/0 | 0.000 | 0.000 |
| B2_FormulaConsensus | B | — | — | 0.333 | 0.000 | — | — | — | 0/1/0/2 | 0.000 | 0.333 |
| B2_FormulaConsensus | Astar | — | — | 0.667 | 0.333 | — | — | — | 1/1/0/1 | 0.333 | 0.667 |
| B3_ExceLintStyle | B | — | — | 0.333 | 0.000 | — | — | — | 0/1/0/2 | 0.000 | 0.333 |
| B3_ExceLintStyle | Astar | — | — | 0.667 | 0.333 | — | — | — | 1/1/0/1 | 0.333 | 0.667 |
| B4_PromptScopedRule | B | — | — | 1.000 | 1.000 | — | — | — | 3/0/0/0 | 1.000 | 1.000 |
| B4_PromptScopedRule | Astar | — | — | 1.000 | 1.000 | — | — | — | 3/0/0/0 | 1.000 | 1.000 |
| codex | B | 1.000 | 1.000 | 0.333 | 0.667 | 0.667 | 0.667 | 0.667 | 1/0/1/1 | 0.333 | 0.333 |
| codex | Astar | 1.000 | 1.000 | 1.000 | 0.333 | 0.000 | 0.000 | 0.667 | 1/2/0/0 | 0.333 | 1.000 |
| deepseek | B | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0/3/0/0 | 0.000 | 1.000 |
| deepseek | Astar | 1.000 | 1.000 | 1.000 | 0.333 | 0.000 | 0.000 | 0.000 | 1/2/0/0 | 0.333 | 1.000 |

交互为 B 的 K−U 减去 A* 的 K−U。comparison.csv 与 comparison.json 同时提供 exact 和 tol_1e-10、四个评分层次、H 行为和配对计数。

## 逐系统核对

|系统|槽数|exact 主评通过|容差主评通过|容差 Dual 通过|API 请求或响应|工具调用|
|---|---:|---:|---:|---:|---:|---:|
| B0_Random | 60 | 20 | 20 | 20 | — | — |
| B1_NeighborCopy | 12 | 6 | 6 | 6 | — | — |
| B2_FormulaConsensus | 12 | 4 | 4 | 4 | — | — |
| B3_ExceLintStyle | 12 | 4 | 4 | 4 | — | — |
| B4_PromptScopedRule | 12 | 12 | 12 | 12 | — | — |
| codex | 24 | 19 | 19 | 19 | 117 | 92 |
| deepseek | 24 | 19 | 19 | 19 | 380 | 363 |

- B0_Random 的失败分类为 {'missed_bug': 15, 'healthy_false_edit': 10, 'collateral_damage': 15}。H 分类为 {'content_edit': 10, 'identical': 20}。
- B1_NeighborCopy 的失败分类为 {'missed_bug': 6}。H 分类为 {'identical': 6}。
- B2_FormulaConsensus 的失败分类为 {'healthy_false_edit': 5, 'collateral_damage': 3}。H 分类为 {'content_edit': 5, 'identical': 1}。
- B3_ExceLintStyle 的失败分类为 {'healthy_false_edit': 5, 'collateral_damage': 3}。H 分类为 {'content_edit': 5, 'identical': 1}。
- B4_PromptScopedRule 的失败分类为 无。H 分类为 {'identical': 6}。
- codex 的失败分类为 {'model_incorrect_decision': 1, 'model_healthy_false_edit': 2, 'no_delivery': 1, 'model_missed_bug': 1}。H 分类为 {'harmless_repack': 4, 'content_edit': 2}。
- deepseek 的失败分类为 {'turn_limit': 4, 'harness_or_env_error': 1}。H 分类为 {'missing': 5, 'identical': 1}。

108 份 G 首交均核验原始输出和决策哈希，无需复现。旧 delivery_business 与新版容差主评有 0 处不同。B3 是 ExceLint 风格启发式复现。所有人工复核均为 pending。

unified_slots.csv 和 unified_slots.json 列出旧分、新分、探针、非目标改动和失败机制。content_edit 表示值、公式或批注作者发生变化，harmless_repack 表示字节变化但规范化后完整保留，missing 表示未交工作簿。环境异常单列。仅对外使用去标识导出，内部评分记录与原始会话含宿主路径或运行元数据。

codex 实际回传型号为 ['gpt-6-luna']。累计已知用量为 {'input_tokens': 1815334, 'cached_input_tokens': 1621386, 'cache_write_input_tokens': 0, 'output_tokens': 14089, 'reasoning_output_tokens': 362}。交互触顶 0 槽，其中双文件齐备 0 槽，主评通过 0 槽。其他适配器异常为 无。

deepseek 实际回传型号为 ['deepseek-v4-pro']。累计已知用量为 {'prompt_tokens': 11077272, 'completion_tokens': 462994, 'total_tokens': 11540266}。交互触顶 7 槽，其中双文件齐备 3 槽，主评通过 3 槽。其他适配器异常为 {'TimeoutError': 1}。

每槽只启动一次，截止时保留文件进入评分。adapter_error 表示会话停止原因，grader_failure 表示评分器原始判定，failure 对主评未通过的槽区分交互上限、环境异常与答题错误。异常请求缺少的用量不作估算。

独立自测退出码为 0，复核全部首交哈希、公开导出、凭据、并发与 112 行配对统计。

## Gemini 隔离鉴权复核

宿主机 `agy login --status` 退出码为 0，连接跟踪确认访问会话总线。仅在独立子进程中将 D-Bus 地址改为不存在的套接字，退出码即变为 1，日志明确显示系统密钥环读取失败，回退到文件也没有找到可用登录态。未改动宿主登录配置。

```text
Failed to load stored token from keyring, falling back to file: dial unix /nonexistent/icml-no-bus: connect: no such file or directory
Error: not signed in; run 'agy login' to sign in
```

在独立空工作目录放置合成工作簿和测试提示，使用外层 bwrap 和嵌入式服务。原挂载以及额外只读挂载 `oauth_creds.json`、`google_accounts.json`、`antigravity-cli/settings.json` 两种情况下，登录状态检查都返回上述未登录错误。四次非题面探针分别使用原挂载、补挂后 accept-edits、补挂后 auto、补挂后 accept-edits 加内置 --sandbox。四次均在工具执行前等待交互登录并超时。以下为首个探针的 stderr，登录网址及授权提示中的敏感字段已遮蔽，各次记录见 agy_diagnostics.json。

```text
Authentication required. Please visit the URL to log in:
  [hidden]

Waiting for authentication (timeout 60s)...
Or, paste the authorization [hidden] here and press Enter:
Error: authentication timed out.
error: authentication failed or timed out
```

同一隔离配置的本地进程无法看到外部模拟私有答案、历史记录或宿主项目目录。合成模型会话未完成，无法核验实际型号及模型端隔离，两项开跑条件均未同时满足。未共享宿主 D-Bus、历史服务或密钥环，未使用跳过工具权限的选项。Gemini 正式槽 0/24，无成绩，原 48 槽与 108 份传统结果保持不变。
