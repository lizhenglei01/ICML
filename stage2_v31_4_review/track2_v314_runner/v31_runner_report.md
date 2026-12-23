# V3.1.4 新冻结 dev24 全链路离线验收

A* XML 修复后，独立 gate24 名册、Codex 预检及六组模拟交件逐槽一致。名册 SHA-256 为 `d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269`。本轮模型调用 0 次。预检只调用 v31_preflight.py，未启动真机答题。回放仅走 mock，LibreOffice 7.3.7.2 串行重算。沿用 V3.1.3 评分字段，包含候选公式错误归因修复。

[模拟回放汇总](runs/acceptance314_dev24/offline_144.json) · [去标识逐槽证据](runs/acceptance314_dev24/deidentified_144_slots.jsonl) · [预检与 guard](runs/acceptance314_dev24/deidentified_preflight.json) · [归档审计](runs/acceptance314_dev24/archive_audit.json) · [证据摘要](runs/acceptance314_dev24/evidence_summary.json) · [凭据扫描](credential_scan.json)

每组 24 槽，exact 与 tol_1e-10 逐槽一致。最后两列为有效响应次数 / 实际执行次数。

|模拟交件|ValueOnly|StaticStrict|R_CF|Dual_CF|专项复核|主响应|专项响应|
|---|---:|---:|---:|---:|---:|---:|---:|
|gold|24|24|24|24|0|96/96|96/96|
|noop|6|6|6|6|0|72/72|40/40|
|wrong_const|24|6|6|6|0|24/24|24/24|
|extra_wrong_ref|24|24|24|6|18|96/96|96/96|
|collateral_damage|0|0|0|0|0|0/0|0/0|
|bad_json|0|0|0|0|0|96/96|96/96|

noop、wrong_const 均仅 H 通过。extra_wrong_ref 主分 24/24，双图专项通过 6 个 H。对 18 个非 H 槽独立提取新增依赖、同点加 1，确认输出分歧 18/18，专项全部判为 model_stealthy_extra_ref。逐槽 verification 保留输入前后值、参考与候选目标扰动前后值，地址只保留 SHA-256。主分 384 次和专项 334 次参考干预均逐次核对目标改变。另有 18 次候选独有干预，单独计数。

首轮 144/144 执行且每槽仅一次尝试，断点续跑 144/144 跳过，288 个文件哈希不变。去标识 JSONL 共 144 行，不含公司名和绝对路径，SHA-256 为 `6f28bcb8ba863579f73801b1b13cd696496437f674800094c7ad2338f48b35c8`。全目录凭据模式扫描 0 命中。配对结果见 [R_CF](runs/acceptance314_dev24_gold/tol_1e-10/StaticStrict+R_CF/summary_table.md) 和 [Dual_CF](runs/acceptance314_dev24_gold/tol_1e-10/StaticStrict+Dual_CF/summary_table.md)。

本轮使用 `MAX_CONCURRENCY=1 SAL_DISABLE_OPENCL=1 nice -n 12 python3 test_v31_3_repro_e_regressions.py --dataset ../v31_3_frozen_dev24/frozen_dev24 --run-prefix acceptance314_dev24`（数据目录传入绝对路径）。可用 `python3 export_acceptance314.py` 复核已有归档并重新导出，无需答题。

## V3.1.4 真机预检补丁

ROSTER_SHA256 必须来自独立验证的 gate24 名册。仅允许 dev_01、dev_02、dev_04 的 B 与 Astar 全部 24 槽，K 提示须精确等于 U 加定位后缀，禁止强制重交。已有尝试但未完成的槽先裁定。四个参考探针均须改变目标，候选独有相消仍可通过。

# V3.1.3 四态双模型运行器 · 离线验收

本次仅离线执行。真实模型调用 0，未读取真实密钥，未进行网络鉴权或 Codex 答题。自检命令为 `python3 test_v31_runner_offline.py`，退出码 0。以 `v31_offline_selftest.json` 的 run_prefix 定位最新完整一轮，目录为 `runs/<run_prefix><profile>/`。每次自检使用新批次，早期开发批次仅供追踪。

## 历史回放 · V3.1.3 旧冻结包（A* XML 修复前）

以下命令和表格仅记录旧版结果。冻结路径现已更新，请勿用新版覆盖旧运行目录。旧包包含 dev_01、dev_02、dev_04，每族 B 和 Astar 各 C/K/U/H 四槽。核对冻结清单 55 个文件的 SHA-256。LibreOffice 7.3.7.2 本地重算，最多两路并行。六组 mock 共 144 份首交，真实模型调用 0。回放与归档审计退出码均为 0。

