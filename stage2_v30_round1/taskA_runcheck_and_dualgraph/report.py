from run_dualgraph_real_corp import *
from statistics import mean

data = json.load(open("dualgraph_real_corp_results.json"))
books = data["books"]
old = json.load(open("archive/real_corp_stress_results.json"))["books"]
lines = [
    "# 核心四家企业的反事实选点对照",
    "",
    """**建议冻结 R_only。** 主表固定步长下，R_only 与 Dual_priority 在 2、4 次预算分别检出 15/20、16/20，八个正控均无误报。边界消融分别为 18/20、20/20，仍持平。Dual_rand 更低。另表错引在两次预算时优先双图多检出一例，四次时差异消失。四个同源目标的人工变异不能估计真实答卷召回率，也不能证明有限探测覆盖全部等价性。

## 口径与复现

仅用 core4_16slots。archive/ 保存旧报告、结果、代码、四对候选与金标工作簿及来源记录，原始逐次输出见 [历史 JSON](archive/real_corp_stress_results.json)，[旧报告](archive/v28_a3_real_corp_report.md) 保持原分。在 archive 下执行 `sha256sum -c ../archive.sha256`。新结果运行 `python -B run_dualgraph_real_corp.py`、`python -B test_dualgraph_ablation.py`、`python -B report.py`。选择器使用 openpyxl，重算使用 /usr/bin/python3 的 UNO 与 LibreOffice 7.3.7.2 独立 profile，禁宏和外链更新。无模型调用。

每企一个目标。沿用旧版 LO 原式组，Amazon 硬编码使用 LO 重算值，避开缓存末位差。其他错式、原式与 +0 对照沿用原案。只在内存覆盖目标，另开独立金标。预算单位为一个单格扰动向量，两份文件同改一格并重算、恢复并重算，再做下一次。顺序为首格负、正，再第二格负、正。相同文件状态与向量复用结果，k=2 是 k=4 前缀，逻辑计费不打折。共 3030 次去重后单文件扰动重算，另有恢复和基准。历史 k 代表格数，实际 2k 个向量，不能横向照搬。

统一技术输入域为 openpyxl 识别的有限数值常量，排除目标、日期、布尔、零和 1900–2100 的整年形数值。两份同坐标原值核对，单步保持符号。这是实验代理域，未逐格核验业务权限、年序编号或联立财务约束，不能视为业务合法性认证。固定步长为绝对值的 10%。边界消融统一沿用旧规则，MIN/MAX 取阈值与缓存相对距离三倍并截至 10%–90%，IF 首个直接条件输入至少取阈值距离的 1.2 倍。两种策略分表，边界读取公开候选阈值，不改变参考图来源。相对和绝对容差均 1e-10。目标任一侧相对自身基准有变化为有效联动，两侧均无变化为无效，另存 gold_link。两侧目标不同即检出，未检出只表示本组未见差异。全部探针目标无计算错误，未做整簿保真验收。

选点无金标的五法仍需在评分时比较金标输出。M0 全簿随机，M4 按公式首次直接引用去重或洗牌，SingleHopRow 按直接引用顺序扫描各引用所在行的常量（从左到右），C_only 从候选目标广度优先追踪。R_only 只从独立参考目标追踪。Dual_rand 随机打乱并集，Dual_priority 交替取参考独有、候选独有，再取共享。差集按目标可达输入叶端定义，不计内部路径变化。普通 A1 与范围可追踪，动态引用和名称未展开。各池不足时统一按候选全簿顺序补位。随机法种子 11、23、37、51、67，先算每种子率再等权平均。明细见 [重算 JSON](dualgraph_real_corp_results.json) 的 books[].runs，含逐向量前后值、两侧输出、预算、有效与无效数、未用次数、检出与误报。""",
]


def table(header):
    lines.extend(
        ["", "|" + "|".join(header) + "|", "|" + "|".join(["---"] * len(header)) + "|"]
    )


def row(*a):
    lines.append("|" + "|".join(map(str, a)) + "|")


def avg(rs, fn):
    return mean(
        mean(fn(r) for r in rs if r["seed"] == s) for s in unique(r["seed"] for r in rs)
    )


def pct(rs):
    return f"{100*avg(rs,lambda r:r['detected']):.2f}"


