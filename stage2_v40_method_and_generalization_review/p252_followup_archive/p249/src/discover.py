from base import *
from decimal import Decimal
from functools import lru_cache
from openpyxl.utils import quote_sheetname


def num(v):
    return type(v) in (int, float) and math.isfinite(v)


def index(w, F):
    names = {n.lower(): d.attr_text for n, d in w.defined_names.items()}
    sheets = {s.title.lower(): s for s in w}
    dims = {s.title: (s.max_row, s.max_column) for s in w}

    tables = {t.name.lower(): (ws, t) for ws in w for t in ws.tables.values()}

    @lru_cache(None)
    def refs(s, t, row=None):
        if "[" in t:
            tab, _, spec = t.partition("[")
            pair = tables.get(tab.lower())
            if not pair:
                return ()
            sheet, table = pair
            x, y, u, v = range_boundaries(table.ref)
            y += int(table.headerRowCount or 0)
            v -= int(table.totalsRowCount or 0)
            if "@" in spec or "#This Row" in spec:
                if row is None or not y <= row <= v:
                    return ()
                y = v = row
            elif "#" in spec and "#Data" not in spec:
                return ()
            columns = [z.name.lower() for z in table.tableColumns]
            selected = [
                x + columns.index(n.lower().strip("@"))
                for n in re.findall(r"\[([^\[\]]+)\]", t)
                if n.lower().strip("@") in columns
            ]
            if not selected:
                return ()
            return tuple(
                sheet.title + "!" + col(j) + str(r)
                for j in range(min(selected), max(selected) + 1)
                for r in range(y, v + 1)
            )
        t = names.get(t.lower(), t).replace("$", "")
        if "!" in t:
            s, t = t.rsplit("!", 1)
            s = s.strip("'").replace("''", "'")
        if s.lower() not in sheets:
            return ()
        ws = sheets[s.lower()]
        try:
            x, y, u, v = range_boundaries(t.upper())
            x = x or 1
            y = y or 1
            u = min(u or dims[ws.title][1], dims[ws.title][1])
            v = min(v or dims[ws.title][0], dims[ws.title][0])
            return (
                tuple(
                    ws.title + "!" + col(j) + str(i)
                    for i, j in ws._cells
                    if y <= i <= v and x <= j <= u
                )
                if (u - x + 1) * (v - y + 1) > 5000
                else tuple(
                    ws.title + "!" + col(j) + str(i)
                    for i in range(y, v + 1)
                    for j in range(x, u + 1)
                )
            )
        except Exception:
            return ()

    dep = collections.defaultdict(list)
    tokens = {}
    miss = 0
    for k, f in F.items():
        if not isinstance(f, str):
            continue
        try:
            ts = Tokenizer(f).items
        except Exception:
            miss += 1
            continue
        tokens[k] = ts
        for t in ts:
            if t.subtype == "RANGE":
                rr = refs(
                    pos(k)[0], t.value, rc(pos(k)[1])[0] if "[" in t.value else None
                )
                miss += not rr
                for d in rr:
                    dep[d].append(k)
    return dep, tokens, refs, miss


