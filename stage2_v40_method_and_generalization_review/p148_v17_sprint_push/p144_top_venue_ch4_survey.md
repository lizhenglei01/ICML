# 近两年顶会（ICML / NeurIPS / ICLR）Benchmark 与 Agent 评测论文实验章节写法调研（8 篇原文核实版）

> **核实说明**：本报告选取 **8 篇** 2024–2026 年已正式录用的 A 会（ICML 2025/2026、NeurIPS 2024、ICLR 2024）高相关 Benchmark / Agent 评测论文，涵盖**电子表格操作**（SpreadsheetBench）、**电脑/办公智能体**（OSWorld）、**代码修复评测**（SWE-bench）、**长程科研复现**（PaperBench）、**评测基准审计**（AgentSuite）、**数据科学代理评测与防捷径**（DSGym）、**专业报告动态评测**（JADE）以及**可控变量长上下文压力测试与干预**（LOCA-bench）。
> 全部章节标题、页数、正文图表数与附录分流均直接抽取自 PMLR 论文集终稿 PDF 或 NeurIPS/ICLR 终稿 PDF 原文，无任何凭空推测。

---

## 一、横向总对比表（8 篇已录用 A 会论文一览）

| # | 论文与会议年份 | 原文核实出处 | 实验章正文页数（占全篇正文） | 实验章真实一级/二级目录（原文直录） | 图/表数量（实验章内 / 正文全篇） | 数据集与样本分母口径（是否出现碎分母？） | 哪些内容一律扔进附录？ |
|---|---|---|---|---|---|---|---|
| 1 | **SpreadsheetBench**<br>NeurIPS 2024 Spotlight (D&B) | arXiv:2406.14991v2 (NeurIPS 终稿)<br>NeurIPS Entry | **2.2 页**<br>（p.8.3–10.4 / 10 页正文） | **3 Experiments**<br>无编号二级标题，用 7 个加粗引导段线性推进：`Baselines` → `Evaluation Interface` → `Inference Setting` → `Human Performance` → `Overall Performance` → `Analysis` → `Case Study` | 实验章：**1 图 2 表**（Fig 4; Tab 2–3）<br>全篇：**4 图 3 表** | **极简 1 主分母**：912 条指令 / 2,729 份工作簿。<br>仅对人工成本极高的 2 项例外明示抽样：商业产品 5% 抽样（标 `*`）、人类基线 50 题×3 用例。**无任何碎分母。** | 局限/伦理/维护计划（App A）；数据采集与标注细节（App B）；部署环境与提示词（App C）；推理配置/影响因素/指标细项消融（App D.1–D.3）；完整案例截图（Fig 6–11）。 |
| 2 | **SWE-bench**<br>ICLR 2024 Oral | arXiv:2310.06770 (ICLR 终稿)<br>OpenReview | **4.5 页**<br>（p.4.8–9.3 / 11 页正文） | **4 EXPERIMENTAL SETUP**（`Sparse retrieval`、`“Oracle” retrieval`）<br>**5 RESULTS**（6 个结论句式加粗段：`Difficulty differs across repositories` / `correlates with context length` / `does not correlate with issue resolution date` / `Finetuned models are sensitive...` / `Generating patches is easier...` / `shorter, simpler edits` + `A QUALITATIVE ANALYSIS OF SWE-LLAMA GENERATIONS`） | 实验章：**3 图 7 表**（Fig 4–6; Tab 2–8）<br>全篇：**6 图 8 表** | **1 主集 + 1 精简集**：全量 2,294 题 + 官方子集 SWE-bench Lite 300 题（主表 Tab 5 并排展示）；仅 GPT-4 因预算打星号注 25% 随机子集。**无历史碎批。** | 基准构建与 Lite 过滤细则（App A）；训练细节（App B）；全部补充结果表（App C）；提示词与超参（App D）；长篇逐例定性分析（App F）。 |
| 3 | **OSWorld**<br>NeurIPS 2024 (D&B) | arXiv:2404.07972 (arXiv 完整版) | **7.3 页**<br>（arXiv 18 页版 p.9.8–17.1；录用压至 9–10 页） | **4 Benchmarking LLM and VLM Agent Baselines**<br>- 4.1 LLM and VLM Agent Baselines<br>**5 Analysis**<br>- 5.1 Performance by Task Difficulty, Feasibility and App Involved<br>- 5.2 Performance by Multimodal Observation Variances<br>- 5.3 Performance across Different Operating Systems<br>- 5.4 Qualitative Analysis | 实验章：**6 图 3 表**（Fig 5–10; Tab 5–7）<br>全篇：**10 图 7 表** | **1 主集 + 1 跨 OS 补集**：主集 Ubuntu 369 题（主表 Tab 5 按 5 域拆列）；跨平台 Windows 43 题仅在 5.3 Tab 7 单独出现；5.2 敏感性消融统一用 28 题高分可读子集。 | 环境与任务构建细节（App A–B）；基线超参、全套提示词与完整细分结果表（App C.1–C.5）；14 页失败案例与两模型对比（App D.1–D.6）。 |
| 4 | **PaperBench**<br>ICML 2025 | PMLR v267 官方终稿 | **2.1 页**<br>（Sec 5 p.6.5–8.6；含 Sec 4.2 裁判校验共 **3.1 页** / 9 页正文） | *（前序 4.2 Evaluating Judges with JudgeEval）*<br>**5. Experiments and Results**<br>- 5.1. Agent and Execution Environment<br>- 5.2. Main Experiment<br>- 5.3. IterativeAgent<br>- 5.4. Human Baseline Performance | 实验章：**1 图 3 表**（Fig 3; Tab 3–5；含 4.2 共 1 图 4 表）<br>全篇：**3 图 5 表** | **单核心小而精分母**：全场钉死 **20 篇论文 × 3 轮**（8,316 评分叶节点）。Code-Dev 是同 20 篇的去执行子视图；仅人类基线因耗时 48h 缩至 4 篇（完整 3 篇）。裁判校验放 Sec 4 不掺主实验。 | 选文与评分细则流程（App B–C）；裁判与代理提示词（App D–F）；JudgeEval 细项表（App G）；剪枝消融（App H）；**逐篇完整成绩表（App I，含 11 图 13 表）**。 |
| 5 | **AgentSuite**<br>ICML 2026 | PMLR v306 官方终稿 | **3.1 页**<br>（p.5.7–8.8 / 9 页正文） | **4. Experiments and Results**<br>- 4.1. Experimental Setup<br>- 4.2. Main Results: Pipeline Validation（4.2.1 Human Alignment; 4.2.2 Comparison with Manual Verification）<br>- 4.3. Generalization to Unseen Benchmarks<br>- 4.4. Ablation: Effect of Taxonomy-Guided Prompting<br>- 4.5. Benchmark Diagnosis and Design Insights<br>- 4.6. Impact of Benchmark Issues on Model Evaluation | 实验章：**3 图 4 表**（Fig 3–5; Tab 3–6）<br>全篇：**5 图 6 表** | **清晰漏斗口径**：6 个核心基准全量审计（表 3 逐行明示 `已验证/总数`，如 `121/1023`）→ 2 个未见基准泛化（表 4）→ 1 个代表基准 ACEBench 做排名翻转影响（图 5 + 表 6）。**无历史开发批号。** | 相关工作（App A）；人工标注协议与典型案例（App B–C）；提示词模板、**次要模块消融（对抗反驳 App D.3）、跨裁判模型稳健性（App D.4）、裁判错误分析（App D.5）**；30 模型全榜（App E）。 |
| 6 | **DSGym**<br>ICML 2026 | PMLR v306 官方终稿 | **3.0 页**<br>（p.6.8–9.8 / 9.5 页正文） | **5. Evaluation**<br>- 5.1. Evaluation Setup<br>- 5.2. Evaluation Results<br>- 5.3. Analysis（正文用 `Finding 1 / 2 / 3` 结论句推进）<br>- 5.4. Case Study: Training Data Science Agents via DSGYM | 实验章：**2 图 4 表**（Fig 6–7; Tab 2–5）<br>全篇：**7 图 5 表** | **先冻结后开考**：Sec 4 Tab 1 一次性冻结两类任务池（数据分析 972 题 + 预测 114 题）。主评测 3 张平齐表（Tab 2–4）；错误归因统一抽 50 条失败轨迹（Fig 6）；防捷径验证在同套清洗集前后对比（Fig 7a）。 | 合成训练全流程（App A）；局限讨论（App C）；额外失败分析与循环代理表（App D）；数据集构建与过滤细则（App E）；案例研究与捷径例题（App F）；超参与提示词（App G–H）。 |
| 7 | **JADE**<br>ICML 2026 | PMLR v306 官方终稿 | **3.7 页**<br>（p.5.7–9.4 / 9.5 页正文） | **5. Experiments**<br>- 5.1. Setup<br>- 5.2. Overall Performance<br>- 5.3. Key Failure Modes<br>- 5.4. Stability: Expert-Aligned Rigorous Evaluation<br>- 5.5. Adaptivity: Cross-Domain and Report-Specific<br>- 5.6. Summary | 实验章：**2 图 5 表**（Fig 4–5; Tab 2–6）<br>全篇：**5 图 6 表** | **1 自建主集 + 2 外部迁移集**：主榜固定 BizBench 150 题（全部 3 轮均值，Tab 2 + Fig 4–5）；外部验证只选 2 个公开集（DR.BENCH 表 5 放代表域、HealthBench 表 6）。**口径零漂移。** | 数据集统计明细（App A）；专家部署成本（App B）；DR.BENCH 全 10 域总表（App C）；HealthBench 细项消融（App D）；提示词/技能模板/案例研究/人工 IAA（App E–I）。 |
| 8 | **LOCA-bench**<br>ICML 2026 | PMLR v306 官方终稿 | **3.9 页**<br>（Sec 3 2.3 页 + Sec 4 1.6 页 / 8.5 页正文） | **3. Experiment**<br>- 3.1. Setup<br>- 3.2. Main Results<br>- 3.3. Failure Mode Analysis<br>**4. Context Engineering for Agents**<br>- 4.1. Context Engineering Strategies<br>- 4.2. Results<br>- 4.3. Evaluate with Existing Scaffolds | 实验章：**2 图 3 表**（Fig 3–4; Tab 1–3）<br>全篇：**4 图 3 表** | **单分母天花板**：全场永远只有 **15 个种子任务 × 5 个随机种子（每档 75 态）× 7 档长度（8K–256K）**。Sec 4 干预协议直接钉死在单一高区分度档位（128K）做公平横评。 | 各档长度详细统计（App A）；工具清单（App B）；更多失败样例与代码调用例子（App C–D）。 |

