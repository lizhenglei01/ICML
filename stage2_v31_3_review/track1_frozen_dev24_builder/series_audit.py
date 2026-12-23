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


def row_heading(c):
    return tuple(
        x.value.strip()
        for x in c.parent[c.row][: c.column - 1]
        if x.data_type in ("s", "inlineStr")
        and isinstance(x.value, str)
        and x.value.strip()
    )


def audit(w, base=None):
    runs = []
    for sheet in w:
        live = {
            (c.row, c.column): c
            for c in list(sheet._cells.values())
            if c.data_type == "f" or num(c.value)
        }
        for dr, dc in ((0, 1), (1, 0)):
            for r, col in sorted(live):
                if (r - dr, col - dc) in live:
                    continue
                line = []
                while (r, col) in live:
                    c = live[r, col]
                    if dr and line and row_heading(line[-1]) != row_heading(c):
                        if len(line) >= 3:
                            runs.append(line)
                        line = []
                    line.append(c)
                    r += dr
                    col += dc
                if len(line) >= 3:
                    runs.append(line)
    series = [list(map(key, line)) for line in runs]
    return dict(
        series=series,
        in_scope_series_count=len(series),
        in_scope_formula_cells=len(
            {key(x) for line in runs for x in line if x.data_type == "f"}
        ),
        h_preexisting_violations=violations(w, series),
    )


def interior(m, scope):
    group = m["scope"]
    return m["target"] in group[1:-1] and any(
        set(group) <= set(run) for run in scope["series"]
    )


def zero_placeholder(c, pivot):
    if not num(c.value) or c.value != 0:
        return False
    try:
        expected = Translator(pivot.value, origin=pivot.coordinate).translate_formula(
            c.coordinate
        )
        (origin,) = refs(c.parent.title, expected[1:])
        return cell(c.parent.parent, origin).value == "."
    except (ValueError, KeyError, TranslatorError):
        return False


def violations(w, runs):
    bad = set()
    for run in runs:
        part = [cell(w, t) for t in run]
        seen = set()
        for i, pivot in enumerate(part):
            if i in seen or pivot.data_type != "f":
                continue
            idx = [k for k, x in enumerate(part) if same(pivot, x)]
            seen.update(idx)
            if len(idx) < 2:
                continue
            for j in range(idx[0] + 1, idx[-1]):
                c = part[j]
                if j in idx or same(c, part[j - 1]) or same(c, part[j + 1]):
                    continue
                if not zero_placeholder(c, pivot):
                    bad.add(key(c))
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
