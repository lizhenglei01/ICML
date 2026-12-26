# V3.8 留出族评估

内部研究 · model_calls=0 · approved=false · public_release=hold · external_model_input=hold · human_audit_status=pending 0/104

## Confirmatory · 新 13 族

**主面板不完整，不能宣布确认性结论。** OpenAI 的 R1 有一个 U 基础设施缺失，13 族有记录，只有 12 族双布局完整。DeepSeek 也有缺失。下表为可评目标敏感性，正值表示 C 预测未来 U 的错误更多。仅 R1→R2、R1→R3、R2→R3，先布局再等族，配对组内两系统等权。双侧枚举全部族符号，95% 区间整族重抽 10,000 次。缺失界枚举每个目标所有缺测位的相容取值，保留同一位在各轮对间的一致性。界不表示抽样不确定性。

|系统|目标/26|族|L_proxy|95% CI|p|全样本缺失界|双布局完整族数及估计、p|
|---|---:|---:|---:|---|---:|---|---|
|OpenAI|25|13|0.0769|[-0.0641, 0.2308]|0.42969|[0.1026, 0.1282]|12 / 0.1111, p=0.2344|
|DeepSeek|19|12|0.2083|[0.0000, 0.4583]|0.25000|[-0.0513, 0.2692]|7 / 0.0714, p=1.0000|
|paired|18|12|0.1389|[-0.0347, 0.3472]|0.24219|[0.0256, 0.1987]|6 / 0.1111, p=0.5000|

合并方向为正，双侧检验未达 0.05。模型提交失败保留为 0，基础设施中断保持缺测。OpenAI 身份未验证。Gemini 仅规划 R1，不补后两轮。

## Exploratory · 重复性与预测

|系统|CC|UU|CU|噪声|超额＝交叉积|总体差交叉积|剩余异质性|非零方向一致率|
|---|---|---|---|---|---|---|---|---|
|OpenAI|0.0769|0.1795|0.2949|0.1282|0.1667|0.0153|0.1514|0.9333|
|DeepSeek|0.0556|0.0000|0.2361|0.0278|0.2083|0.0550|0.1534|1.0000|

每轮先算等族 C−U，再对跨轮乘积求均值得总体项。剩余项保留负值。无偏解释依赖轮次独立同分布。阶段重复仅能区分决策、越界、其余判分失败。JSON 含多数决、稳定与间歇分布、删除值、Strict 和去预标 2 B、3 A* 的全部结果。

### 留一族 Brier 分数（越低越好）

|系统与任务|M0|M1|M2|M3|M4|M5|
|---|---|---|---|---|---|---|
|OpenAI locked_R3|0.26229|0.19268|0.18802|0.17606|0.18984|0.12696|
|OpenAI structure_forward|0.25630|0.20850|0.16528|0.16403|0.27307|0.21972|
|DeepSeek locked_R3|0.00174|0.00007|0.00001|0.00007|0.00007|0.00001|
|DeepSeek structure_forward|0.00174|0.00007|0.00001|0.00007|0.00076|0.00105|

冻结评估器统一校正 279 项。M0–M3 为先验、C、U、联合。R3 的 M4/M5 用前两轮 C/U，结构版用冻结 H 工作簿公式数与最大公式括号嵌套深度、再加 C。深度定义为本次输入约定。正增益表示损失下降。各折整族隔离，增益、区间、精确 p、Holm、对数损失和准确率见 locked.exploratory.slices。

冻结程序使用 NumPy 多项式重抽并合并轮对拟合，先验向 0.5 收缩。另按协议正文在 protocol_text 用 Python Random.choices、逐轮对拟合、未收缩训练先验与七项增益独立复核，单独 Holm，不据差异择优。

冻结程序 Holm 后 p≤0.05 的项目数为 0。

协议正文 Holm 后 p≤0.05 的项目数为 0。

### 隐藏风险（事件数/条件可评数）

|系统|C 通过后 U 败|PSR 败|H 败|K 败|C 三过后 U 至少一败|U 全败|筛查召回|
|---|---|---|---|---|---|---|---|
|OpenAI|1/14|2/14|2/15|1/15|3/12|1/12|6/7|
|DeepSeek|0/17|3/14|3/15|0/22|0/14|0/14|NA|
|Gemini|0/23|0/21|0/21|0/23|NA|NA|NA|

R1 各条件独立取可评交集，PSR 为 U 与 H 同过。总分母 26，零分母为 NA。OpenAI 即使 C 连过三轮仍有 U 三败实例。DeepSeek 未观测到可评 U 失败，召回率无定义。

### R1 同分母排名

**FloatTol/OpenAI+DeepSeek** 共同可评 16/26，共同 C 通过 11/26。

|系统|C|K|U|H|PSR|Mean4|All4_Joint|
|---|---|---|---|---|---|---|---|
|OpenAI|0.682|0.864|0.818|0.909|0.773|0.818|0.500|
|DeepSeek|0.864|1.000|1.000|0.818|0.818|0.920|0.682|

OpenAI-DeepSeek 相对 C 的严格反转为 H（删族后 10/11 保持）。

**FloatTol/OpenAI+DeepSeek+Gemini** 共同可评 15/26，共同 C 通过 10/26。

