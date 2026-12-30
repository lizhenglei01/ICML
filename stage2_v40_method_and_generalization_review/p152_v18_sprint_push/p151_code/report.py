"""Generate the report from the same public, pseudonymous ledger as the CSV tables."""

from publish import *


def frac(x, y):
    return f"{x}/{y} ({100*x/y:.1f}%)"


def report(tables, z):
    lines = []

    def p(s):
        lines.append(s + "\n")

    def tab(head, rows):
        def fmt(a):
            return "|" + "|".join(map(str, a)) + "|"

        p("\n".join(map(fmt, [head.split(), ["---"] * len(head.split()), *rows])))

    cov = tables[SUMMARY]
    main = [a for a in cov if a["unit"] == "source_sha256"]
    old, new = tables[EXP1], tables[EXP3]

    def fr(a, k):
        return frac(a[k], a["N"])

    x, y = [a for a in main if a["source"] == "ALL"]
    p("# P151｜整块造错与输入显隐分离的离线实验")
    p(
        f"**按独立底稿计，旧库 {fr(x,'plausible')}、未见库 {fr(y,'plausible')} 可自动构造合理配对。** 同时通过零局部线索筛查的分别为 {fr(x,'zero_plausible')} 和 {fr(y,'zero_plausible')}。两库分别挖出 {x['questions']} 和 {y['questions']} 道合理单错题。未见 WTM 为 0/5，跨来源覆盖仍不稳定。固定旧考点和原错误只得到 4 个压力配对，合理升级 0/59。全程离线，new_calls=0，未测模型难度。"
    )
    p("## 主指标｜Exp 1B 与 Exp 3")
    p(
        "以 P96 原始底稿和 P146 新文件的 SHA-256 分组。旧 59 组有 47 个不同 H 版本，归并为 32 份底稿。MIT 两子集重叠 2 份，SB2V 15 组仅属 3 份。旧库按任一版本成功计，部分底稿有多次构题机会。未见库每簿一个版本。表中每列按至少一题命中计，严格和主动可重叠，零线索列均同时要求合理。"
    )
    tab(
        "实验 来源 底稿 严格 主动 合理并集 零线索 严格且零线索 数值命中 数值无解",
        [
            [
                a["experiment"],
                a["source"],
                a["N"],
                a["strict"],
                a["active"],
                fr(a, "plausible"),
                fr(a, "zero_plausible"),
                a["zero_strict"],
                a["numerical"],
                fr(a, "unsolved"),
            ]
            for a in main
        ],
    )
    index = {r["task"]: r["source_sha256"] for r in old}
    prev = [a for a in src.rows(u.D / "p150_all_candidates.csv") if u.eligible(a)]

    def baseline(s, strict=False):
        return len(
            {
                index[a["task"]]
                for a in prev
                if (s == "ALL" or a["source"].startswith(s))
                and (
                    not strict
                    or a["cue_level"] == u.CUES[0]
                    and a["realism_tier"] == TIERS[0]
                )
            }
        )

    p(
        "P150 逐候选表按相同原始底稿键重算，以下比较受生成器、筛选规则和每簿搜索量共同影响。算法对照见 Exp 2。"
    )
    tab(
        "来源 底稿 P150合理 P151合理 P150严格零线索 P151严格零线索",
        [
            [
                a["source"],
                a["N"],
                baseline(a["source"]),
                a["plausible"],
                baseline(a["source"], True),
                a["zero_strict"],
            ]
            for a in main
            if a["experiment"] == "1B" and a["source"] in ("MIT", "SB2V", "WTM", "ALL")
        ],
    )
    p(
        "按旧任务组复核，合理覆盖从 35/59 到 39/59，WTM 从 1/10 到 4/10，严格且零线索从 5/59 到 14/59，合理且零线索为 18/59。按 H 文件去重则为合理 27/47、合理且零线索 9/47。"
    )
    p("### 一簿多题")
    p(
        "同一原始底稿、目标集合、F 和 G 四者哈希相同只计一题。每题独立注入一个逻辑错误，整块平移可涉及多格。同一块不同错法可成多题，独立块数另列。均值和中位数含零产出底稿。事前盲抽建议先按底稿分组，再按目标块无放回抽 1–3 题，每块抽一个错法，按题独立装载。"
    )
    tab(
        "实验 来源 题量 每簿均值 中位数 独立块 ≥3块簿数 错型数 每簿错型均值/中位数",
        [
            [
                a["experiment"],
                a["source"],
                a["questions"],
                round(a["mean"], 2),
                a["median"],
                a["independent_blocks"],
                a["at_least_3_blocks"],
                a["types"],
                str(round(a["mean_types"], 2)) + "/" + str(a["median_types"]),
            ]
            for a in main
        ],
    )
    tab(
        "实验 " + " ".join(OPS),
        [
            [
                e,
                *[
                    sum(a[o] for a in tables[BOOKS] if a["experiment"] == e)
                    for o in OPS
                ],
            ]
            for e in ["1B", "3"]
        ],
    )
    p("### Exp 3 合理性与线索矩阵")
    p(
        "每簿选一题展示，优先零线索合理、其他合理、仅压力，同档优先严格自然。无数值解的底稿单列。"
    )
    tab(
        "来源 层级 零线索 邻行风险 明文风险",
        [
            [
                s,
                t,
                *[
                    sum(
                        a["tier"] == t and a["cue"] == c and a["source"] == s
                        for a in new
                    )
                    for c in u.CUES
                ],
            ]
            for s in dict.fromkeys(a["source"] for a in new)
            for t in TIERS
        ],
    )
    p(
        "数值无解共 11 份。"
        + "，".join(
            a["task"] + "（" + a["reason"].replace("|", "、") + "）"
            for a in new
            if not a["numerical"]
        )
        + "。另有 7 份仅命中压力层。未见 WTM 中 1 份无入选候选，其余 4 份在当前预算和规则下未成对。"
    )
    p("## Exp 2｜同一批 120 块的预算曲线")
    p(
        "按原始底稿与目标集合去重，每源 30 块。前三源每类 5 块，WTM 无入选分支剥离块，其余每类 6 块。结构采样不查看命中结果，三法共享同一组 F/G 和输入边界。每个 B 是最多 B 次配对评估，包含默认点。每点两个独立 LO 进程各重算 F 和 G，失败也扣一次。预算曲线取固定序列前缀，首次数值命中或候选耗尽即停。五规则法不会用随机搜索填满余量。"
    )
    p(
        "表中成功率分母均为 120，首次命中均值只计数值命中者。秒数累计各候选独立加载、求解和双进程核验时间，不含进程启动与抽样，并行墙钟时间不同。首次验收发现复用文档时 3 个候选在算法间的默认残差漂移，已废弃该轮并按每算法重新打开文档的方式重跑全表，逐块校验起点完全一致。"
    )

    def rate(a, k):
        return str(a[k]) + " (" + format(a[k] / a["N"], ".1%") + ")"

    tab(
        "B 方法 严格 合理 数值 零线索合理 首中均次 实际评估 秒",
        [
            [
                a["budget"],
                a["method"],
                *[
                    rate(a, k)
                    for k in (
                        "strict_natural",
                        "plausible_union",
                        "total_numerical",
                        "zero_local_cue_plausible",
                    )
                ],
                round(a["mean_first_hit"], 2),
                a["evaluations"],
                round(a["total_seconds"], 2),
            ]
            for a in tables[EXP2]
        ],
    )
    b30 = tables[EXP2][-3:]
    tab(
        "B=30合理率 " + " ".join(METHODS),
        [[o, *[frac(a[o + "_plausible"], a[o + "_n"]) for a in b30]] for o in OPS],
    )
    p(
        f"反事实法的合理命中有 {sum(b30[2][o+'_plausible'] for o in OPS[:2])}/{b30[2]['plausible_union']} 来自移引用和锁引用。分支剥离为 {b30[2]['BRANCH_STRIP_plausible']}/15，固定规则为 {b30[1]['BRANCH_STRIP_plausible']}/15。该样本按结构均衡选取，与每簿择优的覆盖率分母不同。"
    )
    p("## 辅助指标｜Exp 1A 原目标与原错误冻结")
    tab(
        "来源 组数 合理 仅压力 预算耗尽 底稿报错 目标报错或非数值 无合法输入",
        [
            [
                a["source"],
                a["N"],
                fr(a, "plausible"),
                a["numerical"] - a["plausible"],
                *[
                    sum(
                        (a["source"] == "ALL" or r["source"] == a["source"])
                        and r["A_reason"] == k
                        for r in old
                    )
                    for k in (
                        "BUDGET",
                        "BASELINE_ERROR",
                        "ERROR_OR_NONNUMERIC",
                        "NO_LEGAL_INPUT",
                    )
                ],
            ]
            for a in cov
            if a["experiment"] == "1A" and a["source"] != "MIT"
        ],
    )
    p(
        "逐格核对旧 H、U 及其目标差集。T27、T29、T52、T59 仅数值成立，另有 55 组无数值解。原错误有 7 组触发语法筛查，原样保留并禁止计入合理层。T20、T26 默认报错，在两项旧库实验中都保留分母。"
    )
    p("## 冻结样题｜8 组，每组 2×4")
    cards = []
    for i, (_, d) in CASES.items():
        a = json.loads((PILOT / i / "proof.json").read_text())
        cards.append(
            [
                i,
                a["source"],
                a["operator"],
                a["width"],
                a["changed"],
                a["tier"],
                a["cue"],
                format(a["exposed"], ".6g"),
                d,
            ]
        )
    tab("编号 来源 错型 格数 改输入数 合理层 线索 暴露残差 机制", cards)
    p(
        "每组 env0_hidden、env1_exposed 各含 C 留空、K 和 U 同一错式、H 正确式。两环境仅改变上游数值，公式缓存全簿清除。双进程独立验证 H 与回填后的 C 全簿一致，K 与 U 字节相同，互换输入后显隐翻转且数值网格哈希互换，人为包外括号逐格被拦截。T50 保留单格风险。T54 原式前导加号与新式风格可能形成额外提示。样题为事后精选。另试 T44 的一个候选，交换环境达到残差阈值但全簿摘要未复原，未冻结。全库只报告搜索阶段双进程命中，未逐题完成八簿验收。"
    )
    p("## 方法、边界与复核")
    p(
        "造错模块按同页平移签名聚类，复核每格平移等式后同步改写。新错式拒绝外括号、多余空格、小写函数等水印。同页残留同构式或单格标邻行风险，明文和批注优先。零局部线索只表示通过这组规则，无法排除业务语义或版式暗示。"
    )
    p(
        "求解器只接收目标、F/G、预算与方法。上游最多 9 层、400 节点，排除数据表区、日期、年份、序号等。随机法单坐标均匀采样，五规则法按保护分支、加法零元、比较边界、乘法单位元、统计调平提案。反事实法追溯差异引用，配合同格式等值、边界与灵敏度试探，对最大偏差坐标用割线及异号中点。局部算术只复核已计费点的斜率，所有命中由双进程 LO 7.3.7.2 确认。"
    )
    p(
        "目标残差取各格绝对差最大值。隐藏 ≤1e-9，暴露 >1e-4，任一非数值目标或全簿公式报错均拒绝。默认隐藏归严格自然，默认显露后主动隐藏归主动合理，两者还须过商业边界和语法筛查。非零常规量合理变动上限 20.1%，百分率另限 5.1 个百分点，零基数参考同行非零统计量、单位或增长率。可选项目与部分增长率允许归零，正常工资和收入禁归零，禁止输入 −100%。开关、权重等疑点降级。自动标签和数值筛查仍需业务复核。压力层仅计数值命中。"
    )
    p(
        "两库共按 104 个不同文件挖掘。每版最多检查 14001 种结构变体，每类最多保留 100 个，每锚每类最多 4 个，按引用接近、直接输入、线索和错型分层选最多 14 个。对入选池全部搜索，不因首题成功停簿。旧库去重复用后 573 个、新库 710 个候选分别评估 12189 和 13348 次。题量是该预算下的实测下界，未穷举所有变体。未命中统一记 UNSOLVABLE_WITHIN_BUDGET，不能推断数学无解。"
    )
    p(
        "运行 python -B run_p151_experiments.py 重建，python -B verify_p151.py 从任意目录只读验收。p151_coverage_summary.csv 汇总口径，p151_per_book.csv 覆盖 89 份底稿，p151_question_bank.csv 列逐题哈希，p151_trials.json 保存预算轨迹和失败，p151_manifest.json 固定代码、依赖和交付哈希。外发文本只用匿名编号和摘要。冻结工作簿含原业务内容，限内部受控使用。"
    )
    return "\n".join(lines)
