from test_v31_builder import verify, get, read, cells
from pathlib import Path
import json

BASE = Path(__file__).resolve().parent


def load(p):
    return json.loads((BASE / p).read_text())


f = load("v31_funnel.json")
r = load("replay.json")
tests = load("v31_selftest.json")
verify(tests)
assert len(tests) == 8 and sum(x["generated"] for x in f.values()) == 4
header = f"""# V3.1.2 未知工作簿构题器 · 开发池离线验收

**四份开发底稿均成题并配对，三类算子均有实例。** V3.0 同口径三本由 2/3 提升到 3/3，新增 dev_04 也通过。开发样本极小且已暴露，不能外推冷启动成功率。模型答题 0 次，人工盲验 0 次。

|项目|V3.0|V3.1.2|
|---|---:|---:|
|B 成题|2/3|4/4|
|同源 A* / B|1/2|4/4|
|已签发错因|冻结 1 类|冻结、近邻错引、聚合截断 3 类|
|结构|原表下移一行|Inputs 数值叶 + Schedule 依赖子图|
|前三本构建秒数之和|39.10|{sum(x['seconds'] for x in list(f.values())[:3]):.2f}|
|全部构建秒数之和 / LO 文件重算|39.10 / 36|{sum(x['seconds'] for x in f.values()):.2f} / {sum(x['lo_calls'] for x in f.values())}|

时间来自各自最终构建记录，含拒绝，未计调试。构建与改名复跑可并行，耗时之和不等于墙钟。V3.0 数据取自同级 v30_taskB_unknown_builder/v30_unknown_builder_report.md。

## 最终漏斗

|底稿|原表数 / 公式 / AST 解析|静态通过 / 动态尝试|漂移格|算子|候选 B=A*|全部下游|非空格 B→A*|构建 / 复跑秒|
|---|---:|---:|---:|---|---:|---:|---:|---:|
"""
for n, x in f.items():
    m = load(f"private/{n}/Astar/key.json")
    a = read(get(m["files"]["H"]))
    assert a.sheetnames == ["Inputs", "Schedule"]
    header += f"|{n}|{x['sheets']} / {x['formulas']} / {x['parsed']}|{x['static']} / {len(x['attempts'])}|{len(x['drift'])}|{x['operator']}|{len(x['scope'])}|{x['descendants']}|{x['populated']}→{len(cells(a))}|{x['seconds']:.2f} / {r[n]['seconds']:.2f}|\n"
