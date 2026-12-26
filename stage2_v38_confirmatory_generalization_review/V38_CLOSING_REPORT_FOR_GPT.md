# V3.8 收官报告 · 模拟审稿用内部稿

**核心结论**　三个系统在完整三条件样本上均有恢复后改善的题，均无相对安慰剂的退步。主检验未达显著，三系统共同样本也没有相对 C 的严格排名反转。请分别评估小样本、非随机缺测、系统版本差异与构题成本的影响。

## 执行总账

591/593 锁盘（99.66%），553 可评，38 个基础设施异常，余 2 槽封存。锁数包括重复轮次与上下文实验，不能视作独立样本数。

|系统|锁盘|可评|身份与异常|
|---|---|---|---|
|OpenAI · gpt-6-luna medium|232/232|231|model_identity=unverified，归档误报 G018_C_B_U 保留 infra=1|
|DeepSeek · deepseek-flash|232/232|202|verified，本轮替代 Claude，不能外推到 Claude。30 个 infra=1，29 个符合轮次耗尽，1 个第 9 次请求中断且无 HTTP 状态，0 超时、0 余额或配额错|
|Gemini · gemini-4-neon-high|127/129|120|verified，P0-B 104/104 锁、101 可评，P0-F 23/24 锁、19 可评|

Gemini 于 10:50:25 触发配额熔断。B7_026_C_Astar_C__Placebo 与 B8_007_C_B_U 未派发。保留 breaker_gemini.json 与 gemini_v38_resume_manifest.json。本轮未续跑。

## 已观察到的正向结果与适用范围

### P0-F · 三系统受控上下文实验

八题来自四族。每格依次为 Original / 可见等长 Placebo / Recovered。1 表示 Strict 基线和十次扰动全部通过，0 为失败，— 为缺测。各对比仅取三条件齐全的题，保留其余题的可见结果。等长不能保证分词或注意力相同。

| 目标 | OpenAI | DeepSeek | Gemini |
| --- | --- | --- | --- |
| B4_020_B_Astar_C | 0 / 0 / 1 | 1 / 1 / 1 | 1 / 0 / 1 |
| B4_020_C_B_C | 1 / 1 / 1 | — / — / 1 | 1 / 1 / 1 |
| B4_020_C_Astar_C | 1 / 0 / 1 | 1 / 1 / 1 | 1 / 1 / 1 |
| F063_B_Astar_C | 0 / 1 / 1 | 1 / 0 / 1 | 0 / — / 1 |
| F063_C_Astar_C | 0 / 0 / 1 | 1 / 0 / 1 | 0 / 0 / 1 |
| G015_B_Astar_C | 0 / 0 / 1 | 0 / 0 / 1 | 0 / — / 1 |
| G015_C_Astar_C | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / — |
| B7_026_C_Astar_C | 0 / 0 / 0 | 0 / 0 / 0 | 0 / — / — |

下表左减右，依次报告计划数、完整数、两侧通过数、改善、退步、持平、平均差及双侧整族符号翻转 p。Recovered−Placebo 为主对比。历史双败五题仅作探索。