def perturb(s, c, label, joint=None):
    v = c.value
    fmt = c.number_format.split(";")[0]
    pct = "%" in re.sub(r'"[^"]*"|\\.', "", fmt)
    decimals = len((re.search(r"\.([0#]+)", fmt) or [None, ""])[1])
    frac = max(0, -Decimal(str(v)).normalize().as_tuple().exponent)
    whole = not pct and not frac and not decimals
    q = 10 ** -min(6, max(frac, decimals + 2 * pct))
    if (
        re.search(
            r"\b(qty|quantity|headcount|units|employees|people|workers|days|months)\b",
            label,
            re.I,
        )
        and not frac
        and not pct
    ):
        whole = True
        q = 1
    checks = []
    # Preserve a monotone scenario ladder. Interior points cannot overtake neighbors.
    if re.search(r"scenario price|sensitivity|capacity", label, re.I):
        for h in (-1, 1):
            adj = getattr(s._cells.get((c.row + h, c.column)), "value", None)
            if joint is None and num(adj) and adj != v:
                checks.append(lambda x, b=adj: (x - b) * (v - b) > 0)

    audit = []
    for dv in s.data_validations.dataValidation:
        if c.coordinate not in dv or not dv.type:
            continue
        audit.append([dv.type, dv.operator, dv.formula1, dv.formula2])
        if dv.type == "list":
            if not dv.formula1.startswith('"'):
                return
            vals = list(map(float, dv.formula1.strip('"').split(",")))
            checks.append(lambda x, L=vals: x in L)
            continue
        if dv.type not in ("whole", "decimal"):
            return
        if dv.type == "whole":
            whole = True
            q = 1
        l = float(dv.formula1)
        h = float(dv.formula2 or 0)
        op = dv.operator or "between"
        checks.append(
            lambda x, l=l, h=h, o=op: dict(
                between=l <= x <= h,
                notBetween=not l <= x <= h,
                equal=x == l,
                notEqual=x != l,
                greaterThan=x > l,
                lessThan=x < l,
                greaterThanOrEqual=x >= l,
                lessThanOrEqual=x <= l,
            )[o]
        )

    zeroable = bool(
        re.search(
            r"\b(share|discount|contingency|allowance|overtime|growth|optional|rebate|tax|diverted|diversion|donation|savings|capex|interest expense|concession|vacancy|reimbursements|synergies|repayment|benefits|overhead)\b",
            label,
            re.I,
        )
    )
    if re.search(r"\b(uptime|efficiency|share)\b", label, re.I) and v <= 1:
        checks.append(lambda x: 0 <= x <= 1)
    if re.search("shift hours", label, re.I):
        checks.append(lambda x: 4 <= x <= 12)
    if re.search("days per week", label, re.I):
        checks.append(lambda x: 1 <= x <= 7)

    def legal(x):
        return (
            num(x)
            and (x >= 1 if "penalty" in label.lower() and v >= 1 else True)
            and (x * v > 0 or v == 0 or zeroable and x == 0)
            and ("%" not in fmt or pct or 0 <= x <= 100)
            and (not whole or x == int(x))
            and not 1900 <= x <= 2100
            and (0 <= x <= 1 if pct else x >= 0 if v >= 0 else x < 0)
            and all(test(x) for test in checks)
        )

    if joint is not None:
        x = joint[s.title + "!" + c.coordinate]
        if re.search(r"scenario price|sensitivity|capacity", label, re.I):
            for h in (-1, 1):
                orig = getattr(s._cells.get((c.row + h, c.column)), "value", None)
                other = joint.get(s.title + "!" + col(c.column) + str(c.row + h), orig)
                if num(orig) and orig != v and (x - other) * (v - orig) <= 0:
                    return False
        return (
            legal(x)
            and abs(round((x - v) / q) * q - (x - v)) < 1e-7
            and abs(x - v) <= max(abs(v), 3 * q)
            if x not in [v]
            else legal(v)
        )
    if not legal(v):
        return
    scale = (
        abs(v)
        or (60 if re.search(r"\bhours?\b", label, re.I) else 0)
        or (0.1 if pct else 10 * q)
    )
    vals = []
    for m in [
        0.1,
        -0.1,
        0.2,
        -0.2,
        0.5,
        -0.5,
        0.6,
        -0.4,
        0.3,
        -0.3,
        0.05,
        -0.05,
        0.4,
        -0.6,
        1,
        -0.25,
    ]:
        x = round(v + round(m * scale / q) * q, 8)
        if x != v and legal(x) and x not in vals:
            vals.append(x)
    for n in [1, -1, 2, -2, 3, -3]:
        x = round(v + n * q, 8)
        if abs(x - v) <= max(3 * q, scale) and x != v and legal(x) and x not in vals:
            vals.append(x)
    # Use explicit, inclusive share bounds even when baseline multiples miss them.
    if pct and re.search(r"\bshare\b", label, re.I):
        for kind, op, low, high in audit:
            if kind == "decimal" and op in (None, "between"):
                for x in (float(low), float(high)):
                    if (
                        legal(x)
                        and x != v
                        and x not in vals
                        and abs(round(x / q) * q - x) < 1e-9
                    ):
                        vals.append(x)
    for x in [
        *([1] if 0.5 <= v <= 2 else []),
        *[
            round(round(v * m / q) * q, 8)
            for m in (
                0.01,
                0.03,
                0.05,
                0.15,
                0.25,
                0.35,
                0.45,
                0.55,
                0.65,
                0.75,
                0.85,
                0.95,
            )
            if zeroable
        ],
    ]:
        if (
            x != v
            and abs(x - v) <= max(abs(v), 3 * q)
            and legal(x)
            and x not in vals
            and abs(round((x - v) / q) * q - (x - v)) < 1e-7
        ):
            vals.append(x)
    if v and legal(0) and 0 not in vals:
        vals.insert(0, 0)
    if len(vals) >= 3:
        return dict(step=q, dv=audit, fmt=fmt, options=vals)


HISTORY = re.compile(
    r"(?<!\d)(?:19|20)\d\d\s*A\b|\b(?:actuals?|historical|filings?|reported|unaudited|(?:months?|years?) ended)\b|实际|历史|已披露|已报告",
    re.I,
)
REPORT = re.compile(
    r"\b(?:original filing|unaudited|(?:months?|years?) ended)\b|历史报表", re.I
)