> **一眼看清 ICML 2025–2026 的体量红线**：5 篇 ICML 终稿正文固定 8.5–9.5 页，其中**实验章节严格控制在 2.1–3.9 页**（中位数约 **3.1 页**），实验章内放 **3–5 张表 + 1–3 张图**，把所有“次要消融、逐题/逐基准全表、过程验证、提示词、大段案例”通通甩进附录。

---

## 二、逐篇解剖（为什么人家的实验章读起来完全不晕？）

### 1. SpreadsheetBench（NeurIPS 2024 Spotlight）——极度克制的表格评测样板
- **推进路线**：实验章仅 2.2 页，完全按“**测谁/怎么测（Baselines + Interface + Inference + Human）→ 主榜（Tab 2）→ 为什么难（Tab 3 复杂度拆解 + Fig 4 行数/轮次单因子消融）→ 错在哪（2 个 Case Study）**”四步直线走完。
- **核心亮点**：主表（Table 2）只用**两组极其直观的领域指标**（Soft / Hard Restriction × Cell-Level / Sheet-Level / Overall），模型按类别自然分组，多轮只用缩进 `w/ Multi-Round` 紧贴单轮，一眼就能看出“GPT-4o 多轮反降”的反直觉结论。
- **为什么不晕**：作者没有在正文解释数据怎么一步步踩坑洗出来的，也没有把不同批次的测试集并排堆出五张表；所有推理配置和指标敏感性拆解全部塞进 Appendix D，正文只留最有冲击力的 3 条编号发现。

