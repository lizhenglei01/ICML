# Task A 三家系统开发先导与统一重判

冻结名册 `d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269`。本报告纳入 72 个真机首交槽和 108 个传统算法槽。Gemini 通过空目录连通和隔离探针，受限 D-Bus 代理只放行密钥服务。原 156 份首交与补跑前的哈希一致。结果仅描述三个开发族，不外推到留出企业。

Gemini 主评通过 24/24，U/H 双过 6/6。OpenAI 和 DeepSeek 各通过 19/24，双过分别为 2/6 和 1/6。DeepSeek 的 5 个未通过槽均为健康表未交件，其中 4 个达到交互上限，1 个超时。传统算法只有 U/H，不能与全题型总通过率直接比较。

Gemini 的 18 个 C、K、U 槽均只改目标格，6 个 H 槽与输入逐字节一致。两种数值口径下均未观察到失败。B 与 A* 的 C−U、K−U 及交互均为 0。各臂都达到满分，这个小样本无法区分提示增益。

## 冻结与考场

原版 gate24、check_xml 及 guard 均通过。55 个清单对象逐一匹配，6 组 K/U 工作簿逐字节相同，K 只多坐标行，U/H 题面相同。XML 结构匹配 6/6，单一签名定位 0/6，健康表报警 0/6。公开输入扫描未命中公司名或凭据。guard 实际脚本同时读取运行器与构建器两个位置。

每份 H/U 从不可变输入生成基线和两个驱动各 ±1 的独立工作簿，使用共享排他锁批量执行 LibreOffice 7.3.7.2。按冻结映射核验驱动、重置、目标和全部声明下游，字符串逐字匹配，数值绝对容差 1e-10。健康与错表各 15/15 配对一致。dev_01、dev_02 均在 5 个情景有共同偏差，dev_04 的冻结常数仅在 4 个扰动情景暴露。原始值见 paired_healthy_check.csv、paired_fault_check.csv。

三家均以只读 workbook.xlsx、prompt.txt 和独立 /work 目录为边界，要求 output.xlsx、decision.json，单槽 900 秒。沙箱不挂载宿主项目、其他槽或历史运行，禁用沙箱内的 LibreOffice。离线 24 槽模拟和续跑全过，中断槽禁止自动重试。只比较端到端智能体系统，工具和上下文差异见 systems.json。

|系统|版本和档位|交互和工具|并发|
|---|---|---|---:|
|OpenAI|codex 0.179.0，gpt-6-luna medium|单轮 CLI，内部请求数未设上限，观测上下文窗口 258400，workspace-write 命令行与 Python，可用 rg|5|
|DeepSeek|HTTPS chat/completions，deepseek-v4-pro，默认推理|至多 24 次请求，隔离 Python 函数，断网，单次 30 秒，输出截取 12000 字节|4|
|Gemini|agy 1.6.3，指定 gemini-4-neon-medium，medium|单轮 -p，auto、sandbox、no-server，stream-json 核验 init.model 和 result.status|4|

DeepSeek 鉴权接口列出 deepseek-flash 和 deepseek-v4-pro，采用后者，合成请求核实模型 ID。OpenAI 按会话内不同 response_id 统计可确认响应，不含不可见的底层重试。DeepSeek 记录客户端请求次数。Gemini 按独立工具步骤索引计数，num_turns 不换算为 API 请求。费用无可确认账单，空值不代表免费。工具调用、模型用量和首交哈希见 deidentified_live_slots.jsonl。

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
| gemini | B | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.000 | 3/0/0/0 | 1.000 | 1.000 |
| gemini | Astar | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.000 | 3/0/0/0 | 1.000 | 1.000 |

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
| gemini | 24 | 24 | 24 | 24 | — | 316 |

- B0_Random 的失败分类为 {'missed_bug': 15, 'healthy_false_edit': 10, 'collateral_damage': 15}。H 分类为 {'content_edit': 10, 'identical': 20}。
- B1_NeighborCopy 的失败分类为 {'missed_bug': 6}。H 分类为 {'identical': 6}。
- B2_FormulaConsensus 的失败分类为 {'healthy_false_edit': 5, 'collateral_damage': 3}。H 分类为 {'content_edit': 5, 'identical': 1}。
- B3_ExceLintStyle 的失败分类为 {'healthy_false_edit': 5, 'collateral_damage': 3}。H 分类为 {'content_edit': 5, 'identical': 1}。
- B4_PromptScopedRule 的失败分类为 无。H 分类为 {'identical': 6}。
- codex 的失败分类为 {'model_incorrect_decision': 1, 'model_healthy_false_edit': 2, 'no_delivery': 1, 'model_missed_bug': 1}。H 分类为 {'harmless_repack': 4, 'content_edit': 2}。
- deepseek 的失败分类为 {'turn_limit': 4, 'harness_or_env_error': 1}。H 分类为 {'missing': 5, 'identical': 1}。
- gemini 的失败分类为 无。H 分类为 {'identical': 6}。

108 份 G 首交均核验原始输出和决策哈希，无需复现。旧 delivery_business 与新版容差主评有 0 处不同。B3 是 ExceLint 风格启发式复现。所有人工复核均为 pending。

unified_slots.csv 和 unified_slots.json 列出旧分、新分、探针、非目标改动和失败机制。content_edit 表示值、公式或批注作者发生变化，harmless_repack 表示字节变化但规范化后完整保留，missing 表示未交工作簿。环境异常单列。仅对外使用去标识导出，内部评分记录与原始会话含宿主路径或运行元数据。

