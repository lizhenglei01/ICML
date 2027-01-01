"""Bounded symbolic screening. Only full workbook recalculation can accept a plan."""

from discover import *
import operator

ops = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "^": operator.pow,
    "=": operator.eq,
    "<>": operator.ne,
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}
prec = {
    x: i
    for i, g in enumerate(
        [["=", "<>", "<", ">", "<=", ">="], ["+", "-"], ["*", "/"], ["^"]], 1
    )
    for x in g
}


@lru_cache(50000)
def parse(f):
    t = [x for x in Tokenizer(f).items if x.type != "WHITE-SPACE"]
    i = 0

    def expr(level=0):
        nonlocal i
        a = t[i]
        i += 1
        if a.subtype == "OPEN":
            children = [expr()]
            while t[i].type == "SEP":
                i += 1
                children.append(expr())
            assert t[i].subtype == "CLOSE"
            i += 1
            node = (a.value.upper()[:-1], *children)
        elif a.type == "OPERATOR-PREFIX":
            node = ("sign" + a.value, expr(5))
        elif a.subtype == "RANGE":
            node = ("ref", a.value)
        elif a.subtype == "NUMBER":
            node = ("lit", float(a.value))
        elif a.subtype == "TEXT":
            node = ("lit", a.value[1:-1])
        elif a.subtype == "LOGICAL":
            node = ("lit", a.value == "TRUE")
        else:
            raise ValueError()
        while i < len(t):
            op = t[i].value
            if op == "%":
                i += 1
                node = ("/", node, ("lit", 100))
                continue
            if prec.get(op, -1) < level:
                break
            i += 1
            node = (op, node, expr(prec[op] + 1))
        return node

    tree = expr()
    assert i == len(t)
    return tree


def evaluate(tree, s, get, refs):
    op, *args = tree
    if op == "lit":
        return args[0]
    if op == "ref":
        keys = refs(s, args[0])
        if not keys:
            raise ValueError()
        return get(keys[0]) if len(keys) == 1 else [get(k) for k in keys]
    ev = lambda x: evaluate(x, s, get, refs)
    if op == "IF":
        return ev(args[1] if ev(args[0]) else args[2])
    if op == "IFERROR":
        try:
            return ev(args[0])
        except ZeroDivisionError:
            return ev(args[1])
    vals = list(map(ev, args))
    if op in ops:
        return ops[op](*vals)
    if op in ("", "sign+"):
        return vals[0]
    if op == "sign-":
        return -vals[0]
    if op == "ROUND":
        return round(vals[0], int(vals[1]))
    if op == "ABS":
        return abs(vals[0])
    if op == "SUMPRODUCT":
        return sum(math.prod(z) for z in zip(*vals))
    ns = [x for v in vals for x in (v if isinstance(v, list) else [v]) if num(x)]
    return {"MIN": min, "MAX": max, "SUM": sum, "AVERAGE": lambda x: sum(x) / len(x)}[
        op
    ](ns)


def factors(ts, s, touched, refs):
    # A parenthesized expression is one factor, including both delimiters.
    stack = []
    for i, t in enumerate(ts):
        if t.subtype == "OPEN":
            stack.append(i)
            continue
        if t.subtype == "CLOSE":
            l = stack.pop()
        elif t.subtype == "RANGE":
            l = i
        else:
            continue
        if not any(
            x.subtype == "RANGE" and touched.intersection(refs(s, x.value))
            for x in ts[l : i + 1]
        ):
            continue
        if i + 1 < len(ts) and ts[i + 1].value == "^":
            continue
        if l and ts[l - 1].value in ("*", "/"):
            a, b = l - 1, i + 1
        elif (
            i + 1 < len(ts)
            and ts[i + 1].value == "*"
            and (not l or ts[l - 1].value != "^")
        ):
            a, b = l, i + 2
        else:
            continue
        yield "multiply", "=" + "".join(x.value for x in ts[:a] + ts[b:])


