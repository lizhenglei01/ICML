from graph import *
from openpyxl.formula.translate import TranslatorError


def same(a, b):
    try:
        return (
            a.data_type == b.data_type == "f"
            and Translator(a.value, origin=a.coordinate).translate_formula(b.coordinate)
            == b.value
        )
    except (ValueError, IndexError, TranslatorError):
        return False


def audit(w, base):
    # Maximal runs in either direction. Do not split at the injected fault:
    # both states are checked against the same pre-injection membership.
    runs = []
    titles = set()
    for s in w:
        live = {
            (c.row, c.column): c
            for c in list(s._cells.values())
            if c.data_type == "f"
            and num(base.get(key(c)))
            and any(t.subtype == "RANGE" for t in Tokenizer(c.value).items)
        }
        for dr, dc in ((0, 1), (1, 0)):
            for (i, j), c in sorted(live.items()):
                prev = live.get((i - dr, j - dc))
                if prev and same(prev, c):
                    continue
                row = [c]
                while (
                    nxt := live.get((i + len(row) * dr, j + len(row) * dc))
                ) and same(c, nxt):
                    row.append(nxt)
                if len(row) >= 3:
                    runs.append([key(a) for a in row])
                    titles.update(label(a) for a in row if label(a))
    return dict(
        series=runs,
        titles=sorted(titles),
        in_scope_series_count=len(runs),
        in_scope_formula_cells=len(set(t for run in runs for t in run)),
        h_preexisting_violations=len(violations(w, runs)),
    )


def violations(w, runs):
    bad = set()
    for run in runs:
        items = [cell(w, t) for t in run]
        # With at most one changed cell, two of the first three agree.
        a, b, c = items[:3]
        pivot = a if same(a, b) or same(a, c) else b
        bad.update(key(t) for t in items if not same(pivot, t))
    return sorted(bad)


def inventory(g, base, drift, scope):
    buckets = collections.defaultdict(list)
    covered = {t for run in scope["series"] for t in run}
    for c in cells(g.w):
        if c.data_type != "f":
            continue
        k = key(c)
        if k in covered:
            reason = "consensus"
        elif any(
            same(a, c)
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if (a := c.parent._cells.get((c.row + dr, c.column + dc)))
        ):
            reason = "other_copyable"
        else:
            try:
                m = g.candidate(k, base, independent=True)
                g.closure([k] + m["downstream"])
                if set(g.closure([k]) + m["downstream"]) & drift.keys():
                    raise ValueError("core drift")
                # A singleton's original expression alone does not prove intent.
                reason = "static pass pending rule review"
            except (ValueError, KeyError, TypeError, ZeroDivisionError) as ex:
                reason = "unsupported AST" if k not in g.nodes else str(ex)
        buckets[reason].append(k)
    counts = {k: len(v) for k, v in buckets.items()}
    return dict(
        counts=counts,
        cells=dict(buckets),
        independent=sum(counts.values())
        - counts.get("consensus", 0)
        - counts.get("other_copyable", 0),
        rule_verified=None,
        paired=None,
    )
