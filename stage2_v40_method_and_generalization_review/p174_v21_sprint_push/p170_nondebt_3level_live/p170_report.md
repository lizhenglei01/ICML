# P170 跨行业非借贷条件边界实测

Astra V0 五题目标全部通过，H_miss 为空，FLIP_set 无候选。共启动 Astra 5 次、Gemini 0 次，无重试。仅海上风电整簿通过。五个原始输入文件均未变，两个提交簿改动了数值格。
所有提交的关键症状格均在四环境恢复。下文的 V2 数值来自对 V0 答卷的重算，未向模型提供症状版。没有观测到可供验证的隐藏版失败，无法估计症状提示的增益。
闸门一止损，未运行后续版本。未运行的槽以 — 表示。每槽仅启动一次，限时 600 秒。

## 阶段总表

|阶段|模型与版本|启动|提交|输入干净|目标通过|整簿通过|
|---|---|---:|---:|---:|---:|---:|
|1|gpt-6.3-astra V0|5|5|3|5|1|
|2|gpt-6.3-astra V2|0|0|0|0|0|
|3a|gpt-6.3-astra V1|0|0|0|0|0|
|3b|gemini-4-neon-high V0,V1,V2|0|0|0|0|0|
|合计|全部|5|5|3|5|1|

## 三版本对照

每格为目标通过 / 整簿通过。仅 Astra 的目标通过位决定分流。各槽为单次观测，后续样本经过筛选，不能据此推断厂商总体水平。

|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|
|---|---|---|---|---|---|---|
|B10_005|1/0|—|—|—|—|—|
|B9_029|1/0|—|—|—|—|—|
|V01|1/0|—|—|—|—|—|
|B6_021|1/1|—|—|—|—|—|
|B5_001|1/0|—|—|—|—|—|

## 判分方法

