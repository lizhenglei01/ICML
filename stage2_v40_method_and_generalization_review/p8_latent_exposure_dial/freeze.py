from audit import *
from latent_dial_generator import write, dump
import random

why = {
    "B9_029": "第 27 行累计净利润从 C23 起算，C27 和现金流表第 38 行可交叉核对。2028–31 年只移动终点。维护费 C57 增加 3% 影响首年净利。 / Cumulative income starts at C23. C27 and cash flow row 38 corroborate the origin. Only the endpoint advances in 2028–31. Raising maintenance C57 changes first-year income.",
    "SB01": "第 144 行是新增加盟门店数。150–153 行按批次逐年起算，M149 仍用 I144。首批店数固定，单店净收入按第 148 行推进。 / Row 144 counts new branches. Rows 150–153 start successive cohorts and M149 still uses I144. Keep the first cohort fixed while advancing unit revenue along row 148.",
    "B4_012": "G12:K12 是五年收入增长率。封面 D9 经 D12 在第 9–11 行选取 Base、Bull 或 Bear。第 11 行为 Bear 输入，第 13 行为空，F12 和 L12 为空。第 18、24、30 行仍提供其他指标的业务依据。 / G12:K12 covers five years of growth. Cover D9 via D12 selects Base, Bull or Bear in rows 9–11. Bear inputs above, blanks below and empty F12/L12 leave no adjacent template. Rows 18, 24 and 30 document the scenario convention for other metrics.",
    "B8_014": "C10 从 Inputs B6 取情景。C11 和 C12 按同一序号分别取 Data_Energy 的 L、M 两列，C19 用全年 N 列核对。 / C10 takes its case from Inputs B6. Both seasons use that index in Data_Energy columns L and M. C19 checks their total against annual column N.",
    "B5_006": "D5 明示税负为净利润除以税前利润。D6:D8 对应 UPS 三年，D10:D12 对应 FedEx 三年。分别用两张财务表 C:E 的 19/17 与 22/20 行，M 列连乘核对。六项净利润同时上调 3%。 / D5 defines tax burden as NI divided by EBT. UPS rows 6–8 use financial statement rows 19 and 17, FedEx rows 10–12 use 22 and 20, across C:E. M checks the product. All six net incomes rise together.",
    "B8_008": "J5:J292 全列 V1 收入按 F 箱数、G 基础单价与 H 调整率计算。B 逐组索引 Data_Base 的 D 列收入与 C 列箱数，24 组各 12 个月。D5:D28 同增 3%，每月都必须响应。 / J5:J292 covers V1 revenue for 24 groups of 12 months. Multiply F cases by G base price and one plus H. B selects base revenue D divided by cases C. Raising D5:D28 together must move every month.",
}


def freeze():
    runs = {i: json.loads((R / "restricted" / i / "run.json").read_text()) for i in spec}
    checks = verify(runs)
    seed = 827031
    rng = random.Random(seed)
    tasks = {}
    lines = [
        "# 逐题核查 / Item audit",
        "下表按所列目标顺序展示数值。每项从原始状态独立施加，{} 为默认，其他行是切换或将指定输入同步提高 3%。 / Values follow target order. Each probe starts afresh. {} means default. Other rows switch the case or raise the listed drivers by 3%.",
        "M1 反向对照只锁定行号，保留合法移动列，属于同表等价变体。 / M1 reverse controls add a row lock while preserving the moving column. They are equivalent variants.",
    ]
    for i, rr in runs.items():
        mech = ["M1_sliding_window", "M2_selector_bypass", "M3_embedded_hardcode"][
            list(spec).index(i) // 2
        ]
        for rev, x in rr.items():
            for a, f in x["arms"].items():
                tid = "%016x" % rng.getrandbits(64)
                path = "blind/" + tid + "/input.workbook"
                b = (R / "restricted" / i / (a + ".workbook")).read_bytes()
                write(path, b)
                q = x["checks"][a]
                h = heur(b, x["targets"], q)
                tasks[tid] = dict(
                    source=i,
                    arm=a,
                    mechanism=mech,
                    input=path,
                    heuristics=h,
                    **{k: x[k] for k in ["targets", "gold", "probes"]}
                )
                lines += [
                    "## " + tid + " · " + i + " · " + mech + " · " + a,
                    why[i],
                    "目标 / Targets "
                    + ("Build!J5:J292" if i == "B8_008" else ", ".join(x["targets"])),
                ]
                if i == "B8_008":
                    lines += [
                        "每组 12 行。下列箭头表示默认值 → 上游收入增加 3% 后的值。 / Each group spans 12 rows. Arrows show default → after the 3% increase.",
                        "合并收入 / Consolidated revenue D6 "
                        + " → ".join(map(str, x["witness"])),
                    ]
                    for j, k in enumerate(x["targets"]):
                        if j % 12 == 0:
                            lines += [
                                "### Data_Base!D" + str(5 + j // 12) + " × 1.03",
                                "|格 / Cell|原式 / Gold|明显 / Bare|隐蔽 / Zero|漂移 / Drift|本题 / Input|正确值 / Gold values|本题值 / Input values|",
                                "|---|---|---|---|---|---|---|---|",
                            ]
                        row = [
                            k.split("!")[1],
                            x["formula"][j],
                            *[
                                x["arms"][n][j]
                                for n in (
                                    "overt_bare_const",
                                    "latent_embedded_zero",
                                    "latent_embedded_drift",
                                )
                            ],
                            f[j],
                        ]
                        lines.append(
                            "|"
                            + "|".join(
                                ["`" + str(z) + "`" for z in row]
                                + [
                                    " → ".join(v[j] for v in check["values"])
                                    for check in (x["checks"]["gold"], q)
                                ]
                            )
                            + "|"
                        )
                    continue
                for label, z in [("原式 / Gold", x["formula"]), ("本题 / Input", f)] + [
                    (k, v)
                    for k, v in rr["0"]["arms"].items()
                    if not k.startswith("healthy")
                ]:
                    lines.append(label + "  " + " ".join("`" + str(t) + "`" for t in z))
                lines += [
                    "|条件 / Probe|正确值 / Gold|本题值 / Input|金标联动 / Gold witness "
                    + x["downstream"]
                    + "|",
                    "|---|---|---|---|",
                ]
                for p, g, v, w in zip(
                    x["probes"],
                    x["checks"]["gold"]["values"],
                    q["values"],
                    x["witness"],
                ):
                    lines.append(
                        "| `"
                        + json.dumps(p)
                        + "` | "
                        + ", ".join(g)
                        + " | "
                        + ", ".join(v)
                        + " | "
                        + str(w)
                        + " |"
                    )
                lines.append("")
    keys = list(tasks)
    rng.shuffle(keys)
    dump(
        "manifest.json",
        dict(
            seed=seed,
            blind_prompt=(R / "blind_prompt.txt").read_text(),
            model_calls=0,
            network_calls=0,
            gemini_calls=0,
            tasks={k: tasks[k] for k in keys},
        ),
    )
    dump(
        "latent_dial_selftest.json",
        dict(
            categories=checks,
            engine="LibreOffice 7.3.7.2",
            OOXMLRecalcMode=0,
            forced_runs=2,
            heuristics=stats(tasks),
            by_task={k: v["heuristics"] for k, v in tasks.items()},
            runs=runs,
        ),
    )
    write(
        "latent_dial_fairness_audit.md",
        ("\n\n".join(lines).replace("|\n\n|", "|\n|") + "\n").encode(),
    )
    print(stats(tasks))


if __name__ == "__main__":
    freeze()
