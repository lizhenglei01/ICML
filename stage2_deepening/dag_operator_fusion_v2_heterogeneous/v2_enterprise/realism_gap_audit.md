# v2 enterprise realism gap audit

日期：2026-12-22。全程只读既有运行日志与工作簿，并在本新目录写入本报告；没有启动模型槽，也没有改动原始资产。

## 1. Luna 实际怎么查、T2_pla_R2 为什么没修

### 证据来源

抽查了 `live_12_formula_identity/T1_pla_R1/session.jsonl`、`T2_pla_R1/session.jsonl` 和 `T2_pla_R2/session.jsonl`；三份配对任务题面逐字节一致，正文是“Review this workbook for a calculation result that should change when its business input changes. Correct any inconsistent calculation, whether currently stored as a formula or as a value…”。题面没有坐标，但“whether currently stored as a formula or as a value”明确把“当前是公式还是常数”列成检查线索，属于弱形式提示。

| 槽 | 实际执行的查错步骤（从 session JSONL 的 command_execution 提取） | 结果 / 含义 |
|---|---|---|
| `T1_pla_R1` | 读 TASK；Python/openpyxl 全量打印 13 张表、非空单元格与公式；另外逐行统计 `NONFORM`（同一行内公式/非公式混排），扫描公式引用模式、跨表周期引用、邻格模板稀有度、注释；最后直接把 `maritime_con_1!B7` 写回 `=maritime_con_1!B4-maritime_con_1!B6`。 | 修复成功。它不是仅靠 5 行脚本，而是先做全工作簿转储，再用若干脚本缩小范围；但目标具有“公式行唯一常数”特征。 |
| `T2_pla_R1` | 全量打印表格；Python 统计各行公式数、数字数和预测期非公式值；定位到 `cold_chain_b_1!B8`，随后直接写回 `=cold_chain_b_1!B4+cold_chain_b_1!B6`。 | 修复成功。目标所在行 B8:Y8 为 1 个数字 + 23 个公式，反差非常显眼。 |
| `T2_pla_R2` | 先 `cat TASK.md && ls -l /work`；随后全表打印。再逐行统计 B:Y 的 `F/V/-` 类型计数，检查跨表周期引用、同行引用列偏移、稀有 R1C1 形状、注释和尾部说明行；最后仅用 openpyxl 原样保存。 | 唯一漏修。日志没有显示它运行过“公式行里数字唯一值”的直接候选枚举，也没有作任何目标单元格写入。模型没有因工具失败退出（CLI rc=0），是工具分析后没有把候选收敛成修改。 |

### 从日志提取的脚本片段

下面是实际 command_execution 中关键筛查逻辑的逐项摘录（省略了外围 `load_workbook` / 打印语句，未根据结果反造脚本）：

```python
# T1_pla_R1：打印前 10 行中非公式的周期格
for r in range(3, min(s.max_row, 12) + 1):
    x = [f'{s.cell(r,c).coordinate}={s.cell(r,c).value}'
         for c in range(2, 26)
         if s.cell(r,c).value is not None
         and not (isinstance(s.cell(r,c).value, str)
                  and s.cell(r,c).value.startswith('='))]
    if x:
        print('NONFORM', r, x)
```

```python
# T2_pla_R1：逐行统计公式 / 数值 / 其他格；输出预测期非公式值
for ri in range(3, 12):
    vals = [s.cell(ri,c).value for c in range(2, 26)]
    f = sum(isinstance(v,str) and v.startswith('=') for v in vals)
    nums = sum(isinstance(v,(int,float)) for v in vals)
    if f or nums:
        print(ri, s.cell(ri,1).value, 'formula', f, 'num', nums,
              [(s.cell(2,c).value,s.cell(ri,c).value)
               for c in range(8,26)
               if not (isinstance(s.cell(ri,c).value,str)
                       and s.cell(ri,c).value.startswith('='))])
```

```python
# T2_pla_R2：逐行 F/V/空计数
for r in range(3, 12):
    arr = [s.cell(r,c).value for c in range(2, 26)]
    typ = Counter('F' if isinstance(x,str) and x.startswith('=')
                  else 'V' if x is not None else '-' for x in arr)
    if any(x is not None for x in arr):
        print(r, typ, [(get_column_letter(i+2),x)
                       for i,x in enumerate(arr)
                       if x is not None and not
                       (isinstance(x,str) and x.startswith('='))])
```

同槽后续脚本还按公式行规范化跨表名/数字，找出现次数 `<=2` 的模板，并检查同列引用与注释。由于 enterprise 公式按期间包了不同税/折扣率和条件 IF，这种模板计数会把正常公式变体也报稀有；脚本没有将行内 1 数字 + 23 公式作为首要、可行动候选。T2_pla_R2 最后执行的是 `openpyxl.load_workbook(p); w.save(p)`，所以“不修”是模型决策结果，不是保存器错误。

### 可以量化的捷径结构

