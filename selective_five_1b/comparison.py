"""Compare observable decisions, never treat a near-equal total as a hit."""

from collections import Counter
from .config import (
    check,
    ROOT,
    OLD,
    TRIALS,
    VERSIONS,
    STRATEGIES,
    GO,
    NO,
    HOLD,
    THEMES,
    GROUPED,
    read,
    write,
    fp,
)
from .programs import run
from selective_five.office import readback
from selective_five.audit import dual


def rate(num, n):
    return dict(correct=num, denominator=n, rate=num / n)


def data(folder):
    result = {}
    for t, g in TRIALS:
        key = f"{t}_{g}"
        for v in VERSIONS:
            case = folder / "cases" / key / v
            d = readback(case / "public")
            answer = dual(d)
            check(answer == read(case / "private/expected.json"), str(case))
            result[key + "/" + v] = (d, answer)
    return result


def compare(dataset, method, fn):
    detail = {}
    pairs = {}
    per_node = Counter()
    counts = Counter()
    for path, (d, truth) in dataset.items():
        # Inputs restricted to public fields and a method name.
        pred = fn(d, method)
        check(pred["rows"].keys() == truth["rows"].keys(), path)
        errors = {
            i: dict(predicted=r, expected=truth["rows"][i])
            for i, r in pred["rows"].items()
            if r != truth["rows"][i]
        }
        correct = not errors and pred["total"] == truth["total"]
        frozen = next(r[0] for r in d["rows"] if r[1] == "已结")
        for i in truth["rows"]:
            per_node[i] += int(i not in errors)
            counts["objects"] += int(i not in errors)
            if i != frozen:
                counts["editable"] += int(i not in errors)
        counts["full"] += correct
        case = path.split("/")[0]
        pairs[case] = pairs.get(case, True) and correct
        detail[path] = dict(
            match=correct,
            errors=errors,
            correct_total=truth["total"],
            predicted_total=pred["total"],
        )
    return dict(
        tasks=rate(counts["full"], 40),
        pairs=rate(sum(pairs.values()), 20),
        objects=rate(counts["objects"], 240),
        editable=rate(counts["editable"], 200),
        complete_shortcut=method != "reference" and counts["full"] == 40,
        paired_matches=pairs,
        details=detail,
        by_configuration={
            f"G{g}": dict(
                tasks=rate(
                    sum(
                        detail[f"{t}_{g}/{v}"]["match"]
                        for t in THEMES
                        for v in VERSIONS
                    ),
                    10,
                ),
                pairs=rate(sum(pairs[f"{t}_{g}"] for t in THEMES), 5),
            )
            for g in range(1, 5)
        },
    )


def differences(old, new):
    affected = {}
    for k in old:
        a, b = [z[k][1] for z in (old, new)]
        affected[k] = dict(
            old_total=a["total"],
            new_total=b["total"],
            changes={
                i: dict(previous=r, revised=b["rows"][i])
                for i, r in a["rows"].items()
                if b["rows"][i] != r
            },
        )
    return affected


def gate(scores, dataset, tests):
    def missed(method, g):
        return sorted(
            t for t in THEMES if not scores[method]["paired_matches"][f"{t}_{g}"]
        )

    high_no = []
    base = {}
    for t in THEMES:
        c = dataset[t + "_1/perturbed"][0]["claims"]
        if (
            max(c, key=lambda r: r[2])[3] == "驳回"
            and min(c, key=lambda r: r[2])[3] == "核定"
            and t in missed("prefer_grant", 1)
        ):
            high_no.append(t)
        d, y = dataset[t + "_3/base"]
        x = d["claims"][0][1]
        base[t] = dict(id=x, status=y["rows"][x][0])
    individual = sorted(GROUPED.intersection(missed("individual_rank", 4)))
    reserve = {
        m: sorted(
            {
                t
                for t in THEMES
                if any(
                    not scores[m]["details"][f"{t}_{g}/{v}"]["match"]
                    and len(dataset[f"{t}_{g}/{v}"][1]["worlds"]) > 1
                    for g in (2, 3, 4)
                    for v in VERSIONS
                )
            }
        )
        for m in ("reserve_slot", "reserve_slot_proper_rank")
    }
    reserve4 = {m: missed(m, 4) for m in reserve}
    common = sorted(set.intersection(*map(set, reserve.values())))
    common4 = sorted(set.intersection(*map(set, reserve4.values())))
    alt = [x for x in tests["fixtures"].values() if x["kind"] == "equivalent"]
    bad = sum(bool(v["observed_fail"]) for v in alt)
    gates = dict(
        G1=dict(passed=len(high_no) >= 2, high_rejection=high_no),
        G3=dict(passed={v["status"] for v in base.values()} == {GO, NO}, subject=base),
        G4=dict(passed=len(individual) == 3, individual_rank=individual),
        reserve=dict(
            passed=len(common) >= 2,
            undecided_themes=reserve,
            intersection=common,
            G4=reserve4,
            G4_intersection=common4,
        ),
        equivalent=dict(
            passed=len(alt) == 40 and not bad, false_rejects=bad, count=len(alt)
        ),
    )
    check(
        all(x["passed"] for x in gates.values()) and len(missed("no_rank", 4)) == 5,
        gates,
    )
    return gates


def precheck():
    old, new = data(OLD), data(ROOT)
    scores = {
        key: {m: compare(ds, m, run) for m in STRATEGIES}
        for key, ds in [("old", old), ("new", new)]
    }
    check(
        all(v["reference"]["tasks"]["correct"] == 40 for v in scores.values()),
        "independent reference",
    )
    tests = read(ROOT / "post/regression.json")
    gates = gate(scores["new"], new, tests)
    layout = {}
    for t in THEMES:
        variants = {}
        for g in range(1, 5):
            pairs = []
            for v in VERSIONS:
                k = f"{t}_{g}/{v}"
                a, b = old[k][0], new[k][0]
                check(
                    [(r[0], r[1], r[-1]) for r in a["rows"]]
                    == [(r[0], r[1], r[-1]) for r in b["rows"]],
                    "object mapping",
                )
                pairs.append(
                    dict(
                        version=v,
                        original=fp(a["rows"]),
                        revised=fp(b["rows"]),
                        changed_inputs=sum(
                            x != y
                            for left, right in zip(a["rows"], b["rows"])
                            for x, y in zip(left, right)
                        ),
                    )
                )
            variants["G" + str(g)] = pairs
        layout[t] = dict(
            ledger_hashes=variants,
            shared="同一主题四对复用字段、排名制度和分组骨架。每对基础版来自独立随机流，沿用前版的对象编号、分组、拟执行数与调整对象。组内从单一底稿复制，仅一条上游事实变化。",
        )
    payload = dict(
        scores=scores,
        thresholds=gates,
        template_reuse=layout,
        affected=differences(old, new),
    )
    write(ROOT / "precheck.json", payload)
    print(gates)


if __name__ == "__main__":
    precheck()