header += """
原件用 LO 7.3.7.2 独立临时配置冷重算两次，均无错误且读回全表完全相等。盲化统一清理文档属性、选区、公式缓存与计算链，展开共享公式，固定 ZIP 时间戳。四态仅局部改目标 XML，保留其他数值、样式和图形。dev_02 的 Transaction_DCF!C30 仍相差约 4.89×10⁻⁹，未落入最终候选核心。全部 15 格差异逐项载于 v31_funnel.json 的 drift 字段。候选范围的全部上游、目标和目标全部已解析下游要求原始与盲化结果完全一致。仅服务于下游其他分支的附加依赖不参与原件核心门禁，仍参加双表配对核验。dev_02、dev_03 分别因核心漂移过滤 26、17 个候选。

## 配对与难度

按行、列寻找至少三个连续相对共识公式，支持多元四则和单段 SUM。先按种子 731 打乱，再优先聚合和较小闭包，最多试八项。聚合删除非零端点，题面仅提示边界完整性。同表数值叶优先近邻错引，其他适用项冻结。错引和截断有基准见证，冻结以扰动区分。dev_04 用无引用的常数算式保留运算顺序，避免直接写入缓存值导致下游舍入偏差。dev_03 错引导致同值相除后减一，属于明显错例。

重建抽取候选范围与目标所有已识别下游的完整上游依赖。保留空白范围位置、候选复制锚点和横向数组隐式交叉所需的列对齐。固定整数选择的三行 OFFSET 转为 INDEX，命名地址解析为直接引用。初版独立压缩各表列曾使跨表检查值失配，已改用共享列序并复跑。仅验证所列输入域，未证明任意编辑后等价。

"""
header += f"""每本基准及两个输入各 ±1，共 20 组目标，最大绝对差 {max(abs(a-b) for x in f.values() for a,b in x['astar']['targets']):.2g}。全部映射位置共核对 {sum(x['astar']['checked'] for x in f.values())} 次，数值门限 1e-10，文本要求相同。A* 不增加独立样本量。

**正式四对均为 easy_tier。** 逐例用邻格平移验证可复制，包含 SUM 的 dev_02 也一样。公开规则不列操作数，能检验定位和保真，但不能据此宣称需要复杂推理或已测得结构差值。dev_02 的汇总还依赖大量旁支，双表压缩幅度较小。

## 离线验收

四对 × 两版 × 四态 × 八类，共 256 项符合预期。K/U 文件逐字节一致，U/H 题面逐字一致。改名隔离复跑 32 份文件和 32 份题面 SHA-256 全部一致。每版分别篡改真值、删除探针、写入 =0，共 24 项均翻转。控件共重算 {sum(t['lo_calls'] for t in tests.values())} 份文件，同份交件的基准和探针共用一次新建 LO 配置，按字节哈希复用相同结果。

无损另存控件在 openpyxl 重存后恢复其 16 位序列化产生的数值尾差。dev_03/B 的 C30、D30、D32（Commodity 表）发生此类变化，四态额外保留未修正的 raw_openpyxl 交件，严格保真均失败，业务保真均通过，修复正确性另判。缺 decision 的另存一律不计完整交付。工作簿保真评分基于 openpyxl 可表示内容，对扩展图形和页眉页脚不提供逐字节保障。

从任意目录依次用绝对路径运行 `python run.py`、`python replay.py`、`python test_v31_builder.py`、`python report.py`。输入仅为 private 下四份中性开发副本。public 为本地交件目录，未核验再分发许可。签发结果以 v31_funnel.json 和 v31_selftest.json 为准。
"""
u = {
    (
        BASE
        / load(f"private/{n}/{src}/key.json")["files"]["U"]["folder"]
        / "prompt.txt"
    ).read_text()
    for n in f
    for src in ("B", "Astar")
}
assert len(u) == 1
header += (
    """
## 盲查范围与完整 U/H 题面

下列文本在两版、全部底稿中完全一致。C/K 仅另给目标地址、业务标签和一致性要求。

```text
"""
    + u.pop()
    + """```

|底稿|B 序列 / 去重格|A* 序列 / 去重格|H 违例 B / A*|U 违例 B / A*|
|---|---:|---:|---:|---:|
"""
)
for n, x in f.items():
    a = x["astar"]
    header += f"|{n}|{x['in_scope_series_count']} / {x['in_scope_formula_cells']}|{a['in_scope_series_count']} / {a['in_scope_formula_cells']}|0 / 0|1 / 1|\n"
raw = tests["dev_03/B"]["raw_resave"]["H"]["grade"]
header += f"""
对全表有引用且重算为数值的公式，按行列取长度至少三的极大连续平移序列，交叉格只计一次，业务标题去重。以 H 成员为私有审计范围，用三格多数规则复核 H/U，U 唯一违例均为目标。零违例仅指该范围的相对引用一致性，无法排除整段同错或未入选的断裂序列。目标同类块大小相等，但全表搜索规模不同，结构差异与干扰量不能单独归因。

## 双口径

dev_03/B 健康态 raw_openpyxl 的 strict_preserved={raw['strict_preserved']}，strict={raw['strict']}，business_preserved={raw['business_preserved']}，business={raw['business']}。三格精确尾差见自测 tolerated。只容许两侧均为有限数值常量且绝对差不超过 1e-10，重算仍使用原始交件。32 份真实改坏旁格的交件均双失败并标记 collateral。布尔、文本、空值、公式文本和超差数值另有负控。

## standard_tier 只读盘点

|底稿|原公式|共识覆盖|其余可邻移|独立|静态通过|语义规则匹配|双表通过|
|---|---:|---:|---:|---:|---:|---:|---:|
"""
for n, x in f.items():
    v = x["standard_tier"]
    counts = v["counts"]
    header += f"|{n}|{x['formulas']}|{counts['consensus']}|{counts['other_copyable']}|{v['independent']}|{len(v['review'])}|{v['rule_verified']}|{v['paired']}|\n"