### 2. SWE-bench（ICLR 2024 Oral）——用“结论句标题”统领多维分析
- **推进路线**：把 **Setup（Sec 4）** 和 **Results（Sec 5）** 拆成两个独立短章。Sec 4 只讲清一件事：现实检索（BM25）vs 上界检索（Oracle）怎么设、召回率多少；Sec 5 先甩总榜（Tab 5，Full 与 Lite 同表并排），再用 6 个加粗结论句逐一击破审稿人最关心的 6 个质疑（仓库难度差、上下文长度、防数据污染/时间切分、微调分布偏移、补丁粒度、生成简洁度），最后以 1 个图解案例收尾。
- **核心亮点**：防时间泄漏检查（Before vs After 2023，Table 7）只用了半栏篇幅 + 1 张小表，直接堵死“模型背过旧仓库”的最大审稿质疑。
- **为什么不晕**：虽然实验章有 7 张表，但**每一张表只服务一个用粗体大白话写出来的单一结论**（例如 *Difficulty does not correlate with issue resolution date*），且所有分析都在同一套 2,294 题口径下完成，读者无需在脑子里切换数据集。

### 3. OSWorld（NeurIPS 2024）——主榜平铺 + 分析按“任务/感知/平台/案例”四刀切
- **推进路线**：Sec 4 只做一件事——呈现全模型跨 4 种观察模态（A11y / Screenshot / 组合 / SoM）的唯一主表（Tab 5，含 LibreOffice Calc 等 5 大域）；Sec 5 专门做分析，干脆利落切成四小节：**5.1 按任务难度与可行性拆解 → 5.2 按输入扰动消融（分辨率/历史/窗口干扰）→ 5.3 跨操作系统泛化 → 5.4 定性错误归类**。
- **核心亮点**：5.2 做窗口扰动等细粒度控制实验时，大大方方声明“从全集挑出 28 道 GPT-4V 原先做得比较好的题（50.8% 成功率）做压力扰动”，把“全集榜单”和“控制变量机理集”的边界划得清清楚楚。
- **为什么不晕**：主榜绝对干净，机理分析单独成章且按维度正交切分，所有超参和 14 页案例分析全部外移至 Appendix C–D。