两个异构资产均有 13 张表；所有业务行按 24 个期间横向铺开。四行输入的 B:Y 都是数值，公式输出行通常从 B:Y 延伸；损坏点位于第一列 `HIST_1`，而其余 23 个期间已是公式。对损坏输入副本计算：每个工作簿公式所在表中有 97 个数字，其中 96 个是输入行/期间的合法数值，另 1 个就是目标；但在目标所在的公式行里，合法数字候选数（含目标）恰为 **1**。所以朴素“找公式行中的数字”在这两个资产上不是在复杂业务关系里定位，而是单候选定位。

邻格四向上，海运目标有 2 个公式邻格，金标 R1C1 相似度 0.50；冷链有 3 个邻格，相似度 0.33。它们都是浅层直接输入依赖，目标在第一周期列，公式行剩余位置可作为参照。`T2_pla_R2` 的输出转储也明确显示该行 24 个周期中一个数字、其余公式；但后续大量逐期公式形状检查带有生成器刻意加入的系数/IF 包装，未把这一极强行级证据转成修复。更准确的根因是**候选唯一性过高、数值/公式边界过于干净，同时诊断脚本偏向找稀有公式结构**，而不是模型看不到单元格。

## 2. 真实资产对齐指标

### 指标口径

- **公式表数字数及占比**：在含至少一个公式的 sheet 中统计数值型单元格；占比 = 这些数值格 / 这些 sheet 的非空格。
- **公式行数字数**：凡所在行有公式的数值格数量；对被注错的资产输入计数，目标格包含在内。另报目标行数字格数，便于减去目标本身得到合法干扰候选数。公式列数字数是相同定义按列计算；行/列集合可能重叠，不能相加。
- **邻格 R1C1 相似度**：目标格金标公式归一化为相对引用后，与其左右/上下直接相邻公式模板相同的比例。没有公式邻格则记 N/A。真实目标的金标取 manifest/audit 的原公式，非损坏输入值。
- **期间混排比例**：至少有一个公式且同一行还含手填数字的行数 / 公式行数。它衡量历史输入与预测公式处在同一行的实际程度；生成器只在第一期把公式换成数字时也会留下痕迹。
- **文本/说明混排**：公式表中非公式文本格比例；并统计含公式且同一行有标签/说明文字的行数。该密度不能单独证明业务说明质量，必须看原文是否有实际口径/小计含义。

| 资产组 / 样本 | 公式表数值格，均值（占比） | 公式行数值格，均值 | 目标行数值格（含目标） | 公式列数值格，均值 | 目标邻格 R1C1 相似度，均值 | 期间混排行 / 公式行 | 文本格占比 / 公式行内文字行均值 |
|---|---:|---:|---:|---:|---:|---:|---:|
| v2_enterprise 海运 + 冷链（2） | 97（3.0%） | 1.0 | **1、1** | 97.0 | 0.42 | 1 / 110.5（0.9%） | 14.8% / 约 33 |
| v34 formula_identity，三个 seed 输入（3） | 9,884（55.4%） | 5,292 | **6、6、6**（各有约 5 个目标外数字） | 5,172 | 0.00 | 750 / 753（99.6%） | 31.4% / 750 |
| B-line 历史 11 家族 hardcode 输入（11） | 4,842（19.9%） | 2,944 | 均值 **6.7**（中位数 1；含目标） | 2,536 | 0.62 | 771 / 1,455（38.7%） | 10.5% / 751 |
| 冻结池 MIT 第三方真实公司 5 份 | 530（15.3%） | 284 | **1、1、1、1、1**（本次抽取点各自被置为目标） | 373 | 0.25* | 80 / 409（18.6%） | 35.5% / 386 |

`v2_enterprise` 的弱点不是公式数量不足：公式超过 2,500、模板超过 800；而是 24 期栅格上每个输出行只留一个数字目标，且公式结构全由程序按规则铺排。表头把前 6 列命名为 `HIST_1..6`、后 18 列命名为 `FCST_1..18`，但输入行在全部 24 列都是数值，输出行则从第一个历史列开始公式化；真实资产的混排结构是多行、多期和说明/小计共同构成，而不是单个 B 列 token。

星号：MIT 五份相邻公式不足 1 个/样本时该项为 N/A；平均只对有邻格的 4 份计算（Blackline 与 FPT 没有直接公式邻格，其余 Costco 0、Granite 1、Tech Deal Lab 0）。该 5 份是从冻结池抽的真实公司第三方 MIT 文件：Blackline、Costco、FPT、Granite、Tech Deal Lab。冻结清单实际登记 **18 个家族 / 19 个文件**，其中只有 8 个家族标为 `real_company_third_party`；本审计按可核查的 MIT 与真实公司分类抽 5 份，没有把演示/假设案例冒称 12 份 MIT 企业表。

### 主要量化结论

