from .search import F, L, read, save, sha, R
from collections import Counter


def main():
    notes = read(L / "private/notes.json")
    out = {}
    why = Counter()
    doc = [
        "# audit39｜六开发族主动选点诊断",
        "",
        "按冻结上限抽查的 72 对中，严格同期同口径可直入 0 对，六族均为 0/12。没有可送单错、恢复和 LO 三态验收的候选，未执行这些步骤。只读复用原开发健康副本及 audit37 的清缓存重算记录，未重新认证整表。没有回调搜索、替补或触碰留出。",
        "",
        "冻结 SHA-256 为 "
        + sha(L / "frozen.json")
        + "。保留 audit38 字段标准，先查必要条件，任一证据冲突或无法证实即停止该对的正向认证。保留跨期、异主体等可能的其他机制，不作为本轮通过。",
        "",
        "|族|非零带行名公式|扫描有向对|旧对|格式大类不符|同值|符号或比值|粗筛留存|折叠同一行对|超抽查预算|抽查|合格|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    evidence = []
    tot = Counter()
    for f in F:
        a = read(L / "private" / (f + ".json"))
        c = Counter(a["counts"])
        tot.update(c)
        fields = [
            "labelled_formulas",
            "scanned",
            "old_pair",
            "format_class",
            "equal",
            "ratio_sign",
            "prefilter",
            "repeat_row",
            "over_cap",
            "review",
        ]
        assert c["prefilter"] == c["repeat_row"] + c["over_cap"] + c["review"]
        assert c["review"] == len(a["rows"]) == 12
        doc.append(
            "|"
            + f
            + (" *" if a["limit"] else "")
            + "|"
            + "|".join(str(c[k]) for k in fields)
            + "|0|"
        )
        reasons = {}
        evidence += ["", "### " + f, ""]
        for code, span, text in notes[f]:
            for part in span.split(","):
                nums = list(map(int, part.split("-")))
                for n in range(nums[0], nums[-1] + 1):
                    assert n not in reasons
                    reasons[n] = (code, text)
                    why[code] += 1
            evidence.append("- " + span + " · " + code + " · " + text)
        assert set(reasons) == set(range(1, 13))
        evidence += [
            "",
            "|序号|目标|候选来源|原值对|依赖初查|主因|",
            "|---|---|---|---|---|---|",
        ]
        for i, row in enumerate(a["rows"], 1):
            row["blocker"], row["evidence"] = reasons[i]
            row["accepted"] = False
            evidence.append(
                f"|{i}|{'!'.join(row['target'])}|{'!'.join(row['source'])}|{row['left']['value']:.6g} / {row['right']['value']:.6g}|{row['ancestry']}|{row['blocker']}|"
            )
        out[f] = a
    doc += [
        "|合计|" + "|".join(str(tot[k]) for k in fields) + "|0|",
        "",
        "星号表示 fm15 达 300000 对上限，后续未搜索。扫描分母为有向跨表行名词集合 Jaccard ≥0.5 的配对，反向可另计。非零非日期目标按最近左侧文字召回，先剔除旧对、百分数与非百分数格式大类冲突、同值及比例范围外，再按表头相等、行名相似、期间可读性和地址顺序去重。数值接近与格式只用于召回。每族只审前 12 个不同有向行对，不以成败补位。其余 "
        + str(tot["over_cap"])
        + " 个不同行对未审。",
        "",
        "程序完成索引、排序、参考链静态展开、来源交叉提示和哈希校验。some_shared 表示静态路径有交集，upstream_component 表示候选在目标上游；条件分支、整列及动态寻址可能多计或漏计。no_shared_found 不证明独立。报告中的原因是本次按引用地址逐组读表后整理的审计标注，不是独立人工裁决，也不是自动识别准确率。没有仅凭字段缺省伪造匹配证据。",
        "",
        "主因互斥计数："
        + str(dict(why))
        + "。header 为表头与取数冲突，upstream 为上游流量错期，basis 为实绩与预测不同，scope 为主体不符或未证实，metric 为指标或分母不同，component 为成分或依赖冲突，period/window 为日期或频率差别，role 为时间标签，missing 为缺证。正向准入还需同时间窗、业务单位、分母、主体、角色和明确干扰原因、可独立核算的正确式。没有候选进入正向验证，不能声称所有底稿无解。",
        "",
        "例如 dbg02 第 1 对都是毛利，P20 却直引 F28（2030A），与自身 2027A 表头相冲突。fm12 第 2 对都名为流动负债，营运口径少了短期借款。fm15 第 1 对表头相同却不能证明真实期间一致。均不可用近值强行放行。",
        "",
        "复核索引见下。细节含定位坐标，仅供内部使用。",
    ] + evidence
    save(
        "report.json",
        dict(
            counts=tot,
            by_reason=why,
            results=out,
            qualifying=0,
            lo_new=0,
            model_calls=0,
        ),
    )
    with (L / "report.md").open("x") as h:
        h.write("\n".join(doc) + "\n")


if __name__ == "__main__":
    main()
