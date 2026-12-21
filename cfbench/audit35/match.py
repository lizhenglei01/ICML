from .check import *
from cfbench.audit34.search import select, spec
from concurrent.futures import ProcessPoolExecutor


def shape(v):
    return (v.count(1), v.count(-1))


def matched(n, strata, seed):
    rng = random.Random(seed)
    groups = collections.defaultdict(list)
    for v in itertools.product((-1, 0, 1), repeat=n):
        if any(v):
            groups[shape(v)].append(v)
    for k in sorted(groups):
        rng.shuffle(groups[k])
    return [list(groups[x].pop()) for x in strata]


def freeze():
    cfg = spec()
    plans = {}
    for f in F:
        s = read(O / (f + ".search.json"))
        a = cfg["families"][f]
        n = len(a["roots"])
        assert a["gold_sha"] == sha(gold(f))

        def pool(name):
            return [s["vectors"][i] for i in s["strategies"][name]["idx"]]

        e = pool("event")
        d = pool("blind")
        seed = 34000
        strata = [shape(v) for v in e]
        m = matched(n, strata, seed)
        assert (
            len(e) == len(d) == len(set(map(tuple, m)))
            and list(map(shape, m)) == strata
        )
        assert len(e) == min(14, 3**n - 1)
        plans[f] = dict(
            event=e,
            matched=m,
            dense=d,
            n=n,
            count=len(e),
            two_axis14=n * (n - 1) >= 14,
            calibration=(len(e) + 1) * (1 + len(a["train"])),
            search_sha=sha(O / (f + ".search.json")),
            test_sha=sha(O / (f + ".test.json")),
        )
    write(
        "frozen.json",
        dict(
            seed=34000,
            dev_posthoc=True,
            plans=plans,
            definition=sha(O / "registration_v2.json"),
            constraints=cfg["constraints"],
            budget=[1, 3, 5],
            selection=sha(P(__file__).parents[1] / "audit34/search.py"),
            policy="Original event ordering. Match +/- counts per candidate position, 1% each. Uniform without replacement by stratum; matched sampler no edges. Primary subset needs 14 distinct (+,-) vectors. Original fallback slots preserved in descriptive full panel, not pooled as strict. Dense historical blind reference only. Greedy as-is. Calibration includes shared baseline. Evaluate frozen picks only, no replacement.",
        ),
    )
    write("frozen_sha.json", sha(T / "frozen.json"))


def get(f):
    assert sha(T / "frozen.json") == read(T / "frozen_sha.json")
    a = read(T / "frozen.json")
    u = spec()["families"][f]
    p = a["plans"][f]
    assert (
        a["definition"] == sha(O / "registration_v2.json")
        and p["search_sha"] == sha(O / (f + ".search.json"))
        and p["test_sha"] == sha(O / (f + ".test.json"))
    )
    return p, u, read(O / (f + ".search.json"))


def run(f):
    p, u, s = get(f)
    k = tuple(u["key"])
    g = gold(f)

    def idx(v):
        return s["vectors"].index(v)

    def supplement(exprs, vs):
        if not vs:
            return []
        with engine() as calc:
            probes = [[1.0] * p["n"]] + [[1 + 0.01 * x for x in v] for v in vs]
            return [
                calc(g, [k], u["roots"], probes, {k: e} if e else None) for e in exprs
            ]

    missing = [v for v in p["matched"] if v not in s["vectors"]]

    def fetch(base, added, missing, v):
        if v in s["vectors"]:
            return base, idx(v)
        return added, missing.index(v) + 1

    path = T / (f + ".select.json")
    if not path.exists():
        ext = supplement([None] + u["train"], missing)
        orig = [s["ref"]] + s["train"]
        for a, b in zip(orig, ext):
            assert same(a["values"][0][0], b["values"][0][0])
        orders = {}
        for m in ["event", "matched", "dense"]:
            sets = []
            seconds = 0
            for v in p[m]:
                vals = []
                for j, base in enumerate(orig):
                    r, i = fetch(base, ext[j] if ext else None, missing, v)
                    seconds += r["seconds"][i]
                    vals.append(r["values"][i][0])
                assert all(type(x) in [float, int] for x in vals)
                sets.append({j for j, x in enumerate(vals[1:]) if not same(vals[0], x)})
            picks, steps = select(p[m], sets)
            vs = [p[m][j] for j in picks]
            if m != "matched":
                old = s["strategies"]["blind" if m == "dense" else m]
                assert [idx(v) for v in vs] == old["orders"]["coverage"][0]
            orders[m] = dict(
                selected=vs,
                gains=steps,
                cal_seconds=seconds + sum(x["seconds"][0] for x in orig),
            )
        write(
            path.name,
            dict(
                missing=missing, extra=ext, orders=orders, frozen=sha(T / "frozen.json")
            ),
        )
    z = read(path)
    assert z["frozen"] == sha(T / "frozen.json")
    selected = z["orders"]["matched"]["selected"]
    need = [v for v in selected if v in missing]
    rows = [
        r
        for r in read(O / (f + ".test.json"))["rows"]
        if r["group"] in ("test", "equivalent")
    ]
    expr = u["test"] + u["equivalent"]
    assert [(x["group"], x["id"]) for x in rows] == [
        (lab, i) for lab in ["test", "equivalent"] for i in range(len(u[lab]))
    ]
    test = supplement(expr, need)
    for a, b in zip(rows, test):
        assert same(a["values"][0][0], b["values"][0][0])
    out = {}
    for m, o in z["orders"].items():
        hits = set()
        steps = []
        cost = sum(x["seconds"][0] for x in rows)
        for v in o["selected"]:
            y, j = fetch(s["ref"], z["extra"][0] if missing else None, missing, v)
            before = len(hits)
            ref = y["values"][j][0]
            for i, r in enumerate(rows):
                b, t = fetch(r, test[i] if test else None, need, v)
                val = b["values"][t][0]
                assert type(val) in [int, float]
                cost += b["seconds"][t]
                if not same(val, ref):
                    hits.add(i)
            steps.append(
                dict(
                    hits=sorted(hits),
                    test=sum(rows[i]["group"] == "test" for i in hits),
                    reject=sum(rows[i]["group"] == "equivalent" for i in hits),
                    gain=len(hits) - before,
                    cost=cost,
                    axes=sum(shape(v)),
                )
            )
        out[m] = steps
    write(
        f + ".result.json",
        dict(
            n=len(u["test"]),
            eq=len(u["equivalent"]),
            selection=sha(path),
            need=need,
            extra=test,
            results=out,
        ),
    )
    print(f, len(missing), len(need), flush=True)


if __name__ == "__main__":
    if not (T / "frozen.json").exists():
        freeze()
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(run, F))