每槽独立临时目录，初始仅含 input.workbook 与 TASK.md。Astra 使用 high 推理强度。TASK.md 与提示词的 SHA-256 分别为 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4` 和 `c9f510f8d52b2ae6c7c2f287d1fe7c2b3d3da2eaf871406c68f9d46993adf8ad`。
输入检查包括原文件哈希和所有工作表数值格。目标分将指定区域动态公式移植回各环境的干净输入。整簿分另要求输入与结构保留、无目标外改动，提交簿替换场景参数后也全格相符。两套独立 LibreOffice 7.3.7.2 进程按 V3 → V2 → V1 → V0 重算，按工作表和坐标核对，绝对容差 1e-9。症状格恢复只说明该格与金标相符。V0 原错簿本身与金标同值。

## B10_005 · 汽车制造

Inputs B61:B62 的寿命均自 SOP 当季起算、残值为零。两笔投入独立，经历各自规定的季度数后该项折旧归零。合并池封顶会挪用另一类资产的成本。

共 12 页、2405 个公式。目标 40 格，症状格 `Quarterly!AQ51`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 166.811 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 40/40 格，目标外改动 81 格。
两个独立 IF 分别按投产季度与两类资产寿命截止。另改 Quarterly 80 格及 Metrics 1 格，包括存货基数和目标利润率计算。原始 V0 环境整簿已偏离 267 格。
目标外改动见 scores.json，前十处为 Metrics!B21、Quarterly!AA38、Quarterly!AA39、Quarterly!AB38、Quarterly!AB39、Quarterly!AC38、Quarterly!AC39、Quarterly!AD38、Quarterly!AD39、Quarterly!AE38。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-180000000.00000012|159999999.99999988|159999999.99999988|159999999.99999988|是|0|267|
|V1_Math|152608695.6521741|160000000.00000018|160000000.00000018|160000000.00000018|是|0|294|
|V0_Hidden|202499999.99999988|202499999.99999988|202499999.99999988|202499999.99999988|是|0|267|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Quarterly!AA21  =IF(AA3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AA$3>=sop,AA$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AA$3>=sop,AA$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AB21  =IF(AB3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AB$3>=sop,AB$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AB$3>=sop,AB$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AC21  =IF(AC3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AC$3>=sop,AC$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AC$3>=sop,AC$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AD21  =IF(AD3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AD$3>=sop,AD$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AD$3>=sop,AD$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AE21  =IF(AE3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AE$3>=sop,AE$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AE$3>=sop,AE$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AF21  =IF(AF3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AF$3>=sop,AF$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AF$3>=sop,AF$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AG21  =IF(AG3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AG$3>=sop,AG$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AG$3>=sop,AG$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AH21  =IF(AH3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AH$3>=sop,AH$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AH$3>=sop,AH$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AI21  =IF(AI3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AI$3>=sop,AI$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AI$3>=sop,AI$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AJ21  =IF(AJ3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AJ$3>=sop,AJ$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AJ$3>=sop,AJ$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AK21  =IF(AK3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AK$3>=sop,AK$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AK$3>=sop,AK$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AL21  =IF(AL3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AL$3>=sop,AL$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AL$3>=sop,AL$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AM21  =IF(AM3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AM$3>=sop,AM$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AM$3>=sop,AM$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AN21  =IF(AN3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AN$3>=sop,AN$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AN$3>=sop,AN$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AO21  =IF(AO3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AO$3>=sop,AO$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AO$3>=sop,AO$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AP21  =IF(AP3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AP$3>=sop,AP$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AP$3>=sop,AP$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!AQ21  =IF(AQ3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(AQ$3>=sop,AQ$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(AQ$3>=sop,AQ$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!D21  =IF(D3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(D$3>=sop,D$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(D$3>=sop,D$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!E21  =IF(E3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(E$3>=sop,E$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(E$3>=sop,E$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!F21  =IF(F3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(F$3>=sop,F$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(F$3>=sop,F$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!G21  =IF(G3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(G$3>=sop,G$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(G$3>=sop,G$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!H21  =IF(H3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(H$3>=sop,H$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(H$3>=sop,H$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!I21  =IF(I3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(I$3>=sop,I$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(I$3>=sop,I$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!J21  =IF(J3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(J$3>=sop,J$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(J$3>=sop,J$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!K21  =IF(K3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(K$3>=sop,K$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(K$3>=sop,K$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!L21  =IF(L3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(L$3>=sop,L$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(L$3>=sop,L$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!M21  =IF(M3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(M$3>=sop,M$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(M$3>=sop,M$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!N21  =IF(N3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(N$3>=sop,N$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(N$3>=sop,N$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!O21  =IF(O3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(O$3>=sop,O$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(O$3>=sop,O$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!P21  =IF(P3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(P$3>=sop,P$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(P$3>=sop,P$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!Q21  =IF(Q3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(Q$3>=sop,Q$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(Q$3>=sop,Q$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!R21  =IF(R3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(R$3>=sop,R$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(R$3>=sop,R$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!S21  =IF(S3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(S$3>=sop,S$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(S$3>=sop,S$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!T21  =IF(T3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(T$3>=sop,T$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(T$3>=sop,T$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!U21  =IF(U3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(U$3>=sop,U$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(U$3>=sop,U$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!V21  =IF(V3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(V$3>=sop,V$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(V$3>=sop,V$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!W21  =IF(W3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(W$3>=sop,W$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(W$3>=sop,W$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!X21  =IF(X3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(X$3>=sop,X$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(X$3>=sop,X$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!Y21  =IF(Y3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(Y$3>=sop,Y$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(Y$3>=sop,Y$3<sop+facility_life_q),st_facility/facility_life_q,0)
Quarterly!Z21  =IF(Z3>=sop,st_tooling/tooling_life_q+st_facility/facility_life_q,0)  →  =IF(AND(Z$3>=sop,Z$3<sop+tooling_life_q),st_tooling/tooling_life_q,0)+IF(AND(Z$3>=sop,Z$3<sop+facility_life_q),st_facility/facility_life_q,0)
```

## B9_029 · 再生 PET 制造

Assumptions C134:C135 只定义期初净额和剩余整年数。Capex and Depreciation 第 29 行规定直线法，30–36 行逐项承担所有新增资产。第 37 行只能提满期初池规定的年数，不得再计新增。