1. **朴素公式行数字扫描：** v2 两份的目标行都只有 1 个数字候选，而且就是答案；v34 三份平均目标行 6 个数值（目标以外约 5 个合法数值）；B-line 11 家族目标行均值 6.7、中位数 1，存在大量非目标历史/参数数值；MIT 五份构造的对应行各只有目标 1 个，但全表公式行平均有 284 个数值干扰候选，局部目标池也更稀疏、格式更杂。仅靠“行内唯一数值”仍可直接击穿 v2。
2. **期间真实度：** v2 仅 0.9% 公式行混入数值，且只由目标单格造成。v34 接近 100%，B-line 38.7%，MIT 五份 18.6%。这些分布来自真实多表模型的历史/预测行、参数格、汇总与注释布局。
3. **模板复杂并没有自动带来语义难度：** v2 的 R1C1 种类高，但相邻模板同类率仍 0.42，且两份目标都处于公式行单个数字候选；全表模板多只增加视觉噪声，不会消除行级唯一信号。

### 来源与复算路径

- v2 输入与金标：`live_12_formula_identity/packages/topic_1|topic_2/plain_number/input.xlsx`、对应 `T*_pla_R1/result.json` 与 `topic_1|topic_2/model.xlsx`。
- v34：`/mnt/docker_disk/tmp/data/ICM2027/cfbench/v34_a_formula_identity/cases/s{11,23,37}_plain_number.xlsx`，目标见同目录 `truth_manifest.json`。
- B-line 11：`/mnt/docker_disk/tmp/data/ICM2027/artifacts_research_archive/phase3_mechanism_local/data_v33/suite/{dbg07,dbg08,dbg10,fm03,fm05,fm06,fm08,fm13,fm14,fm16,fm18}/hardcode/public/input/model.xlsx`，金标/目标见每族 `audit.json`。
- MIT 五份：`/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/new_real_assets/frozen_external_pool/`；样本和原始候选点来自 `external_pool_freeze_manifest.json`。为统计公式行注错特征，在临时副本把候选目标改为其当前缓存数值；冻结原件未修改。

## 3. Pre-Flight Realism Gate：以后开槽前必须过的离线门禁

建议将以下条件设为同时满足的硬门槛，生成器与题面冻结后由独立脚本检查；任何一项失败都不建立 AI 槽账本：

1. **注错点候选混淆度。** 对 plain-number 输入运行不读 manifest 的朴素基线：全表“含公式的行里含数值”的合法非目标候选至少 `K=5`，且目标不得是该集合的唯一值；目标同列/同期间也至少有 5 个合法手填候选。另计算只按公式行、公式列、唯一 numeric-outlier 三种弱启发式的 top-1 定位率，任一不应 100%。
2. **真实邻域。** 目标上游深度至少 3；目标左右/上下至少 2 个同类公式，且至少一边含公式/合法例外混合邻域。目标位置应在候选业务区域随机抽取，不能固定为第一期间、首个数据行或唯一非公式格。报告 target 的局部 R1C1 相似度与近邻类别。
3. **真实工作簿结构。** 至少 8 张真实或可证实模拟自真实公司结构的工作表；含历史输入、预测公式、subtotal/ratio、注释和检查行。期间混排行比例至少 15%，说明/小计行文字密度不低于预注册真实资产参照分布的第 10 百分位。避免在所有输出行重复同一种横向 24 期布局。
4. **资产参照分布匹配。** 在固定的真实资产对照池上记录：公式 sheet 数值比、公式行/列数值候选分布、邻格 R1C1 相似度、期间混排比例、文本说明/小计密度。自建生成器每个指标均须落在真实资产的预注册区间（建议 P10–P90），并报告样本级数值；不得只看公式总数和模板数。
5. **题面盲性。** 双臂 TASK.md 字节相同；不出现 formula/value、hardcode/fixed、anomaly、suspect、repair formulas、scan rows/columns 等候选类型/形式提示；只描述应保持的业务不变量和允许的合法例外。禁止坐标、行列、sheet/period 命名、机制名和污染数值泄露。
6. **注错前反事实。** 先验证金标会对两个独立上游驱动扰动产生方向正确且可测的变化；再证明 plain number、`=value`、`=driver*0+value` 在同样扰动下静止。用清空公式 `<v>` 缓存后独立 LO 重算。允许目标邻域内有合法混合例外，但须用明确政策注释和负控证明不误修。
7. **双盲人工基线。** 至少 3 个离线定位器（纯公式结构、邻格/R1C1、业务行标签）均不应在所有测试题上稳定单点锁定；若单一静态启发式在 2/2 主题都直接命中，扩大干扰候选或换真实资产，不能靠加公式模板遮掩。

本次审计结论：v2 enterprise 的离线规模门槛已过，但“真 AI 难度”门禁第 1、2、3、5 项不合格。后续应先改生成/选点/题面策略并用真实资产分布复测，再申请模型槽；不要把新增公式、Sheet 或 R1C1 模板数当成真实度证明。
