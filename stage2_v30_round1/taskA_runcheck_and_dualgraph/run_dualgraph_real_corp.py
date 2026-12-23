import os, sys, json, subprocess, math, re, random, itertools, time
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
seeds = [11, 23, 37, 51, 67]
methods = [
    "M0",
    "M4_doc",
    "M4_rand",
    "SingleHopRow",
    "C_only",
    "R_only",
    "Dual_rand",
    "Dual_priority",
]
groups = {
    "original": "control",
    "equivalent": "control",
    "const_hardcode": "broken",
    "partial_freeze": "broken",
    "outer_cap": "intact",
    "outer_floor": "intact",
    "branch_inactive": "intact",
    "wrong_ref": "extra",
    "zero": "test",
}


def close(x, y):
    return math.isclose(x, y, abs_tol=1e-10, rel_tol=1e-10)


def unique(xs):
    return list(dict.fromkeys(xs))


def plans():
    import openpyxl
    from archive.selectors_real_corp import refs, index, trace
    from functools import lru_cache

    @lru_cache(None)
    def parse(s, f):
        return tuple(refs(s, f))

    def graph(d):
        return {p: parse(p[0], v) for p, v in d.items() if isinstance(v, str)}

    books = []
    for i, r in enumerate(json.load(open("archive/sources.json"))):
        assert r["cohort"] == "core4_16slots" and r["copy"] == f"book{i}.xlsx"
        t = r["sheet"], r["target"]
        d, g = [
            index(openpyxl.load_workbook("archive/" + p))
            for p in (r["copy"], f"gold{i}.xlsx")
        ]
        assert d[t] == g[t] == r["formula"]
        nums = {
            p: x
            for p, x in d.items()
            if p != t
            and type(x) in (int, float)
            and math.isfinite(x)
            and x
            and not (1900 <= x <= 2100 and int(x) == x)
        }
        assert all(close(x, g[p]) for p, x in nums.items())
        R = trace(graph(g), nums, t)
        a, x = r["drivers"][1]
        alt = min(
            (p for p in nums if p[0] == t[0] and p not in R and nums[p] > 0),
            key=lambda p: abs(nums[p] - x),
        )
        r["cases"]["wrong_ref"] = r["formula"].replace(a, f"({alt[1]}-{nums[alt]}+{x})")
        b = dict(
            company=r["company"],
            target=t,
            forms=r["cases"],
            wrong_cell=alt,
            runs=[],
            R=R,
        )
        books.append(b)
        for name, f in b["forms"].items():
            d[t] = f
            G = graph(d)
            C = trace(G, nums, t)
            flat = unique(p for edges in G.values() for p in edges if p in nums)
            row = lambda p: (p[0], re.search(r"\d+", p[1])[0])
            hop = unique(p for u in G.get(t, []) for p in nums if row(u) == row(p))
            missing = [p for p in R if p not in C]
            extra = [p for p in C if p not in R]
            priority = [
                p for pair in itertools.zip_longest(missing, extra) for p in pair if p
            ] + [p for p in R if p in C]
            for m, source in zip(
                methods, [list(nums), flat, flat, hop, C, R, unique(C + R), priority]
            ):
                for seed in seeds if m in ("M0", "M4_rand", "Dual_rand") else [None]:
                    order = source.copy()
                    if seed:
                        random.Random(seed).shuffle(order)
                    for policy in ("fixed", "boundary"):
                        probes = []
                        for sh, addr in unique(order + list(nums))[:2]:
                            v = nums[sh, addr]
                            step = 0.1
                            if policy == "boundary" and str(f).startswith(
                                ("=MIN(", "=MAX(")
                            ):
                                base = r["baseline"]
                                step = min(
                                    0.9,
                                    max(
                                        0.1,
                                        3
                                        * abs(float(f.rsplit(",", 1)[1][:-1]) - base)
                                        / abs(base),
                                    ),
                                )
                            gap = step * abs(v)
                            if (
                                policy == "boundary"
                                and str(f).startswith("=IF(")
                                and (sh, addr) == G[t][0]
                            ):
                                gap = max(
                                    gap,
                                    1.2 * abs(float(f.split(">")[1].split(",")[0]) - v),
                                )
                            for sign in (-1, 1):
                                probes.append([sh, addr, v, v + sign * gap])
                        b["runs"].append(
                            dict(
                                case=name,
                                group=groups[name],
                                method=m,
                                seed=seed,
                                policy=policy,
                                probes=probes,
                                pool_size=len(source),
                            )
                        )
    return books


