# P197 · DeepSeek v4 Pro High 盲测

冻结 15 槽，启动 15，交件 4。仅 DeepSeek 答题，每槽至多一次会话，未补跑。

P197 与 P195 共用 P191 冻结输入。双进程 LibreOffice 7.3.7.2 按 V3 → V2 → V1 → V0 复算，容差 1e-9。

每格依次为目标四环境通过数 / 严格整本通过数 / 可判数。缺测不计入分母。

|厂商与批次|题组|V0|V1|V2|
|---|---|---:|---:|---:|
|DeepSeek P197|全部|0/0/1|0/0/1|1/1/2|
|DeepSeek P197|外部|0/0/1|缺测|0/0/1|
|DeepSeek P197|回归|缺测|0/0/1|1/1/1|
|DeepSeek P197|X003|缺测|缺测|缺测|
|DeepSeek P197|X006|缺测|缺测|缺测|
|DeepSeek P197|X046|0/0/1|缺测|0/0/1|
|DeepSeek P197|E08|缺测|0/0/1|缺测|
|DeepSeek P197|B4_002|缺测|缺测|1/1/1|
|Google Gemini Neon High P195|全部|1/1/5|4/4/4|3/2/3|
|Google Gemini Neon High P195|外部|1/1/3|3/3/3|2/1/2|
|Google Gemini Neon High P195|回归|0/0/2|1/1/1|1/1/1|
|Google Gemini Neon High P195|X003|0/0/1|1/1/1|1/0/1|
|Google Gemini Neon High P195|X006|1/1/1|1/1/1|缺测|
|Google Gemini Neon High P195|X046|0/0/1|1/1/1|1/1/1|
|Google Gemini Neon High P195|E08|0/0/1|1/1/1|1/1/1|
|Google Gemini Neon High P195|B4_002|0/0/1|缺测|缺测|
|OpenAI Astra High P190|E08|0/0/1|1/0/1|1/0/1|

DeepSeek 超时 11 槽（均达 720 秒上限），未取得最终交件。缺测较多，无法据此比较厂商整体表现。

超时槽为 X003_V0_Hidden、X003_V1_Math、X003_V2_Symptom、X006_V0_Hidden、X006_V1_Math、X006_V2_Symptom、X046_V1_Math、E08_V0_Hidden、E08_V2_Symptom、B4_002_V0_Hidden、B4_002_V1_Math。

P190 仅列历史 E08。Astra 在 V1、V2 各额外改动 25 格，目标通过，整本未通过。仅 E08 V1 可三方配对，DeepSeek、Gemini、Astra 的目标与整本结果分别为 0/0、1/1、1/0。

P197 组外编辑共 5 格，输入干净 4 槽，目标编辑共 7 格。逐槽见 p197_slots.csv。
