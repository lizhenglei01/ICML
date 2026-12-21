from .match import *
from statistics import mean
from research_archive import verify_inventory


def main():
    names = ["event", "matched", "dense"]
    results = {}
    cost = 0
    extra = 0
    logs = [
        "# audit35 六开发族事后强度对照",
        "",
        "**严格可比的四族中，五步检出为事件 51/102、匹配无图 52/102。** 原密集无图在这四族为 92/102，同时改动更多输入。两种稀疏方法各领先一族、两族打平。不能把原差距解释成图有害，也未证明密度是唯一原因。单种子、同一批开发错式、事后对照，不作独立确证。",
        "",
        "## 判分前置检查",
        "",
        "旧模块 5 项自检通过，36 样件和 18 三态记录只读核对。原严格两份 fm12 引号或绝对引用误拒；若直接套用现行检查则会误拒两份 dbg02 前导正号改写。旧动态指纹单独硬拒会把六份等价重存都拦下。联合报警须复核。合同草案见 contract.md。",
        "",
        "争议三件均仍有独立目标漏修，原判未改。dbg11 I15 的 H11 是同源 D33 直接引用；锁定 H11、数值域内代入化简成立，原件与交件在基准、两单轴及联合扰动均同值，按数值等价记录，直接依赖改写另列。fm15 两份 AB49 多加空白 AB48，基准同值，副本设 AB48 为 1 后偏差为 1。该压力场景非许可业务输入，不能据此定损，两件待定。详见 disputes.json。",
        "",
        "## 冻结与比较范围",
        "",
        "frozen.json 哈希 "
        + read(T / "frozen_sha.json")
        + "。只读 audit34 的同一许可上游、训练错式、125 个独立植入错式与 12 个等价件。训练每轴两方向，改动因子为 0.99 或 1.01。种子 34000，逐候选匹配事件池正负方向数，从同一许可域按方向分层无放回抽样，不读路径。第三组复用原无图三值向量抽样，密度自然变化。三组都沿用原训练覆盖贪心及零增益距离规则，先定选点再读测试，预算 1/3/5 嵌套，基准另计。每族每臂校准次数为（候选数+1）×（训练式数+1），测试次数为（预算+1）×（独立错式数+2）。",
        "",
        "dbg11 仅 12 种有向反向对，原池另有两个单轴。fm15 仅 2 种反向对，全部非零方案共 8，三臂候选集合相同。两族均不可作 14 个纯反向候选的严格比较，保留原回填层、单列说明，不另补题。密集组无强度匹配，仅为参照。",
        "",
        "|族|组|候选/校准次数|k1/3/5 检出数|错式数|k5 误拒|每步轴数|k5 累计相对改幅百分点|校准秒|k5 测试秒|",
        "|---|---|---:|---|---:|---:|---|---:|---:|---:|",
    ]
    for f in F:
        p, u, s = get(f)
        a = read(T / (f + ".result.json"))
        b = read(T / (f + ".select.json"))
        assert a["selection"] == sha(T / (f + ".select.json")) and b["frozen"] == sha(
            T / "frozen.json"
        )
        assert list(map(shape, p["matched"])) == list(map(shape, p["event"]))
        assert p["count"] == len(p["dense"]) == len(p["matched"])
        assert p["matched"] == matched(p["n"], list(map(shape, p["event"])), 34000)
        results[f] = dict(
            strict=p["two_axis14"],
            n=a["n"],
            eq=a["eq"],
            calibration=p["calibration"],
            count=p["count"],
            arms={},
        )
        for x in b["extra"] + a["extra"]:
            cost += x["wall"]
            extra += len(x["values"])
        for m in names:
            z = b["orders"][m]
            steps = a["results"][m]
            axes = [x["axes"] for x in steps]
            assert len(z["selected"]) == 5 and all(x in p[m] for x in z["selected"])
            assert all(i["reject"] == 0 for i in steps)
            if m != "dense" and p["two_axis14"]:
                assert all(shape(v) == (1, 1) for v in p[m])
            if m != "matched":
                old = read(O / "ablation.json")["families"][f]["records"][
                    ("event" if m == "event" else "blind") + "/coverage"
                ]
                assert [x["test"] for x in steps] == [x["test"] for x in old[1:]]
            num = "/".join(str(steps[j]["test"]) for j in (0, 2, 4))
            results[f]["arms"][m] = dict(
                cal_seconds=z["cal_seconds"],
                steps=steps,
                axes=axes,
                pool_mean_axes=mean(sum(shape(x)) for x in p[m]),
                k5_L1_pct=sum(axes),
                k5_test_calls=6 * (a["n"] + 2),
            )
            logs.append(
                f"|{f}|{m}|{p['count']}/{p['calibration']}|{num}|{a['n']}|0/2|{','.join(map(str,axes))}|{sum(axes)}|{z['cal_seconds']:.3f}|{steps[-1]['cost']:.3f}|"
            )
        assert (
            results[f]["arms"]["event"]["axes"] == results[f]["arms"]["matched"]["axes"]
        )
    combined = {}
    for group in ["strict", "all"]:
        fam = [v for v in results.values() if group == "all" or v["strict"]]
        hits = {
            m: [sum(x["arms"][m]["steps"][j]["test"] for x in fam) for j in (0, 2, 4)]
            for m in names
        }
        combined[group] = dict(
            n=sum(x["n"] for x in fam),
            hits=hits,
            axes={m: sum(x["arms"][m]["k5_L1_pct"] for x in fam) for m in names},
            macro={
                m: mean(x["arms"][m]["steps"][4]["test"] / x["n"] for x in fam)
                for m in names
            },
        )
    assert (
        combined["all"]["hits"]["dense"][-1] == 114
        and combined["all"]["hits"]["event"][-1] == 70
    )
    logs += ["", "## 汇总与成本", ""]
    for label, x in combined.items():
        logs.append(
            f"{label} 组按 event、matched、dense 排列。分母 {x['n']}，各组 k=1/3/5 检出 {list(x['hits'].values())}。五步累计改动轴次 {list(x['axes'].values())}，按族等权检出率 "
            + "、".join(f"{v:.2%}" for v in x["macro"].values())
            + "。"
        )
    logs += [
        "",
        f"六族三组等价误拒均 0/12。全样本 114−70 可描述为 114−73 与 73−70 两段，但包含候选结构、活跃轴和抽样差别。每轴 1% 按绝对相对变化相加，不代表业务影响相等。上游许可列表来自既有开发设计，无图仅指分配过程不读边。",
        "",
        f"成本列按同预算逐次累加 Calc 重算秒（含基准，不含进程、加载及复制），历史与补算并非同机时段测速。缺失的校准和入选测试响应才使用清缓存独立副本，补算含重复基准共 {extra} 个引擎状态，副本累计墙钟 {cost:.2f} 秒（含加载和复制，非并行实际历时）。争议复核另计。逐步命中索引、增益与开销见 *.select.json、*.result.json 和 report.json。正式派发 0，未读取留出工作簿。",
    ]
    write(
        "report.json",
        dict(
            results=results,
            aggregate=combined,
            additional_states=extra,
            additional_wall=cost,
        ),
    )
    with (T / "report.md").open("x") as file:
        file.write("\n".join(logs) + "\n")


if __name__ == "__main__":
    main()