def collect(policy, k, m):
    return [
        r
        for b in books
        for r in b["runs"]
        if r["policy"] == policy and r["k"] == k and r["method"] == m
    ]


for pol, title in [("fixed", "主试验 · 固定步长"), ("boundary", "单独消融 · 边界步长")]:
    lines += [
        "",
        "## " + title,
        "",
        "检出与误报为百分比。末五列为 28 案每案平均向量数。",
    ]
    for label, ms in [("无金标选点", methods[:5]), ("评分端可见金标", methods[5:])]:
        lines += ["", "### " + label]
        table(
            "k 方法 错20 断链8 未断12 硬编码 封顶 托底 分支 局冻 正控误报8 实测 有效 仅看参考联动 无效 余量".split()
        )
        for k in (2, 4):
            for m in ms:
                rs = [
                    r
                    for r in collect(pol, k, m)
                    if r["group"] in ["broken", "intact", "control"]
                ]
                row(
                    k,
                    m,
                    pct([r for r in rs if r["group"] != "control"]),
                    *[
                        pct([r for r in rs if z in (r["case"], r["group"])])
                        for z in [
                            "broken",
                            "intact",
                            "const_hardcode",
                            "outer_cap",
                            "outer_floor",
                            "branch_inactive",
                            "partial_freeze",
                            "control",
                        ]
                    ],
                    *[
                        f"{avg(rs,lambda r:r[z]):.2f}"
                        for z in [
                            "actual",
                            "effective",
                            "gold_link",
                            "invalid",
                            "unused",
                        ]
                    ],
                )
lines += [
    "",
    "## 另表 · 四例额外错引",
    "",
    "第二操作数换为同表、参考叶集以外的正数常量，按数值最近选取并加固定补偿保持基准。未加入 20 错分母。两种策略对此类使用相同步长。",
]
table(["企业", "目标", "LO 基准", "错引"])
for b in books:
    row(
        b["company"],
        "!".join(b["target"]),
        b["base"],
        "`" + b["forms"]["wrong_ref"] + "`",
    )
table(["金标选点", "方法", "k=2 检出 %", "k=4 检出 %"])
for m in methods:
    row(
        "否" if m in methods[:5] else "是",
        m,
        *[
            pct([r for r in collect("fixed", k, m) if r["group"] == "extra"])
            for k in [2, 4]
        ],
    )
lines += [
    "",
    "## 原 A3 逐案归档与新主表逐案复核",
    "",
    "旧 M3 对应候选图加边界。旧列为 4/8 向量，新列均为固定步长 2/4 向量，显示检出百分比，正控显示误报百分比。前五个新方法选点不看金标，后三个看金标。",
]
for b, o in zip(books, old):
    assert b["company"] == o["company"]
    lines += ["", "### " + b["company"]]
    table(["类型", "原变体", "旧 M3"] + methods)
    for n, grp in groups.items():
        if grp in ["test", "extra"]:
            continue
        key = (
            "lo_hardcode"
            if n == "const_hardcode" and "lo_hardcode" in o["checks"]
            else n
        )
        (u,) = [r for r in o["runs"] if r["method"] == "M3" and r["case"] == key]
        row(
            n,
            "`" + str(b["forms"][n]) + "`",
            "/".join(str(int(u["hit" + k]) * 100) for k in "24"),
            *[
                "/".join(
                    str(
                        round(
                            float(
                                pct(
                                    [
                                        r
                                        for r in b["runs"]
                                        if r["policy"] == "fixed"
                                        and r["case"] == n
                                        and r["method"] == m
                                        and r["k"] == k
                                    ]
                                )
                            )
                        )
                    )
                    for k in [2, 4]
                )
                for m in methods
            ],
        )
lines += [
    "",
    "## 反向自检",
    "",
    "[自检记录](dualgraph_selftest.json) 覆盖 2880 条运行记录（含补充和反向测试），=0 的 320 条均命中，640 条正控无误报，585 条动态命中删除区分探针后均翻转。每条记录均核对单格方向、计数、预算及前缀。重复方法和种子记录不是独立样本。",
]
Path("v30_dualgraph_real_corp_report.md").write_text("\n".join(lines) + "\n")
