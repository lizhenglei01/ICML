from .common import *
from concurrent.futures import ProcessPoolExecutor


def register():
    a = read(O / "registration.json")
    assert sha(O / "registration.json") == (O / "registration.sha256").read_text()
    for f, u in a["families"].items():
        y = read(O / (f + ".baseline.json"))["outputs"][u["gold_sha"]]["values"][0][0]
        assert read(O / (f + ".baseline.json"))["keys"][0] == u["key"]
        u["train"] = [
            s.replace(">1,", ">1.000001," + str(y) + ",").replace(
                "<1,", "<0.999999," + str(y) + ","
            )[:-3]
            + ")"
            for s in u["train"]
        ]
    a["amendment"] = (
        "Pre-run only. Original draft IF branches incorrectly returned zero at equality. Directional stale-output branch now returns healthy anchor outside tolerance and healthy formula at baseline. Test manifests unchanged."
    )
    a["event"] = (
        "Closest legal ternary steps ordered by edge overlap and opposite normalized movement across converging paths. Training IF branch changes verified through Calc output. No assumption of original CHOOSE switch."
    )
    p = O / "registration_v2.json"
    if not p.exists():
        dump(p, a)
        (O / "registration_v2.sha256").write_text(sha(p))
    assert read(p) == a


def spec():
    p = O / "registration_v2.json"
    assert sha(p) == (O / "registration_v2.sha256").read_text()
    return read(p)


def blind(n, seed):
    return random.Random(seed).sample(
        [p for p in itertools.product((-1, 0, 1), repeat=n) if any(p)],
        min(14, 3**n - 1),
    )


def pools(f):
    src, key, cells, paths, roots, probes, _ = dep.prepare("old" + f)
    n = len(roots)
    path = [set(paths[r]) for r in roots]

    def vec(m):
        return tuple(m.get(i, 0) for i in range(n))

    one = [tuple(round((p.get(k, 1) - 1) * 100) for k in roots) for p in probes]
    opp = [
        vec({i: s, j: -s})
        for i, j in itertools.combinations(range(n), 2)
        for s in (1, -1)
    ]
    mixed = list(itertools.chain.from_iterable(itertools.zip_longest(one, opp)))
    # Transfer search_revision's bounded domain, endpoint inclusion, near-first changes and crossing filter.
    rng = random.Random(34000)
    domain = sorted(
        {-1, 1, *rng.sample(range(-1, 2), 3)} - {0}, key=lambda v: (abs(v), v)
    )
    events = []
    audit = []
    for i, j in itertools.combinations(range(n), 2):
        joint = path[i] & path[j]
        if not joint:
            continue
        for s in domain:
            v = vec({i: s, j: -s})
            events.append((-len(joint), i, j, v))
            audit.append([i, j, sorted(joint), v])
    ordered = [e[-1] for e in sorted(events)]
    return (
        dict(
            base=one,
            opposite=[x for x in mixed if x][:14],
            event=list(dict.fromkeys(ordered + one))[:14],
            blind=blind(n, 34000),
        ),
        path,
        audit,
    )


def select(pool, sets):
    remain = list(range(len(pool)))
    chosen = []
    covered = set()
    steps = []
    while remain and len(chosen) < 5:

        def rank(i):
            d = min(
                (sum(abs(a - b) for a, b in zip(pool[i], pool[j])) for j in chosen),
                default=0,
            )
            gain = len(sets[i] - covered)
            return gain, 0 if gain else d, -i

        i = max(remain, key=rank)
        steps.append([i, len(sets[i] - covered)])
        covered.update(sets[i])
        chosen.append(i)
        remain.remove(i)
    return chosen, steps


def run(f):
    a = spec()
    u = a["families"][f]
    g = gold(f)
    k = tuple(u["key"])
    assert sha(g) == u["gold_sha"]
    t = time.monotonic()
    ps, paths, audit = pools(f)
    gen = time.monotonic() - t
    vectors = list(dict.fromkeys([(0,) * len(paths)] + sum(ps.values(), [])))
    probes = [[1 + x * 0.01 for x in v] for v in vectors]
    out = O / (f + ".search.json")
    test = O / (f + ".test.json")
    with engine() as calc:

        def measure(src, expr=None):
            return calc(src, [k], u["roots"], probes, {k: expr} if expr else None)

        if not out.exists():
            ref = measure(g)
            train = [measure(g, e) for e in u["train"]]
            y = ref["values"]
            assert all(same(r["values"][0][0], y[0][0]) for r in train)
            strategies = {}
            for name, pool in ps.items():
                idx = [vectors.index(v) for v in pool]
                ss = [
                    {
                        i
                        for i, r in enumerate(train)
                        if not same(r["values"][j][0], y[j][0])
                    }
                    for j in idx
                ]
                st = time.monotonic()
                orders = {}
                gains = {}
                for label, sets in [
                    ("coverage", ss),
                    (
                        "graph",
                        (
                            [
                                set().union(*(paths[i] for i, x in enumerate(v) if x))
                                for v in pool
                            ]
                            if name != "blind"
                            else []
                        ),
                    ),
                ]:
                    if sets:
                        choice, gains[label] = select(pool, sets)
                        orders[label] = [[idx[i] for i in choice]]
                orders["random"] = [random.Random(s).sample(idx, 5) for s in a["seeds"]]
                strategies[name] = dict(
                    idx=idx, orders=orders, gains=gains, selection=time.monotonic() - st
                )
            dump(
                out,
                dict(
                    registration=sha(O / "registration_v2.json"),
                    vectors=vectors,
                    ref=ref,
                    train=train,
                    paths=[sorted(x) for x in paths],
                    events=audit,
                    strategies=strategies,
                    generation=gen,
                ),
            )
        d = read(out)
        assert d["vectors"] == list(map(list, vectors)) and d["registration"] == sha(
            O / "registration_v2.json"
        )
        print(f, "selection frozen", sha(out), flush=True)
        if test.exists():
            return
        rows = []
        for lab in ["test", "equivalent"]:
            for i, e in enumerate(u[lab]):
                rows.append(dict(group=lab, id=i, **measure(g, e)))
        for r, p in history():
            if f == r["family"]:
                rows.append(
                    dict(
                        group="real",
                        id=str(p.relative_to(D)),
                        fixed=r["fixed"],
                        condition=r["condition"],
                        sha=sha(p),
                        **measure(p)
                    )
                )
        dump(test, dict(selection=sha(out), rows=rows))
        print(f, "tested", len(rows), flush=True)


if __name__ == "__main__":
    register()
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(run, F))
