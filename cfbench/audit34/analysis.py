from .search import *
from statistics import mean


def summary(f):
    s = read(O / (f + ".search.json"))
    ts = read(O / (f + ".test.json"))
    fix = read(O / (f + ".fixed.json"))
    assert ts["selection"] == sha(O / (f + ".search.json"))
    rows = ts["rows"]
    assert len(rows) == len(fix["rows"])
    y = [x[0] for x in s["ref"]["values"]] + [fix["ref"]["values"][0][0]]
    groups = collections.defaultdict(list)
    for r, oldr in zip(rows, fix["rows"]):
        group = r["group"]
        if group == "real":
            group = (
                "H" if r["condition"] == "H" else "correct" if r["fixed"] else "wrong"
            )
        vals = [x[0] for x in r["values"]] + [oldr["values"][0][0]]
        assert all(type(x) in [float, int] for x in y + vals)
        r["hits"] = {i for i, (a, b) in enumerate(zip(vals, y)) if not same(a, b)}
        if group in ("test", "equivalent"):
            assert 0 not in r["hits"], (f, group, r["id"])
        r["seconds"].append(oldr["wall"])
        groups[group].append(r)
    # Independent response-layer computation, v33 definitions applied to observed native outputs.
    active = [
        i
        for i in range(len(s["vectors"][0]))
        if any(not same(y[0], y[j]) for j in [2 * i + 1, 2 * i + 2])
    ]
    assert active
    for i in active:
        for fn in [
            lambda x, v: x + y[0] * (v[i] * 0.01) ** 2,
            lambda x, v: (x + y[0]) / 2 if v[i] < 0 else x,
        ]:
            groups["sim"].append(
                dict(
                    hits={
                        j
                        for j, v in enumerate(
                            s["vectors"] + [[0] * len(s["vectors"][0])]
                        )
                        if not same(fn(y[j], v), y[j])
                    }
                )
            )
    for i, l in zip(active, active[1:]):
        groups["sim"].append(
            dict(hits={j for j, v in enumerate(s["vectors"]) if v[i] != v[l]})
        )
    for fn in [lambda x: y[0], lambda x: min(x, y[0]), lambda x: max(x, y[0])]:
        groups["sim"].append(
            dict(hits={j for j, x in enumerate(y) if not same(x, fn(x))})
        )
    methods = {"static": [[]], "fixed": [[len(y) - 1]]}
    costs = {}

    def cost(r, inds):
        return r["wall"] - sum(r["seconds"]) + sum(r["seconds"][i] for i in [0] + inds)

    for name, st in s["strategies"].items():
        for m, orders in st["orders"].items():
            methods[name + "/" + m] = orders
        costs[name] = dict(
            pool=len(st["idx"]),
            gold=cost(s["ref"], st["idx"]),
            calibration=sum(cost(x, st["idx"]) for x in s["train"]),
            selection=st["selection"],
            gains=st["gains"],
        )
    records = {}
    for name, orders in methods.items():
        records[name] = []
        for k in range(6):
            ids = [set([0] + order[:k]) for order in orders]
            row = {
                g: mean(sum(bool(x["hits"] & pick) for x in group) for pick in ids)
                for g, group in groups.items()
            }
            row["calls"] = len(ids[0]) - 1
            row["inference_seconds"] = mean(
                sum(sum(r["seconds"][j] for r in rows) for j in pick) for pick in ids
            )
            row["increment"] = row["test"] - (records[name][-1]["test"] if k else 0)
            records[name].append(row)
    comparisons = {}
    for m in ("random", "coverage"):
        for a, b in [
            ("event", "opposite"),
            ("event", "base"),
            ("opposite", "base"),
            ("event", "blind"),
        ]:
            comparisons[a + "-" + b + "/" + m] = [
                (records[a + "/" + m][i]["test"] - records[b + "/" + m][i]["test"])
                / len(groups["test"])
                for i in [1, 3, 5]
            ]
    for a in s["strategies"]:
        comparisons[a + "/coverage-random"] = [
            (records[a + "/coverage"][i]["test"] - records[a + "/random"][i]["test"])
            / len(groups["test"])
            for i in [1, 3, 5]
        ]
    return dict(
        records=records,
        paired_rate_deltas=comparisons,
        counts={g: len(v) for g, v in groups.items()},
        costs=costs,
        generation=s["generation"],
        shared_train_wall=sum(x["wall"] for x in s["train"]) + s["ref"]["wall"],
        copy_load=sum(x["copy_time"] + x["load"] for x in rows),
        shared_test_wall=sum(x["wall"] for x in rows),
        fixed_wall=sum(x["wall"] for x in fix["rows"]) + fix["ref"]["wall"],
        historical=read(dep.OUT / ("old" + f + ".eval.json"))["records"],
    )


def main():
    by = {f: summary(f) for f in F}
    first = by[F[0]]
    tot = {g: sum(a["counts"][g] for a in by.values()) for g in first["counts"]}
    out = {}
    for method in first["records"]:
        out[method] = []
        for i in range(6):

            def value(a, g):
                return a["records"][method][i][g]

            out[method].append(
                dict(
                    **{
                        g: sum(value(a, g) for a in by.values())
                        for g in list(tot) + ["inference_seconds", "increment"]
                    },
                    macro=mean(
                        value(a, "test") / a["counts"]["test"] for a in by.values()
                    )
                )
            )
    paired = {}
    for pair in first["paired_rate_deltas"]:
        paired[pair] = []
        for i in range(3):
            dif = [a["paired_rate_deltas"][pair][i] for a in by.values()]
            paired[pair].append(
                dict(
                    mean=mean(dif),
                    two_sided=sum(
                        abs(sum(x * y for x, y in zip(dif, s))) >= abs(sum(dif)) - 1e-12
                        for s in itertools.product([-1, 1], repeat=6)
                    )
                    / 64,
                )
            )
    dump(O / "ablation.json", dict(families=by, totals=tot, methods=out, paired=paired))
    print(tot)
    for m, a in out.items():
        print(
            m,
            [round(a[k]["test"], 2) for k in (1, 3, 5)],
            a[5]["wrong"],
            a[5]["correct"],
            a[5]["equivalent"],
        )


if __name__ == "__main__":
    main()
