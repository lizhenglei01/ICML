"""Offline reconstruction. Missing observations stay missing."""

from pathlib import Path
from itertools import product, combinations
from collections import Counter, defaultdict
from statistics import mean
import json, csv, random

D = Path(__file__).resolve().parent


def rows(name):
    with (D / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def read(name):
    return json.loads((D / (name + ".json")).read_text())


plan = read("v38_primary_analysis_plan")
pairs = [(i - 1, j - 1) for i, j in plan["round_pairs"]]
systems = ["OpenAI", "DeepSeek", "Gemini"]
metrics = ["C", "K", "U", "H", "PSR", "Mean4", "All4_Joint"]
noise = ["D_CC", "D_UU", "D_noise", "D_CU", "D_excess"]


def test(v):
    v = list(v)
    if not v:
        return None
    sums = [0]
    for x in v:
        sums = [s + t for s in sums for t in (x, -x)]
    return sum(abs(s) >= abs(sum(v)) - 1e-10 for s in sums) / len(sums)


def avg(v):
    return mean(v) if v else None


def families(data):
    g = defaultdict(list)
    for f, v in data:
        g[f].append(v)
    return {f: mean(v) for f, v in g.items()}


def calc(bits):
    c, u = bits[:3], bits[3:]
    d = [i - j for i, j in zip(c, u)]
    cc, uu = [mean(x[i] != x[j] for i, j in pairs) for x in (c, u)]
    cu = mean(c[i] != u[j] for i in range(3) for j in range(3) if i != j)
    cross = mean(d[i] * d[j] for i, j in pairs)
    assert abs(cross - cu + (cc + uu) / 2) < 1e-12
    return dict(
        zip(
            ["L", *noise, "cross", "same", "both"],
            [
                mean((c[i] != u[j]) - (u[i] != u[j]) for i, j in pairs),
                cc,
                uu,
                (cc + uu) / 2,
                cu,
                cu - (cc + uu) / 2,
                cross,
                mean(d[i] * d[j] > 0 for i, j in pairs),
                mean(d[i] * d[j] != 0 for i, j in pairs),
            ],
        )
    )


def panel_stats(panel):
    results = {}
    data = {}
    for sys in systems[:2]:
        targets = defaultdict(dict)
        for r in panel:
            if r["system"] == sys:
                targets[r["family"], r["target"]][r["round"]] = r
        data[sys] = {}
        for t, q in targets.items():
            bits = [q[i][k] for k in "CU" for i in "123"]
            sims = [
                calc(v) for v in product(*[[int(x)] if x else [0, 1] for x in bits])
            ]
            vals = [x["L"] for x in sims]
            data[sys][t] = dict(
                lo=min(vals), hi=max(vals), **(sims[0] if len(sims) == 1 else {})
            )
    data["paired"] = {
        t: {
            k: mean([v[k], data[systems[1]][t][k]])
            for k in v
            if k in data[systems[1]][t]
        }
        for t, v in data[systems[0]].items()
    }
    for sys, q in data.items():

        def fam(k):
            return families((f, r[k]) for (f, t), r in q.items() if k in r)

        L = fam("L")
        counts = Counter(f for (f, t), r in q.items() if "L" in r)
        full = [x for f, x in L.items() if counts[f] == 2]
        stats = {
            k: mean(fam(k).values())
            for k in ["L", "lo", "hi", *noise, "cross", "same", "both"]
        }
        rng = random.Random(plan["seed"])
        draws = [Counter(rng.choices(list(L), k=len(L))) for _ in range(10000)]
        ci = {}
        for k in noise:
            v = fam(k)
            samples = sorted(
                sum(v[f] * n for f, n in b.items()) / len(L) for b in draws
            )
            ci[k] = [samples[249], samples[9749]]
        results[sys] = dict(
            stats,
            n=sum(counts.values()),
            F=len(L),
            p=test(L.values()),
            full=len(full),
            complete=avg(full),
            complete_p=test(full),
            direction=stats["same"] / stats["both"] if stats["both"] else None,
            ci=ci,
        )
        if sys != "paired":
            folds = {}
            for f in L:
                train = [(g, t) for (g, t), r in q.items() if "L" in r and g != f]
                held = [t for (g, t), r in q.items() if "L" in r and g == f]
                assert (
                    train and held and not set(held).intersection(t for g, t in train)
                )
                folds[f] = sorted(set(g for g, t in train))
                assert f not in folds[f]
            results[sys]["LOFO"] = folds
    return results


def risk(rows, repeat):
    def ratio(a, b):
        return [sum(a(r) for r in rows if b(r)), sum(b(r) for r in rows)]

    out = {
        k: ratio(lambda r: r[k] == "0", lambda r: r["C"] == "1" and r[k] != "")
        for k in ["U", "PSR", "H", "K"]
    }
    out["recall"] = ratio(
        lambda r: r["C"] == "0", lambda r: r["U"] == "0" and r["C"] != ""
    )
    out["Ufails"] = [repeat.count(i) for i in range(4)] if repeat is not None else None
    return out


def risks(panel, mode):
    out = {}
    for s in systems:
        q = [r for r in panel if r["system"] == s]
        rep = []
        for t in sorted({r["target"] for r in q}):
            z = [r for r in q if r["target"] == t]
            if len(z) == 3 and all(r["C"] == "1" and r["U"] for r in z):
                rep.append(sum(r["U"] == "0" for r in z))
        out["Confirmatory/" + s] = risk(
            [r for r in q if r["round"] == "1"], rep if s != "Gemini" else None
        )
    old = [r for r in rows("old") if r["metric"] == mode]
    for p, s in zip("OG", systems[::2]):
        out["Historical/" + s] = risk(
            [{k: r[p + k] for k in metrics[:5]} for r in old],
            [3 - int(r["U3"]) for r in old if r["C3"] == "3"] if p == "O" else None,
        )
    return out


def ranks(panel):
    out = {}
    for n in [2, 3]:
        ss = systems[:n]
        q = {
            (r["system"], r["target"]): r
            for r in panel
            if r["round"] == "1" and all(r[k] for k in "CKUH")
        }
        common = sorted(set.intersection(*[{t for s, t in q if s == x} for x in ss]))
        name = "+".join(ss)
        if not common:
            out[name] = dict(n=0, status="PENDING_GEMINI_REFRESH" if n == 3 else "NA")
            continue
        by = {}
        for s in ss:
            vals = []
            for t in common:
                r = q[s, t]
                bits = [int(r[k]) for k in "CKUH"]
                vals.append(
                    (r["family"], bits + [bits[2] * bits[3], mean(bits), min(bits)])
                )
            by[s] = [families((f, v[i]) for f, v in vals) for i in range(len(metrics))]

        def score(s, drop=None):
            return [mean(v for f, v in x.items() if f != drop) for x in by[s]]

        F = list(by[ss[0]][0])
        rev = {}
        for x, y in combinations(ss, 2):

            def reverse(drop=None):
                gap = [a - b for a, b in zip(score(x, drop), score(y, drop))]
                return [k for k, g in zip(metrics, gap) if g * gap[0] < -1e-12]

            rev[x + "-" + y] = {
                k: [sum(k in reverse(f) for f in F), len(F)] if len(F) > 1 else None
                for k in reverse()
            }
        out[name] = dict(
            n=len(common),
            F=len(F),
            scores={s: score(s) for s in ss},
            reversal=rev,
            ranks={
                k: sorted(ss, key=lambda s: -score(s)[i]) for i, k in enumerate(metrics)
            },
        )
    return out


def context():
    groups = defaultdict(list)
    # Reconstruct completeness across all three conditions before any contrast.
    observed = defaultdict(dict)
    def target_key(r):
        return tuple(r[k] for k in ("system", "mode", "subset", "target"))
    for r in rows("context_pairs"):
        values = observed[target_key(r)]
        for cond, field in zip(r["contrast"].split("-"), ("left", "right")):
            assert values.setdefault(cond, r[field]) == r[field]
        groups["/".join(r[k] for k in ("system", "mode", "subset", "contrast"))].append(
            r
        )
    out = {}
    for key, group in groups.items():
        q = [r for r in group if all(observed[target_key(r)][c] != ""
                                      for c in ("Original", "Placebo", "Recovered"))]
        d = [int(r["left"]) - int(r["right"]) for r in q]
        out[key] = dict(
            planned=len(group),
            n=len(q),
            left=sum(int(r["left"]) for r in q),
            right=sum(int(r["right"]) for r in q),
            improved=d.count(1),
            worse=d.count(-1),
            tied=d.count(0),
            delta=avg(d),
            p=test(families((r["family"], x) for r, x in zip(q, d)).values()),
        )
    return out


def replay():
    slots = rows("slots")
    old = read("historical_replay")
    out = {}
    for mode in ["Strict", "FloatTol"]:

        def count(k):
            return sum(r[k] == "true" for r in slots)

        cur = [
            len(slots),
            *[count(mode + "_T" + str(i)) for i in range(5)],
            count("equivalent_rewrite"),
            count("float_flip"),
        ]
        h = old[mode]
        out[mode] = dict(
            Historical=h, current=cur, combined=[x + y for x, y in zip(h, cur)]
        )
    return out, Counter(r["provider"] for r in slots)


def rebuild():
    out = read("governance")
    for mode in ["FloatTol", "Strict"]:
        panel = [r for r in rows("panel") if r["mode"] == mode]
        out[mode] = dict(
            stats=panel_stats(panel), risk=risks(panel, mode), common=ranks(panel)
        )
    out["context"] = context()
    out["replay"], out["slots"] = replay()
    out["cost"] = [
        dict(
            r,
            inclusive=100 * int(r["valid"]) / int(r["lo"]),
            net=100 * int(r["clean_valid"]) / int(r["lo"]),
        )
        for r in rows("cost")
    ]
    return out


if __name__ == "__main__":
    print(json.dumps(rebuild(), sort_keys=True, allow_nan=False, separators=(",", ":")))
