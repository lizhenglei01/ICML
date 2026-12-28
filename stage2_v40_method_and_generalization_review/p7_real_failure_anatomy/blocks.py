# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from anatomy_analyzer import *


def probe(p):
    f, v, _ = read(p.read_bytes())
    u, d = graph(f, 32)
    checks = {(s, coordinate_to_tuple(a)[0]) for s, a in check(v)}
    result = []
    seen = set()
    for k, x in f.items():
        if not re.fullmatch(
            r"=[+-]?\$?[A-Z]{1,3}\$?\d+(?:[+-]\$?[A-Z]{1,3}\$?\d+){2,}", x
        ):
            continue
        s, a = k
        r, c = coordinate_to_tuple(a)
        if not d[k] or (s, r) in seen:
            continue
        ks = [(s, col(j) + str(r)) for j in range(c, c + 5)]
        if not all(
            b in f and num(v.get(b)) and d[b] and signature(b, f[b]) == signature(k, x)
            for b in ks
        ):
            continue
        deps, _ = reach(d, ks)
        if deps.intersection(ks) or any(
            (sh, coordinate_to_tuple(ad)[0]) in checks for sh, ad in deps
        ):
            continue
        refs = [
            [
                v.get((s, m.replace("$", "")))
                for m in re.findall(r"\$?[A-Z]{1,3}\$?\d+", f[b])
            ]
            for b in ks
        ]
        if not all(num(t) for row in refs for t in row):
            continue
        options = []
        for i, vals in enumerate(zip(*refs)):
            if any(abs(x) > 1e-7 for x in vals):
                options.append(
                    (next(j for j, x in enumerate(vals) if abs(x) > 1e-7), i + 1)
                )
        if not options:
            continue
        mask, term = max(options)
        result.append(
            dict(
                sheet=s,
                start=a,
                end=ks[-1][1],
                formula=x,
                term=term,
                zero_prefix=mask,
                fanout=len(deps),
                check_rows=len(checks),
            )
        )
        seen.add((s, r))
    return sorted(result, key=lambda x: (-x["zero_prefix"], -x["fanout"]))[:4]


def witness(p, z):
    b = p.read_bytes()
    f, v, _ = read(b)
    s = z["sheet"]
    r, c = coordinate_to_tuple(z["start"])
    edits = {}
    for j in range(c, c + 5):
        k = s, col(j) + str(r)
        terms = re.findall(r"[+-]?\$?[A-Z]{1,3}\$?\d+", f[k])
        terms.pop(z["term"] - 1)
        edits[k] = "=" + "".join(terms)
    raw = calc([patch(b), patch(b, edits)])
    base, alt = map(lo_values, raw)
    diff = {
        k
        for k, x in base.items()
        if num(x) and num(alt.get(k)) and abs(alt[k] - x) > 1e-7
    }
    checks = {(s, coordinate_to_tuple(a)[0]) for s, a in check(v)}
    return dict(
        delta=[alt[k] - base[k] for k in edits],
        downstream_changed=len(diff - edits.keys()),
        changed_checks=sum(
            (k[0], coordinate_to_tuple(k[1])[0]) in checks and base.get(k) != alt.get(k)
            for k in f
        ),
        errors=sum(t == "e" for t, x in raw[1].values()),
    )
