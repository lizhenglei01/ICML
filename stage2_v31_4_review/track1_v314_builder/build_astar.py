from build_four_state import *
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def rebuild(g, m, ref, e, *, inventory_only=False):
    w = Workbook()
    i = w.active
    i.title = "Inputs"
    s = w.create_sheet("Schedule")
    loc = {}
    inputs = {}
    rows = {}
    cols = collections.defaultdict(set)
    for k in m["closure"]:
        c = cell(g.w, k)
        cols[c.parent.title].add(c.column)
    # A horizontal array passed to a scalar function may intersect the formula column.
    if any(
        re.search(r"(?i)ABS\([^()]*:", str(cell(g.w, t).value)) for t in m["closure"]
    ):
        shared_columns = set().union(*cols.values())
        cols = {name: shared_columns for name in cols}
    for sheet in (i, s):
        sheet.freeze_panes = "B2"
        sheet.sheet_view.showGridLines = False
        sheet.column_dimensions["A"].width = 48
        sheet["A1"] = "Financial item / source"
        for j in range(1, max(map(len, cols.values())) + 1):
            sheet.cell(1, j + 1, "Column " + str(j))
            sheet.column_dimensions[get_column_letter(j + 1)].width = 17
        for c in sheet[1]:
            c.font = Font(color="FFFFFF", bold=True)
            c.fill = PatternFill("solid", fgColor="183552")

    def order(k):
        c = cell(g.w, k)
        return c.parent.title, c.row, c.column

    seen_groups = set()
    for k in sorted(m["closure"], key=order):
        name, r, j = order(k)
        c = cell(g.w, k)
        x = 2 + sorted(cols[name]).index(j)
        for sheet in [s, i] if num(c.value) else [s]:
            if (sheet.title, name) not in seen_groups:
                seen_groups.add((sheet.title, name))
                for header in g.w[name].iter_rows(max_row=min(12, g.w[name].max_row)):
                    years = [
                        a
                        for a in header
                        if a.column in cols[name]
                        and re.fullmatch(r"FY[0-9]{4}E?", str(a.value))
                    ]
                    if len(years) >= 3:
                        hr = sheet.max_row + 1
                        sheet.cell(hr, 1, name + " | Fiscal year")
                        for a0 in years:
                            sheet.cell(
                                hr, 2 + sorted(cols[name]).index(a0.column), a0.value
                            )
                        break
            label_col = max(
                (
                    a.column
                    for a in c.parent[r][: j - 1]
                    if a.data_type == "s"
                    and a.value
                    and str(a.value).strip() not in ("-", "X")
                ),
                default=0,
            )
            y = rows.setdefault((sheet.title, name, r, label_col), sheet.max_row + 1)
            sheet.cell(
                y,
                1,
                name
                + " | "
                + (
                    label(c)
                    if label(c) not in ("-", "(Days)", "(%)", "")
                    else next(
                        (
                            str(a.value)
                            for a in c.parent[r][: c.column - 1]
                            if a.data_type == "s"
                            and str(a.value).lower() not in ("x", "-")
                        ),
                        label(c) or str(r),
                    )
                ),
            )
            a = sheet.cell(y, x)
            a.number_format = c.number_format
            if sheet == i:
                a.value = c.value
                a.font = Font(color="1667B5")
                inputs[k] = key(a)
            else:
                loc[k] = key(a)

    def translate(k, f):
        if f is None:
            return None
        if f.startswith("=OFFSET("):
            driver, choices = g.extra[k]
            return (
                "=INDEX("
                + loc[choices[0]].split("!")[1]
                + ":"
                + loc[choices[-1]].split("!")[1]
                + ","
                + loc[driver[0]].split("!")[1]
                + ")"
            )
        tokens = Tokenizer(f).items
        for t in tokens:
            if t.subtype == "RANGE":
                rr = g.resolve(k.rsplit("!", 1)[0], t.value)
                dst = [loc[x].split("!")[1] for x in rr]
                # Keep copy/fill behavior for the published consensus block.
                if "$" in t.value:
                    raw = t.value.rsplit("!", 1)[-1].split(":")
                    for j, endpoint in enumerate(raw):
                        pos = 0 if j == 0 else -1
                        mapped = cell(w, loc[rr[pos]])
                        dst[pos] = (
                            ("$" if endpoint.startswith("$") else "")
                            + mapped.column_letter
                            + ("$" if re.search(r"\$[0-9]", endpoint) else "")
                            + str(mapped.row)
                        )
                t.value = dst[0] + (":" + dst[-1] if len(dst) > 1 else "")
                if refs("Schedule", t.value) != [loc[x] for x in rr]:
                    raise ValueError("range geometry")
        return "=" + "".join(t.value for t in tokens)

    for k, d in loc.items():
        cell(w, d).value = (
            "=" + inputs[k] if k in inputs else translate(k, cell(g.w, k).value)
        )
    b = patch(pack(w), {t: cell(g.w, k).value for k, t in inputs.items()}, blind=True)
    k = m["target"]
    a = dict(
        target=loc[k],
        scope=[loc[t] for t in m["scope"]],
        downstream=[loc[t] for t in m["downstream"]],
        probes=[{inputs[t]: v for t, v in p.items()} for p in m["probes"]],
        formula=cell(w, loc[k]).value,
        fault=translate(k, m["fault"]),
        operator=m["operator"],
        tier=m["tier"],
        kind=m["kind"],
        mapping=loc,
        inputs=inputs,
    )
    values = e.run([b] + [patch(b, p) for p in a["probes"]])
    pairs = []
    for v, u in zip(ref, values):
        pairs.append([v[k], u[loc[k]]])
        for t, d in loc.items():
            if not close(v.get(t), u.get(d)):
                raise ValueError("pair mismatch " + t + " " + str((v.get(t), u.get(d))))
    if inventory_only:
        # No challenge is issued for singleton formulas under a multi-period prompt.
        c = cell(w, a["target"])
        if any(
            same(peer, c)
            for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0))
            if (peer := c.parent._cells.get((c.row + dr, c.column + dc)))
        ):
            raise ValueError("copyable in rebuilt schedule")
        return dict(
            targets=pairs,
            checked=len(loc) * len(ref),
            target=a["target"],
            sha256=digest(b),
        )
    states = build(b, a, values, e)
    if any(not close(x[0], y[0]) for x, y in zip(a["witness"], m["witness"])):
        raise ValueError("fault mismatch")
    return dict(
        eligible=True,
        targets=pairs,
        checked=len(loc) * 5,
        inputs=len(inputs),
        scope=len(a["scope"]),
    ), (a, states)