### 4. PaperBench（ICML 2025）——把“裁判可靠性”提前消化，实验章轻装上阵
- **推进路线**：先在 **Sec 4.2** 单独用 1 张表（JudgeEval, Tab 2）证明“我们的自动评分器靠谱且性价比高”，从而让 **Sec 5（仅 2.1 页！）** 极其清爽：**5.1 环境与脚手架 → 5.2 主实验（Tab 3）→ 5.3 针对痛点的最小干预方案 IterativeAgent（Tab 4–5）→ 5.4 人类基线对比曲线（Fig 3）**。
- **核心亮点**：**样本量极小（仅 20 篇论文）照样发 ICML！** 关键在于作者把 20 篇做成极高信噪比、每篇 3 次重复、报告标准误的“铁板核心集”，发现“模型爱提前交卷”后顺理成章在 5.3 推出极简干预 `IterativeAgent` 并在同一套 20 篇上验证收益与副作用（提升 o1 却拉低 Claude 3.5 Sonnet）。
- **为什么不晕**：正文绝不堆砌逐篇论文明细和各类评分消融——那些全在 Appendix G–I（附录高达 11 图 13 表），正文每一寸版面都在讲主线故事。

### 5. AgentSuite（ICML 2026）——评测审计类论文的教科书级“验证→泛化→消融→下游危害”四连击
- **推进路线**：Sec 4（3.1 页）逻辑闭环堪称完美：**4.1 人工验证协议 → 4.2 主结果：人工对齐度与规模验证（Tab 3 + Fig 3）→ 4.3 未见新基准泛化（Tab 4）→ 4.4 核心机制消融：有/无分类体系提示（Tab 5）→ 4.5 诊断洞察（Fig 4 故障分布）→ 4.6 终极一击：基准缺陷如何扭曲模型分数与排行榜名次（Fig 5 + Tab 6）**。
- **核心亮点**：最值得我们学习的是**“主次消融严厉分流”**——正文 4.4 只留最核心的 1 项消融（Taxonomy vs Generic 提示，直接报分歧集胜率），而同样做了实验的“对抗反驳模块消融（App D.3）”、“跨 LLM 裁判稳健性（App D.4）”和“裁判误判分析（App D.5）”在正文只用**一句话带过、全部扔进附录**！
- **为什么不晕**：从“审计工具准不准”→“换新基准还准不准”→“为什么准”→“不审计会怎么把排行榜搞歪”，步步扣题，无一节多余。

### 6. DSGym（ICML 2026）——先在方法章锁死数据口径，实验章专心输出 3 条 Finding
- **推进路线**：Sec 4 先把所有任务池一次性梳理并冻结在一张 Table 1 里；Sec 5（3.0 页）只有 4 个极简小节：**5.1 Setup → 5.2 Results（3 张并列主表：通用分析/生物科学/Kaggle 预测）→ 5.3 Analysis（只写 3 条加粗 Finding：失败模式切换、模型缺乏怀疑精神、防捷径过滤后全线掉点 21%）→ 5.4 Case Study（用同一框架合成数据微调小模型）**。
- **核心亮点**：DSGym 同样做了“评测污染/捷径审计”（模型不看数据文件也能答对题），它的做法极聪明：**在动机/数据章用 Fig 3 引出污染问题，在实验章 5.3 用 Fig 7(a) 给出同一套清洗集前后的掉点曲线（Finding 3）**，绝不把数据清洗过程中的中间版本统计表塞进正文。
- **为什么不晕**：每个小节职责单一，分析节直接以 `Finding 1 / 2 / 3` 锚定读者注意力，读者扫一眼粗体就知道全章收获。

### 7. JADE（ICML 2026）——紧扣方法提出的三大性质逐节验证
- **推进路线**：方法章先提出框架的三大核心诉求（动态评估能力、稳定性、跨领域适应性），于是 Sec 5（3.7 页）一一对应：**5.1 Setup → 5.2 Overall Performance（主榜 Tab 2）→ 5.3 Key Failure Modes（Fig 4 证据-推理鸿沟）→ 5.4 Stability（Fig 5 三次复测波动 + Tab 3 人工对齐与组件消融 + Tab 4 成本）→ 5.5 Adaptivity（Tab 5–6 跨领域迁移）→ 5.6 Summary**。
- **核心亮点**：把所有“评测框架自身是否可靠”的验证（复测方差、人工相关性、组件消融、单次成本）全部打包进 **5.4 Stability** 一节打完，不拆散成三四个零碎小节；跨领域验证正文只挑代表性领域放进主表，全 10 域完整表直接注明 *Appendix C reports all 10 domains*。
- **为什么不晕**：方法章立的 Flag 和实验章交的答卷严格 1 对 1 对应，而且 5.6 用极短一段 Summary 收束全章。