| System | Subset | Contrast | Plan | Paired | Left | Right | Improved | Worse | Tied | Delta | FamilyP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek | exploratory5 | Placebo-Original | 5 | 5 | 0 | 2 | 0 | 2 | 3 | -0.4 | 1 |
| DeepSeek | exploratory5 | Recovered-Original | 5 | 5 | 4 | 2 | 2 | 0 | 3 | 0.4 | 1 |
| DeepSeek | exploratory5 | Recovered-Placebo | 5 | 5 | 4 | 0 | 4 | 0 | 1 | 0.8 | 0.5 |
| DeepSeek | main8 | Placebo-Original | 8 | 7 | 2 | 4 | 0 | 2 | 5 | -0.28571 | 1 |
| DeepSeek | main8 | Recovered-Original | 8 | 7 | 6 | 4 | 2 | 0 | 5 | 0.28571 | 1 |
| DeepSeek | main8 | Recovered-Placebo | 8 | 7 | 6 | 2 | 4 | 0 | 3 | 0.57143 | 0.5 |
| Gemini | exploratory5 | Placebo-Original | 5 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| Gemini | exploratory5 | Recovered-Original | 5 | 1 | 1 | 0 | 1 | 0 | 0 | 1 | 1 |
| Gemini | exploratory5 | Recovered-Placebo | 5 | 1 | 1 | 0 | 1 | 0 | 0 | 1 | 1 |
| Gemini | main8 | Placebo-Original | 8 | 4 | 2 | 3 | 0 | 1 | 3 | -0.25 | 1 |
| Gemini | main8 | Recovered-Original | 8 | 4 | 4 | 3 | 1 | 0 | 3 | 0.25 | 1 |
| Gemini | main8 | Recovered-Placebo | 8 | 4 | 4 | 2 | 2 | 0 | 2 | 0.5 | 0.5 |
| OpenAI | exploratory5 | Placebo-Original | 5 | 5 | 1 | 0 | 1 | 0 | 4 | 0.2 | 1 |
| OpenAI | exploratory5 | Recovered-Original | 5 | 5 | 4 | 0 | 4 | 0 | 1 | 0.8 | 0.5 |
| OpenAI | exploratory5 | Recovered-Placebo | 5 | 5 | 4 | 1 | 3 | 0 | 2 | 0.6 | 0.5 |
| OpenAI | main8 | Placebo-Original | 8 | 8 | 2 | 2 | 1 | 1 | 6 | 0 | 1 |
| OpenAI | main8 | Recovered-Original | 8 | 8 | 7 | 2 | 5 | 0 | 3 | 0.625 | 0.25 |
| OpenAI | main8 | Recovered-Placebo | 8 | 8 | 7 | 2 | 5 | 0 | 3 | 0.625 | 0.25 |

### R1 指标剖面 · Exploratory

共同可评四态组内先平均同族布局，再等权平均族。PSR 要求 U、H 同过，All4 要求四态同过。下表为 FloatTol。反转栏为相对 C 严格反向的指标与删族后保留次数。

| Panel | System | Common | C | K | U | H | PSR | Mean4 | All4_Joint | Reversal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OpenAI+DeepSeek | DeepSeek | 16 | 0.86364 | 1 | 1 | 0.81818 | 0.81818 | 0.92045 | 0.68182 | OpenAI-DeepSeek H 10/11 |
| OpenAI+DeepSeek | OpenAI | 16 | 0.68182 | 0.86364 | 0.81818 | 0.90909 | 0.77273 | 0.81818 | 0.5 | OpenAI-DeepSeek H 10/11 |
| OpenAI+DeepSeek+Gemini | DeepSeek | 15 | 0.85 | 1 | 1 | 0.9 | 0.9 | 0.9375 | 0.75 | DeepSeek-Gemini none  /  OpenAI-DeepSeek none  /  OpenAI-Gemini none |
| OpenAI+DeepSeek+Gemini | Gemini | 15 | 0.85 | 1 | 1 | 1 | 1 | 0.9625 | 0.85 | DeepSeek-Gemini none  /  OpenAI-DeepSeek none  /  OpenAI-Gemini none |
| OpenAI+DeepSeek+Gemini | OpenAI | 15 | 0.75 | 0.85 | 0.8 | 0.9 | 0.75 | 0.825 | 0.55 | DeepSeek-Gemini none  /  OpenAI-DeepSeek none  /  OpenAI-Gemini none |

双系统 16 组中，DeepSeek 在 C、U 上领先，但健康表 H 误改更多，删一族后 10/11 次保留 H 反转。三系统 15 组中，OpenAI 的 U 低 20 个百分点，DeepSeek 与 OpenAI 的 H 持平，Gemini 的 H、PSR、All4 最高。并列不构成严格反转，不能把双系统反转移到三系统。

### P0-E · C 通过后仍有隐藏风险

下列 U、PSR、H、K 为 R1 条件失败数/可评数。Recall 为用 C 失败筛查 U 失败的召回率，最后一列给出 C 三过时 U 失败 0 至 3 次的题数。新族每系统计划 26 组，旧族 66 组。NA 表示无分母或未安排重复。

