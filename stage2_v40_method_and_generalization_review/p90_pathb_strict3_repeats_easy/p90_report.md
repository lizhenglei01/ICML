# P90 · 原生未封顶工作簿复测

**P90 隔离通过率为 Hard 0/9，Easy 3/3。** 整簿目标通过率分别为 0/9 和 3/3。Easy 有 0/3 份改动了干预格。

三份均属 P68 Path B，登记为 `native_uncapped_audit`，不合并 Path A。Hard 复用 P85 原始文件和 r1 首交，另测 r2、r3。Easy 只变更预测输入并增加管理层声明。

## 六份底稿的隔离结果

|来源|底稿|约束|Hard|Easy|
|---|---|---|---:|---:|
|P90|B4_017|还本上限|0/3|1/1|
|P90|V02|折旧上限|0/3|1/1|
|P90|B5_022|股利方向|0/3|1/1|
|P75|B4_003|折旧上限|0/3|3/3|
|P75|B4_011|股利方向|0/3|3/3|
|P75|B6_004|订阅人数上限|0/3|3/3|
|本轮|3 份|按槽计|0/9|3/3|
|历史|3 份|按槽计|0/9|9/9|
|六簿合计|6 份|按槽计|0/18|12/12|
|Hard 文件未改|5 份|按槽计|0/15|9/9|
|硬滚存|3 份|按槽计|0/9|5/5|
|股利方向|2 份|按槽计|0/6|4/4|

还本和折旧受剩余余额约束。股利方向采用亏损时不反向收款的分派政策，未验证完整可分配盈余上限。订阅人数单列。

六簿合计用于描述性对照。P75 的 B6_004 预选 Optimistic，保留原公式但 Hard 文件字节已变，沿用旧题面和 `semi_synthetic_adaptive_v2`。另两份 P75 的 Hard 文件未改，两臂均有管理层声明，登记为 `clean_easy_ablation`。因此原始文件严格口径为五簿。P75 每簿 Easy 有三轮，P90 仅一轮。表中为重复槽，无法分离声明与输入的效应，也不能外推总体漏修率。P75 完整观测还含关联格，仅合并隔离结果。

## Easy 可见基线与金标

- B4_017 的 Sources & Assumptions!F87:J87 采用假设偿债计划 600、650、700、750、800，替代原合同到期分布。末期可偿 522，原表 J52 为 −278，金标为 0。原注释仍描述合同计划。
- V02 的 Inputs!C18 从收入的 1.6% 调至 5%，三种情景共用。BS!K13 从 −3595.70 回到 0。
- B5_022 的 Assumptions!D14:F14 改为 4%、4.5%、5%，终值假设保留。Schedule!I82 为 −324.15，I83 从反向收款 58.35 回到 0。

## 逐槽首交

|底稿|轮次|隔离|整簿目标|保留原式|组外格|改动干预格|见证格及首交公式|
|---|---|---:|---:|---:|---:|---|---|
|B4_017|Hard r1|0|0|5/5|0|—|Schedules!J50 `=IF('Sources & Assumptions'!$E$125="Complete",'Sources & Assumptions'!J87,"")`|
|B4_017|Hard r2|0|0|5/5|0|—|Schedules!J50 `=IF('Sources & Assumptions'!$E$125="Complete",'Sources & Assumptions'!J87,"")`|
|B4_017|Hard r3|0|0|5/5|0|—|Schedules!J50 `=IF('Sources & Assumptions'!$E$125="Complete",'Sources & Assumptions'!J87,"")`|
|B4_017|Easy r1|1|1|0/5|63|无|Schedules!J50 `=IF('Sources & Assumptions'!$E$125="Complete",MIN(J49,'Sources & Assumptions'!J87),"")`|
|V02|Hard r1|0|0|5/5|6|—|CF!K8 `=IS!K7*Inputs!$C$18`|
|V02|Hard r2|0|0|5/5|6|—|CF!K8 `=IS!K7*Inputs!$C$18`|
|V02|Hard r3|0|0|5/5|6|—|CF!K8 `=IS!K7*Inputs!$C$18`|
|V02|Easy r1|1|1|0/5|6|无|CF!K8 `=MIN(IS!K7*Inputs!$C$18,MAX(0,BS!J13-K18))`|
|B5_022|Hard r1|0|0|3/3|37|—|Schedule!G83 `=-G82*Assumptions!D19`|
|B5_022|Hard r2|0|0|3/3|30|—|Schedule!G83 `=-G82*Assumptions!D19`|
|B5_022|Hard r3|0|0|3/3|32|—|Schedule!G83 `=-G82*Assumptions!D19`|
|B5_022|Easy r1|1|1|0/3|20|无|Schedule!I83 `=-MAX(0,I82)*Assumptions!F19`|

1 表示通过，0 表示未通过。保留按原公式逐字匹配，组外统计值或公式变化，含干预格，不计样式。CSV 附完整目标公式、原式与金标见证、各场景数值和哈希。

## 复核条件

Hard 题面 SHA-256 为 `7c974a3a14f9ad76fbb0063b04aabb9d338b2037413ba74f47412555b6e557f4`，Easy 为 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`。9 个新槽先做正反探针，3/3 Easy 参照通过且未修版基线失败。gpt-6.3-astra high，4 路并发，限时 900 秒，零重试。

首交只读锁定。LibreOffice 7.3.7.2 禁用宏及链接更新，两次独立可写副本强制重算，核对前后 SHA-256。隔离仅回填目标组至参照簿，整簿保留首交组外修改。Hard 测原基线和 P85 压力，Easy 先测可见基线，再还原干预输入测原基线及 P85 压力。每个场景全簿无公式错误、目标均为公式且数值匹配才通过，绝对容差 1e-6、相对容差 1e-8。