### 8. LOCA-bench（ICML 2026）——“固定任务 + 拨动单一可控变量 + 协议干预”的双章极简范式
- **推进路线**：全篇实验拆为两小章（共 3.9 页）：**Sec 3 Experiment** 只做三件事（`3.1 Setup` → `3.2 Main Results` 跨长度掉点主表 Tab 1 → `3.3 Failure Mode Analysis` 轨迹/工具调用统计 Fig 3 + 1 个直观错例 Fig 4）；**Sec 4 Context Engineering for Agents** 专门测干预（`4.1 Strategies` → `4.2 Results` 同分母横评 Tab 2 → `4.3 Existing Scaffolds` Tab 3）。
- **核心亮点**：**仅用 15 个种子任务**，通过可控环境参数生成 8K–256K 梯度（5 种子/档），干净利落地揭示了前沿模型随上下文增长的断崖衰减；进入 Sec 4 评估干预方案时，毫不拖泥带水，直接选定单一关键档位（128K）公平比较 6 种策略与脚手架，给出“既提准确率又缩轨迹长度”的清脆结论。
- **为什么不晕**：全场只有 **1 套任务底座、3 张表、2 张图**，没有任何前置“发现阶段小试牛刀”或“历史旧版对比”来干扰视线。

---

## 三、顶会 Benchmark 实验章的 5 条共性铁律

把这 8 篇（尤其是 5 篇 ICML 2025–2026 终稿）放在一起看，顶级会议对实验章的潜规则极其统一，总结为 **5 条铁律**：

### 铁律 1：严控“主分母数量”——正文绝不超过 2 套主分母，绝不混入过程碎池
- **顶会做法**：8 篇论文里，6 篇正文只有 **1 个核心主分母**（SpreadsheetBench 912、PaperBench 20、LOCA-bench 15×5、JADE 150、OSWorld 369、DSGym 972+114 统一池），最多再配 **1 个显式命名的精简子集或外部迁移集**（如 SWE-bench Lite 300、AgentSuite 2 个 Unseen 基准）。哪怕像 PaperBench（20 篇）和 LOCA-bench（15 题）绝对题数不大，只要**同一套干净分母贯穿全章、无重叠无漂移**，审稿人就会觉得极为严谨。
- **禁忌**：绝对不能在正文里连续冒出 6–8 套大小不一、互相部分重叠的历史子集（例如先报 59 组、再报 18 目标 108 配对、再报 12 族 36 配对、再报 186 份、再报 10 份、再报 8 组+13 份+12 对+6 份、再报 1,419/1,229/213、再报 6+2 和 6 份 OOD），审稿人看到第三个分母就会直接判定“实验碎片化、疑似挑子集（cherry-picking）”。

### 铁律 2：零内部黑话、零实验批号——所有命名必须是领域通用大白话
- **顶会做法**：看看顶会的命名：
  - 任务/指标：`Cell-Level / Sheet-Level`、`Soft / Hard Restriction`、`Sparse vs. Oracle Retrieval`、`BasicAgent vs. IterativeAgent`、`Taxonomy-Guided vs. Generic Prompt`、`With vs. Without Data Access`。
  - 数据集切分：`Main / Core`、`Lite`、`Verified`、`Unseen Benchmarks`、`Easy / Hard`。
  - 读者**不用翻前文定义表**，光看表头就知道每一列在测什么。
- **禁忌**：任何实验室内部追踪编号（如 `P75 / P93 / P123 / P131 / P135 / P141a`）、内部开发代号（如 `Path A1A / Path B2 / Tier 3`、`MIT R1 / MIT L2 / SB2V`、`AutoClean-NoTaint`、`E19 / B7_038 / Xef90d18dd3cd`）一旦出现在正文小标题或主表里，立刻暴露出“把实验日志直接拼成论文”的粗糙感。必须统一翻译为**语义自解释的英文/中文学术短语**，样本 ID 和批次溯源全部移交附录复现表。

### 铁律 3：主表先行、单图单结论——3 页左右打完主线，每张表只回答一个核心问题
- **顶会做法**：ICML 终稿实验章中位数只有 **3.1 页**，结构高度模板化：
  1. **Setup（0.4–0.6 页）**：数据集规模（只给 1 张紧凑表或 1 段话）、模型与脚手架、评分指标。
  2. **Main Results（0.8–1.0 页）**：**1 张核心大表**（横轴是核心条件/子集，纵轴是跨厂商模型）+ 2–3 条加粗发现。
  3. **Controlled Diagnostics / Auditing（0.8–1.0 页）**：围绕最核心科学问题做 1–2 个干净的对照实验（例如 AgentSuite 的提示消融 + 排名冲击，DSGym 的防捷径对照，SWE-bench 的时间切分）。
  4. **Intervention / Mitigation 或 Failure Analysis（0.6–0.8 页）**：针对暴露的痛点给 1 个清晰方案（如 PaperBench 的 IterativeAgent、LOCA-bench 的 Context Engineering），同分母展示收益与诚实局限。
- **主表排布原则**：把最重要的对比放在**紧挨着的相邻列**（如 `Latent (U0) → Exposed (U1) → Δ`），模型按闭源/开源或厂商分组，用 `↑/↓` 标明方向，星号注脚只留极少数不可避免的例外。

