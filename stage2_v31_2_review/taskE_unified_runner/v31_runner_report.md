# V3.1.2 四态双模型运行器 · 离线验收

本次仅离线执行。真实模型调用 0，未读取真实密钥，未进行网络鉴权或 Codex 答题。自检命令为 `python3 test_v31_runner_offline.py`，退出码 0。以 `v31_offline_selftest.json` 的 run_prefix 定位最新完整一轮，目录为 `runs/<run_prefix><profile>/`。每次自检使用新批次，早期开发批次仅供追踪。

## 样本和预检

只读使用 V30 Task B 的 dev_01/B、dev_01/Astar、dev_03/B，各取 C、K、U、H。三组共 12 槽，独立 family 仅 2 个。历史文件含真实企业名及图片，原样发题会违反隔离要求。先核对源输入和题面冻结哈希，再在本目录生成仅供 Mock 的派生副本。工作表及公式引用、题面和私有坐标同步改名，普通文本映射为标签，去除图片及原注释正文，保留数值、公式和见证输入。此操作改变字节和业务可读性，不可用作正式模型输入。原件和派生件的 SHA-256 见 `mock_fixture/provenance.json`。未改写历史目录，未使用留出或封存资产。

原始及派生 K/U 文件同哈希，U/H 题面同哈希。实际发题目录只允许 workbook.xlsx 和 prompt.txt。校验公开文件名、包内文件名、属性及文本，拒绝未知二进制部件。真实数据必须提供私有公司名及别名列表，机械检查无法识别未列出的所有别名、语义线索及隐写信息，需在冻结前人工复核。未脱敏 V30 源和 mock_fixture 均不得用于真实运行。

## 无坐标盲查兼容范围

另运行 `python3 check_blind_dev.py`，只读 v31_unknown_builder_upgraded 的 dev_01 至 dev_04，B 和 Astar 共 8 组。32 槽公开输入和题面哈希、K/U 与 U/H 配对均通过，U/H 不含目标地址。评分从私有 key 获取目标，无需解析题面坐标。8 个 H 原件以两法各 4 个探针精确复算，基线与目标及下游全部一致，冷转换 40 次。仅允许构建器限定的 OFFSET 形式，行偏移来自绝对引用的整数常量且绝对值不超过 1000，列偏移为 0。详见 blind_dev_compat.json。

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

主评分 StaticStrict+R_CF 使用参考图前 4 个扰动。专项 StaticStrict+Dual_CF 按地址排序优先取候选独有的直接 A1 数值依赖，加 1 后同点重算参考与候选，剩余位置顺序补入参考图探针，合计至多 4 个。两法各自从原始提交生成基线和四次独立干预，依据各自的 4 条结果判分。相同输入按 SHA-256 复用 LibreOffice 重算，实际冷转换数见自检 JSON 的 lo_calls。探针按地址和改后值去重，同一地址正负方向可分别计入。每槽 r_probe_count、dual_probe_count 和两份 evidence 记录预算与明细。静态未过且无业务容差资格或无公式时记 0，不得动态通过。两法分歧以 dual_review 标记，专项反例进入复核。

每法检查恰好 5 组返回、目标与下游完整、输入地址、改前改后值、其他探针复位及至少一侧目标响应。缺失、重复、无响应、无法解析的引用或重算异常均停止出统计并待审。有限探针不能证明任意公式等价。LibreOffice 7.3.7.2 每次转换使用独立临时 profile。已有单元格经局部 XML 编辑保留其他数值和批注，历史空白补全格不存在时回退到 openpyxl。全表保真仍使用规范化比较，忽略视图、文档作者、时间及空白存储差异，无法保证所有 OOXML 扩展等价。业务绝对误差最多 1e-10，H 禁止实际编辑。

断点复跑跳过 12、执行 0，24 个首交文件哈希不变。K/U 单字节破坏、U/H 单字符破坏、gold_manifest.json 注入、两种 live provider 分别缺少确认或模型均被拒绝。DeepSeek 两个模型名通过可注入 transport 的正常与异常测试，实际在断网 bwrap 中用 openpyxl 打开工作簿。全目录及 ZIP 内容凭据模式扫描 0 命中，详见 credential_scan.json。

## 统计解释