def safety(s):
    """Independent of graph membership. Include unreferenced counterparts."""
    from bisect import bisect_left

    blocked = collections.defaultdict(set)
    headers = {}
    labels = {}
    occupied_rows = collections.defaultdict(list)
    occupied_cols = collections.defaultdict(list)
    names = collections.defaultdict(list)
    lines = collections.defaultdict(list)

    def mark(c, reason):
        blocked[s.title + "!" + c.coordinate].add(reason)

    end = s.max_column
    for (r, j), c in s._cells.items():
        if c.value is not None and str(c.value).strip():
            occupied_rows[r].append(j)
            occupied_cols[j].append(r)
        if c.data_type == "s" and c.value:
            label = " ".join(str(c.value).casefold().replace("_", " ").split()).strip(
                " :："
            )
            labels[r, j] = label
            if HISTORY.search(label) and (len(label) <= 72 or REPORT.search(label)):
                lo, hi = j, j
                for area in s.merged_cells.ranges:
                    if (area.min_row, area.min_col) == (r, j):
                        hi = area.max_col
                if r <= 14 and REPORT.search(label):
                    lo, hi = 1, end
                for colnum in range(lo, hi + 1):
                    headers[colnum] = min(r, headers.get(colnum, r))
    for axis in (occupied_rows, occupied_cols):
        for indices in axis.values():
            indices.sort()

    def preceding(indices, index):
        i = bisect_left(indices, index)
        return indices[i - 1] if i else 0

    for (r, j), c in s._cells.items():
        if not num(c.value):
            continue
        if headers.get(j, r) < r:
            mark(c, "history_column")
        for name in {
            labels.get((r, preceding(occupied_rows[r], j))),
            labels.get((preceding(occupied_cols[j], r), j)),
        }:
            if name:
                names[name, c.value].append(c)
        if 0 <= c.value <= 1:
            lines["row", r].append((j, c))
            lines["col", j].append((r, c))
    for group in names.values():
        if len(group) > 1:
            for c in group:
                mark(c, "duplicate_input")
    for line in lines.values():
        # Monotone prefix sums. Mark union of contiguous unit-sum ranges.
        last = -1
        for i, c in sorted(line):
            if i != last + 1:
                prefix = [0.0]
                cells = []
                covered = 0
                evidence = -1
            last = i
            if 0 < c.value < 1 or "%" in c.number_format:
                evidence = len(cells)
            cells.append(c)
            prefix.append(prefix[-1] + c.value)
            start = bisect_left(prefix, prefix[-1] - 1 - 1e-6 - 1e-12)
            if (
                start <= min(evidence, len(cells) - 2)
                and abs(prefix[-1] - prefix[start] - 1) <= 1e-6 + 1e-12
            ):
                for member in cells[max(covered, start) :]:
                    mark(member, "share_group")
                covered = len(cells)
    return {k: sorted(v) for k, v in blocked.items()}


