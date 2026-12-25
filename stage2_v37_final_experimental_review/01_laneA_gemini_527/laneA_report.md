# 甲线收官

首次配额错误发生在 `B8_007_C_B_H`，当即停派。在飞的 `B8_007_C_B_K` 随后也以退出码 3 完成，虽有双件仍按配额异常剔除。唯一未派键为 `B8_007_C_B_U`。本次未到截止时间，未重试，保留新熔断文件。

## 主实验

计划 528 槽，已锁 527，可评 504，配额异常 23，未派 1。

T9F 计划 112 槽，已锁 111，可评 94，配额异常 17，未派 1。保留原 54 锁。

|口径|范围|配对数|Gemini 通过|OpenAI 通过|差值 pp|
|---|---|---:|---:|---:|---:|
|Strict|joint|240|233|198|14.583|
|Strict|all_planned|264|233|217|6.061|
|FloatTol|joint|240|233|206|11.250|
|FloatTol|all_planned|264|233|226|2.652|

joint 只含共同可评位置。all_planned 将异常及未派位置均计败，仅作敏感性分析。差值为 Gemini 减 OpenAI。缺失上下界允许每个不可评或未派位置独立取 0 或 1，差分指标对两臂反向取端点。

- Strict overall 差值精确界为 [6.0606, 15.1515] pp。
- Strict K-U 差值精确界为 [-24.2424, -6.0606] pp。
- Strict PSR 差值精确界为 [22.7273, 34.8485] pp。
- FloatTol overall 差值精确界为 [2.6515, 11.7424] pp。
- FloatTol K-U 差值精确界为 [-24.2424, -6.0606] pp。
- FloatTol PSR 差值精确界为 [18.1818, 30.3030] pp。

LibreOffice 7.3.7.2，FloatTol 1e-12。OpenAI 实际模型身份未核验。public_release=hold，external_model_input=hold。

## C_recovered 独立对照

因 T9F 熔断，8 槽全部跳过。空值表示无可评结果。两组均按 Strict / FloatTol 排列。

|槽|原始|恢复|状态|
|---|---|---|---|
|B4_020_B_Astar_C|1 / 1|— / —|pending|
|B4_020_C_B_C|1 / 1|— / —|pending|
|B4_020_C_Astar_C|1 / 1|— / —|pending|
|F063_B_Astar_C|0 / 0|— / —|pending|
|F063_C_Astar_C|0 / 0|— / —|pending|
|G015_B_Astar_C|0 / 0|— / —|pending|
|G015_C_Astar_C|0 / 0|— / —|pending|
|B7_026_C_Astar_C|0 / 0|— / —|pending|

## M 线 Gemini 独立复测

因 T9F 熔断，264 槽全部未派。同题波动及净不一致差均不可估计。

只分析 R2、R3 四槽齐全的目标布局，按族等权。工具默认 R1 来自 OpenAI，故排除依赖 R1 的指标。历史输入采用本地原始文件，逐项复核历史统计与冻结排程一致。

Strict 完整组 0/66。

FloatTol 完整组 0/66。
