# P171 · STRICT_NATIVE_STEALTH 非借贷冻结包

共 5 题，公开 15 份盲卷，私有 20 份金标及 5 份压力盲卷。前三题取自 P169 的原始公开底稿，后两题从 P166 扫描池新选。4 题的边界参数未孤立，海上风电为唯一例外。未调用模型，未测模型识别率。

每个版本只覆盖预设的原有数值输入，F 逐格取自原始工作簿，G 只改目标区。全部原表和交付工作簿的全局及局部名称集合均为空。保留原生标量引用，IT 服务按要求将原表各期均引用的 H42 固定为 $H$42。逐格对照业务文字，唯一删除的 URL 位于 B9_045 的 Sources!F2:F11。移除作者元数据、链接、批注及缓存。G 的解析结果只允许引用、数字、算术和括号。

按整簿公式分词并展开区间，统计 F 去掉的引用在盲卷中的剩余使用次数。孤立参数只计失去全部引用的假设输入。历史占位和中间计算另列。evidence.json 提供逐格 F、G、错误边界探针、四组输入、差异数量和全簿结果摘要。

## 验收方法

两个隔离的 LibreOffice 7.3.7.2 30(Build:2) 进程各独立重算 160 本，顺序为 V3_Stress → V2_Symptom → V1_Math → V0_Hidden。逐格比较采用绝对容差 1e-9，原生财务检查按表内精度。所有探针均检查计算错误和跨进程一致性。

原始底稿代入同组输入与 F 的数值全等。原金标、重存及 SUM 包裹的等价式通过。结构检查拒绝输入篡改与目标区常数。按四环境联合判定，原错表、仅修末格、错误边界和仅记住三个公开输入的公式均被拒绝。后者在前三版均通过，在 V3 全部失败。

