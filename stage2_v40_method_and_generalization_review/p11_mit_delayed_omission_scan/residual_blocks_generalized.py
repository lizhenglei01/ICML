import re, itertools
from collections import defaultdict
from openpyxl.utils.cell import coordinate_to_tuple as rc, get_column_letter as col
from residual_blocks import equal, number

addr = r"\$?[A-Za-z]{1,3}\$?[1-9]\d*"
ref = rf"(?:(?:'(?:[^']|'')+'|[\w.]+)!)?{addr}"
arg = rf"{ref}(?::{addr})?"
term = re.compile(rf"([+-]?)(SUM\({arg}(?:,{arg})*\)|{ref})", re.I)
cell = re.compile(addr)


def resolve(s, a):
    if "!" in a:
        s, a = a.rsplit("!", 1)
        s = s.strip("'").replace("''", "'")
    return s, a.replace("$", "").upper()


def parts(s, f, c, v):
    pos = 0
    terms = []
    sig = []
    while pos < len(f):
        m = term.match(f, pos)
        if not m or (pos and not m[1]):
            return
        pos = m.end()
        a = m[2]
        summed = a.upper().startswith("SUM(")
        q = 0
        shape = []
        for item in a[4:-1].split(",") if summed else [a]:
            first, _, last = item.partition(":")
            sh, k = resolve(s, first)
            r1, c1 = rc(k)
            r2, c2 = rc(last.replace("$", "").upper()) if last else (r1, c1)
            if r2 < r1 or c2 < c1 or (r2 - r1 + 1) * (c2 - c1 + 1) > 10000:
                return
            shape.append(
                (
                    sh,
                    tuple(
                        (
                            (
                                z
                                if z.startswith("$")
                                else rc(z.replace("$", "").upper())[1] - c
                            ),
                            re.search(r"\$?\d+$", z)[0],
                        )
                        for z in [first.split("!")[-1], last]
                        if z
                    ),
                )
            )
            for r in range(r1, r2 + 1):
                for j in range(c1, c2 + 1):
                    x = v.get((sh, col(j) + str(r)))
                    if not number(x):
                        if summed:
                            continue
                        return
                    q += x
        terms.append((m[0], -q if m[1] == "-" else q))
        sig.append((m[1], summed, tuple(shape)))
    if len(terms) >= 2:
        return tuple(sig), terms


def candidates(fs, v, min_columns=4):
    groups = defaultdict(list)
    for (s, k), f in fs.items():
        if not ("+" in f or "-" in f) or not number(v.get((s, k))):
            continue
        r, c = rc(k)
        p = parts(s, f[1:].strip(), c, v)
        if p and equal(sum(t[1] for t in p[1]), v[s, k]):
            groups[s, r, p[0]].append((c, k, p[1]))
    for (s, r, sig), g in groups.items():
        for _, it in itertools.groupby(enumerate(sorted(g)), lambda t: t[1][0] - t[0]):
            a = [x for j, x in it]
            if len(a) < min_columns:
                continue
            for i in range(len(sig)):
                d = [-ts[i][1] for c, k, ts in a]
                lag = next((j for j, x in enumerate(d) if not equal(x, 0)), 0)
                if not lag or any(
                    equal(x, 0) or equal(v[s, k], v[s, k] + x)
                    for x, (_, k, _) in zip(d[lag:], a[lag:])
                ):
                    continue
                edits = {
                    k: "="
                    + "".join(t[0] for j, t in enumerate(ts) if i != j).lstrip("+")
                    for c, k, ts in a
                }
                yield dict(
                    sheet=s,
                    row=r,
                    lag=lag,
                    delta=d,
                    edits=edits,
                    removed=a[0][2][i][0],
                    original=fs[s, a[0][1]],
                )