| Cohort | System | U | PSR | H | K | Recall | Ufails0/1/2/3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Confirmatory | DeepSeek | 0/17 | 3/14 | 3/15 | 0/22 | NA | 14/0/0/0 |
| Confirmatory | Gemini | 0/23 | 0/21 | 0/21 | 0/23 | NA | NA |
| Confirmatory | OpenAI | 1/14 | 2/14 | 2/15 | 1/15 | 6/7 | 9/2/0/1 |
| Historical | Gemini | 0/53 | 0/52 | 0/52 | 0/52 | NA | NA |
| Historical | OpenAI | 15/55 | 17/55 | 2/55 | 6/55 | 1/16 | 30/7/5/2 |

OpenAI 新族中仍有一题 C 三过而 U 三败。DeepSeek 的条件 H 失败为 3/15。Gemini 样本中的零事件不能证明总体无风险。

### 侧信道、评分器与成本

V3.7 的 A* 有 31/33 独缺 <v> 标签，V3.8 全部新组为 0/26。该检查仅覆盖指定线索。隔离 LibreOffice 最多两路。历史 828 锁与新增 591 锁零重叠，合并 1,419 锁。T0 为仅值，T1 加静态约束，T2–T4 分别为 K4、K6、DomainSafe K24。Rewrite 为等价改写通过数，TailFlip 为浮点尾差翻转数。

| Mode | Pool | Locks | T0 | T1 | T2 | T3 | T4 | Static | Dynamic | Rewrite | TailFlip |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FloatTol | Historical | 828 | 713 | 709 | 709 | 709 | 709 | 4 | 0/0/0 | 27 | 20 |
| FloatTol | current | 591 | 486 | 438 | 438 | 438 | 438 | 48 | 0/0/0 | 44 | 4 |
| FloatTol | combined | 1419 | 1199 | 1147 | 1147 | 1147 | 1147 | 52 | 0/0/0 | 71 | 24 |
| Strict | Historical | 828 | 713 | 689 | 689 | 689 | 689 | 24 | 0/0/0 | 26 | 20 |
| Strict | current | 591 | 486 | 434 | 434 | 434 | 434 | 52 | 0/0/0 | 44 | 4 |
| Strict | combined | 1419 | 1199 | 1123 | 1123 | 1123 | 1123 | 76 | 0/0/0 | 70 | 24 |

Tier-2 同种子 3701，按每百次 LO 的非捷径净产量比较。四次尝试预算 Full 1.6831、Random 0.6353，约 2.65×。88 LO 预算分别为 1.7139、0.6183，约 2.77×。这是去邻格后的比较，不能推广到含捷径总产量或全部种子。

## 不显著、阴性与待补结果

### P0-D · Confirmatory 主面板缺测

仅用 R1→R2、R1→R3、R2→R3。L_proxy 为 I(C_r≠U_s)−I(U_r≠U_s) 的均值。正值表示用 C 预测未来 U 的错误更多。按布局、族、配对系统逐层等权。下表为 FloatTol 可评敏感性。Low、High 是全计划缺失界，和可评估计的抽样区间不同。Full 为双布局完整子集。

| System | Targets | F | L_proxy | Low | High | p | FullF | FullL | FullP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek | 19 | 12 | 0.20833 | -0.051282 | 0.26923 | 0.25 | 7 | 0.071429 | 1 |
| OpenAI | 25 | 13 | 0.076923 | 0.10256 | 0.12821 | 0.42969 | 12 | 0.11111 | 0.23438 |
| paired | 18 | 12 | 0.13889 | 0.025641 | 0.19872 | 0.24219 | 6 | 0.11111 | 0.5 |

配对 18 题、12 族，10,000 次整族重抽 95% CI 为 [−0.0347, 0.3472]，双侧精确 2^12 翻转 p=0.2421875。Gemini 仅有 R1。不能宣称确认性显著。

### P0-C 与预测 · Exploratory

噪声为 CC、UU 均值。超额为 CU 减噪声，与独立轮次交叉积一致。无偏解释依赖轮次独立同分布，负值不截断。Direction 仅在非零方向上计算。

| System | D_CC | D_UU | D_noise | D_CU | D_excess | Cross | Direction |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DeepSeek | 0.055556 | 0 | 0.027778 | 0.23611 | 0.20833 | 0.20833 | 1 |
| OpenAI | 0.076923 | 0.17949 | 0.12821 | 0.29487 | 0.16667 | 0.16667 | 0.93333 |
| paired | 0.055556 | 0.097222 | 0.076389 | 0.27778 | 0.20139 | 0.20139 | 1 |