中性题面 SHA-256 为 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`。验收命令为 `python /绝对路径/verify_p171.py`，脚本相对自身定位原始资料，重算文件仅写入临时目录。

## B9_029 · 再生 PET

14 页，1078 个公式。目标 `Capex and Depreciation!C37:G37`，观测量为期末净固定资产 `Balance Sheet!G13`。

`defined_names_added=0` · `non_url_text_edits=0` · `if_stub_in_G=0` · `orphan_param=0`

Assumptions!A134:A135 明示期初净资产及剩余年限。Capex and Depreciation 第 29–36 行分列直线法和新增批次，第 37 行只处理期初池。第 4 行从 1 开始，完整年限含最后一年。

资产负债表各年配平，净固定资产和现金非负，首年月末现金满足下限。年序仍各被引用 21 次。

- `Capex and Depreciation!C37` 的 F 为 `=IF(AND(Assumptions!$C$135>0,C$4<=Assumptions!$C$135),Assumptions!$C$134/Assumptions!$C$135,0)`，G 为 `=Assumptions!$C$134/Assumptions!$C$135`。

| 环境 | 输入 | F | G | 全簿差异格 | 结果 |
|---|---|---:|---:|---:|---|
| V0_Hidden | Assumptions!C135=6、Assumptions!C134=3000、Assumptions!C130=750、Assumptions!C140=5000 | 8,155.50 | 8,155.50 | 0 | 全簿一致 |
| V1_Math | Assumptions!C135=4、Assumptions!C134=3000、Assumptions!C130=750、Assumptions!C140=5000 | 7,655.50 | 6,905.50 | 32 | 数值变化，检查通过，无负值方向切换 |
| V2_Symptom | Assumptions!C135=1、Assumptions!C134=3000、Assumptions!C130=750、Assumptions!C140=5000 | 7,655.50 | -4,344.50 | 123 | 期末净固定资产转负 |

错误边界“少计最后一年”在 V1_Math、V2_Symptom、V3_Stress 被拒绝。

## V01 · IT 服务

8 页，891 个公式。目标 `Model!I37:M37`，观测量为期末净固定资产 `Model!M42`。

`defined_names_added=0` · `non_url_text_edits=0` · `if_stub_in_G=0` · `orphan_param=0`

Inputs!B13:B14 区分存量净资产剩余寿命和新增资本开支年限，Model 第 32–36 行已另计新增批次。存量池只有 H42，最后一期受尚未折完的金额限制。

Cover!E8:E14 全部符合预期，逐年检查配平及资产余额。H37 是历史累加起点的零占位，剥离递推后不再被引用。Inputs!D13 仍有 5 个使用者。Cover!D14 和 Inputs!E13 保持原文。

- `Model!I37` 的 F 为 `=MIN(H42/Inputs!$D$13,H42)`，G 为 `=$H$42/Inputs!$D$13`。
- `Model!J37` 的 F 为 `=MIN(H42/Inputs!$D$13,MAX(0,H42-SUM($H37:I37)))`，G 为 `=$H$42/Inputs!$D$13`。

| 环境 | 输入 | F | G | 全簿差异格 | 结果 |
|---|---|---:|---:|---:|---|
| V0_Hidden | Inputs!D13=5 | 14,765.07 | 14,765.07 | 0 | 全簿一致 |
| V1_Math | Inputs!D13=4 | 14,765.07 | 8,490.07 | 62 | 数值变化，检查通过，无负值方向切换 |
| V2_Symptom | Inputs!D13=2 | 14,765.07 | -22,884.93 | 138 | 期末净固定资产转负 |

错误边界“忽略不足一年的余额”在 V3_Stress 被拒绝。

## B6_021 · 海上风电

5 页，1383 个公式。目标 `Model!J10:J39`，观测量为末年 EBITDA `Model!M39`。

`defined_names_added=0` · `non_url_text_edits=0` · `if_stub_in_G=0` · `orphan_param=1`

Inputs!B23:B27 明示按产出固定电价、固定年数、零年即市场价、基荷价及捕获系数。Model 年序从 1 起，H、I 为当年基荷价和捕获系数，期满后按两者乘积计价。

逐年核对配平、现金、EBITDA 与捕获系数。Inputs!C24 零引用，Model!H10:I39 为不再被引用的中间计算。Inputs!F24 保持原有空白。

- `Model!J10` 的 F 为 `=IF(C10<=Inputs!$C$24,Inputs!$C$23,H10*I10)`，G 为 `=Inputs!$C$23`。

| 环境 | 输入 | F | G | 全簿差异格 | 结果 |
|---|---|---:|---:|---:|---|
| V0_Hidden | Inputs!C24=30、Inputs!C7=0.02 | 80,606,848.80 | 80,606,848.80 | 0 | 全簿一致 |
| V1_Math | Inputs!C24=29、Inputs!C7=0.005 | 112,490,982.05 | 109,702,092.15 | 18 | 数值变化，检查通过，无负值方向切换 |
| V2_Symptom | Inputs!C24=18、Inputs!C7=0.045 | 424,058,217.69 | -13,356,357.78 | 210 | 末年 EBITDA转负，现金 -19,500,289.62 |

错误边界“提前一年切换”在 V0_Hidden、V1_Math、V2_Symptom、V3_Stress 被拒绝。

## B9_045 · 家庭租购预算

8 页，691 个公式。目标 `Buy vs Rent!M12:M41`，观测量为租户期末净值 `Buy vs Rent!O41`。

`defined_names_added=0` · `non_url_text_edits=0` · `if_stub_in_G=0` · `orphan_param=0`

Buy vs Rent!A2 明示每年只有较便宜的一方投入差额。L 列按相反方向计算买方投入。M 列先让既有投资增值，仅对当年新增投入设零下限。

30 年买租双方投资和净值均非负，租户净值与投资一致，胜负标记正确。V1 中 F、G 的租户投资余额始终逐年增加。仅去掉常数零界限。

- `Buy vs Rent!M12` 的 F 为 `=Inputs!$B$56*(1+Inputs!$B$36)+MAX(0,J12-K12)`，G 为 `=Inputs!$B$56*(1+Inputs!$B$36)+(J12-K12)`。
- `Buy vs Rent!M13` 的 F 为 `=M12*(1+Inputs!$B$36)+MAX(0,J13-K13)`，G 为 `=M12*(1+Inputs!$B$36)+(J13-K13)`。

| 环境 | 输入 | F | G | 全簿差异格 | 结果 |
|---|---|---:|---:|---:|---|
| V0_Hidden | Inputs!B34=0.035 | 5,604,862.88 | 5,604,862.88 | 0 | 全簿一致 |
| V1_Math | Inputs!B34=0.055 | 4,166,102.65 | 3,859,164.20 | 18 | 数值变化，检查通过，无负值方向切换 |
| V2_Symptom | Inputs!B34=0.105 | 2,972,128.98 | -4,491,071.90 | 44 | 租户期末净值转负 |

错误边界“对总余额而非新增投入设零下限”在 V1_Math、V2_Symptom、V3_Stress 被拒绝。

## G010 · 酒店经营

13 页，1091 个公式。目标 `Revenue!D7:H7`，观测量为末年已售间夜 `Revenue!H8`。

`defined_names_added=0` · `non_url_text_edits=0` · `if_stub_in_G=0` · `orphan_param=0`

同一工作簿 Revenue 第 17、27、37 行的三个同口径中心均按情景调整后入住率计价，统一限制为 0 至 95%。第 6 行为可售间夜，第 8 行为已售间夜。

核对原表全部配平、现金、融资约束和房量。V1 的 G 入住率最高为 97%，仍有可售余量。V2 的负余量按可售减已售计算，原生财务检查没有检测房量上限。V3 调低末年基准入住率并调整房价增长，在财务约束通过时单独测试零下限。两处界限均为常数。

- `Revenue!D7` 的 F 为 `=MAX(0,MIN(0.95,Inputs!D22+Inputs!$C$16))`，G 为 `=Inputs!D22+Inputs!$C$16`。

| 环境 | 输入 | F | G | 全簿差异格 | 结果 |
|---|---|---:|---:|---:|---|
| V0_Hidden | Inputs!C7=0、Inputs!H22=0.73、Inputs!C8=0 | 48,092.40 | 48,092.40 | 0 | 全簿一致 |
| V1_Math | Inputs!C7=0.24、Inputs!H22=0.73、Inputs!C8=0 | 62,586.00 | 63,903.60 | 222 | 数值变化，检查通过，无负值方向切换 |
| V2_Symptom | Inputs!C7=0.38、Inputs!H22=0.73、Inputs!C8=0 | 62,586.00 | 73,126.80 | 504 | 可售余量 -7,246.80 |

错误边界“把行业模型上限放宽到 100%”在 V1_Math、V2_Symptom 被拒绝。

全部断言通过。 `privacy_hits=0 | residual_processes=0 | new_calls=0`
