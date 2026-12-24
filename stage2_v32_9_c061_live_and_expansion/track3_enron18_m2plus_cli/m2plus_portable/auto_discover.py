from build_astar import *
import random


def literal_tree(g, k):
    """Freeze arithmetic without rounding the live result through a cached value."""
    c = cell(g.w, k)
    if num(c.value):
        return "(" + str(c.value) + ")"
    tokens = Tokenizer(c.value).items
    for token in tokens:
        if token.subtype == "RANGE":
            r = g.resolve(c.parent.title, token.value)
            if len(r) != 1:
                raise ValueError("non-scalar freeze")
            token.value = literal_tree(g, r[0])
    result = "(" + "".join(t.value for t in tokens) + ")"
    if len(result) > 8100:
        raise ValueError("long freeze")
    return result


def assign(g, m, base):
    k = m["target"]
    c = cell(g.w, k)
    rs = g.nodes[k][1]
    if m["kind"] == "sum":
        r = rs[0]
        a, b = cell(g.w, r[0]), cell(g.w, r[-1])
        if a.row != b.row and a.column != b.column:
            raise ValueError("rectangular sum")
        for end in [0, -1]:
            if not num(base.get(r[end])) or not base[r[end]]:
                continue
            keep = r[1:] if end == 0 else r[:-1]
            prefix = (
                quote_sheetname(a.parent.title) + "!" if a.parent != c.parent else ""
            )
            m.update(
                operator="sum_range_truncation",
                fault="=SUM("
                + prefix
                + cell(g.w, keep[0]).coordinate
                + ":"
                + cell(g.w, keep[-1]).coordinate
                + ")",
                omitted=r[end],
            )
            return
        raise ValueError("zero endpoints")
    if all(cell(g.w, t).parent == c.parent for t in m["leaves"]):
        tokens = Tokenizer(c.value).items
        for token in tokens:
            if token.subtype != "RANGE":
                continue
            x = refs(c.parent.title, token.value)[0]
            a = cell(g.w, x)
            for dr, dc in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                if a.row + dr < 1 or a.column + dc < 1:
                    continue
                z = a.offset(dr, dc)
                y = key(z)
                if (
                    y not in m["closure"]
                    or y in m["downstream"] + [k]
                    or not num(base.get(y))
                    or close(base[y], base[x])
                ):
                    continue
                token.value = (
                    quote_sheetname(z.parent.title) + "!"
                    if a.parent != c.parent
                    else ""
                ) + z.coordinate
                m.update(
                    operator="wrong_period_or_neighbor_ref",
                    fault="=" + "".join(t.value for t in tokens),
                    shift=[x, y],
                )
                return
    try:
        expression = literal_tree(g, k)
    except ValueError:
        # A rounded constant is allowed only if all baseline outputs still match.
        expression = str(base[k])
    m.update(operator="freeze_const", fault="=" + expression)
