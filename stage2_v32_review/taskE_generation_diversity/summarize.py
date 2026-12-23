from pathlib import Path
from collections import Counter
import json, csv, hashlib
from openpyxl.formula import Tokenizer

OUT = Path(__file__).resolve().parent
BOOKS = ["dev_%02d" % x for x in range(1, 5)]
SEEDS = range(1001, 1011)
BUDGETS = [1, 2, 4, 8, 16]


def read(p):
    return json.loads(p.read_text())


def dump(p, d):
    (OUT / p).write_text(json.dumps(d, indent=2, ensure_ascii=False))


def table(p, rows):
    with (OUT / p).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        for r in rows:
            w.writerow(
                {
                    k: (
                        json.dumps(v, sort_keys=True, ensure_ascii=False)
                        if isinstance(v, dict)
                        else v
                    )
                    for k, v in r.items()
                }
            )


def template(f):
    return "".join(
        ("RANGE" if ":" in t.value else "REF") if t.subtype == "RANGE" else t.value
        for t in Tokenizer(f).items
        if t.type != "WHITE-SPACE"
    )


def cost(r):
    return dict(
        lo_calls=sum(e["files"] for e in r["events"]),
        lo_batches=len(r["events"]),
        lo_seconds=sum(e["seconds"] for e in r["events"]),
        queue_seconds=sum(e["wait"] for e in r["events"]),
        seconds=r["seconds"],
    )


def levels(rows):
    return dict(
        file_sha256_unique=len({x["u_sha256"] for x in rows}),
        target_unique=len({(x["book"], x["target"]) for x in rows}),
        formula_template_unique=len({x["template"] for x in rows}),
        valid_rows=len(rows),
    )


def metrics(rows, prior=0):
    valid = [x for x in rows if x["valid"]]
    pairs = [x for x in valid if x["joint"]]
    d = levels(valid)
    n = d["file_sha256_unique"]
    return dict(
        candidates=len(rows),
        valid_outputs=len(valid),
        unique_u=n,
        unique_targets=d["target_unique"],
        unique_formula_templates=d["formula_template_unique"],
        joint=len(pairs),
        joint_unique_u=levels(pairs)["file_sha256_unique"],
        pair_rate=len(pairs) / len(valid) if valid else None,
        duplicate_ratio=1 - n / len(valid) if valid else None,
        marginal_new=n - prior,
        operators=dict(Counter(x["operator"] for x in valid)),
        depth_hist=dict(Counter(x["depth"] for x in valid)),
        rejections=dict(Counter(x["reason"] for x in rows if not x["valid"])),
        pair_failures=dict(Counter(x["reason"] for x in valid if not x["joint"])),
    )


def costs(rows, setup):
    unique = {r["index"]: r for r in rows}
    n = len({r["u_sha256"] for r in rows if r["valid"]})
    d = {k: sum(x[k] for x in unique.values()) + v for k, v in cost(setup).items()}
    return d | {k + "_per_unique_valid": v / n if n else None for k, v in d.items()}