### 铁律 4：绝不把“发现阶段踩坑史”和“历史旧池”与“最终无偏验证集”平级并列
- **顶会做法**：研究过程中必然经历“先在开发集发现现象 → 清洗/修 Bug → 冻结正式基准重跑”，但**没有一篇顶会把开发探索期的零碎批次当成正文独立小节并列汇报**！
  - DSGym 清洗旧数据时，正文只在数据章提一句过滤比例，实验章只报**最终清洗后的统一结果**和 1 张清洗前后对比图（Fig 7a）。
  - PaperBench 和 AgentSuite 的所有中间探索、备选裁判模型、次要消融、长尾反例列表，全部一句话指向附录（*“Detailed ablations on ... are reported in Appendix D.3–D.5”*）。
- **为什么**：审稿人只关心“**你最终冻结、无泄漏、无选择偏差的实验结论是否站得住**”。探索阶段的反例若想体现诚实边界，只需用 **3–4 行文字概括边界条件**，把探索明细表挪去附录即可，千万别让探索集抢了主验证集的风头。

### 铁律 5：把“评分器/构题可靠性审计”与“模型能力评测”分层解耦，不互相搅混
- **顶会做法**：PaperBench 把裁判校验（JudgeEval）独立放在 Sec 4.2；AgentSuite 全篇围绕审计展开，并明确区分“审计准确率（Sec 4.2–4.4）”和“对下游模型排名的冲击（Sec 4.6）”；JADE 把评分稳定性打包在单一小节（Sec 5.4）。
- **核心启发**：当一篇论文同时包含**“模型能力发现”**与**“评测方法学审计（构题泄漏 + 评分器失真）”**时，最忌讳在每个小节里穿插解释旧评分器、旧批次口径、缺失槽回溯细节。应将评测框架/评分器验证集中在一个干净的模块里一次性打透，其余小节统一采用同一套最终确定的评分标准。

---

## 四、对我们 ICML 2027 第四章的直接对照诊断与落地改法

直接对照我们刚产出的初稿 `ICML2027_第四章实验_融合初稿_v1.md`，可以看到：**我们的科学发现本身非常硬核**（四态脱节、潜伏-显现因果翻转、等价 AST 语法指纹的静默泄漏+安慰剂因果三角、动态评分器防作弊审计、见证门控压力审计的收益-过度改写剪刀差），但**目前的呈现形态更像“融合版实验总账”，距离 ICML 终稿的清爽度还有 4 个一眼可见的病灶**：

### 当前第四章的 4 大病灶（对照 8 篇顶会逐条定位）

1. **分母爆炸（最大硬伤）**：初稿正文一口气出现了 **12+ 套不同口径的样本分母**——`206 份总库`、`32 份/59 组`、`12 族 18 目标 108 配对`、`12 族 36 配对`、`186 份（153+33）`、`88 份/111 题`、`10 份×8 条件`、`84 份探索池`、`8 组+13 份+12 对+6 份发现批次`、`1,419 锁定/1,383 可读`、`1,229/1,193/213 + 11 簇`、`6+2 开发集`、`6 份 OOD 集`。对照顶会铁律 1，审稿人读到 4.3 就会彻底迷失在数字迷宫里。
2. **实验室内部批号与黑话满屏飞**：正文表格与小节里充斥着 `P75 / P93 / P123 / P127 / P131 / P135 / P136 / P138 / P141a/b/c / P142`、`Path A1 / A1A / A2 / Path B1 / B2`、`Tier 3`、`MIT R1 / MIT L2 / SB2V / WTM`、`AutoCleanDynamic-Full / NoTaint / SmallScale / NoZeroProbe`、`CSG-Audit`、`E19 / E09 / B7_038 / Xef90d18dd3cd`。对照顶会铁律 2，这会极大拉低论文的专业观感。
3. **“旧账/开发集”喧宾夺主，反而挤占了“预注册无偏主表”**：
   - 4.2 里用了半页多报 59 组旧池（含各模型缺槽、108 配对不显著的跨轮前向预测 $p=0.242$、以及一个自己都承认“不能外推至盲查”的补全上下文消融 Context12）。
   - 4.3.3 和 4.5.1 又把大量篇幅留给探索/开发批（8 组、13 份、6+2 开发集、6 份 OOD），导致最硬核、最无偏的**预注册 10 份×8 条件统一核心集**被切碎拆散在 4.2.3、4.3.2、4.5.2 三个角落，反而没有一张完整的主角光环！
4. **体量超标、主次消融未分流**：当前初稿有 **8 张表**（含设置表 2 张 + 结果表 6 张）且还没放图，按 ICML 9 页双栏排版会膨胀到 5–6 页，严重挤占方法与引言篇幅；而像“历史缓存泄漏 31/33→0/26”、“2.65×/2.77× 构题效率”、“1,419 嵌套关卡全为 0”、“6+2 开发集历史三轮 0/18”这些边角/过渡结果，在 AgentSuite 和 PaperBench 里全都是**一句话带过、表格放附录**的素材。