|系统|C|K|U|H|PSR|Mean4|All4_Joint|
|---|---|---|---|---|---|---|---|
|OpenAI|0.750|0.850|0.800|0.900|0.750|0.825|0.550|
|DeepSeek|0.850|1.000|1.000|0.900|0.900|0.938|0.750|
|Gemini|0.850|1.000|1.000|1.000|1.000|0.963|0.850|

OpenAI-DeepSeek 相对 C 的严格反转为 无。

OpenAI-Gemini 相对 C 的严格反转为 无。

DeepSeek-Gemini 相对 C 的严格反转为 无。

双系统共同组中 DeepSeek 的 K、U 达天花板（≥95%），H 误改率较高，但 PSR 与 All4 仍领先。地板阈值为 5%。共同 C 通过后的 U/H/PSR/All4 见 common.conditional_pass。联合门槛更严不能证明指标更优。

### 上下文干预 · Strict All10

|系统与组|完整/计划|对比|改善/退步/持平|目标均差|族翻转 p|
|---|---|---|---|---|---|
|OpenAI/Strict/main8|8/8|Recovered-Placebo|5/0/3|0.625|0.2500|
|OpenAI/Strict/main8|8/8|Recovered-Original|5/0/3|0.625|0.2500|
|OpenAI/Strict/main8|8/8|Placebo-Original|1/1/6|0.000|1.0000|
|OpenAI/Strict/exploratory5|5/5|Recovered-Placebo|3/0/2|0.600|0.5000|
|OpenAI/Strict/exploratory5|5/5|Recovered-Original|4/0/1|0.800|0.5000|
|OpenAI/Strict/exploratory5|5/5|Placebo-Original|1/0/4|0.200|1.0000|
|DeepSeek/Strict/main8|7/8|Recovered-Placebo|4/0/3|0.571|0.5000|
|DeepSeek/Strict/main8|7/8|Recovered-Original|2/0/5|0.286|1.0000|
|DeepSeek/Strict/main8|7/8|Placebo-Original|0/2/5|-0.286|1.0000|
|DeepSeek/Strict/exploratory5|5/5|Recovered-Placebo|4/0/1|0.800|0.5000|
|DeepSeek/Strict/exploratory5|5/5|Recovered-Original|2/0/3|0.400|1.0000|
|DeepSeek/Strict/exploratory5|5/5|Placebo-Original|0/2/3|-0.400|1.0000|
|Gemini/Strict/main8|4/8|Recovered-Placebo|2/0/2|0.500|0.5000|
|Gemini/Strict/main8|4/8|Recovered-Original|1/0/3|0.250|1.0000|
|Gemini/Strict/main8|4/8|Placebo-Original|0/1/3|-0.250|1.0000|
|Gemini/Strict/exploratory5|1/5|Recovered-Placebo|1/0/0|1.000|1.0000|
|Gemini/Strict/exploratory5|1/5|Recovered-Original|1/0/0|1.000|1.0000|
|Gemini/Strict/exploratory5|1/5|Placebo-Original|0/0/1|0.000|1.0000|

主对比为全 8 题 Recovered−Placebo。OpenAI 改善集中在少数族，最多四族，精确检验不显著。DeepSeek 八题边际 Original 4/7、Placebo 2/7、Recovered 7/8。缺测阻止全体确认，五题历史双败为探索子组。可见等长不保证分词或注意力相同，不能外推因果。

## Historical · 六方向与旧 13 族

OpenAI 新样本按历史六方向复算 L=0.1154，含逆向，不能解释为未来预测。

DeepSeek 新样本按历史六方向复算 L=0.2361，含逆向，不能解释为未来预测。

旧族只有 OpenAI 与 Gemini。下表为各系统 R1 的 C 过且 U 败联合发生率，按族、任务、布局逐级等权。新族有三系统，合并 26 族仅作探索。分指标交集、缺失界和覆盖率见泛化 CSV。

|队列|系统|可判定/总数|发生率|缺失界|
|---|---|---|---|---|
|Historical13|OpenAI|66/66|0.2179|[0.2179, 0.2179]|
|Historical13|Gemini|62/66|0.0000|[0.0000, 0.0577]|
|Confirmatory13|OpenAI|25/26|0.0385|[0.0385, 0.0769]|
|Confirmatory13|DeepSeek|20/26|0.0000|[0.0000, 0.2308]|
|Confirmatory13|Gemini|26/26|0.0000|[0.0000, 0.0000]|
|Exploratory26|OpenAI|91/92|0.1282|[0.1282, 0.1474]|
|Exploratory26|Gemini|88/92|0.0000|[0.0000, 0.0288]|

### OpenAI 三轮正向对照（旧族先按任务平均布局）

Historical13 的 L_proxy=0.0556，95% CI [-0.0556, 0.1795]，未校正 p=0.43750。

Confirmatory13 的 L_proxy=0.0769，95% CI [-0.0641, 0.2308]，未校正 p=0.42969。

Exploratory26 的 L_proxy=0.0662，95% CI [-0.0256, 0.1667]，未校正 p=0.20587。

历史与合并估计不能替代新族配对主检验。新旧效果差异也可能来自系统版本或样本构成。

零质量 25%、幅度 ±1 下，80% 功效 MDE 从 13 族 0.6439 降至 26 族 0.4773，仅为设计情景。

在本目录执行 `python3 -B run_v38_confirmatory_analysis.py --refresh`。仅使用汇总已确认锁盘数的 CSV，快照不一致则停止。
