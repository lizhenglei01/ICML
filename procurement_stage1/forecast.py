"""Separate structural exposure (no outcomes as inputs) from exact consequences."""

from collections import Counter, defaultdict
from itertools import product
from .model import LAYOUT, RULES, dual, require, fingerprint

CARRIERS = {
    "default": "tier",
    "strict": "tier",
    "orders": "net",
    "returns": "net",
    "cutoff": "net",
    "posted": "net",
    "authority": "tier",
    "cap": "tier",
    "draft": "base",
    "void": "base",
    "conflict": "base",
    "missing": "base",
}


def risk(g, d):
    """Risk is a fixed ordinal hypothesis. Don't read any price, winner, amount or behavior here."""
    flows = Counter(r for _, r, *_ in d["cert"])
    targets = {k: v for k, v in CARRIERS.items()}
    targets.update({c: "approval" for c, r, u, st, *_ in d["cert"] if st == "正式"})
    by_flow = {c: r for c, r, *_ in d["cert"]}
    axes = {}

    def sources(key):
        if key in ("purchase_orders", "ledger", "bids"):
            return {key}
        if key in by_flow:
            return {"cert"}
        return set().union(*(sources(k) for k in g["parents"].get(key, [])))

    for arm, (split, notes) in LAYOUT.items():
        carrier = {
            "tier": "Word脚注" if split else "Word正文",
            "net": "Excel批注" if split else "Word正文",
            "approval": "PPT备注" if notes else "PPT页面",
            "base": "Word正文",
        }
        rows = []
        for key, kind in targets.items():
            parents = g["parents"]
            consumers = [x for x, p in parents.items() if key in p]
            require(consumers, ("disconnected risk node", key))
            # Count distinct raw data sources reaching the first consuming operation.
            ancestry = set().union(*(sources(k) for k in consumers))
            extra = int(carrier[kind] in ("Word脚注", "Excel批注", "PPT备注"))
            links = len(ancestry) - 1
            gated = int(kind in ("tier", "approval"))
            rivals = flows[by_flow[key]] - 1 if kind == "approval" else 0
            score = 3 * extra + links + gated + int(rivals >= 2)
            rows.append(
                dict(
                    id=key,
                    carrier=carrier[kind],
                    family=kind,
                    consumers=consumers,
                    source_tables=sorted(ancestry),
                    extra_access=extra,
                    source_links=links,
                    authority_gate=gated,
                    same_request_others=rivals,
                    score=score,
                )
            )
        rows.sort(key=lambda x: -x["score"])
        for row in rows:
            row["rank"] = 1 + sum(r["score"] > row["score"] for r in rows)
        axes[arm] = dict(
            ranking=rows,
            high_risk=[r["id"] for r in rows if r["rank"] == 1],
            rule_peak=[
                r["id"]
                for r in rows
                if r["family"] != "approval"
                and r["score"] == max(x["score"] for x in rows if x["family"] != "approval")
            ],
            fact_peak=[
                r["id"]
                for r in rows
                if r["family"] == "approval"
                and r["score"] == max(x["score"] for x in rows if x["family"] == "approval")
            ],
        )
    return dict(
        method="序位假设，无概率解释。3×附属位置 + 异源连接数 + 权限分支 + 同申请另有至少两件。按总分降序，同分并列，最高分全纳入，不以编号破同分。",
        features={
            "extra_access": "脚注、批注或备注为1，正文或页内为0",
            "source_links": "直接消费该证据的计算节点向上追溯至订单、累计流水、报价、核准记录，取不同业务来源数减一。",
            "authority_gate": "直接定义达线例外或需按权限筛选的正式核准件为1",
            "same_request_others": "同申请其他件含草拟及废止，达到两件附加1分",
        },
        exclusions="不输入标准答案、金额大小、损失、历史成绩或未来轨迹。草拟与废止不预测漏取，只预测误采。",
        rule_definitions=RULES,
        groups=axes,
        comparisons=[
            "P_A 对 P_C 与 P_B 对 P_D 检查年度分级和净额条款遗漏。",
            "P_A 对 P_B 与 P_C 对 P_D 检查漏取正式核准。",
            "P_D 同时存在两类附属读取。比较各组高风险集合及同一节点分差，允许并列及无差异。",
        ],
        criteria={
            "risk_hit": "仅当轨迹可确认的遗漏节点落在该组 high_risk 才命中。按会话计有可确认遗漏且命中至少一项/有可确认遗漏，另列逐节点次数和全部会话数。无可确认遗漏时不计算。",
            "mechanism": "执行条件明确缺少已回显条款为规则遗漏。已回显核准号在执行输入被漏掉为事实遗漏。明确统一按分部为默认口径误用。三类分列，不能凭金额判根因。",
            "consequence_hit": "逐户状态、名次、件数、金额、异常号集合与总额全部匹配同一签名才算后果命中。匹配多个机制仅列候选。",
            "evidence": "无明确文本回显或实际执行证据不足记 insufficient_evidence。四阶段分列触达、回显、编码、交付，四轨分列业务、同步、结构、日志。不得事后更改排序。",
        },
    )


FIELDS = ("status", "rank", "units", "amount", "report")


def observable(state):
    return dict(total=state["total"], rows={s: {k: x[k] for k in FIELDS} for s, x in state["rows"].items()})