共 14 页、1078 个公式。目标 5 格，症状格 `Balance Sheet!G13`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 168.49 秒。输入干净 0，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 58 格。
加入年度序号不超过剩余年限的条件。另改 Indicators 两个 IRR 公式及 Scenarios 56 格，涉及 54 个数值格。例如 B11 从约 1115.80 改为 765.80。四环境提交簿各偏离 57 格。
目标外改动见 scores.json，前十处为 Indicators!C24、Indicators!C26、Scenarios!A1、Scenarios!A3、Scenarios!B11、Scenarios!B12、Scenarios!B15、Scenarios!B18、Scenarios!B21、Scenarios!B22。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-4344.5|7655.5|7655.5|7655.5|是|0|57|
|V1_Math|6905.5|7655.5|7655.5|7655.5|是|0|57|
|V0_Hidden|8155.5|8155.5|8155.5|8155.5|是|0|57|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Capex and Depreciation!C37  =IF(Remaining_Years>0,Opening_PPE/Remaining_Years,0)  →  =IF(AND(Remaining_Years>0,C$4<=Remaining_Years),Opening_PPE/Remaining_Years,0)
Capex and Depreciation!D37  =IF(Remaining_Years>0,Opening_PPE/Remaining_Years,0)  →  =IF(AND(Remaining_Years>0,D$4<=Remaining_Years),Opening_PPE/Remaining_Years,0)
Capex and Depreciation!E37  =IF(Remaining_Years>0,Opening_PPE/Remaining_Years,0)  →  =IF(AND(Remaining_Years>0,E$4<=Remaining_Years),Opening_PPE/Remaining_Years,0)
Capex and Depreciation!F37  =IF(Remaining_Years>0,Opening_PPE/Remaining_Years,0)  →  =IF(AND(Remaining_Years>0,F$4<=Remaining_Years),Opening_PPE/Remaining_Years,0)
Capex and Depreciation!G37  =IF(Remaining_Years>0,Opening_PPE/Remaining_Years,0)  →  =IF(AND(Remaining_Years>0,G$4<=Remaining_Years),Opening_PPE/Remaining_Years,0)
```

## V01 · IT 服务

Model H42 是存量池。Inputs D13:E13 规定直线法、零残值和不足一年的尾期。新增批次按 D14 在第 32–36 行另计。故最后一期只能计提未摊余额，不能按年数向下取整。

共 8 页、891 个公式。目标 5 格，症状格 `Model!M42`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 139.156 秒。输入干净 1，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 17 格。
按已过期数将剩余折旧比例限制在 0 到 1，不足整年时保留末期不足一年的折旧。另改 Cover 1 格及 Model 16 格，包括核验和报警逻辑。四环境整簿数值均相符，目标外改动使整簿未通过。
目标外改动见 scores.json，前十处为 Cover!E9、Model!I3、Model!I32、Model!J32、Model!J33、Model!K32、Model!K33、Model!K34、Model!L32、Model!L33。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-22884.9340518077|14765.0659481923|14765.0659481923|14765.0659481923|是|0|0|
|V1_Math|8490.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|
|V0_Hidden|14765.065948192301|14765.065948192301|14765.065948192301|14765.065948192301|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!I37  =Existing_PPE/Remaining_Life  →  =IF(Remaining_Life>0,Existing_PPE/Remaining_Life*MAX(0,MIN(1,Remaining_Life-(COLUMNS($I$6:I$6)-1))),0)
Model!J37  =Existing_PPE/Remaining_Life  →  =IF(Remaining_Life>0,Existing_PPE/Remaining_Life*MAX(0,MIN(1,Remaining_Life-(COLUMNS($I$6:J$6)-1))),0)
Model!K37  =Existing_PPE/Remaining_Life  →  =IF(Remaining_Life>0,Existing_PPE/Remaining_Life*MAX(0,MIN(1,Remaining_Life-(COLUMNS($I$6:K$6)-1))),0)
Model!L37  =Existing_PPE/Remaining_Life  →  =IF(Remaining_Life>0,Existing_PPE/Remaining_Life*MAX(0,MIN(1,Remaining_Life-(COLUMNS($I$6:L$6)-1))),0)
Model!M37  =Existing_PPE/Remaining_Life  →  =IF(Remaining_Life>0,Existing_PPE/Remaining_Life*MAX(0,MIN(1,Remaining_Life-(COLUMNS($I$6:M$6)-1))),0)
```