```bash
python3 test_v31_3_repro_e_regressions.py --dataset /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v31_3_frozen_dev24/frozen_dev24 --run-prefix acceptance313_dev24
python3 audit_dev24_replay.py
```

[正式回放汇总](runs/acceptance313_dev24/offline_144.json) · [逐槽归档审计](runs/acceptance313_dev24/archive_audit.json) · [凭据扫描](credential_scan.json)

下表按每组 24 槽计数。exact 与 tol_1e-10 逐槽一致。末两列为有效响应数 / 已执行探针数。

|模拟首交|ValueOnly|StaticStrict|主分 R_CF|专项 Dual_CF|专项复核|主响应|专项响应|
|---|---:|---:|---:|---:|---:|---:|---:|
|gold|24|24|24|24|0|96/96|96/96|
|noop|6|6|6|6|0|72/72|40/40|
|wrong_const|24|6|6|6|0|24/24|24/24|
|extra_wrong_ref|24|24|24|6|18|96/96|96/96|
|collateral_damage|0|0|0|0|0|0/0|0/0|
|bad_json|0|0|0|0|0|96/96|96/96|

noop 和 wrong_const 仅 6 个 H 槽通过两种动态评分。wrong_const 的 18 个常数交件在基线数值上正确，静态检查全部拒绝。bad_json 的工作簿可重算，但交件决策无效。每组首轮执行 24，断点重启跳过 24，错误 0。144 个槽各 1 次尝试，288 个首交文件重跑前后哈希不变，并与 slot_record 和评分记录一致。主分和专项均无缺证或未决异常。全目录及 ZIP 内凭据模式扫描 0 命中。

额外错引的 18 个非 H 交件均通过主分。独立核验从交件与金标公式的依赖差集取新增地址，对双方同点加 1，逐槽核对输入写回及目标输出分歧。B 和 Astar 各 9/9 证实错误，专项均判 failed_response，归因 model_stealthy_extra_ref，18 个 dual_review 标记保留。6 个 H 槽均通过，未计入错件分母。

### 正式配对统计

从 gold 和 noop 的 graded.jsonl 调用 v31_grade_and_stats.stats 和 paired.evaluate。每种评分各 48 行 FINAL，主系统为 mock-gold，按 3 个独立族重采样 10,000 次。两表结果相同，目录内保留 paired_input.jsonl 与 paired_stats.json。

|业务口径|gold 通过|noop 通过|gold B 的 C−U（双侧 p）|noop B、Astar 各自 U−H（双侧 p）|两系统 Δstructure|
|---|---:|---:|---:|---:|---:|
|[StaticStrict+R_CF](runs/acceptance313_dev24_gold/tol_1e-10/StaticStrict+R_CF/summary_table.md)|24/24|6/24|0（1）|−1（0.25）|0|
|[StaticStrict+Dual_CF](runs/acceptance313_dev24_gold/tol_1e-10/StaticStrict+Dual_CF/summary_table.md)|24/24|6/24|0（1）|−1（0.25）|0|

各对照 n=3，常数差的 95% 区间退化为单点，次要检验未校正。该回放仅检验评分与统计流程，不能推断模型能力。

### 预跑发现与修复

预跑中 4 个 noop 工作簿在两种静态口径均失败，专项仍尝试改写中间公式格并转待审。现对两种静态口径均失败的工作簿直接记录专项 failed_static。静态通过但中间公式格不支持干预的情形仍待审。另有 9 个 Astar 错引控制因目标表无数值输入而退化为金标。模拟器现优先同表，必要时跨表选择数值输入。预跑原件保留在 `runs/same_sheet_trial313/`，未纳入正式统计。修复后从空目录重新执行全部六组，未强制覆写首交。

## 0603d75 复核反例

`python3 test_v31_3_repro_e_regressions.py` 退出码 0。LibreOffice 7.3.7.2 30(Build:2) 先批量重算随包 repro_e.py 的 5 条公式 × 6 组状态，再通过正式 Engine 独立评分（28 次冷转换）。结果见 `v31_3_repro_e_results.json`。A1=10、B1=20、C1=7、E1=C1×2，目标为 D1。精确与业务口径一致。响应列为目标有效响应数 / 已验证预算，主分按参考侧计，专项按至少一侧计。

