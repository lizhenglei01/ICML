import json, subprocess, openpyxl as xl
from selectors_real_corp import *
from functools import lru_cache

refs = lru_cache(None)(lambda s, f, fn=refs: tuple(fn(s, f)))
import selectors_real_corp as sel

sel.refs = lambda s, f: iter(refs(s, f))
methods = [
    "M0",
    "M1",
    "M2",
    "M3",
    "M4_doc",
    "M4_rand",
    "M5_doc",
    "M5_rand",
    "unrelated",
]
books = json.load(open("sources.json"))
for r in books:
    t = (r["sheet"], r["target"])
    data = index(xl.load_workbook(r["copy"]))
    baseline = xl.load_workbook(r["copy"], data_only=True)[t[0]][t[1]].value
    r["counts"] = [
        sum(isinstance(v, str) for v in data.values()),
        sum(type(v) in (float, int) for v in data.values()),
    ]
    r["runs"] = []
    # Use the first formula whose leaves are disjoint from the candidate.
    for name, f in r["cases"].items():
        data[t] = f
        graph = {p: refs(p[0], v) for p, v in data.items() if isinstance(v, str)}
        nums = set(data) - set(graph) - {t}
        leaves = set(trace(graph, nums, t))
        other = next(
            p
            for p in graph
            if len(z := trace(graph, nums, p)) >= 4
            and not leaves.intersection(z)
            and t not in z
        )
        for m in methods:
            for seed in (
                [11, 23, 37, 51, 67]
                if m in ["M0", "M1"] or m.endswith("rand")
                else [None]
            ):
                probes = (
                    list(select(data, t, 4, m, seed, baseline))
                    if m != "unrelated"
                    else list(select(data, t, 4, "M3", seed, baseline, other))
                )
                r["runs"].append(
                    dict(
                        case=name,
                        method=m,
                        seed=seed,
                        probes=probes,
                        root=other if m == "unrelated" else t,
                    )
                )
    print(r["company"], r["counts"], flush=True)
json.dump(books, open("plans.json", "w"))
subprocess.run(["/usr/bin/python3", "evaluate.py"], check=True)
