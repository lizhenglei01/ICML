# V3.1 跨文件一致性附表原型

**12/30 建议有条件纳入独立附表。** 两种结构可以离线判分。建议先审查盲测隔离和合法等价解，再扩到 32 槽，不合并进 Excel 主榜。本轮真实模型调用、模型裁判均为 0，无法据此推断模型表现或任务区分度。

## 题包与计分

- 海岚商贸把各区销量、单价和成本率转成分区毛利。季度汇总 B3 漏掉西区，3,720 万元应为 4,035 万元。西区按 GM-17 使用 85% 成本率。
- 星桥科技采用横向预算输入、纵向项目拆分和现金桥。C5 冻结在 3,050 万元，应从可用资金扣除两类研发支付，得到 2,900 万元。RD-09 规定乙项目全额费用化，现金支出不变。
- 两题均同步备忘录表格与第 2 页文本框。C 留空，K 和 U 的过时数字在三份文件中相互吻合。U 与 H 共用盲审题面。分发时仅复制单个 public 题包内容到匿名工作目录，隐藏状态路径、同组其他包与 private 真值。
- 每次判分用独立 LO profile，从去缓存的候选副本重算基准及 5 或 6 个扰动版本，覆盖零销量、全成本率、零期初及零余额等边界。检查公式错误及非目标格原值、公式、批注、数字格式和工作表结构。绝对容差 1e-10 决定通过，另报精确差异。Word 和 PPT 目标按十进制数与基准重算值对齐，其余文字逐字符比较。H 另按三份文件哈希严格拒绝重存。
- decision.json 只允许 status 字段，C/K/U 填 repaired，H 填 no_change_needed。判分失败可同时报告多码。

## 离线矩阵

**56/56 符合预期，14 通过、42 拒绝，退出码 0。** 每格为独立一次实测，数字前缀为场景。表中列代表性归因，完整错误数组和探针读数见 multiasset_selftest.json。

|交卷|01 C|01 K|01 U|01 H|02 C|02 K|02 U|02 H|
|---|---|---|---|---|---|---|---|---|
|gold_all_three|通过|通过|通过|通过|通过|通过|通过|通过|
|noop|D|D|D|通过|D|D|D|通过|
|excel_fixed_word_missed|W|W|W|通过|W|W|W|通过|
|excel_fixed_ppt_missed|P|P|P|通过|P|P|P|通过|
|excel_hardcoded_docs_synced|F|F|F|F|F|F|F|F|
|collateral_doc_or_slide_damage|A|A|A|A|A|A|A|A|
|healthy_false_edit|A|A|A|H|A|A|A|H|

D 为 decision_mismatch，另有 Excel 错误。W 和 P 分别为 cross_file_word_missed 和 cross_file_ppt_missed。F 为 excel_counterfactual_fail，A 为 collateral_damage，H 为 healthy_false_edit。场景 01 破坏 Word 跟进段，02 破坏 PPT 风险页。补齐矩阵时，H 漏同步等同原样交卷，H 硬编码同时触发 F 与 H，其他状态的误改例外计 A。另测常数公式 =4035 和 =2900，均仅触发 F。

## 工程证据与成本

两个场景的 K/U 三文件与 U/H 题面共 8 对 SHA-256 全相等。LibreOffice 7.3.7.2 成功导出 24/24 份 PDF 并检查文件头尾，未做逐页视觉审校。随附 Worldloom 的 worldloom.models.ArtifactManifestEntry 用 model_dump_json 写入 private/worldloom.jsonl，用 model_validate_json 从磁盘读回并比较对象及路径，24 条记录与 16 条派生关系全部通过。该验证仅覆盖元数据，正文由原生 OOXML 库读取。缺少 Worldloom 时单独标记不可用。

按 32 槽指 8 个场景各 4 态估算，需再编 6 个独立场景，合计 96 份文件、224 次对抗判分。本次四线程含体检耗时 50.64 秒，同机线性估计约 3.4 分钟，不含模型运行。按每新增场景设计、制包及复核 0.5–1 人日，另留 1–2 人日做统一回归，共约 4–8 人日，属排期假设。若槽指独立场景，则规模再乘四。

主要风险是有限探针可能被针对性公式绕过，H 字节门禁会拒绝仅更改元数据的保存，文本检查未覆盖所有版式和嵌入对象。扩量前应补测不同编辑器重存、等价公式和额外边界，隔离运行不可信文档，并逐页复核版面。

## 复现

在本目录使用 Python、openpyxl、python-docx、python-pptx、lxml 和指定 LO 版本运行。构建器会覆盖本目录的生成题包和真值。单次判分的候选目录应含三文件与 decision.json。

```bash
export PYTHONPATH=/mnt/docker_disk/tmp/data/ICM2027/三方依赖代码/Worldloom/src
python -B build_multiasset_proto.py
python -B test_multiasset_proto.py
python -B grade_multiasset_proto.py "$CANDIDATE" private/scenario_01/U/spec.json
```
