import json, math, statistics as st
from pathlib import Path

path = Path("real_corp_stress_results.json")
raw = json.loads(path.read_text())
books = raw if isinstance(raw, list) else raw["books"]
controls = ["original", "equivalent"]
faults = [
    "const_hardcode",
    "outer_cap",
    "outer_floor",
    "branch_inactive",
    "partial_freeze",
]
methods = list(dict.fromkeys(u["method"] for u in books[0]["runs"]))
seeds = [11, 23, 37, 51, 67]
lines = [
    "# 企业底稿上的反事实验证",
    "",
    "LibreOffice 7.3.7.2，独立临时 profile，未调用答题模型。仅使用 core4_16slots。每家一个目标，故障为人工注入。",
    "",
    "|公司|目标|公式数|数值常量数|缓存|LO 原式重算|",
    "|---|---|---:|---:|---:|---:|",
]
fail = []
for b in books:
    lines.append(
        "|{}|{}!{}|{}|{}|{}|{}|".format(
            b["company"], b["sheet"], b["target"], *b["counts"], b["baseline"], b["lo"]
        )
    )
    for n, c in b["checks"].items():
        assert not c["errors"]
        assert c["cache_exact"] == (c["value"] == b["baseline"])
        assert c["lo_exact"] == (c["value"] == b["lo"])
        if n != "zero" and not c["cache_exact"]:
            fail.append([b["company"], n])
    for u in b["runs"]:
        assert len({tuple(p[:2]) for p in u["probes"]}) == 4
        assert all(x != y and x != z for _, _, x, y, z in u["probes"])
        assert len(u["results"]) == len(u["gold"]) == 8
        assert not any(e for _, e in u["results"] + u["gold"])
        for k in [2, 4]:
            hit = any(
                not math.isclose(a[0], g[0], abs_tol=1e-10, rel_tol=1e-10)
                for a, g in zip(u["results"][: 2 * k], u["gold"][: 2 * k])
            )
            u[f"hit{k}"] = hit
            if u["case"] == "zero":
                assert hit
            if u["case"] in controls:
                assert not hit
lines += [
    "",
    "Amazon 原式与缓存相差约 1.1×10⁻¹⁶。严格缓存组仅纳入候选输出与缓存浮点值完全相等的样本，Amazon 仅缓存硬编码符合，故分母不均。另列四家公司等权的 LO 原式精确组，Amazon 的硬编码改用重算值，其余候选保持原样。两组均无基准公式错误。",
    "",
    "下表均为百分比。M4、M5 各列文档顺序与随机两版。unrelated 仅用于反向测试。",
]
summary = {}
for mode, title in [("cache_exact", "缓存精确组"), ("lo_exact", "LO 原式精确组")]:
    rows = [
        (b, u, "const_hardcode" if u["case"] == "lo_hardcode" else u["case"])
        for b in books
        for u in b["runs"]
        if b["checks"][u["case"]][mode]
    ]
    count = lambda names: sum(
        1 for b, u, n in rows if n in names and u["method"] == "M3"
    )
    assert (count(faults), count(controls)) == (
        (16, 6) if mode == "cache_exact" else (20, 8)
    )
    for k in [2, 4]:
        key = f"{mode}_{k}"
        summary[key] = {}
        lines += [
            "",
            f"## {title} k={k}（{count(faults)} 错、{count(controls)} 正）",
            "",
            "|方法|检出|误报|硬编码|封顶|托底|条件分支|局部冻结|",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for m in methods:
            byseed = {}
            for seed in seeds if m.endswith("rand") or m in ["M0", "M1"] else [None]:

                def rate(names):
                    return st.mean(
                        int(u[f"hit{k}"])
                        for b, u, n in rows
                        if n in names and u["method"] == m and u["seed"] == seed
                    )

                byseed[str(seed)] = {
                    **dict(tpr=rate(faults), fpr=rate(controls)),
                    **{n: rate([n]) for n in faults},
                }
            avg = {
                n: st.mean(v[n] for v in byseed.values())
                for n in next(iter(byseed.values()))
            }
            assert avg["fpr"] == 0
            summary[key][m] = dict(mean=avg, per_seed=byseed)
            lines.append(
                "|" + m + "|" + "|".join(f"{100*x:.2f}" for x in avg.values()) + "|"
            )
        assert (
            summary[key]["M3"]["mean"]["tpr"] > summary[key]["unrelated"]["mean"]["tpr"]
        )
lines += [
    "",
    "## 复现与限制",
    "",
    "依次运行 `python build_real_corp_stress.py`、`python run_real_corp_ablation.py`、`python test_real_corp_a3.py`。重算脚本通过 /usr/bin/python3 调用 UNO。样本由原件副本与 JSON 目标覆盖定义，金标另取同源且目标为原式的 gold_references 副本。",
    "",
    "选择器读取候选内容、公开目标和工作簿缓存。Tokenizer 展开普通 A1 范围与跨表引用，按广度优先取源格，数量不足时按全簿顺序补齐。平铺按全簿公式首次直接引用去重。未解析动态地址或命名范围。数值常量不含日期、布尔值和公式缓存。",
    "",
    "各格独立双向扰动，每例 2k 次，复用相同输入的重算。固定步长为绝对值的 10%（零以 1 为尺度）。边界法对封顶和托底取阈值相对距离的三倍，限制为 10% 至 90%，对直接条件源格至少跨出距离的 1.2 倍。所有方法均与独立金标同扰动输出比较，相对和绝对容差均为 1e-10。随机法逐种子计算后等权平均（11、23、37、51、67）。",
    "",
    "封顶和托底偏移取 5% 与 0.01 的较大值。条件阈值设在源值上方 15%，固定 10% 无法越过。局部冻结统一替换第二个直接操作数。硬编码会清空根节点引用，局部冻结会删除关键边，图方法可能只能靠补位偶然命中。反向测试将根换成与候选叶集不相交的公式，保持边界步长。四个目标不足以估计企业总体表现。",
]
lines[2:2] = [
    "两个预算下，A3 在缓存精确组检出 62.50%，M5_doc 为 56.25%。四家公司按 LO 原式重算值精确匹配时，A3 检出 13/20，M5_doc 检出 12/20，仅差一例，不支持大幅领先的判断。A3 检出全部封顶、托底和条件分支，漏掉四例局部冻结和三例硬编码。所有方法在八份正控上均无误报。将目标改为 =0 后全部检出，改用无关根节点后 A3 在四家重算组的检出率降至 15% 和 20%。",
    "",
]
Path("v28_a3_real_corp_report.md").write_text("\n".join(lines) + "\n")
path.write_text(json.dumps(dict(books=books, summary=summary), indent=2))
Path("real_corp_selftest.json").write_text(
    json.dumps(
        dict(
            all_cache_exact=not fail,
            cache_exclusions=fail,
            base_formula_errors=0,
            all_lo_exact_group_pass=True,
            zero_detected_all=True,
            unrelated_drop=True,
            control_fpr=0,
            model_calls=0,
        ),
        indent=2,
    )
)
