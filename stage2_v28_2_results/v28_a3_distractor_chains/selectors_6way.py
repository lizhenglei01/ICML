"""Scalar A1 subset used by the suite. No label, oracle or filename access."""

import re, random

A1 = r"(?:(?:'[^']+'|[A-Za-z_]\w*)!)?\$?[A-Z]{1,3}\$?\d+"
REF = re.compile(r"(?<![\w.])(" + A1 + r")(?![\w.(])")
BOUND = re.compile(
    r"(?:(MIN|MAX)\(\s*(" + A1 + r")\s*,|(" + A1 + r")\s*([<>]=?))\s*(-?\d+(?:\.\d+)?)"
)


def refs(f):
    return [x.replace("$", "") for x in REF.findall(f)]


def bounds(f):
    return [
        (
            (a or b).replace("$", ""),
            float(n),
            -1 if op == "MAX" or cmp.startswith("<") else 1,
        )
        for op, a, b, cmp, n in BOUND.findall(f)
    ]


def qualify(sh, r):
    return r.replace("'", "") if "!" in r else sh + "!" + r


def walk(wb, target):
    seen = set()

    def visit(node):
        if node in seen:
            return
        seen.add(node)
        sh, c = node.split("!")
        f = wb[sh][c].value
        yield sh, c, f
        if isinstance(f, str) and f.startswith("="):
            for r in refs(f):
                yield from visit(qualify(sh, r))

    return list(visit(target))


def trace(wb, target):
    return [
        c for sh, c, f in walk(wb, target) if sh == "Inputs" and type(f) in (float, int)
    ]


def scan(wb):
    direct = []
    thresholds = []
    for ws in wb:
        for row in ws:
            for c in row:
                if c.data_type != "f":
                    continue
                direct.extend(r[7:] for r in refs(c.value) if r.startswith("Inputs!"))
                thresholds.extend(n + d for _, n, d in bounds(c.value))
    return list(dict.fromkeys(direct)), thresholds


def select(wb, target, k, method, seed=None):
    pool = [c.coordinate for c in wb["Inputs"]["B"] if type(c.value) in (int, float)]
    hints = {}
    if method in ("M2", "M3"):
        order = trace(wb, target)
        if method == "M3":
            for sh, _, f in walk(wb, target):
                if not isinstance(f, str):
                    continue
                for ref, n, d in bounds(f):
                    for x in trace(wb, qualify(sh, ref)):
                        hints.setdefault(x, n + d)
            order.sort(key=lambda x: x not in hints)
    else:
        direct, thresholds = scan(wb)
        if method in ("M0", "M1"):
            order = random.Random(seed).sample(pool, len(pool))
        else:
            assert method in ("M4_doc", "M5_doc", "M4_rand", "M5_rand")
            order = [x for x in direct if x in pool]
            if method.endswith("_rand"):
                order = random.Random(seed).sample(order, len(order))
        if method.startswith(("M1", "M5")) and thresholds:
            hints = dict.fromkeys(pool, thresholds[0])
    order = list(dict.fromkeys(order + pool))
    out = []
    for j, x in enumerate(order[:k]):
        v = wb["Inputs"][x].value
        t = hints.get(x, v + (-10 if j % 2 else 10))
        if t == v:
            t += 10
        out.append(dict(cell=x, old=v, to=t))
    assert len(out) == k
    return out