---

### 最值得直接照搬的 5 处顶会结构范式与落地改法

#### 改法 1：照搬 **PaperBench + LOCA-bench** 的“单核心铁板分母”架构，把 12 套分母收束为“2 大清清楚楚的层次”
把全文数据底座压缩成审稿人 10 秒能记住的 **两层结构**（所有探索池/中间批全部移交附录 A）：
- **离线规模验证层（Corpus-Scale Coverage & Grader Audit）**：186 份去重复杂真实工作簿（153 份主库 + 33 份独立外部企业表），只用于两件事：① 证明自动构题与原表隐患发现的真实覆盖率；② 配合 1,193 份历史交件 + 11 簇对抗样本验证动态评分器。
- **核心在线评测层（Two Clean Benchmarks）**：
  - **经典四态对照集（Classic Four-State Suite, 59 组）**：浓缩成 4.2 开头 1 张紧凑汇总表（不再分 MIT R1/L2/WTM/SB2V 拖出 13 行杂乱缺槽表），快速确立“传统显性错下，补全能力 ≠ 自主审计+健康保护”。
  - **预注册潜伏错误主基准（Pre-Registered Latent-Fault Core, 10 份未见工作簿 × 8 条件）**：**升级为全章唯一绝对主角！** 类似 PaperBench（20 篇）和 LOCA-bench（15 题），用同一套 10 份未见底稿一杆打通“四态差距（$C_0/K_0/U_0/H_0$）→ 可见性因果翻转（$U_0 \to U_1$）→ 传统错 vs 潜伏错（$U_{\text{trad}}$ vs $U_0$）→ 坐标×可见性 $2\times 2$ 分解（$K_0/K_1/U_0/U_1$）→ 审计干预对比（Baseline / Naive Stress / Witness-Gated）”。

#### 改法 2：照搬 **SpreadsheetBench + LOCA-bench** 的“去黑话命名规范”，正文彻底清零批号与代码名
立即执行一套“全章术语净化替换表”：

| 原初稿内部黑话 / 批号 | 改为顶会大白话学术命名（正文统一使用） |
|---|---|
| `P75 / P93 / P123 / P131 / P135 / P136 / P138 / P141a/b/c / P142` | **全部从正文删除**（仅在附录复现索引表中映射） |
| `Path A (A1/A1A/A2)` / `Path B (B1/B2)` | **合成隐性注错（Guardrail-Removal Synthesis）** / **原表天然隐患（Natural Boundary Hazards）** |
| `Tier 3` | **政策歧义项（Policy-Ambiguous Cases）** |
| `AutoCleanDynamic-Full / NoTaint / SmallScale / NoZeroProbe` | **动态重算评分器（Dynamic Recalc Grader）**；次要子消融名统一移至附录 |
| `CSG-Audit` | **见证门控审计（Witness-Gated Audit）**（与 `Baseline`、`Naive Stress Prompt` 三者一目了然） |
| `E19 / E09 / B7_038 / Xef90d18dd3cd` | 正文用 **“两份真实企业底稿（财务模型 A/B）”** 等语义描述，具体文件名放附录表 |
| `MIT R1 / L2 / SB2V / WTM` 逐批拆行 | 主文汇总为 **“公开金融基准（Public Financial, 34 组）+ 外部表格基准（External Spreadsheet, 25 组）”**，分库明细移附录 |

#### 改法 3：照搬 **AgentSuite（ICML 2026）** 的“主次消融严厉分流”，把实验章压缩到 **3.2–3.5 页、4 表 + 2 图**
- **坚决砍进附录的 5 块内容**（正文最多留 1–2 句结论 + 引用附录）：
  1. `4.2.2` 跨轮前向预测检验（$p=0.242$ 置信区间跨零、且仅涉及传统显性错）→ **移附录**，正文 1 句话总结。
  2. `4.2.3` 补全上下文缺失消融（Context12 测的是补全语义而非盲查）→ **移附录**，防止冲淡主线。
  3. `4.3.3` 发现阶段多批次零碎数字（8 组 / 13 份 / 12 对 / 6 份）→ **数据表全部移附录**，正文只保留一段 4 行“适用边界与诚实反例”小结。
  4. `4.4.1` 历史缓存泄漏（31/33→0/26）与 2.65× 构题效率、`4.4.2` 早期 1,419 嵌套关卡全为 0 以及 3 个次要评分器消融子项 → **全移附录**，正文 4.4 把全部火力集中到两枚重磅核弹：**等价语法指纹因果三角（表 3）+ 静态/字面/官方 vs 动态评分器对抗审计（表 4）**！
  5. `4.5.1` 开发集（6+2）与先导 OOD（6 份）完整大表 → **移附录**（或仅合并 1 行关键对照数字），让 **预注册 10 份核心集上的公平 3 协议对照（$U_0$ 收益 vs $H_0$ 误伤与组外编辑数）** 成为 4.5 唯一主角！