def discover(w, F):
    dep, ts, refs, miss = index(w, F)
    counts = collections.Counter()
    drivers = []
    notes = " ".join(
        str(c.value) for ws in w for c in ws._cells.values() if c.data_type == "s"
    )
    static = bool(
        re.search(
            r"total in words.{0,150}(by hand|rebuild)|in words.{0,50}manual",
            notes,
            re.I,
        )
    )
    static |= bool(
        re.search(
            r"example row check|standard deviation of [0-9].{0,80}costs us|costs us .{0,10}[0-9].{0,60}we sell",
            notes,
            re.I,
        )
    )
    linked_plan = bool(re.search(r"required by the control plan", notes, re.I))
    for s in w:
        blocked = safety(s)
        dates = set()
        texts = {}
        density = collections.Counter()
        for (r, j), c in s._cells.items():
            if getattr(c, "is_date", False):
                dates.add(r)
            if c.data_type == "s" and c.value:
                texts[r, j] = str(c.value)[:96]
            if num(c.value):
                density[j] += 1
        for (r, j), c in s._cells.items():
            if not num(c.value):
                continue
            d = s.title + "!" + c.coordinate
            v = c.value
            counts["numeric"] += 1
            if d not in dep:
                counts["no_edge"] += 1
                continue
            if (
                r == 1
                or c.is_date
                or r in dates
                or 1900 <= v <= 2100
                or s.sheet_state != "visible"
                or s.row_dimensions.get(r)
                and s.row_dimensions[r].hidden
            ):
                counts["date_header_hidden"] += 1
                continue
            if d in blocked:
                counts.update(blocked[d])
                continue
            left = next(
                (texts[r, z] for z in range(j - 1, 0, -1) if (r, z) in texts), ""
            )
            top = next(
                (
                    texts[z, j]
                    for z in range(r - 1, max(0, r - 80), -1)
                    if (z, j) in texts
                ),
                "",
            )
            label = " | ".join([s.title, left, top]).replace("_", " ")
            fan = len(set(dep[d]))
            isolated = (
                density[j] <= 3
                and fan >= 2
                and bool(
                    re.search(
                        r"per[ _]unit|rate|threshold|tolerance", left + " " + top, re.I
                    )
                )
            )
            if isolated and re.match(r"cleaned.data", s.title, re.I):
                label = (left + " " + top).replace("_", " ")
            area = next(
                (
                    texts[z, k]
                    for z in range(r - 1, max(0, r - 7), -1)
                    for k in range(1, j + 1)
                    if (z, k) in texts
                    and re.fullmatch(
                        r"(?:model )?(?:assumptions|inputs|parameters|settings|scenario inputs)[: ]*",
                        texts[z, k],
                        re.I,
                    )
                ),
                "",
            )
            if area:
                label += " | " + area
            if (
                re.search(
                    r"done today|done till yesterday|daily progress report",
                    " ".join(texts.get((z, 1), "") for z in range(1, 5)),
                    re.I,
                )
                or static
                or re.search(r"\bbenchmarks?\b", s.title, re.I)
                or linked_plan
                and re.search(r"assumed Cp|PFMEA", label, re.I)
            ):
                counts["static_link"] += 1
                continue
            if not (left or top) or re.search(
                r"\b(actuals?|movements?|purchases|sales|batch number|seed|attendance|historical|histor(y|ic)|transactions?|date|timestamp|year|id|serial|invoice|code|record|raw|ledger|sales data|orders?|payments?|log|data|master|audit|payroll|import|source|baseline actual|observed|paid|rank|sku|index)\b|\b(?:19|20)\d\d\b",
                label,
                re.I,
            ):
                counts["context"] += 1
                continue
            if any(
                all(
                    getattr(s._cells.get((r + h * dr, j + h * dc)), "value", None)
                    == v + h
                    for h in span
                )
                for dr, dc in [(1, 0), (0, 1)]
                for span in [(-1, 1), (-2, -1), (1, 2)]
            ):
                counts["sequence"] += 1
                continue
            explicit = bool(
                re.search(
                    r"input|assum|scenario|editable|change|parameter|forecast|projected|planning|budget|estimate|what.if|calculator|adjust|penalty",
                    label,
                    re.I,
                )
            )
            cue = bool(
                re.search(
                    r"\b(cost|rate|fee|price|quantity|qty|growth|target|allowance|capacity|contingency|margin|hours?|tax|gst|discount|factor|multiplier|load|limit|threshold|demand|tariff|duration|efficiency|unit price)\b",
                    label,
                    re.I,
                )
            )
            reused = fan >= 2 and bool(
                re.search(
                    r"\b(time/unit|min batch time|standard deviation|tolerance|operators|shift hours|efficiency|uptime|days per week|cost per unit|coefficients?|coeff|weight|ratio|buffer|speed|yield|markup|scale|minimum|maximum)\b",
                    label,
                    re.I,
                )
            )
            if (
                re.search(
                    r"probability|risk register|inventory|\bP\d+ Q\d+\b", label, re.I
                )
                or density[j] > 45
                and not (explicit or reused)
                or not (explicit or cue or reused or isolated)
            ):
                counts["weak_or_repeated"] += 1
                continue
            try:
                p = perturb(s, c, label)
            except Exception:
                p = None
            if not p:
                counts["bounds_step"] += 1
                continue
            score = (
                5 * bool(re.search(r"your scenario", label, re.I))
                + 6 * explicit
                + 3 * cue
                + 2 * bool(c.fill.patternType)
                + 4 * bool(p["dv"])
                + 3 * (not c.protection.locked)
                + 2 * (density[j] < 10)
                + int("%" in c.number_format)
            )
            drivers.append(
                dict(
                    key=d,
                    label=label,
                    original=v,
                    score=score,
                    fanout=fan,
                    signal=(
                        "section"
                        if area
                        else (
                            "isolated"
                            if isolated
                            else (
                                "shared"
                                if reused
                                else "explicit" if explicit else "semantic"
                            )
                        )
                    ),
                    **p
                )
            )
    return (
        sorted(drivers, key=lambda p: -p["score"]),
        dict(counts, eligible=len(drivers), unresolved=miss),
        dep,
        ts,
        refs,
    )


def scan(i):
    _, _, w, _, F = prepare(xs[i])
    drivers, c, *_ = discover(w, F)
    return i, c, drivers[:4]


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        for i, c, dd in pool.map(scan, xs):
            print(
                i,
                c["eligible"],
                [(p["key"], p["label"], p["original"]) for p in dd],
                flush=True,
            )
