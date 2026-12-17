"""Post-hoc probes, not task selection. The shortcut functions use only public fields."""

from .anchor import ROOT, FROZEN, REVIEW, TRIALS, VERSIONS, read, write, digest, check
from selective_five.model import choices
from selective_five.audit import dual
from selective_five.office import readback
from selective_five_1b.programs import proposals, finish

TIE, LOCAL, OR = NAMES = (
    "force_direct_hold",
    "missing_direct_only",
    "or_instead_of_and",
)


def simulate(d, method):
    claims = d["claims"]
    x = claims[0][1]
    missing = all(c[3] == "待补" for c in claims)
    tie = len({c[2] for c in claims}) == 1 and {c[3] for c in claims} == {
        "驳回",
        "核定",
    }
    active = tie if method == TIE else missing
    worlds = []
    for state, g in choices(claims):
        if missing and method == OR:
            g = int(any(state.values()))
        if missing and method == LOCAL:
            # Re-evaluate only the claimant's eligibility and place; keep all peers at 00.
            vals = proposals(d, 0)
            vals[x] = proposals(d, g)[x]
        else:
            vals = proposals(d, g)
        worlds.append(dict(state=state, grant=g, values=vals))
    observed = [w["values"].copy() for w in worlds]
    if method == TIE and tie:
        # Override the decision only, do not misreport the override as a numeric world.
        for v in observed:
            v[x] = None
    return active, worlds, finish(d, observed)


def run():
    details = {}
    for t, g in TRIALS:
        for v in VERSIONS:
            name = f"{t}_{g}/{v}"
            case = FROZEN / "cases" / name
            d = readback(case / "public")
            ref = dual(d)
            check(ref == read(case / "private/expected.json"), name)
            x = d["claims"][0][1]
            truth = {k: ref[k] for k in ("rows", "total")}
            details[name] = dict(subject=x, expected=ref, methods={})
            for method in NAMES:
                applies, worlds, out = simulate(d, method)
                changes = []
                check(len(worlds) == len(ref["worlds"]), name)
                for a, b in zip(ref["worlds"], worlds):
                    check(a["state"] == b["state"], name)
                    diff = {
                        i: [a["values"][i], y]
                        for i, y in b["values"].items()
                        if a["values"][i] != y
                    }
                    changes.append(
                        dict(
                            state=b["state"],
                            grant=[a["grant"], b["grant"]],
                            amount_changes=diff,
                        )
                    )
                details[name]["methods"][method] = dict(
                    applies=applies,
                    compared_worlds=changes,
                    terminal=out,
                    match=out == truth,
                    matched_rows=sum(
                        row == truth["rows"][i] for i, row in out["rows"].items()
                    ),
                )
    summary = {}
    for m in NAMES:
        rs = {k: v["methods"][m] for k, v in details.items()}
        tested = [r for r in rs.values() if r["applies"]]
        states = [w for r in tested for w in r["compared_worlds"]]
        summary[m] = dict(
            tasks=sum(r["match"] for r in rs.values()),
            pairs=sum(
                all(rs[f"{t}_{g}/{v}"]["match"] for v in VERSIONS) for t, g in TRIALS
            ),
            objects=sum(r["matched_rows"] for r in rs.values()),
            applicable=len(tested),
            matched_applicable=sum(r["match"] for r in tested),
            applicable_states=len(states),
            changed_grants=sum(w["grant"][0] != w["grant"][1] for w in states),
            changed_amount_worlds=sum(bool(w["amount_changes"]) for w in states),
            changed_amount_tasks=sum(
                any(w["amount_changes"] for w in r["compared_worlds"]) for r in tested
            ),
        )
    h = details["hotel_3/perturbed"]
    x = h["subject"]
    example = dict(
        task="hotel_3/perturbed",
        id=x,
        states=[
            "".join(map(str, w["state"].values())) for w in h["expected"]["worlds"]
        ],
        correct=[w["values"][x] for w in h["expected"]["worlds"]],
        alternative=[
            w["amount_changes"].get(x, [a["values"][x]])[-1]
            for w, a in zip(
                h["methods"][OR]["compared_worlds"], h["expected"]["worlds"]
            )
        ],
        final=h["expected"]["rows"][x],
    )
    prev = REVIEW / "post/strategy_comparison.json"
    other = {
        k: {field: r[field]["correct"] for field in ("tasks", "pairs", "objects")}
        for k, r in read(prev)["scores"]["new"].items()
    }
    print(summary, example, other)
    check(
        all(r["tasks"] == 40 for r in summary.values()), "report unexpected difference"
    )
    write(
        ROOT / "post/identifiability_audit.json",
        dict(
            anchor_review_sha256=digest(prev),
            prior_comparators=other,
            answer_calls=0,
            post_hoc=True,
            summary=summary,
            example=example,
            denominators=dict(tasks=40, pairs=20, objects_including_protected=240),
            boundaries={
                TIE: "仅把直接对象强制暂停，其他对象正常传播。没有同权互斥但当事人结论确定的样本。决策覆盖不算数值变化。",
                LOCAL: "缺证时仅重算直接当事人，其他对象固定为双驳回时的数值。样本未覆盖缺证导致其他对象翻转的分支。G4 的互斥冲突不属于缺证。",
                OR: "两个待补凭证可独立取值。AND 与 OR 的核定集合均为 {0,1}，联合状态映射已变，但终稿只比较可能结果集合。不能从终稿识别所用逻辑。",
                "limits": "匹配只看逐对象三态、数值、上报编号和总额。未触发的题按原规则执行。离线策略与模型行为无关。",
            },
            details=details,
        ),
    )


if __name__ == "__main__":
    run()
