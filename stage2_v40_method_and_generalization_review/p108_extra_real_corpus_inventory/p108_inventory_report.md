# P108 真实工作簿增量盘点

四批来源原件共 102 份，命中 P76 的 32 份。新增 **70** 个 SHA-256，其中 **59** 份通过前三项结构门槛，**51** 份同时含条件或护栏函数。这里的新增仅相对 P76 的 303 个唯一哈希（MIT 192、SB2V 111），不能推断为独立作者、全新模板或历史从未扫描。未做 LO 重算、错误检查或模型调用。

|来源|口径|文件或索引行|P76 命中|新增哈希|过结构|其中有护栏|
|---|---|---:|---:|---:|---:|---:|
|Git19|source|19|16|3|3|3|
|Git13|source|13|11|2|1|1|
|Cold43|source|43|1|42|37|32|
|Cold27|source|27|4|23|18|15|
|Old11|excluded|11|0|11|11|11|
|Debugging|excluded|10|10|0|0|0|
|Template|excluded|81|81|0|0|0|
|Financial_Model|excluded|20|20|0|0|0|
|WTM_excluded|excluded|150|0|135|1|0|
|MIT_ledger|metadata_only|373|168|202|NA|NA|
|Enron_index|metadata_only|320|0|320|NA|NA|
|Enron_shortlist|metadata_only|18|0|18|NA|NA|

## 建议顺序

1. 优先核权并按作者与结构聚类 Cold43（v30_taskC 的 sealed_raw_workbooks，第三方真实公司分析）和 Cold27（v31_merged 的 sealed_gpt_22groups，公开仓库原件）。各有 37、18 份结构通过。旧台账明确尚未放行，不能直接外发或视为 55 个独立家族。
2. 补查 Git19（new_real_assets）与 Git13（v25_external）的 raw_verified，各有 3、1 份通过。跨批同一字节仅记在首个来源。可按 inventory.py 的 sources 顺序及 audit.jsonl 哈希定位，不复制工作簿。
3. SB2V verified [artifact] 仅核对 golden，三个子集全部已纳入。Old11 为旧冻结 dbg/fm 包，无法证明与现有任务独立。WTM 的 Backward_EnronFuse_v3 属评测输入。二者即使字节不同也不计增量。排除合成题、注入版、首交、输出、检查副本和 live_ready。
4. MIT 旧筛查与 Enron 仅查 v37 taskO 和 v33 q02b 公开索引，未进入私有目录。索引行不等于已确认存在的 xlsx，按表序扣除 P76、四批原件和前序索引，NA 表示结构未知。MIT 旧账中 205 个非 P76 项含 111 个结构冲突、88 个拒收、6 个旧池回收，不能直接加总。

## 范围和口径

定向盘点 Lenovo 项目盘与 docker_disk 的 ICM2027、WTM 等项目数据目录。未确认另有 EUSES、SEC 独立原件池。目录发现未完成全盘遍历，精确计数仅限列示来源，不代表全机上限。未读取凭据或私有源目录。

按 XLSX 工作表 XML 计至少 2 页、150 个公式格、10 个含乘除运算的公式格，共享公式沿用主式。护栏按过门槛工作簿计，含 IF、IFS、MIN、MAX、ABS、IFERROR、SUMIF(S)、COUNTIF(S)、AVERAGEIF(S) 任一。CSV 单函数列可以重叠。只读验收核对归档、去重和统计，进程与隐私检查限本任务及交付文本。