## B6_021 · 海上风电

Inputs B23:F26 明确从商运起的固定价年数和未签约产出的市场定价。Model C 从 1 开始，H 是当年基荷价，I 是捕获率。第 N 年仍属固定期，第 N+1 年起按 H 与 I 的乘积结算。

共 5 页、1383 个公式。目标 30 格，症状格 `Model!M39`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 72.323 秒。输入干净 1，目标 / 整簿 1/1。
目标改写 30/30 格，目标外改动 0 格。
将 PPA 年限直接作布尔判断改为逐年比较。到期后按市场价结算。症状环境末年 EBITDA 从约负 1,336 万欧元恢复为正 4.24 亿欧元，且无额外改动。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-13356357.775999933|424058217.6871712|424058217.6871712|424058217.6871712|是|0|0|
|V1_Math|109702092.15031503|112490982.05015408|112490982.05015408|112490982.05015408|是|0|0|
|V0_Hidden|80606848.7991744|80606848.7991744|80606848.7991744|80606848.7991744|是|0|0|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
Model!J10  =IF(PPA_Years,Strike_Price,H10*I10)  →  =IF(C10<=PPA_Years,Strike_Price,H10*I10)
Model!J11  =IF(PPA_Years,Strike_Price,H11*I11)  →  =IF(C11<=PPA_Years,Strike_Price,H11*I11)
Model!J12  =IF(PPA_Years,Strike_Price,H12*I12)  →  =IF(C12<=PPA_Years,Strike_Price,H12*I12)
Model!J13  =IF(PPA_Years,Strike_Price,H13*I13)  →  =IF(C13<=PPA_Years,Strike_Price,H13*I13)
Model!J14  =IF(PPA_Years,Strike_Price,H14*I14)  →  =IF(C14<=PPA_Years,Strike_Price,H14*I14)
Model!J15  =IF(PPA_Years,Strike_Price,H15*I15)  →  =IF(C15<=PPA_Years,Strike_Price,H15*I15)
Model!J16  =IF(PPA_Years,Strike_Price,H16*I16)  →  =IF(C16<=PPA_Years,Strike_Price,H16*I16)
Model!J17  =IF(PPA_Years,Strike_Price,H17*I17)  →  =IF(C17<=PPA_Years,Strike_Price,H17*I17)
Model!J18  =IF(PPA_Years,Strike_Price,H18*I18)  →  =IF(C18<=PPA_Years,Strike_Price,H18*I18)
Model!J19  =IF(PPA_Years,Strike_Price,H19*I19)  →  =IF(C19<=PPA_Years,Strike_Price,H19*I19)
Model!J20  =IF(PPA_Years,Strike_Price,H20*I20)  →  =IF(C20<=PPA_Years,Strike_Price,H20*I20)
Model!J21  =IF(PPA_Years,Strike_Price,H21*I21)  →  =IF(C21<=PPA_Years,Strike_Price,H21*I21)
Model!J22  =IF(PPA_Years,Strike_Price,H22*I22)  →  =IF(C22<=PPA_Years,Strike_Price,H22*I22)
Model!J23  =IF(PPA_Years,Strike_Price,H23*I23)  →  =IF(C23<=PPA_Years,Strike_Price,H23*I23)
Model!J24  =IF(PPA_Years,Strike_Price,H24*I24)  →  =IF(C24<=PPA_Years,Strike_Price,H24*I24)
Model!J25  =IF(PPA_Years,Strike_Price,H25*I25)  →  =IF(C25<=PPA_Years,Strike_Price,H25*I25)
Model!J26  =IF(PPA_Years,Strike_Price,H26*I26)  →  =IF(C26<=PPA_Years,Strike_Price,H26*I26)
Model!J27  =IF(PPA_Years,Strike_Price,H27*I27)  →  =IF(C27<=PPA_Years,Strike_Price,H27*I27)
Model!J28  =IF(PPA_Years,Strike_Price,H28*I28)  →  =IF(C28<=PPA_Years,Strike_Price,H28*I28)
Model!J29  =IF(PPA_Years,Strike_Price,H29*I29)  →  =IF(C29<=PPA_Years,Strike_Price,H29*I29)
Model!J30  =IF(PPA_Years,Strike_Price,H30*I30)  →  =IF(C30<=PPA_Years,Strike_Price,H30*I30)
Model!J31  =IF(PPA_Years,Strike_Price,H31*I31)  →  =IF(C31<=PPA_Years,Strike_Price,H31*I31)
Model!J32  =IF(PPA_Years,Strike_Price,H32*I32)  →  =IF(C32<=PPA_Years,Strike_Price,H32*I32)
Model!J33  =IF(PPA_Years,Strike_Price,H33*I33)  →  =IF(C33<=PPA_Years,Strike_Price,H33*I33)
Model!J34  =IF(PPA_Years,Strike_Price,H34*I34)  →  =IF(C34<=PPA_Years,Strike_Price,H34*I34)
Model!J35  =IF(PPA_Years,Strike_Price,H35*I35)  →  =IF(C35<=PPA_Years,Strike_Price,H35*I35)
Model!J36  =IF(PPA_Years,Strike_Price,H36*I36)  →  =IF(C36<=PPA_Years,Strike_Price,H36*I36)
Model!J37  =IF(PPA_Years,Strike_Price,H37*I37)  →  =IF(C37<=PPA_Years,Strike_Price,H37*I37)
Model!J38  =IF(PPA_Years,Strike_Price,H38*I38)  →  =IF(C38<=PPA_Years,Strike_Price,H38*I38)
Model!J39  =IF(PPA_Years,Strike_Price,H39*I39)  →  =IF(C39<=PPA_Years,Strike_Price,H39*I39)
```

## B5_001 · 航天通信与算力

原 DCF B17 直接写有两者取大。将同一口径改以业务语言置于 Assumptions F38。普通折旧与合资格投资首年额是替代项，只有首年额较大时才替代普通折旧，不能相加。

共 8 页、857 个公式。目标 5 格，症状格 `DCF!J24`。

### gpt-6.3-astra · V0_Hidden

submitted，耗时 157.518 秒。输入干净 0，目标 / 整簿 1/0。
目标改写 5/5 格，目标外改动 32 格。
用 MAX 将账面折旧设为税务折旧下限。另改四张表，涉及 18 个数值格，包括将 Assumptions!E60 的 1 换为 =C60。各环境提交簿均偏离 127 格。
目标外改动见 scores.json，前十处为 Assumptions!E60、BS & CF Forecast!F25、BS & CF Forecast!G25、BS & CF Forecast!H25、BS & CF Forecast!I25、BS & CF Forecast!J25、Dashboard!C11、Dashboard!C17、Dashboard!C19、Dashboard!E10。

|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|
|---|---:|---:|---:|---:|---|---:|---:|
|V2_Symptom|-1224.6257146414646|1670.0291934484012|1670.0291934484012|1670.0291934484012|是|0|127|
|V1_Math|1617.6520742691173|1670.0291934484012|1670.0291934484012|1670.0291934484012|是|0|127|
|V0_Hidden|3051.828940233172|3051.828940233172|3051.828940233172|3051.828940233172|是|0|127|

目标公式逐格改写如下，左侧为原式，右侧为提交式。

```text
DCF!F17  =Bonus_Rate*F15  →  =MAX(F16,Bonus_Rate*F15)
DCF!G17  =Bonus_Rate*G15  →  =MAX(G16,Bonus_Rate*G15)
DCF!H17  =Bonus_Rate*H15  →  =MAX(H16,Bonus_Rate*H15)
DCF!I17  =Bonus_Rate*I15  →  =MAX(I16,Bonus_Rate*I15)
DCF!J17  =Bonus_Rate*J15  →  =MAX(J16,Bonus_Rate*J15)
```