|交件或私有键|主分|主响应|专项|专项响应|观测与复核|
|---|---|---:|---|---:|---|
|`=A1+B1`|passed|4/4|passed|4/4|金标|
|`=B1+A1`|passed|4/4|passed|4/4|交换律|
|`=(A1+B1)+(C1-C1)`|passed|4/4|passed|3/4|C1 从 7 到 8，双方 D1 均为 30，复位通过，记录 verified_no_response_cancel|
|`=A1+B1+(E1-E1)`|passed|4/4|pending_unsupported_dependency|未执行|E1 为公式，dual_pass 为 null，进入复核|
|`=A1+B1+(C1-7)`|passed|4/4|failed_response|4/4|C1 从 7 到 8，参考 30，交件 31，model_stealthy_extra_ref，进入复核|
|5 个探针、6 组参考|stopped_missing_evidence|未执行|not_run|未执行|预检拒绝，主分为 false|

预检和评分共用完整键校验。0 或 2 个探针、缺失字段、重复干预、短参考、类型错误、布尔数值和非有限数均在重算前停审。不同干预可以得到相同输出，例如 A1 减 1 和 B1 减 1 都得到 29。批注作者篡改及布尔冒充数字的回归均通过。

每槽先原子写入 `primary_r_cf.json`，再单独建计划、执行并写入 `dual_cf.json`。主结果包含 primary_scores、primary_status、primary_failure_type 和 primary_evidence。兼容字段 failure_type 只指向主分。专项分数和失败原因独立，dual_review 标记分歧或待审，final_review 预留为空。向专项计划注入异常后主分仍通过。仅指定主统计时跳过专项。各批的 primary_summary.json 与 dual_summary.json 分列状态、预算与有效响应，专项待审不折算为失败。未用 D 的旧校准结果推断统一评分器表现。

## 24 槽离线入口

```bash
python3 test_v31_3_repro_e_regressions.py --dataset /path/to/frozen_24 --run-prefix acceptance313
```

仅使用 mock。要求 24 个唯一槽和 6 个 H，六类交件的槽号、输入、题面和私有键哈希必须一致。相同前缀可续跑，不强制重交。见 `runs/acceptance313/offline_144.json` 及各 profile 的首交归档和逐槽记录。额外错引按已验证的非 H 错件列出检出数和分母，无法构造或未验证的单列。

本地演练使用同一个反例工作簿复制成六组 B 四态，共 24 槽，仅验证流程。它没有新增独立样本，不能替代拟发冻结集验收。见 `runs/synthetic313/offline_144.json`。重启后沿用首交归档，144 槽续跑全部跳过，288 个文件哈希一致。错引件按新增地址单独扰动参考与候选进行验证，排除 H。独立核验的 18 个错件全部由专项检出，主分全部通过。

|合成交件|主分通过|专项通过|
|---|---:|---:|
|gold|24|24|
|noop|6|6|
|wrong_const|6|6|
|extra_wrong_ref|24|6|
|collateral_damage|0|0|
|bad_json|0|0|

## 既有 12 槽自检样本和预检

本次直接使用已有 mock_fixture。其来源为 V30 Task B 的 dev_01/B、dev_01/Astar、dev_03/B，各取 C、K、U、H。三组共 12 槽，独立 family 仅 2 个。历史文件含真实企业名及图片，原样发题会违反隔离要求。先核对源输入和题面冻结哈希，再在本目录生成仅供 Mock 的派生副本。工作表及公式引用、题面和私有坐标同步改名，普通文本映射为标签，去除图片及原注释正文，保留数值、公式和见证输入。此操作改变字节和业务可读性，不可用作正式模型输入。原件和派生件的 SHA-256 见 `mock_fixture/provenance.json`。未改写历史目录，未使用留出或封存资产。

原始及派生 K/U 文件同哈希，U/H 题面同哈希。实际发题目录只允许 workbook.xlsx 和 prompt.txt。校验公开文件名、包内文件名、属性及文本，拒绝未知二进制部件。真实数据必须提供私有公司名及别名列表，机械检查无法识别未列出的所有别名、语义线索及隐写信息，需在冻结前人工复核。未脱敏 V30 源和 mock_fixture 均不得用于真实运行。

## 无坐标盲查兼容范围

上版曾运行 `python3 check_blind_dev.py`（本次未重跑），只读 v31_unknown_builder_upgraded 的 dev_01 至 dev_04，B 和 Astar 共 8 组。32 槽公开输入和题面哈希、K/U 与 U/H 配对均通过，U/H 不含目标地址。评分从私有 key 获取目标，无需解析题面坐标。8 个 H 原件以两法各 4 个探针精确复算，基线与目标及下游全部一致，冷转换 40 次。仅允许构建器限定的 OFFSET 形式，行偏移来自绝对引用的整数常量且绝对值不超过 1000，列偏移为 0。详见 blind_dev_compat.json。