def main():
    rows = []
    curves = []
    books = {}
    exhausted = []
    pooled = []
    for book in BOOKS:
        folder = OUT / "cache" / book
        setup = read(folder / "pool.json")
        pool = []
        for i in range(len(setup["orders"]["1001"])):
            rec = read(folder / str(i) / "result.json")
            pool.append(
                {
                    k: rec[k]
                    for k in [
                        "book",
                        "index",
                        "target",
                        "operator",
                        "depth",
                        "formula",
                        "valid",
                        "joint",
                        "reason",
                        "u_sha256",
                    ]
                }
                | dict(template=template(rec["formula"]))
                | cost(rec)
            )
        exhausted.extend(pool)
        local = []
        seen = set()
        for seed in SEEDS:
            run = []
            for rank, i in enumerate(setup["orders"][str(seed)][:16], 1):
                run.append(
                    pool[i] | dict(seed=seed, candidate_rank=rank, cache_hit=i in seen)
                )
                seen.add(i)
            local += run
            prev = 0
            for b in BUDGETS:
                sub = run[:b]
                m = metrics(sub, prev)
                curves.append(
                    dict(book=book, seed=seed, budget=b) | m | costs(sub, setup)
                )
                prev = m["unique_u"]
        rows += local
        prev = 0
        curve = []
        for b in BUDGETS:
            sub = [x for x in local if x["candidate_rank"] <= b]
            m = metrics(sub, prev)
            curve.append(dict(budget=b) | m | costs(sub, setup))
            prev = m["unique_u"]
        allm = metrics(pool)
        books[book] = dict(
            source_sha256=setup["source"],
            lo=setup["lo"],
            static_rejections=setup["reject"],
            prefix_cache_keys=len(seen),
            by_budget=curve,
            exhaustive=allm | costs(pool, setup),
            exact_saturation_rank=max(
                (
                    min(seq.index(r["index"]) + 1 for seq in setup["orders"].values())
                    for r in pool
                    if r["valid"]
                ),
                default=None,
            ),
            saturation_budget=(
                next(
                    (x["budget"] for x in curve if x["unique_u"] == allm["unique_u"]),
                    None,
                )
                if allm["unique_u"]
                else None
            ),
        )
    table("diversity_runs.csv", rows)
    table("budget_curves.csv", curves)
    d = levels([r for r in rows if r["valid"]])
    for tag, s in [("prefix16", rows), ("exhaustive", exhausted)]:
        d[tag] = {}
        for key in ["valid", "joint"]:
            good = [r for r in s if r[key]]
            d[tag][key] = levels(good) | dict(
                sha256=sorted({x["u_sha256"] for x in good}),
                targets=sorted({x["book"] + "/" + x["target"] for x in good}),
                templates=sorted({x["template"] for x in good}),
            )
    dump("dedupe_levels.json", d)
    summary = dict(
        status="completed",
        seeds=list(SEEDS),
        budgets=BUDGETS,
        run_rows=len(rows),
        budget_rows=len(curves),
        cache_hit_rows=sum(r["cache_hit"] for r in rows),
        model_calls=0,
        credential_scans=0,
        books=books,
        prefix16=metrics(rows),
        exhaustive=metrics(exhausted),
    )
    dump("diversity_summary.json", summary)
    report(summary, d)