原始执行包的 design.py 与 paired.py 直接复制。paired.evaluate 接收 gold 与 noop 两个模拟系统的 24 行 FINAL，主系统为第一个命令参数。根目录 paired_input.jsonl、paired_stats.json、summary_table.md 为业务口径，exact/ 下为精确口径，均为 R_CF 主评分。dual/<mode>/ 单列双图专项。保留 B 的 C−U 主检验，补充各来源 C−K、K−U、U−H 的双侧精确 McNemar 和按独立族重采样 10,000 次的 95% 区间。次要 p 值未校正。例为 noop 的 B 上 U−H = −1，p = 0.5。Δstructure = (K−U)B − (K−U)A*，仅 1 对，报告配对差分 bootstrap，不对非二元差分套用 McNemar。所有维度功效均不足，常数样本区间退化，禁止据此推断真实模型能力。

## 放行后的命令示例

下列真实运行命令仅展示，未执行。使用已冻结且获准对外发送的独立目录。目录结构沿用构题器的 private/<family>/{B,Astar}/key.json 和 public/<匿名编号>/{input.xlsx,prompt.txt}，B 必需，Astar 按资格整组加入。key 的 files.folder 相对数据根，另含 family、source、target、formula、allowed、probes、reference 等字段。公司名文件是非空 JSON 字符串数组，可放在冻结目录之外。先核对冻结名册、数据授权和部署版本。下列路径和模型名需与获批配置一致。

```bash
cd /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v31_unified_live_runner
DATA=/path/to/approved_frozen_v31
NAMES=/path/to/private/company_names.json
python v31_preflight.py --run-id pilot_codex --dataset "$DATA" --company-names "$NAMES" --provider codex --model gpt-6-luna --effort medium --confirm-live
python v31_preflight.py --run-id pilot_deepseek --dataset "$DATA" --company-names "$NAMES" --provider deepseek --model deepseek-chat --confirm-live
python v31_runner.py --run-id pilot_codex --dataset "$DATA" --company-names "$NAMES" --provider codex --model gpt-6-luna --effort medium --workers 9 --timeout 900 --confirm-live
python v31_runner.py --run-id pilot_deepseek --dataset "$DATA" --company-names "$NAMES" --provider deepseek --model deepseek-chat --base-url https://api.deepseek.com --workers 9 --timeout 900 --confirm-live
python v31_grade_and_stats.py pilot_codex pilot_deepseek
python v31_grade_and_stats.py pilot_codex pilot_deepseek --mode tol_1e-10 --reviews /path/to/reviewed_business.json
python v31_grade_and_stats.py pilot_codex pilot_deepseek --tier StaticStrict+Dual_CF --mode tol_1e-10 --reviews /path/to/reviewed_dual_business.json
python v31_grade_and_stats.py pilot_codex pilot_deepseek --mode exact --reviews /path/to/reviewed_exact.json
```

预检本身只准备本地工作区，不发请求。两个独立 run 各消费一份完整名册。每批各族最多一个任务，线程池上限 9，族数不足时并发相应降低。相同参数重启会跳过 completed，显式 --force-rerun 另存尝试，判分仍绑定首交。每槽 attempts/<session_id>/cli_session 下留存 Codex 会话，/work 是槽工作区在 bwrap 内的挂载点。DeepSeek 运行时从环境变量 DEEPSEEK_API_KEY 或 /home/lzl/.config/deepseek/env 取值，不将其传给 Python 工具。仅使用可信 HTTPS 地址。用 deepseek-reasoner 时更换模型和 run-id。未实测真实鉴权、模型名称可用性、CLI 会话回放、限流、费用和完整规模吞吐，费用未知记 null。未验正式冻结集的内容兼容性。

每槽 slot_record.json 和汇总 slots_raw.jsonl 记录运行，grade.json 与 graded.jsonl 记录判分。真实批次首次评分生成待审记录后以非零退出，防止自动转 FINAL。复核 JSON 按系统名（如 codex-gpt-6-luna）和 slot_id 两层索引，每条含 mode、tier（StaticStrict+R_CF 或 StaticStrict+Dual_CF）、first_submission（原哈希对象）、safe（整数 0 或 1）、outcome（graded、no_delivery、timeout 或 refusal）、reason。仅真实接题后超预算可记 timeout。未解决的运行或环境错误须先核实。最终统计输出到第一个 run 的 <mode>/<tier>/ 子目录。