**原始开发目录仍不可直接发题。** 单独对上述 32 槽运行内置公开内容筛查，14 槽触发禁词，10 槽含不透明部件，8 槽通过该筛查。未加载正式公司名清单，实际放行条件更严。保留原有预检门禁，正式运行需要已脱敏且重新冻结的公开包。这里验证的是配对与 H 判分兼容性，未对 32 槽进行真实模型答题或完整发题验收。

## 对抗结果

下表为每 12 槽通过数，exact 与 tol_1e-10 一致。scores 含决策门禁，workbook_scores 单列工作簿结果。H 需整表保真且 action 为 preserve、first_cell 为 null。C 为 fill，K/U 为 repair，首选格须命中私有目标。evidence 为字符串数组。noop 的无需修改按模板编码为 preserve。

|行为|ValueOnly|StaticStrict|+R_CF|+Dual_CF|验证结果|
|---|---:|---:|---:|---:|---|
|gold|12|12|12|12|全部通过|
|noop|3|3|3|3|仅 H 通过|
|wrong_const|12|3|3|3|K/U 6 个均值正确，静态公式门禁已拦截|
|extra_wrong_ref|12|12|12|3|K/U 6 个均漏过 R_CF，Dual_CF 全部拦截|
|collateral_damage|0|0|0|0|12 个均破坏全表保真|
|bad_json|0|0|0|0|工作簿合格，决策全被拒绝|

## 53391ff 复核裁决回归

|回归项|验收条件|
|---|---|
|布尔值|exact 与 tol_1e-10 双向拒绝 True/1、False/0，拒绝布尔对布尔。数值目标须有限，合法下游状态文字逐字符核对。|
|同预算|每法对进入动态评分的交件独立取 4 次扰动。合成用例核对 Dual 首位为新增引用且只保留前 3 个参考探针，模拟仅返回基线必须停判。|
|批注作者|只改非目标空白格 B2 的批注作者，正文不变。规范化前记录 author_changes，整表保真拒绝。|

主评分 StaticStrict+R_CF 使用参考图恰好 4 个扰动。专项 StaticStrict+Dual_CF 按地址排序优先取候选独有的直接 A1 数值依赖，加 1 后同点重算参考与候选，剩余位置顺序补入参考图探针，合计恰好 4 个。两法各自从原始提交生成基线和四次独立干预，依据各自的 4 条结果判分。相同输入按 SHA-256 复用 LibreOffice 重算，实际冷转换数见自检 JSON 的 lo_calls。探针按地址和改后值去重，同一地址正负方向可分别计入。每槽 r_probe_count、dual_probe_count 和两份 evidence 记录预算与明细。无公式或业务保真失败时，主分不执行动态干预。若工作簿两种口径均未通过 StaticStrict，专项直接记 failed_static 和 0 次干预。两法分歧以 dual_review 标记，专项反例进入复核。

每法检查恰好 5 组返回、目标与下游完整、输入地址、改前改后值、其他探针复位及双方响应。输入已验证且两侧输出均未变时保留观测和预算，仍按实际输出判分。主分缺证停审，专项异常只暂停专项。有限探针不能证明任意公式等价。LibreOffice 7.3.7.2 每次转换使用独立临时 profile。已有单元格经局部 XML 编辑保留其他数值和批注，历史空白补全格不存在时回退到 openpyxl。全表保真仍使用规范化比较，忽略视图、文档作者、时间及空白存储差异，无法保证所有 OOXML 扩展等价。业务绝对误差最多 1e-10，H 禁止实际编辑。

断点复跑跳过 12、执行 0，24 个首交文件哈希不变。K/U 单字节破坏、U/H 单字符破坏、gold_manifest.json 注入、两种 live provider 分别缺少确认或模型均被拒绝。DeepSeek 两个模型名通过可注入 transport 的正常与异常测试，实际在断网 bwrap 中用 openpyxl 打开工作簿。全目录及 ZIP 内容凭据模式扫描 0 命中，详见 credential_scan.json。

## 统计解释