def score(base, gold, probes):
    return not close(base, gold) or any(p["hit"] for p in probes)


def evaluate(books):
    from archive import calc

    engine = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in engine
    calc.start()
    try:
        for i, b in enumerate(books):
            print(b["company"], flush=True)
            d, g = [calc.load(f"archive/{p}{i}.xlsx") for p in ("book", "gold")]
            for doc in (d, g):
                doc.enableAutomaticCalculation(False)
            t, u = [calc.cell(doc, b["target"]) for doc in (d, g)]
            base = b["base"] = u.Value
            assert t.Value == base and not t.Error and not u.Error
            b["forms"]["const_hardcode"] = base
            cache = {}

            def probe(doc, target, name, p):
                key = (name, *p)
                if key not in cache:
                    c = calc.cell(doc, p[:2])
                    old = c.Value
                    assert close(old, p[2]) and old != p[3] and c.Type.value == "VALUE"
                    c.Value = p[3]
                    doc.calculateAll()
                    cache[key] = (target.Value, target.Error)
                    c.Value = old
                    doc.calculateAll()
                    assert close(target.Value, base if doc == g else baseline)
                return cache[key]

            rows = []
            for name, f in b["forms"].items():
                if isinstance(f, str):
                    t.Formula = f.replace(",", ";").replace("!", ".")
                else:
                    t.Value = f
                d.calculateAll()
                baseline = t.Value
                assert not t.Error and (close(baseline, base) == (name != "zero")), (
                    name,
                    t.Error,
                    baseline,
                    base,
                )
                for r in b["runs"]:
                    if r["case"] != name:
                        continue
                    ps = []
                    for p in r["probes"]:
                        y, e = probe(g, u, "gold", p)
                        x, h = probe(d, t, name, p)
                        hit = not e and (bool(h) or not close(x, y))
                        valid = not e and (
                            not close(y, base) or bool(h) or not close(x, baseline)
                        )
                        ps.append(
                            dict(
                                vector=p,
                                candidate=x,
                                reference=y,
                                errors=[h, e],
                                hit=hit,
                                effective=valid,
                                gold_link=not e and not close(y, base),
                            )
                        )
                    for k in (2, 4):
                        sub = ps[:k]
                        n = sum(p["effective"] for p in sub)
                        found = score(baseline, base, sub)
                        rows.append(
                            dict(
                                r,
                                k=k,
                                actual=len(sub),
                                unused=k - len(sub),
                                effective=n,
                                invalid=len(sub) - n,
                                gold_link=sum(p["gold_link"] for p in sub),
                                baseline=baseline,
                                probes=sub,
                                detected=found,
                                false_positive=found and r["group"] == "control",
                            )
                        )
            b["runs"] = rows
            b["unique_recalcs"] = len(cache)
            for doc in (d, g):
                doc.close(True)
    finally:
        calc.stop()
    json.dump(
        dict(engine=engine, books=books, seeds=seeds),
        open("dualgraph_real_corp_results.json", "w"),
        ensure_ascii=False,
    )


if __name__ == "__main__":
    if "--uno" in sys.argv:
        evaluate(json.load(sys.stdin))
    else:
        subprocess.run(
            ["/usr/bin/python3", "-B", __file__, "--uno"],
            input=json.dumps(plans()),
            text=True,
            check=True,
        )