def screen(p, bad, depth, dd, dep, F, refs, grid, trace, stats):
    d = p["key"]
    by = {q["key"]: q for q in dd}

    def mappings():
        yield [d]
        if len(bad) == 1:
            return
        sheet, addr = pos(d)
        for anchor in bad:
            if anchor not in trace(d, dep):
                continue
            try:
                keys = [
                    sheet
                    + "!"
                    + Translator("=" + addr, origin=pos(anchor)[1]).translate_formula(
                        pos(k)[1]
                    )[1:]
                    for k in bad
                ]
                if all(j in by and k in trace(j, dep) for k, j in zip(bad, keys)):
                    yield keys
                    return
            except Exception:
                continue

    for keys in mappings():
        affected = set().union(*(trace(j, dep) for j in keys))
        if not set(bad) <= affected:
            continue

        def calc(v, mut):
            @lru_cache(None)
            def get(k):
                if k in v:
                    return v[k]
                if k not in affected or k not in F:
                    return grid.get(k, 0)
                return evaluate(parse(mut.get(k, F[k])), pos(k)[0], get, refs)

            return [get(k) for k in bad]

        base = {j: by[j]["original"] for j in keys}

        def points():
            yield base
            for x in (0, 1):
                if x == 1 and abs(base[d]) > 2:
                    continue
                if all(x in by[j]["options"] or x == base[j] for j in keys):
                    yield dict.fromkeys(keys, x)
            for i in range(min(len(by[j]["options"]) for j in keys)):
                yield {j: by[j]["options"][i] for j in keys}

        equal = []
        weak = []
        strong = []
        seen = set()
        for v in points():
            if v[d] in seen:
                continue
            seen.add(v[d])
            try:
                g = calc(v, {})
                b = calc(v, bad)
                if v == base and any(
                    not math.isclose(x, grid[k], abs_tol=1e-7) for x, k in zip(g, bad)
                ):
                    raise ValueError()
                dif = [abs(x - y) for x, y in zip(g, b)]
                if max(dif) < 1e-8:
                    equal.append(v)
                    continue
                if min(dif) <= 1e-8:
                    continue
                rel = max(a / max(1e-9, abs(x)) for a, x in zip(dif, g))
                if rel >= 0.0001:
                    (weak if rel < 0.3 else strong).append((v, max(dif)))
            except Exception:
                if v == base:
                    stats["unsupported"] += 1
                    break
        else:
            if not equal:
                stats["no_U0"] += 1
                continue
            if not weak or not strong:
                stats["missing_tier"] += 1
                continue
            for u, a1 in sorted(weak, key=lambda z: -z[1]):
                for z, a2 in strong:
                    if a2 <= a1:
                        continue
                    for q, _ in weak + strong:
                        if q != u and q != z:
                            yield [equal[0], u, z, q]
                            return


def thresholds(w, dd, dep, ts, refs, grid):
    # Direct comparison roots and MIN/MAX sibling bounds, snapped to the input lattice.
    for p in dd:
        d = p["key"]
        v = p["original"]
        q = p["step"]
        s, addr = pos(d)
        bounds = set()
        for k in dep[d]:
            t = ts[k]
            if not any(
                x.value.upper() in ("MIN(", "MAX(", "IF(", "<", ">", "<=", ">=")
                for x in t
            ):
                continue
            for x in t:
                if x.subtype == "NUMBER":
                    bounds.add(float(x.value))
                elif x.subtype == "RANGE":
                    rr = refs(pos(k)[0], x.value)
                    if len(rr) == 1 and num(grid.get(rr[0])):
                        bounds.add(grid[rr[0]])
        for b in sorted(bounds):
            if abs(b - v) > max(abs(v), q * 3):
                continue
            for off in (0, -1, 1, -2, 2):
                x = round(v + (round((b - v) / q) + off) * q, 8)
                if x == v or x in p["options"] or (v > 2 and x < 0.1 * v):
                    continue
                if perturb(w[s], w[s][addr], p["label"], {d: x}):
                    p["options"].append(x)
