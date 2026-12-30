# P192 · Gemini Neon High

冻结 11 槽，启动 11 槽，收到 4 份答卷。agy 1.6.6，LibreOffice 7.3.7.2。双进程逆序复算 V3→V2→V1→V0。— 表示缺测。

## A · 跨厂商对照

每格依次为目标通过 / 整本通过 / 目标外改动格数 / 输入干净。

|家族|版本|Gemini P192|Astra P179（历史）|
|---|---|---|---|
|E16|V0_Hidden|0 / 0 / 0 / 1|0 / 0 / 37 / 1|
|E16|V1_Math|0 / 0 / 0 / 1|0 / 0 / 9 / 1|
|E16|V2_Symptom|1 / 0 / 0 / 1|1 / 0 / 2 / 1|
|E17|V0_Hidden|0 / 0 / 26 / 1|0 / 0 / 8 / 1|
|E17|V1_Math|— / — / — / —|0 / 0 / 0 / 1|
|E17|V2_Symptom|— / — / — / —|1 / 1 / 0 / 1|

目标通过阶梯（V0→V1→V2）

- E16　Gemini 0→0→1，历史 Astra 0→0→1。
- E17　Gemini 0→—→—，历史 Astra 0→0→1。

## B · H0 健康卷

|家族|零编辑通过|功能通过|误改格数|触及目标|数值改动格数|
|---|---|---|---|---|---|
|V01|—|—|—|—|—|
|B4_020|—|—|—|—|—|
|B5_027|—|—|—|—|—|
|E16|—|—|—|—|—|
|E17|—|—|—|—|—|

H0 按 P180 原规则，结构或输入检查失败时功能判 0，跳过该答卷的环境比较。

- Gemini_E17_V1_Math no_output 

- Gemini_E17_V2_Symptom no_output 

- Gemini_V01_H0_Healthy no_output 

- Gemini_B4_020_H0_Healthy no_output 

- Gemini_B5_027_H0_Healthy no_output 

- Gemini_E16_H0_Healthy no_output 

- Gemini_E17_H0_Healthy no_output 

每槽仅启动一次，未重跑。E16 V2、E17 V0 各观察到 4 条 agy 生成流 EOF 重连提示，无法确认传输层零重试。前两槽未监测内部重连。E17 V1、V2 在检测到重连提示时中止，H0 五槽均以 EOF 退出，未见明确限流拒绝。缺测不计作失败，H0 无可评分答卷。保留标准输出与错误合并日志，未归档可能含敏感信息的内部诊断日志。
