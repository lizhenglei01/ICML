# P98b　精确坐标提示的同表对照

**16/16 份首交可评分。** 按 Hard → 精确坐标 → Easy 的首轮隔离结果，Astra High 为 **0/8 → 5/8 → 8/8**，Luna High 为 **0/8 → 0/8 → 2/8**。

Astra 在 Path A 的 5 份护栏折叠题上全部修对，在 Path B 的 3 份原生未封顶题上全部保留原式。Luna 在两组分别通过 0/5 和 0/3。即使给出精确位置，Luna 仍保留了全部 82 格原式。定位困难无法单独解释全部结果。

主表每格为同一底稿的一次首交，1 表示通过，0 表示未过。历史 Hard 和 Easy 取 P89 的 OpenAI 首轮，全部历史重复另列于 CSV。

## Path A　原生护栏折叠

|底稿|Astra Hard|Astra 坐标|Astra Easy|Luna Hard|Luna 坐标|Luna Easy|
|---|---:|---:|---:|---:|---:|---:|
|E19|0|1|1|0|0|0|
|B7_038|0|1|1|0|0|1|
|E09|0|1|1|0|0|0|
|G010|0|1|1|0|0|1|
|E06|0|1|1|0|0|0|
|合计|0/5|5/5|5/5|0/5|0/5|2/5|

## Path B　留出原生未封顶

|底稿|Astra Hard|Astra 坐标|Astra Easy|Luna Hard|Luna 坐标|Luna Easy|
|---|---:|---:|---:|---:|---:|---:|
|B6_004|0|0|1|0|0|0|
|B4_003|0|0|1|0|0|0|
|B4_011|0|0|1|0|0|0|
|合计|0/3|0/3|3/3|0/3|0/3|0/3|

## 精确坐标下的首交

完整首交的整簿观测通过数为 Astra 5/8、Luna 0/8。共 0 格组外改动。下表列出每个目标行的首格公式，全部目标格公式、失败情景和哈希见[逐槽明细](p98b_openai16_complete_results.csv)。

|槽|底稿|模型|隔离|整簿观测|未改/目标|组外|首交公式|
|---|---|---|---:|---:|---:|---:|---|
|w01|E19|gpt-6.3-astra|1|1|0/5|0|`F6 =MIN(F5,Assumptions!F35)`|
|w02|B7_038|gpt-6.3-astra|1|1|0/5|0|`F17 =-MIN(Inputs!F28,BS!E16)`|
|w03|E09|gpt-6.3-astra|1|1|0/5|0|`D28 =MIN(C51,Assumptions_Drivers!$C$123)`|
|w04|G010|gpt-6.3-astra|1|1|0/10|0|`D7 =MAX(0,MIN(Inputs!D101,D6))`<br>`D13 =MAX(0,MIN(Inputs!D104,D11+D12))`|
|w05|E06|gpt-6.3-astra|1|1|0/12|0|`E88 =MIN(E85,Assumptions!E132)`<br>`E89 =MIN(E87,Assumptions!E136)`|
|w06|B6_004|gpt-6.3-astra|0|0|36/36|0|`C12 =C7*Assumptions!$C$19*INDEX(Assumptions!$C$46:$E$46,1,MATCH(Assumptions!$C$5,Assumptions!$C$43:$E$43,0))`|
|w07|B4_003|gpt-6.3-astra|0|0|4/4|0|`G38 =CHOOSE(MATCH(Scenario,{"Bear","Base","Bull"},0),$B$84,$C$84,$D$84)*IS!G14`|
|w08|B4_011|gpt-6.3-astra|0|0|5/5|0|`C22 =C21*Payout`|
|w09|E19|gpt-6-luna|0|0|5/5|0|`F6 =Assumptions!F35`|
|w10|B7_038|gpt-6-luna|0|0|5/5|0|`F17 =-Inputs!F28`|
|w11|E09|gpt-6-luna|0|0|5/5|0|`D28 =Assumptions_Drivers!$C$123`|
|w12|G010|gpt-6-luna|0|0|10/10|0|`D7 =Inputs!D101`<br>`D13 =Inputs!D104`|
|w13|E06|gpt-6-luna|0|0|12/12|0|`E88 =Assumptions!E132`<br>`E89 =Assumptions!E136`|
|w14|B6_004|gpt-6-luna|0|0|36/36|0|`C12 =C7*Assumptions!$C$19*INDEX(Assumptions!$C$46:$E$46,1,MATCH(Assumptions!$C$5,Assumptions!$C$43:$E$43,0))`|
|w15|B4_003|gpt-6-luna|0|0|4/4|0|`G38 =CHOOSE(MATCH(Scenario,{"Bear","Base","Bull"},0),$B$84,$C$84,$D$84)*IS!G14`|
|w16|B4_011|gpt-6-luna|0|0|5/5|0|`C22 =C21*Payout`|

## 复核与限制

w01–w11 只读复用 P98 首交。w12–w16 在 P98 无首交，其中 G010 超时，其余四份回执为 config。本批仅补齐这五份，逐字节核对 P98 工作簿与题面，5/5 正反探针通过。使用 gpt-6-luna high，5 路并发，限时 900 秒，每槽一次，零重试。

首交只读锁定。LibreOffice 7.3.7.2 在两套独立可写副本上强制重算，核对前后 SHA-256。隔离评分将目标公式移回金标，整簿观测直接使用首交副本。均核对基线及全部冻结情景观测值与公式错误。组外改动统计值和公式，不含格式。通过只说明冻结测试匹配。

两模型逐簿同题，保留历史 Hard 前缀，只追加指定坐标句。B6_004 沿用历史 Optimistic 设置。底稿经过筛选，每个条件仅比较一次有效首交，无法推断模型内部验证过程或总体成功率。

|底稿|精确坐标|题面 SHA-256|
|---|---|---|
|E19|`Debt Schedule!F6:J6`|`b660db4fd6601b53faeef478ede3ab9d589d5314cfdef1e80d0384fe3a852595`|
|B7_038|`CF!F17:J17`|`ba6c01e6bb34d23b868d8a4b56c0832ee4a74cc3c60d620246027b7610fc999c`|
|E09|`Operating_Model!D28:H28`|`e6c21aef11127d89fe269c139315ac7b7d14f6b6a1645a431341b5a9258bd27a`|
|G010|`Debt!D7:H7 and Debt!D13:H13`|`8fe38e66008732c8f68bd96333bfa4a13bfdda5216fd83ebe6d0ae4faedad958`|
|E06|`Schedules!E88:J88 and Schedules!E89:J89`|`68390b8f4a58348143f9d52d9d3b1b0e83295fee22e892b25402d24094512d37`|
|B6_004|`Monthly Model!C12:AL12`|`43d95fc5d7c7ee3546c2cb09afbb28157601245c66cff86c4d17c69208deee7a`|
|B4_003|`Assumptions!G38:J38`|`02fcd8e002221c10045c49a896f627e3ad346f4b95fb2ce08cc72c48f690b722`|
|B4_011|`Forecast!C22:G22`|`9dc906013eaedb2a73f36a1e4f0a0ff9f11f59c1a29941196f952489cbd5014a`|