def report(s, d):
    def fmt(v):
        return "—" if v is None else f"{v:.2f}"

    def pct(v):
        return "—" if v is None else f"{v:.1%}"

    a = s["exhaustive"]
    b = s["prefix16"]
    lines = [
        "# 自动构题的多样性与预算收益",
        "",
        f"四份开发底稿合计筛出 {a['candidates']} 个静态候选。逐个走完构题流程后，独立裁判认可 {a['unique_u']} 个不同 B 题，其中 {a['joint_unique_u']} 个同时通过 A* 配对。按底稿、工作表和地址去重有 {a['unique_targets']} 个目标，按健康公式结构去重有 {a['unique_formula_templates']} 种模板。",
        "",
        f"每个种子最多取 16 个候选时，{b['valid_outputs']} 次有效产出对应 {b['unique_u']} 份不同 U 文件，重复比例为 {pct(b['duplicate_ratio'])}。相同候选多次入选只计算一次裁判结果。十个种子共享底稿，不能当成十份独立工作簿。",
        "",
        "## 各底稿完整枚举",
        "",
        "|底稿|候选|有效 B|不同 U|目标|模板|配对数|配对率|首次覆盖全部有效 U 的预算|每题重算文件数|每题秒数|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for book, data in s["books"].items():
        m = data["exhaustive"]
        sat = data["saturation_budget"] or ("未覆盖" if m["unique_u"] else "无有效题")
        lines.append(
            f"|{book}|{m['candidates']}|{m['valid_outputs']}|{m['unique_u']}|{m['unique_targets']}|{m['unique_formula_templates']}|{m['joint']}|{pct(m['pair_rate'])}|{sat}|{fmt(m['lo_calls_per_unique_valid'])}|{fmt(m['seconds_per_unique_valid'])}|"
        )
    lines += [
        "",
        "## 十个种子合并后的预算曲线",
        "",
        "|底稿|预算|有效次数|不同 U|新增 U|目标|模板|重复率|配对率|每题重算文件数|每题秒数|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for book, data in s["books"].items():
        for m in data["by_budget"]:
            lines.append(
                f"|{book}|{m['budget']}|{m['valid_outputs']}|{m['unique_u']}|+{m['marginal_new']}|{m['unique_targets']}|{m['unique_formula_templates']}|{pct(m['duplicate_ratio'])}|{pct(m['pair_rate'])}|{fmt(m['lo_calls_per_unique_valid'])}|{fmt(m['seconds_per_unique_valid'])}|"
            )
    lines += ["", "## 有效题的错误类型与依赖深度", ""]
    for book, data in s["books"].items():
        m = data["exhaustive"]
        lines.append(
            f"- {book} 的注错分布为 `{m['operators']}`，深度分布为 `{m['depth_hist']}`。未形成有效 B 的候选有 {m['candidates']-m['valid_outputs']} 个，B 通过后未配对的有 {m['valid_outputs']-m['joint']} 个。"
        )
    lines += [
        "",
        "## 饱和点与未产出的候选",
        "",
        "按十种子完整排序回溯，首次覆盖各自全部有效目标的最小前缀长度为 "
        + "、".join(
            f"{book} 第 {data['exact_saturation_rank']} 位"
            for book, data in s["books"].items()
        )
        + "。这是全池回溯结果，五档预算中只有 dev_04 达到饱和。四本合计的不同 U 数依次为 11、11、18、33、60。增加预算能覆盖更多目标，但优先级排序使种子之间高度重叠。",
        "",
        "dev_02 有 19 个目标因核心依赖漂移在静态阶段排除。旧冻结 dev_02_build.json 的来源哈希与本轮授权输入不同，不能直接套用旧候选数。dev_03 的 12 个候选在 A* 的 Schedule 序列检查失败，未形成完整八态，故未送裁判。表中配对率以独立裁判认可的 B 为分母。按静态候选计，端到端成功率为 92/104（88.5%），其中 dev_03 为 21/33（63.6%）。",
        "",
        "## 口径与复现",
        "",
        "- 固定种子 1001 至 1010。沿用冻结构题器的静态过滤、注错与优先级，洗牌只改变同优先级内的次序。每个目标使用该构题器分配的一种错误。表中上限仅适用于这四份底稿和当前规则，不外推到新企业或其他错误设计。",
        "- B 和 A* 构建完成后将八份工作簿写入 cache，再调用 Task B 的 score。B 有效采用 valid，配对采用 joint。构建失败不算有效。分母为零时率和单位成本留空。已有违规或无合格目标的工作簿记录零产出。",
        "- 去重按 U 原始字节 SHA-256、含底稿和表名的坐标、健康公式的标记序列计算。模板保留运算、常量和函数，单格及区域引用分别替换为 REF 和 RANGE。深度为目标到上游叶子的最长依赖边数。错误和深度按表中相应的有效产出计数。",
        "- 合并曲线先对每个种子截取前 B 个候选，再取并集。新增量相对前一档，第一档相对零。只有覆盖枚举得到的全部有效 U 才标记饱和。重复率为 1 减不同 U 数除以有效次数。",
        "- 重算以转换的工作簿份次计，另记 LO 批次数、批处理秒数和排队秒数。成本含底稿预处理、失败候选和裁判。预算成本按入选候选首次实测值去重分摊，受跨候选输入缓存影响，不能解释为单独冷启动耗时。完整枚举表使用整本实测成本。版本查询不计重算。",
        "- 执行 python -B run_diversity_sweep.py 可重建。仅重做汇总可执行 python -B summarize.py。使用 python -B test_taskE_diversity.py 校验。未扫描凭据，未调用答题模型。缓存含开发数据，仅供本地评测。",
    ]
    (OUT / "taskE_generation_diversity_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