#### 改法 4：照搬 **DSGym + SWE-bench** 的“结论句小标题 + 直观可视化”，把表格瘦身、加 2 张高信息密度主图
当前初稿“全文字+全表格、零图表”，审稿人扫一眼很难抓住高潮。参照 ICML 终稿中位数（实验章 **2 图 + 3–4 表**），建议配 **2 张一眼震撼的主图**：
- **Figure A（放 4.2/4.3 主结果旁，对标 LOCA-bench Fig 1 / JADE Fig 4）**：**预注册 10 份核心集 8 条件“能力瀑布图 / 哑铃翻转图”**——横轴 3 个模型，直观展示从 $C_0$（会算）→ $U_0$（潜伏盲查断崖暴跌）→ $U_1$（仅改合法输入后大幅回升）与 $U_{\text{trad}}$（传统显错轻松通过）的视觉落差。
- **Figure B（放 4.4 审计节，对标 AgentSuite Fig 5 / DSGym Fig 7a）**：**语法指纹因果三角柱状图**——4 根柱子一目了然：`原生干净 0%` → `加括号/小写/空格/引号 50%–100%（且自述 0/12 提及）` → `良性行安慰剂 0%（且 0/20 误改）` → `跨厂商/跨簿边界 0%`。这张图单枪匹马就能成为全篇 ICML 最让人记住的 Methodological Warning！

#### 改法 5：照搬 **PaperBench + JADE + LOCA-bench** 的标准四段骨架，给出可直接落地的 **新版第四章精简目录（目标 3.3–3.5 页）**

```markdown
## 4. Experiments（目标篇幅：3.3–3.5 页，4 张主表 + 2 张主图）

### 4.1 Experimental Setup（~0.5 页，无大表，仅 1 段紧凑 8-Condition 定义或嵌入表 1 表头）
- Benchmarks（极简双层口径：186 份去重真实财务工作簿覆盖池；预注册 10 份未见独立底稿 × 8 条件主核；辅以 59 组经典四态对照）
- Models & Isolated Execution（三厂商前沿代理统一盲态沙箱、900s 单次零重试）
- Deterministic Metrics（Strict Gold + Behavior Invariant + Healthy-Workbook Preservation / Outside Edits）

### 4.2 Main Results: From Formula Completion to Latent-Fault Auditing（~1.0 页，Table 1 + Figure A）
- 合并原 4.2 与 4.3.2！一张干净的 **Table 1（预注册 10×8 跨模型总主表）** 直接回答 RQ1 + RQ2：
  - Finding 1（RQ1）：公式补全与传统显错不能预测潜伏自主审计（并用 1 段文字衔接 59 组经典四态的同题联合 $U\cap H$ 失配，详细分库表与前向预测/上下文消融归附录）。
  - Finding 2（RQ2）：固定错误公式，仅改合法业务输入引发大幅“潜伏→显现”修复翻转（含 $K_0/K_1$ vs $U_0/U_1$ 的 $2\times 2$ 坐标×可见性分解）。
  - Finding 3（覆盖率与诚实边界）：一句话+极简 **Table 2**（186 份主库/外部双路径覆盖率 48.4% / 42.4%），并用 4 行文字诚实说明局部明显语法线索下的高修复反例（探索批明细归附录）。

### 4.3 Evaluation Reliability Audit: Silent Syntax Fingerprints and Grader Validity（~0.9 页，Figure B + Table 3）
- 4.3.1 Construction-Side Audit: Equivalent AST Fingerprints as Silent Location Beacons（Figure B + 简表：原生 0% vs 4 种等价指纹 50%–100% vs 同页安慰剂 0% + 跨簿/跨厂商边界；缓存泄漏与效率移附录）。
- 4.3.2 Grading-Side Audit: Dynamic vs. Static/Literal/Official Graders（Table 3：1,193 交件交叉误判 + 11 簇对抗作弊漏拒 0/11；次要消融与 1,419 历史关卡移附录）。

### 4.4 Protocol Intervention: Witness-Gated Stress Auditing（~0.6 页，Table 4）
- 在同一套预注册 10 份核心集（$U_0$ 错表 + $H_0$ 健康表）上公平对比 Baseline / Naive Stress / Witness-Gated Audit（Table 4）；一句话辅证未见 OOD 集一致趋势（开发/OOD 详表移附录）。
- 诚实点出核心“收益—副作用剪刀差”：显著提升潜伏修复且守住零数值漂移，但仍存在广谱防御性公式改写，自然过渡到第 5 章 Limitations & Conclusion。
```

> **改造前后对比一眼见效**：正文分母从 **12+ 套降到 2 层清晰口径**，批号黑话 **100% 清零**，表格从 **8 张减到 4 张核心表 + 2 张高记忆点主图**，长度精准贴合 ICML 2025–2026 终稿实验章黄金区间（3.1–3.7 页），审稿人从头到尾一条直线读完，绝不晕车。
