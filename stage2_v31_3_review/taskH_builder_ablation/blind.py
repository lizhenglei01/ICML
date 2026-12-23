"""Scan both axes. A gap is bracketed by two translating live formulas."""

from graph import label
from series_audit import same, key, num, Tokenizer, cell


def gaps(w, base):
    hits = set()
    for s in w:
        live = {
            ij: c
            for ij, c in s._cells.items()
            if c.data_type == "f"
            and num(base.get(key(c)))
            and any(t.subtype == "RANGE" for t in Tokenizer(c.value).items)
        }
        for (i, j), a in live.items():
            for dr, dc in [(0, 1), (1, 0)]:
                b = live.get((i + 2 * dr, j + 2 * dc))
                m = s._cells.get((i + dr, j + dc))
                if b and m and num(base.get(key(m))) and same(a, b) and not same(a, m):
                    if (
                        dr
                        and len({label(a), label(m), label(b)}) > 1
                        and not any(
                            x and same(a, x)
                            for x in [live.get((i - 1, j)), live.get((i + 3, j))]
                        )
                    ):
                        continue
                    hits.add(key(m))
    return sorted(hits)
