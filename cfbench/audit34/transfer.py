"""Audit the bounded event search independently of held-out responses."""

from .search import *


def measure(f):
    s = read(O / (f + ".search.json"))
    cfg = spec()["families"][f]
    paths = [set(map(tuple, k)) for k in s["paths"]]

    def generate(m):
        n = len(cfg["roots"])
        if m == "blind":
            return blind(n, 34000)
        singles = [
            tuple(x if i == j else 0 for j in range(n))
            for i in range(n)
            for x in (1, -1)
        ] + [(1,) * n, (-1,) * n]
        if m == "base":
            return singles

        def pair(i, j, x):
            return tuple(x if k == i else -x if k == j else 0 for k in range(n))

        if m == "opposite":
            opp = [
                pair(i, j, x)
                for i, j in itertools.combinations(range(n), 2)
                for x in [1, -1]
            ]
            return [v for p in itertools.zip_longest(singles, opp) for v in p if v][:14]

        # Independent replay of the event predicate. Only directional IFs in the frozen training pool.
        def decisions(v):
            return {
                j
                for j, expr in enumerate(cfg["train"])
                if (v[j // 2] > 0 if ">1.000001," in expr else v[j // 2] < 0)
            }

        old = decisions([0] * n)
        events = []
        for i, j in itertools.combinations(range(n), 2):
            joint = paths[i] & paths[j]
            if not joint:
                continue
            for x in (-1, 1):
                v = pair(i, j, x)
                changed = decisions(v) ^ old
                if {i, j} <= {z // 2 for z in changed}:
                    events.append((-len(joint), i, j, v))
        return list(dict.fromkeys([r[-1] for r in sorted(events)] + singles))[:14]

    out = {}
    for m, z in s["strategies"].items():
        begin = time.perf_counter()
        for _ in range(100):
            vs = generate(m)
        elapsed = (time.perf_counter() - begin) / 100
        assert [list(x) for x in vs] == [s["vectors"][j] for j in z["idx"]]
        out[m] = dict(generator_seconds=elapsed, excludes_path_parse=True, steps={})
        for selector, picks in z["orders"].items():
            paid = []
            for order in picks:
                seen = set()
                gains = []
                for j in order:
                    gain = {
                        i
                        for i, r in enumerate(s["train"])
                        if not same(r["values"][j][0], s["ref"]["values"][j][0])
                    }
                    gains.append(len(gain - seen))
                    seen |= gain
                paid.append(gains)
            out[m]["steps"][selector] = [sum(x) / len(x) for x in zip(*paid)]
    return out


if __name__ == "__main__":
    dump(O / "transfer.json", {f: measure(f) for f in F})
    print("training branch search replay matched all original pools")
