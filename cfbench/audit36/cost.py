"""Read-only analysis of frozen hit indices. No recalculation."""

from .headers import *

T = D / "audit35"


def main():
    inv = read(T / "inventory.json")

    def checked(n):
        assert sha(T / n) == inv[n]["sha256"]
        return read(T / n)

    p = checked("frozen.json")
    a = checked("report.json")["results"]
    assert p["definition"] == sha(O / "registration_v2.json")
    cfg = read(O / "registration_v2.json")["families"]
    methods = ["event", "matched", "dense"]
    names = ["事件", "匹配", "密集"]
    curves = {}
    witnesses = []
    ids = {}
    for f in F:
        s = checked(f + ".select.json")
        q = checked(f + ".result.json")
        assert q["selection"] == sha(T / (f + ".select.json"))
        ids[f] = {}
        curves[f] = {}
        for m in methods:
            points = []
            used = set()
            edits = 0
            sets = []
            for i, (v, row) in enumerate(
                zip(s["orders"][m]["selected"], q["results"][m]), 1
            ):
                changed = {j for j, x in enumerate(v) if x}
                assert len(changed) == row["axes"] and row["reject"] == 0
                edits += len(changed)
                used |= changed
                hits = set(row["hits"])
                assert len(hits) == row["test"] and hits <= set(range(q["n"]))
                if sets:
                    assert sets[-1] <= hits
                sets.append(hits)
                points.append([edits, len(used), i + 1, row["test"]])
            curves[f][m] = points
            ids[f][m] = sets
    areas = {
        **{f: [f] for f in F},
        "strict": [f for f in F if a[f]["strict"]],
        "all": F,
    }
    for label in ("strict", "all"):
        fam = areas[label]
        curves[label] = {
            m: [
                [sum(curves[f][m][i][j] for f in fam) for j in range(4)]
                for i in range(5)
            ]
            for m in methods
        }
    overlaps = {}
    mincost = {}
    for label, fam in areas.items():
        overlaps[label] = {}
        mincost[label] = {}
        for m in methods[1:]:
            trace = []
            for i in range(5):

                def hit(method):
                    return {(f, j) for f in fam for j in ids[f][method][i]}

                e = hit("event")
                d = hit(m)
                space = {(f, j) for f in fam for j in range(a[f]["n"])}
                trace.append([sorted(x) for x in (e - d, d - e, e & d, space - e - d)])
                if len(fam) == 1 and i == 4:
                    for owner, other, unique in [
                        ("event", m, e - d),
                        (m, "event", d - e),
                    ]:
                        if not unique:
                            continue
                        f, j = min(unique)
                        u = cfg[f]
                        order = checked(f + ".select.json")["orders"]
                        k = next(t for t in range(5) if j in ids[f][owner][t])
                        n = len(u["roots"])
                        mech = (
                            "上调阈值"
                            if j < n
                            else (
                                "下调阈值"
                                if j < 2 * n
                                else (
                                    "跨轴差阈值"
                                    if j < len(u["test"]) - 2
                                    else (
                                        "平方偏差"
                                        if j == len(u["test"]) - 2
                                        else "联合下调阈值"
                                    )
                                )
                            )
                        )
                        witnesses.append(
                            dict(
                                f=f,
                                owner=owner,
                                other=other,
                                index=j,
                                mechanism=mech,
                                expression=u["test"][j],
                                roots=u["roots"],
                                first=k + 1,
                                vector=order[owner]["selected"][k],
                                missed=order[other]["selected"],
                            )
                        )
            overlaps[label][m] = trace
        for m in methods:
            mincost[label][m] = [
                {
                    alt: next(
                        (r for r in curves[label][alt] if r[-1] >= point[-1]), None
                    )
                    for alt in methods
                }
                for point in curves[label][m]
            ]
    out = dict(curves=curves, overlaps=overlaps, mincost=mincost, witnesses=witnesses)
    with (Z / "cost.json").open("x") as h:
        json.dump(out, h, ensure_ascii=False, indent=2)
    lines = [
        "# 冻结命中索引的事后分解",
        "仅复用 audit35 已记录的五步索引。严格四族优先。dbg11 和 fm15 缺 14 个不同反向对，六族仅作描述。事件与匹配按候选位置匹配正负轴数，每轴 ±1%，五步累计轴次相同；密集不控轴数。单种子，不推断因果或泛化。",
        "",
    ]

    def point(v):
        return "/".join(map(str, v)) if v else "不可达"

    for label in ["strict", "all"] + F:
        fam = areas[label]
        n = sum(a[f]["n"] for f in fam)
        lines += [
            f"## {label} · {n} 个独立植入错式",
            f"每臂另计校准 {sum(a[f]['calibration'] for f in fam)} 次。组内各族同步取相同步数。下表每格为累计修改轴次 / 不同输入数 / 每族取一个交件时合计重算数（含基准） / 检出总数。不同族同名变量分开计。",
            "",
            "|步|事件|匹配无图|密集无图|每臂全错式与等价件重算次数|",
            "|---|---|---|---|---|",
        ]
        for i in range(5):
            lines.append(
                "|"
                + str(i + 1)
                + "|"
                + "|".join(point(curves[label][m][i]) for m in methods)
                + f"|{(i+2)*(n+2*len(fam))}|"
            )
        lines += [
            "",
            "每格为事件独有 / 对方独有 / 共同 / 皆漏。",
            "",
            "|步|对匹配无图|对密集无图|",
            "|---|---|---|",
        ]
        for i in range(5):
            lines.append(
                "|"
                + str(i + 1)
                + "|"
                + "|".join(
                    point(list(map(len, overlaps[label][m][i]))) for m in methods[1:]
                )
                + "|"
            )
        lines += [
            "",
            "达到各臂第五步检出数的最早实测前缀，列顺序同上。累计轴次、不同输入数、次数均不递减。只比较检出数量，不要求检出同一批错式。所有其他步的门槛与不可达项见 cost.json 的 mincost。",
            "",
            "|门槛|事件|匹配无图|密集无图|",
            "|---|---|---|---|",
        ]
        for m, name in zip(methods, names):
            lines.append(
                "|"
                + name
                + str(curves[label][m][-1][-1])
                + "|"
                + "|".join(point(mincost[label][m][-1][alt]) for alt in methods)
                + "|"
            )
    lines += [
        "",
        "## 独有项例证",
        "每族每方向取第五步最小零基独有索引。向量按冻结根顺序，单位为 1%。其他臂的五个向量、根地址和全部索引见 cost.json。独有命中只描述本次选点，不能证明图或搜索带来了额外能力。",
    ]
    for w in witnesses:
        lines.append(
            f"- {w['f']} {w['owner']} 相对 {w['other']} 独有 #{w['index']}，{w['mechanism']}，第 {w['first']} 步 {w['vector']}。原式 `{w['expression']}`"
        )
    with (Z / "cost.md").open("x") as h:
        h.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