header += """
独立指四邻均不能直接平移。按首次阻断计数，静态筛选含可解析性、业务标签、独立求值、两个可扰动输入、下游、依赖闭包和核心漂移。静态通过后，按开发池观察制定的三条语义规则核对标签与运算树（净债务、企业价值、订单积压与收入之比），只计能由该规则集解释的实例。通过者还须通过 B 基准及四个探针、下游响应、A* 全映射等价和重建后不可邻移。该项为只读可行性验证，未给独立单格签发多期间盲查题，不计入正式四对。

"""
for n, x in f.items():
    v = x["standard_tier"]
    reasons = [
        f"{k} {z}"
        for k, z in v["counts"].items()
        if k not in ("other_copyable", "consensus", "static pass pending rule review")
    ]
    header += f"- {n} 首次阻断为 " + "、".join(reasons) + "。\n"
    for rec in v["review"]:
        if rec["paired"]:
            a = rec["astar"]
            result = f"通过，映射至 {a['target']}，五态最大差 {max(abs(u-v) for u,v in a['targets']):.2g}"
        else:
            result = rec["reject"]
        header += f"  - {rec['target']} · {rec['rule'] or '无匹配规则'} · {result}\n"
rows = [row for x in tests.values() for row in x["rows"]]
cases = tests["dev_01/B"]["synthetic_regressions"]
assert len(cases) == 12 and all(
    not x["delivery_strict"] and not x["delivery_business"] for x in cases.values()
)
assert cases["baseline_only"]["scenario_count"] == 1
assert cases["comment_author"]["status"] == "collateral"
assert all(
    cases[name]["status"] == "stopped"
    for name in (
        "baseline_only",
        "boolean_True",
        "boolean_False",
        "extra_scenario",
        "missing_downstream",
        "boolean_downstream",
        "missing_target",
    )
)
fields = (
    "workbook_strict",
    "workbook_business",
    "localization_pass",
    "delivery_strict",
    "delivery_business",
)
header += """
## V3.1.2 评分器复核

下表为控制交件的通过数。定位只检查 decision.json 的字段类型、动作和首格，H 要求 preserve 与空首格。负控也可带正确决策，因此定位数不代表模型能力。完整交付要求工作簿与定位同时通过。旧字段 strict、business 和 pass 状态仅反映工作簿，汇总完整交付须用 delivery_strict 或 delivery_business。

|交件|数量|工作簿严格|工作簿业务|定位|完整严格|完整业务|
|---|---:|---:|---:|---:|---:|---:|
"""
for name in sorted(set(r["control"] for r in rows)) + ["合计"]:
    group = [r for r in rows if name == "合计" or r["control"] == name]
    header += (
        "|"
        + name
        + "|"
        + str(len(group))
        + "|"
        + "|".join(str(sum(r[k] for r in group)) for k in fields)
        + "|\n"
    )
header += f"""
八份健康态无损另存均通过工作簿检查，缺决策使完整交付均失败。额外的 dev_03/B 健康态 raw_openpyxl 工作簿业务通过，定位为 {raw['localization_pass']}，完整业务为 {raw['delivery_business']}。

另用独立合成工作簿验证 {len(cases)} 项反证，结果保存在 v31_selftest.json 的 dev_01/B.synthetic_regressions，未计入上表或开发样本量。

- 缺决策、证据字段类型错误、动作不符、首格错误时，工作簿双通过，定位和完整交付均失败。
- 本地 LO 实算 TRUE() 与 FALSE() 对照 1 与 0，均拦截。精确和容差比较另做双向布尔断言。
- 仅返回基线、返回六组、末组缺目标或下游、末组下游为布尔值均停止评分。有效交件必须返回基准加四组扰动，逐组核对目标和全部下游。文本状态精确比较。无动态公式的空目标直接判语义失败。
- 保持空白旁格批注正文不变，只把作者改为 TamperedAuthor，规范化前捕获 {cases['comment_author']['comment_changes'][0]}，双保真失败，判 collateral。

从 /home/lzl 以绝对路径运行 test_v31_builder.py，退出码 0。未进行模型答题或先导运行。
"""
Path(BASE, "v31_builder_upgrade_report.md").write_text(header)