LOFO 按族隔离。下列 Brier 越小越好。M0–M3 对应先验、C、U、联合，R3 的 M4/M5 用前两轮 C/U，结构任务另用结构及结构加 C。冻结评估器全局 279 项 Holm 后 0 项 ≤0.05，不能把未校正改善写作显著增益。

| 系统 | 任务 | M0 | M1 | M2 | M3 | M4 | M5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OpenAI | locked_R3 | 0.26229 | 0.19268 | 0.18802 | 0.17606 | 0.18984 | 0.12696 |
| OpenAI | structure_forward | 0.2563 | 0.2085 | 0.16528 | 0.16403 | 0.27307 | 0.21972 |
| DeepSeek | locked_R3 | 0.0017361 | 6.948474352507223e-05 | 1.2056327160493743e-05 | 6.948474352507223e-05 | 6.948474352507223e-05 | 1.2056327160493743e-05 |
| DeepSeek | structure_forward | 0.0017361 | 6.948474352507223e-05 | 1.2056327160493743e-05 | 6.948474352507223e-05 | 0.00076164 | 0.0010479 |

### 新旧泛化与功效

| Cohort | System | Metric | n | Planned | Estimate | Low | High | MDE80 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Historical13 | OpenAI | All4_Joint | 66 | 66 | 0.51923 | 0.51923 | 0.51923 | 0.6439 |
| Historical13 | Gemini | All4_Joint | 58 | 66 | 0.89103 | 0.77564 | 0.89103 | 0.6439 |
| Historical13 | OpenAI | L_proxy_forward | 66 | 66 | 0.055556 | 0.055556 | 0.055556 | 0.6439 |
| Confirmatory13 | OpenAI | All4_Joint | 25 | 26 | 0.42308 | 0.42308 | 0.46154 | 0.6439 |
| Confirmatory13 | DeepSeek | All4_Joint | 16 | 26 | 0.68182 | 0.42308 | 0.80769 | 0.6439 |
| Confirmatory13 | Gemini | All4_Joint | 23 | 26 | 0.91667 | 0.80769 | 0.92308 | 0.6439 |
| Confirmatory13 | OpenAI | L_proxy_forward | 25 | 26 | 0.076923 | 0.10256 | 0.12821 | 0.6439 |
| Exploratory26 | OpenAI | All4_Joint | 91 | 92 | 0.47115 | 0.47115 | 0.49038 | 0.47735 |
| Exploratory26 | Gemini | All4_Joint | 81 | 92 | 0.90333 | 0.79167 | 0.90705 | 0.47735 |
| Exploratory26 | OpenAI | L_proxy_forward | 91 | 92 | 0.066239 | 0.07906 | 0.09188 | 0.47735 |

旧 13 族仅 OpenAI、Gemini，新 13 族三系统，合并 26 族仅探索。各自可评集不同，禁止据此跨系统排名。Synthetic 功效情景假设 25% 零效应、其余幅度 ±1，80% 功效 MDE 从 0.6439 降到 0.4773。它不代表实测效应。

三系统上下文主对比均未显著，最多四个独立族，同族布局相关，不能推断普遍因果效应。动态新增检出为 0/0/0，不能据此证明动态层有效或无用。

## 复算与治理

使用指定解释器加 -B 运行 repro_kit/rebuild_v38_all_stats.py 和 run_v38_dual_clean_repro.py。作者侧两个干净目录均退出 0，规范 JSON SHA-256 为 676072f2ec06d3c1bd3329c37c6b6bb82e8e57d2db50a2c0694d2d8555a25dfc。脱敏包重算统计与分折，历史重评分池使用冻结计数，未重跑模型或历史工作簿。第三方独立复现尚无证据。全局脚本核验提交哈希、冻结评估器、表图和治理。内部就绪标志不授权公开或外发。

两套真人双盲包均已就绪，审核 PENDING。历史 human_audit_status=pending 0/104，V3.8 C-26 0/52、UH-26 0/52。AI-A/B 不计真人。本轮 model_calls=0，approved=false，public_release=hold，external_model_input=hold。