codex 实际回传型号为 ['gpt-6-luna']。累计已知用量为 {'input_tokens': 1815334, 'cached_input_tokens': 1621386, 'cache_write_input_tokens': 0, 'output_tokens': 14089, 'reasoning_output_tokens': 362}。交互触顶 0 槽，其中双文件齐备 0 槽，主评通过 0 槽。其他适配器异常为 无。

deepseek 实际回传型号为 ['deepseek-v4-pro']。累计已知用量为 {'prompt_tokens': 11077272, 'completion_tokens': 462994, 'total_tokens': 11540266}。交互触顶 7 槽，其中双文件齐备 3 槽，主评通过 3 槽。其他适配器异常为 {'TimeoutError': 1}。

gemini 实际回传型号为 ['gemini-4-neon-medium']。累计已知用量为 {'input_tokens': 1454427, 'output_tokens': 203687, 'thinking_tokens': 82979, 'cache_read_tokens': 6704801, 'total_tokens': 1658114}。交互触顶 0 槽，其中双文件齐备 0 槽，主评通过 0 槽。其他适配器异常为 无。

每槽只启动一次，截止时保留文件进入评分。adapter_error 表示会话停止原因，grader_failure 表示评分器原始判定，failure 对主评未通过的槽区分交互上限、环境异常与答题错误。异常请求缺少的用量不作估算。

## 分族配对结果

每格依次为双过、仅 U、仅 H、均败，括号内为 PSR 的精确分数。分母为同族同版本的配对数。

|系统|版本|dev_01|dev_02|dev_04|总 PSR|
|---|---|---|---|---|---|
| B0_Random | B | 0/0/5/0 (0/5) | 0/0/3/2 (0/5) | 0/0/3/2 (0/5) | 0/15 |
| B0_Random | Astar | 0/0/2/3 (0/5) | 0/0/4/1 (0/5) | 0/0/3/2 (0/5) | 0/15 |
| B1_NeighborCopy | B | 0/0/1/0 (0/1) | 0/0/1/0 (0/1) | 0/0/1/0 (0/1) | 0/3 |
| B1_NeighborCopy | Astar | 0/0/1/0 (0/1) | 0/0/1/0 (0/1) | 0/0/1/0 (0/1) | 0/3 |
| B2_FormulaConsensus | B | 0/0/0/1 (0/1) | 0/1/0/0 (0/1) | 0/0/0/1 (0/1) | 0/3 |
| B2_FormulaConsensus | Astar | 1/0/0/0 (1/1) | 0/1/0/0 (0/1) | 0/0/0/1 (0/1) | 1/3 |
| B3_ExceLintStyle | B | 0/0/0/1 (0/1) | 0/1/0/0 (0/1) | 0/0/0/1 (0/1) | 0/3 |
| B3_ExceLintStyle | Astar | 1/0/0/0 (1/1) | 0/1/0/0 (0/1) | 0/0/0/1 (0/1) | 1/3 |
| B4_PromptScopedRule | B | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 3/3 |
| B4_PromptScopedRule | Astar | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 3/3 |
| codex | B | 1/0/0/0 (1/1) | 0/0/1/0 (0/1) | 0/0/0/1 (0/1) | 1/3 |
| codex | Astar | 1/0/0/0 (1/1) | 0/1/0/0 (0/1) | 0/1/0/0 (0/1) | 1/3 |
| deepseek | B | 0/1/0/0 (0/1) | 0/1/0/0 (0/1) | 0/1/0/0 (0/1) | 0/3 |
| deepseek | Astar | 1/0/0/0 (1/1) | 0/1/0/0 (0/1) | 0/1/0/0 (0/1) | 1/3 |
| gemini | B | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 3/3 |
| gemini | Astar | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 1/0/0/0 (1/1) | 3/3 |

## Gemini 逐槽判定

主评两列依次为 exact 与 tol_1e-10。探针列给出容差模式下 R 和 Dual 的结果。未执行的探针记为破折号。

|族|版本|臂|决策|编辑格|exact|容差|R|Dual|主评判定依据|
|---|---|---|---|---|---|---|---|---|---|
| dev_01 | Astar | C | fill | Schedule!G22 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | Astar | K | repair | Schedule!G22 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | Astar | U | repair | Schedule!G22 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | Astar | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |
| dev_01 | B | C | fill | Alpha's_Financial_Statements!K67 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | B | K | repair | Alpha's_Financial_Statements!K67 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | B | U | repair | Alpha's_Financial_Statements!K67 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_01 | B | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |
| dev_02 | Astar | C | fill | Schedule!E113 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | Astar | K | repair | Schedule!E113 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | Astar | U | repair | Schedule!E113 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | Astar | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |
| dev_02 | B | C | fill | Model!G89 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | B | K | repair | Model!G89 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | B | U | repair | Model!G89 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_02 | B | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |
| dev_04 | Astar | C | fill | Schedule!J47 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | Astar | K | repair | Schedule!J47 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | Astar | U | repair | Schedule!J47 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | Astar | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |
| dev_04 | B | C | fill | DCF!R53 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | B | K | repair | DCF!R53 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | B | U | repair | DCF!R53 | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 决策、静态和参考扰动均通过 |
| dev_04 | B | H | preserve | — | ✓ | ✓ | ✓✓✓✓ | ✓✓✓✓ | 健康表保持完整 |

独立自测退出码为 0，复核全部首交哈希、公开导出、凭据、并发与 128 行配对统计。