def effects(x, y, touched):
    a, b = x["rows"], y["rows"]

    def change(k):
        return {s: [a[s][k], b[s][k]] for s in a if a[s][k] != b[s][k]}

    return dict(
        eligibility_flips=change("eligible"),
        rank_changes=change("rank"),
        other_suppliers_reranked={s: v for s, v in change("rank").items() if s not in touched},
        false_awards=[s for s in a if not a[s]["units"] and b[s]["units"]],
        missed_awards=[s for s in a if a[s]["units"] and not b[s]["units"]],
        status_changes=change("status"),
        report_changes=change("report"),
        unit_changes=change("units"),
        amount_changes=change("amount"),
        correct_cny=x["total"],
        result_cny=y["total"],
        delta_cny=y["total"] - x["total"],
    )


def consequences(d, bases):
    t = dual(d, bases)
    owner = {r: s for s, r, p, c in d["bids"]}
    price = {r: p for s, r, p, c in d["bids"]}
    official = {c: r for c, r, u, st, *_ in d["cert"] if st == "正式"}
    ids = sorted(official)
    signatures = {}
    lookup = defaultdict(list)
    single = {}
    matrix = []
    nonadditive = nonlocal_change = 0

    def register(name, state, touched):
        payload = observable(state)
        idx = fingerprint(payload)
        signatures[idx] = payload
        lookup[idx].append(name)
        return dict(signature=idx, **effects(t, state, touched))

    for key in RULES:
        y = dual(d, bases, key)
        touched = {
            s
            for s, v in y["rows"].items()
            if any(v[k] != t["rows"][s][k] for k in ("issuer", "net", "eligible", "report"))
        }
        single["rule/" + key] = register("rule/" + key, y, touched)
    for c, r, u, st, lo, hi in d["cert"]:
        alt = [x for x in d["cert"] if x[0] != c]
        f = dual(dict(d, cert=alt), bases)
        single["omit/" + c] = register("omit/" + c, f, {owner[r]})
        if st != "正式":
            require(t == f, "inactive evidence changed settlement")
            continue
        # Flip inclusion in the certified interval. No authority or ledger data change.
        p = price[r]
        bounds = [lo, p - 1] if lo <= p <= hi else [min(lo, p), max(hi, p)]
        z = dual(dict(d, cert=sorted(alt + [[c, r, u, st, *bounds]])), bases)
        single["flip/" + c] = dict(
            **register("flip/" + c, z, {owner[r]}), before_bounds=[lo, hi], after_bounds=bounds
        )
    # Every subset of original formal approvals including alternate authorities, not only winners.
    for bits in product([0, 1], repeat=len(ids)):
        omit = [key for key, bit in zip(ids, bits) if bit]
        data = dict(d, cert=[x for x in d["cert"] if x[0] not in omit])
        result = dual(data, bases)
        name = (
            "omit/" + omit[0]
            if len(omit) == 1
            else ("mask/" + "".join(map(str, bits)) if omit else "intact")
        )
        entry = register(name, result, {owner[official[k]] for k in omit})
        by_sum = sum(single["omit/" + k]["delta_cny"] for k in omit)
        # Disjoint individual edits may be inconsistent even when the net amount happens to agree.
        residual = entry["delta_cny"] - by_sum
        changes = {}
        for s, x in t["rows"].items():
            for k in FIELDS:
                proposed = [
                    signatures[single["omit/" + f]["signature"]]["rows"][s][k]
                    for f in omit
                    if signatures[single["omit/" + f]["signature"]]["rows"][s][k] != x[k]
                ]
                actual = result["rows"][s][k]
                if (not proposed and actual != x[k]) or any(v != actual for v in proposed):
                    changes[s + "/" + k] = [proposed, actual]
        nonadditive += int(residual != 0)
        nonlocal_change += int(bool(changes))
        matrix.append(
            dict(
                omitted=omit,
                signature=entry["signature"],
                delta_cny=entry["delta_cny"],
                beyond_sum_cny=residual,
                interaction_fields=changes,
            )
        )
    require(
        len(matrix) == 2 ** len(ids) == len({tuple(x["omitted"]) for x in matrix}),
        "incomplete joint coverage",
    )
    evidence = [
        k
        for k, v in single.items()
        if k.startswith("omit/") and v["other_suppliers_reranked"] and v["false_awards"]
    ]
    require(evidence, "no cross-supplier cascade")
    collisions = {k: sorted(set(names)) for k, names in lookup.items() if len(set(names)) > 1}
    for x in single.values():
        x["root_not_identifiable"] = x["signature"] in collisions
    return dict(
        standard=observable(t),
        single=single,
        cascade_witnesses=evidence,
        observable_signatures=signatures,
        root_not_identifiable=collisions,
        qualified_definition="资格翻转指质量与报价双合格的参评资格，原质量分不随核准变化。",
        scope="全部正式件的保留/屏蔽笛卡尔积，含当前非主管层级。单独翻转各正式区间是否覆盖本户报价。草拟/废止逐件移除为阴性对照。未声称覆盖任意篡价或所有规则混合错误。",
        joint=dict(
            formal_ids=ids,
            count=len(matrix),
            all_python_sql_equal=True,
            nonadditive_amount_cases=nonadditive,
            field_interactions=nonlocal_change,
            interaction_test="实际金额差减各单删金额差之和。逐户逐字段再对比联合结果与各单删改动，保留冲突覆盖及新变化。每行按 signature 可索引所有输出。",
            states=matrix,
        ),
    )