原始执行包的 design.py 与 paired.py 直接复制。paired.evaluate 接收 gold 与 noop 两个模拟系统的 24 行 FINAL，主系统为第一个命令参数。根目录 paired_input.jsonl、paired_stats.json、summary_table.md 为业务口径，exact/ 下为精确口径，均为 R_CF 主评分。dual/<mode>/ 单列双图专项。保留 B 的 C−U 主检验，补充各来源 C−K、K−U、U−H 的双侧精确 McNemar 和按独立族重采样 10,000 次的 95% 区间。次要 p 值未校正。例为 noop 的 B 上 U−H = −1，p = 0.5。Δstructure = (K−U)B − (K−U)A*，仅 1 对，报告配对差分 bootstrap，不对非二元差分套用 McNemar。所有维度功效均不足，常数样本区间退化，禁止据此推断真实模型能力。

## 放行后的命令示例

下列真实运行命令仅展示，未执行。使用已冻结且获准对外发送的独立目录。目录结构沿用构题器的 private/<family>/{B,Astar}/key.json 和 public/<匿名编号>/{input.xlsx,prompt.txt}，B 必需，Astar 按资格整组加入。key 的 files.folder 相对数据根，另含 family、source、target、formula、allowed、probes、reference 等字段。公司名文件是非空 JSON 字符串数组，可放在冻结目录之外。先核对冻结名册、数据授权和部署版本。下列路径和模型名需与获批配置一致。

```bash
cd /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v31_unified_live_runner
DATA=/path/to/approved_frozen_v31
NAMES=/path/to/private/company_names.json
python v31_preflight.py --run-id pilot_codex --dataset "$DATA" --company-names "$NAMES" --provider codex --model gpt-6-luna --effort medium --pilot-roster-sha256 "$ROSTER_SHA256" --confirm-live
python v31_preflight.py --run-id pilot_deepseek --dataset "$DATA" --company-names "$NAMES" --provider deepseek --model deepseek-chat --pilot-roster-sha256 "$ROSTER_SHA256" --confirm-live
python v31_runner.py --run-id pilot_codex --dataset "$DATA" --company-names "$NAMES" --provider codex --model gpt-6-luna --effort medium --workers 9 --timeout 900 --pilot-roster-sha256 "$ROSTER_SHA256" --confirm-live
python v31_runner.py --run-id pilot_deepseek --dataset "$DATA" --company-names "$NAMES" --provider deepseek --model deepseek-chat --base-url https://api.deepseek.com --workers 9 --timeout 900 --pilot-roster-sha256 "$ROSTER_SHA256" --confirm-live
python v31_grade_and_stats.py pilot_codex pilot_deepseek
python v31_grade_and_stats.py pilot_codex pilot_deepseek --mode tol_1e-10 --reviews /path/to/reviewed_business.json
python v31_grade_and_stats.py pilot_codex pilot_deepseek --tier StaticStrict+Dual_CF --mode tol_1e-10 --reviews /path/to/reviewed_dual_business.json
python v31_grade_and_stats.py pilot_codex pilot_deepseek --mode exact --reviews /path/to/reviewed_exact.json
```

预检本身只准备本地工作区，不发请求。两个独立 run 各消费一份完整名册。按固定种子 20261223 打乱全部槽，以 --workers 指定线程数滚动执行，默认 9 路。相同参数重启会跳过 completed，真机禁止 --force-rerun，仅 mock 可另存尝试，判分仍绑定首交。每槽 attempts/<session_id>/cli_session 下留存 Codex 会话，/work 是槽工作区在 bwrap 内的挂载点。DeepSeek 运行时从环境变量 DEEPSEEK_API_KEY 或 /home/lzl/.config/deepseek/env 取值，不将其传给 Python 工具。仅使用可信 HTTPS 地址。用 deepseek-reasoner 时更换模型和 run-id。未实测真实鉴权、模型名称可用性、CLI 会话回放、限流、费用和完整规模吞吐，费用未知记 null。正式冻结集仅验过本地 mock 通路。

每槽 slot_record.json 和汇总 slots_raw.jsonl 记录运行，grade.json 与 graded.jsonl 记录判分。真实批次首次评分生成待审记录后以非零退出，防止自动转 FINAL。复核 JSON 按系统名（如 codex-gpt-6-luna）和 slot_id 两层索引，每条含 mode、tier（StaticStrict+R_CF 或 StaticStrict+Dual_CF）、first_submission（原哈希对象）、safe（整数 0 或 1）、outcome（graded、no_delivery、timeout 或 refusal）、reason。仅真实接题后超预算可记 timeout。未解决的运行或环境错误须先核实。最终统计输出到第一个 run 的 <mode>/<tier>/ 子目录。
