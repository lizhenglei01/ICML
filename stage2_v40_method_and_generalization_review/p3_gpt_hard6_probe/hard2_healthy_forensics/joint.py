from audit import *


def joint(i, g, sets):
    a, b, z, x, y = load(i, g)
    groups0 = list(groups(z, x, y).items())
    blobs = [a, b]
    for ids in sets:
        w = book(a)
        for j in ids:
            (s, n), cs = groups0[j - 1]
            for c in cs:
                w[s][c].value = y[s][c].value
        blobs.append(saved(w))
    results = recalc(blobs)
    base = vals(results[0])
    full = vals(results[1])
    l = []
    for ids, blob in zip(sets, results[2:]):
        v = vals(blob)
        dif = delta(base, v)
        l.append(
            dict(
                ids=[f"{i[:2]}-{j:02}" for j in ids],
                count=len(dif),
                matched=len(set(dif) - set(delta(v, full))),
                metrics={
                    s + "!" + c: v.get(s + "!" + c)
                    for s, cs in metrics(i).items()
                    for c in cs
                },
            )
        )
    (D / (i + ".joint")).write_text(json.dumps(l, default=str))


if __name__ == "__main__":
    p = pairs()
    joint("01_01", p["01_01"][2], [[14, 63], [3, 4], [3, 4, 52], [52, 14, 63]])
    joint(
        "04_01",
        p["04_01"][2],
        [
            [68, 78],
            [68, 70, 71, 73, 74],
            [22, 23, 24, 25, 26, 28, 29],
            [68, 70, 71, 73, 74, 77, 78, 79, 80],
        ],
    )
