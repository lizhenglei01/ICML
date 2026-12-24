# Q02 · SheetJS Enron 离线构题复核

本轮只计 **1 个企业档案来源**。16 份代表用于主分析，EN11、EN13 为近似复核，不并入代表分母。两种预处理复用相同输入，不累加。模型调用为 0，public_release 为 hold。

## 转档与缓存

按固定清单恢复并核对 18 份原件的字节数、Git blob ID 和 SHA-256。使用 LibreOffice 7.3.7.2 30(Build:2) 持锁逐本转档，独立配置禁用宏与链接更新。转档与构题进程通过 seccomp 禁止创建 IPv4 和 IPv6 套接字。

|组别|转档成功|原公式|转后公式|缓存精确相等|容差内一致（含精确）|缺失|
|---|---:|---:|---:|---:|---:|---:|
|代表|16|41910|41910|29773|41910|0|
|近似|2|3386|3386|3184|3386|0|

按表顺序和坐标比对 BIFF 公式缓存与 OOXML 缓存，先核对表名和类型。精确相等指解析后相等。数值另用相对容差 1e-12、绝对容差 1e-9，其他类型严格比对。公式位置无增减，缓存一致不证明所有输入下公式语义等价。逐本摘要见 conversion_lo7372_summary.json。

## 构题结果

冻结 m2plus_portable 使用 seed 731、budget 8、step 2。raw_inputs 是提交的槽位记录数，complete_sets 要求同一族两布局各四态和 8 个不同 ID，valid_slots 为通过联合门禁、文件校验和去重的槽位数。

|预处理|组别|工作簿|raw_inputs|complete_sets|valid_slots|通过代号|
|---|---|---:|---:|---:|---:|---|
|v326|代表|16|32|4|32|EN04、EN10、EN12、EN14|
|v326|近似|2|8|1|8|EN13|
|v328_prep|代表|16|32|4|32|EN04、EN10、EN12、EN14|
|v328_prep|近似|2|8|1|8|EN13|

## 未成题原因

每份只按冻结 CLI 最终报告的原因归类。候选预算耗尽时，末次拒绝原因不能代表全部尝试。

### v326 · 代表

- build / NoPassingCandidate / no eligible candidate，共 8 份（EN01、EN05、EN06、EN07、EN08、EN16、EN17、EN18）。
- build / NoPassingCandidate / no passing interior candidate within budget / joint or exact parity failed，共 1 份（EN02）。
- build / NoPassingCandidate / no passing interior candidate within budget / endpoint，共 2 份（EN03、EN15）。
- build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，共 1 份（EN09）。

### v326 · 近似

- build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，共 1 份（EN11）。

### v328_prep · 代表

- build / NoPassingCandidate / no eligible candidate，共 8 份（EN01、EN05、EN06、EN07、EN08、EN16、EN17、EN18）。
- build / NoPassingCandidate / no passing interior candidate within budget / joint or exact parity failed，共 1 份（EN02）。
- build / NoPassingCandidate / no passing interior candidate within budget / endpoint，共 2 份（EN03、EN15）。
- build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，共 1 份（EN09）。

### v328_prep · 近似

- build / NoPassingCandidate / no passing interior candidate within budget / shared rebuild: rebuild ValueError，共 1 份（EN11）。

## 历史对照

旧 rsheets 样本单列为 **0/15**。V3.2.7 Task B 在严格层和允许终端回退后均为 0/15。这 15 个结构签名同属 Enron，不能增加企业来源数。样本选择、文件来源、转档链和预处理均可能影响结果，未做逐本配对控制，不能把差异归因于单一因素。

## 本地迁移与边界

ready_enron_v326.json 与 ready_enron_v328_prep.json 按 role 标记完整套件。主分析仅取 representative。按相对路径 package 和 sha256 读取本地评分元数据，再按 items 中的 ID 和两项摘要核对文件。元数据通过冻结裁判从已通过的槽位重取，不含额外模型评测。

仅汇总、清单及本报告纳入脱敏检查。原件和转档件留在各自私有目录。out_* 中的工作簿、提示与评分包均按敏感材料保管，匿名 ID 不保证正文匿名。目标盘为 exFAT，目录名及权限位无法保证用户级隔离。未授权外发。

在本目录执行 python3 -B test_q02_enron18_lo7372.py 可复核。
