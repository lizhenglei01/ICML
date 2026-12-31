"""Uniform end truncation of translated one-dimensional SUM blocks."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import json, re, math, os, csv, subprocess, sys, warnings
import calc_io as io
from openpyxl.utils import get_column_letter as col, coordinate_to_tuple as rc
from openpyxl.formula.translate import Translator

D = Path(__file__).resolve().parent
LOCK = D.parent / "p217_multidomain_corpus_wave2" / "holdout_lock.json"
REF = r"\$?[A-Z]{1,3}\$?[1-9]\d*"
SPAN = re.compile(r"(?<!\w)SUM\s*\(\s*(" + REF + r")\s*:\s*(" + REF + r")\s*\)", re.I)
TOTAL = re.compile(
    r"\b(?:sub[ -]?total|grand total|total|sum|totals?|somme)\b|合计|总计|小计", re.I
)
INSTRUCTION = re.compile(
    r"\b(?:include[sd]?|including|must sum|through the last|all items|sum of all)\b|必须计入|包含末项|全部计入",
    re.I,
)
HISTORY = re.compile(
    r"\b(?:history|historical|actuals?|realized|audited|recorded|observed|measured|export|posted|prior|baseline|opening|base year|\d{4}A)\b|实绩|历史|已发生|期初|基期",
    re.I,
)
UNSAFE = re.compile(
    r"\b(?:date|day|serial|month|year|index|code|id|switch|toggle|flag|enabled|headcount|people|price|salary|fixed|base|principal|inventory|balance|stock|revenue|capital|rate|cost per|sequence|unit cost|count)\b|日期|序号|开关|人数|单价|底数|收入|库存|余额",
    re.I,
)
OPTION = re.compile(
    r"\b(?:optional|discretionary|contingency|extra|misc(?:ellaneous)?|bonus|overtime|promotion|other requests|variable expense|donations?)\b|可选|额外|临时|机动|促销",
    re.I,
)
PLAN = re.compile(
    r"\b(?:plan(?:ned)?|forecast|budget|scenario|projected|estimate|assumptions?)\b|预测|计划|预算|假设",
    re.I,
)


def key(c):
    return c.parent.title + "!" + c.coordinate


def point(r, c):
    return col(c) + str(r)


def coords(a):
    return rc(a.replace("$", "").upper())


def trim(a, vertical):
    r, c = coords(a)
    return (
        ("$" if a.startswith("$") else "")
        + col(c - int(not vertical))
        + ("$" if "$" in a[1:] else "")
        + str(r - int(vertical))
    )


@dataclass(frozen=True)
class Term:
    sheet: str
    at: str
    start: str
    end: str
    full: str

    @property
    def target(self):
        return self.sheet + "!" + self.at

    @property
    def omitted(self):
        return self.sheet + "!" + self.end.replace("$", "").upper()

    @property
    def vertical(self):
        return coords(self.start)[1] == coords(self.end)[1]

    @property
    def length(self):
        return 1 + sum(b - a for a, b in zip(coords(self.start), coords(self.end)))

    @property
    def shape(self):
        return tuple(
            v - u
            for p in (self.start, self.end)
            for u, v in zip(rc(self.at), coords(p))
        )

    @property
    def mutant(self):
        return "=SUM(" + self.start + ":" + trim(self.end, self.vertical) + ")"

    @property
    def equivalent(self):
        return self.mutant[:-1] + "," + self.end + ")"

    def members(self, w):
        r, c = coords(self.start)
        return [
            w[self.sheet].cell(r + i * self.vertical, c + i * (not self.vertical))
            for i in range(self.length)
        ]


def parse(c):
    m = SPAN.fullmatch(str(c.value)[1:]) if c.data_type == "f" else None
    if not m:
        return
    a, b = coords(m[1]), coords(m[2])
    if sum(x == y for x, y in zip(a, b)) == 1 and all(x <= y for x, y in zip(a, b)):
        return Term(c.parent.title, c.coordinate, m[1], m[2], c.value)


def blocks(w):
    for s in w:
        terms = {
            t.at: t
            for c in list(s._cells.values())
            if (t := parse(c)) and t.length >= 3
        }
        seen = set()
        for a in sorted(terms, key=rc):
            if a in seen:
                continue
            t = terms[a]
            g = [t]
            r, c = rc(a)
            while True:
                r += int(not t.vertical)
                c += int(t.vertical)
                q = terms.get(point(r, c))
                if (
                    not q
                    or q.shape != t.shape
                    or Translator(t.full, origin=a).translate_formula(q.at).upper()
                    != q.full.upper()
                ):
                    break
                g.append(q)
                seen.add(q.at)
            if len(g) >= 2:
                yield g


def formula_gate(w, g, edits):
    keys = {t.target for t in g}
    uniform = len(g) > 1 and any(b == g for b in blocks(w)) and set(edits) == keys
    pure = edits == {t.target: t.mutant for t in g}
    leaks = defaultdict(set)
    t = g[0]
    row, colnum = rc(t.at)
    visual = set()
    for u in g:
        c = io.get(w, u.target)
        if (
            c.font.bold
            or getattr(c.border.top, "style", None)
            or getattr(c.border.left, "style", None)
        ):
            visual.add("emphasized_total")
        if (
            c.parent.row_dimensions[c.row].hidden
            or c.parent.column_dimensions[c.column_letter].hidden
        ):
            visual.add("hidden_summary")
        if c.row > 1 and c.column > 1:
            visual.add("header_and_total_alignment")
    for s in w:
        for c in list(s._cells.values()):
            if key(c) in keys and not c.comment:
                continue
            if getattr(c, "comment", None) and (
                INSTRUCTION.search(c.comment.text) or SPAN.search(c.comment.text)
            ):
                leaks["explicit_note"].add(key(c))
            if c.value is None or key(c) in keys:
                continue
            if c.data_type == "s":
                if INSTRUCTION.search(c.value) or SPAN.search(c.value):
                    leaks["explicit_note"].add(key(c))
                continue
            if c.data_type != "f":
                continue
            f = str(c.value).upper().replace("$", "")
            cross = s.title != t.sheet
            for match in re.finditer(r"(" + REF + r")\s*:\s*(" + REF + r")", f):
                a, b = match.groups()
                start, end = coords(a), coords(b)
                z = Term(s.title, c.coordinate, a, b, f)
                same_source = not cross or t.sheet.upper() + "!" in f.replace("'", "")
                aligned = c.row == row if t.vertical else c.column == colnum
                axis = 0 if t.vertical else 1
                full_span = any(
                    (start, end) == (coords(u.start), coords(u.end)) for u in g
                )
                agg = bool(
                    re.search(
                        r"\b(?:SUM|SUBTOTAL|AGGREGATE|SUMIF[S]?|SUMPRODUCT)\s*\(", f
                    )
                )
                if agg and (z.shape == t.shape or (full_span and same_source)):
                    leaks["related_sheet" if cross else "translated_or_duplicate"].add(
                        key(c)
                    )
                elif (
                    agg
                    and aligned
                    and start[axis] == coords(t.start)[axis]
                    and end[axis] == coords(t.end)[axis]
                ):
                    leaks["parallel_range"].add(key(c))
                elif (
                    agg
                    and same_source
                    and any(
                        start[0] <= coords(u.end)[0] <= end[0]
                        and start[1] <= coords(u.end)[1] <= end[1]
                        and start[axis] <= coords(u.start)[axis]
                        for u in g
                    )
                ):
                    leaks["covering_total"].add(key(c))
            if "+" in f or "SUM(" in f:
                refs = set(re.findall(r"(?<![A-Z0-9_])([A-Z]{1,3}\d+)(?![A-Z0-9_])", f))
                if (not cross or t.sheet.upper() + "!" in f.replace("'", "")) and any(
                    u.end.replace("$", "").upper() in refs
                    and u.start.replace("$", "").upper() in refs
                    for u in g
                ):
                    leaks["explicit_endpoints"].add(key(c))
    return dict(
        uniform=uniform,
        pure=pure,
        no_residual_constants_or_parentheses=pure,
        no_template=not leaks,
        hard_leaks={k: sorted(v) for k, v in leaks.items()},
        visual_risks=sorted(visual),
        passed=uniform and pure and not leaks,
    )


def literal(c, grid):
    v = grid.get(key(c), c.value)
    return v.strip() if isinstance(v, str) and not v.startswith("=") else ""


def lane(w, g, grid):
    t = g[0]
    s = w[t.sheet]
    r, c = rc(t.at)
    for i in range((c if t.vertical else r) - 1, 0, -1):
        sample = lambda at: s.cell(at, i) if t.vertical else s.cell(i, at)
        text = literal(sample(r if t.vertical else c), grid)
        if TOTAL.search(text):
            labels = [
                literal(sample(a.row if t.vertical else a.column), grid)
                for a in t.members(w)
            ]
            if all(labels):
                return text, labels
            if not any(labels):
                continue
    return "", []


def unit(c, label):
    f = c.number_format.lower() + " " + label.lower()
    return set(
        re.findall(
            r"%|[$€¥£]|\b(?:usd|eur|kg|kwh|mwh|hours?|units?|tons?|days?|liters?|meters?|people|pieces?|lbs?)\b|公斤|千瓦时|小时|人数|件数",
            f,
        )
    )


def inclusion(w, g, grid):
    total, labels = lane(w, g, grid)
    reasons = set()
    if not total:
        reasons.add("missing_total_or_member_lane")
    if labels and any(
        re.search(
            r"\b(?:rate|price|ratio|percent|average|opening|balance|margin)\b|单价|比率|余额",
            l,
            re.I,
        )
        for l in labels
    ):
        reasons.add("non_additive_label")
    if (
        not labels
        or len(set(labels)) < len(labels)
        or any(
            not re.search(r"[^\W\d_]", l)
            or TOTAL.search(l)
            or re.search(r"^(?:notes?|blank|n/a|other section|header)$", l, re.I)
            for l in labels
        )
    ):
        reasons.add("ambiguous_members")
    for t in g:
        end = coords(t.end)
        r, c = rc(t.at)
        if end != (r - int(t.vertical), c - int(not t.vertical)):
            reasons.add("not_adjacent")
        cells = t.members(w)
        if any(not io.numeric(grid.get(key(x))) or x.is_date for x in cells):
            reasons.add("non_numeric_or_gap")
        if any(
            x.parent.row_dimensions[x.row].hidden
            or x.parent.column_dimensions[col(x.column)].hidden
            for x in cells
        ):
            reasons.add("hidden_member")
        if labels:
            units = [unit(x, label) for x, label in zip(cells, labels)]
            if len(set.union(*units)) > 1 or len({x.number_format for x in cells}) != 1:
                reasons.add("unit_mismatch")
            if any(
                x.style_id != cells[-1].style_id
                or (
                    x.parent.row_dimensions[x.row].outlineLevel
                    if t.vertical
                    else x.parent.column_dimensions[col(x.column)].outlineLevel
                )
                != (
                    cells[-1].parent.row_dimensions[cells[-1].row].outlineLevel
                    if t.vertical
                    else cells[-1]
                    .parent.column_dimensions[col(cells[-1].column)]
                    .outlineLevel
                )
                for x in cells
            ):
                reasons.add("section_change")
            if getattr(
                cells[-1].border.top if t.vertical else cells[-1].border.left,
                "style",
                None,
            ):
                reasons.add("separator_before_last")
    return dict(
        passed=not reasons,
        reasons=sorted(reasons),
        total_semantics=bool(total),
        member_labels=len(labels),
        expected=g[0].length,
    )


def context(c):
    return " ".join(
        [c.parent.title]
        + [
            x.value
            for x in c.parent._cells.values()
            if x.data_type == "s"
            and x.value
            and (
                (x.column < c.column and x.row == c.row)
                or (x.row < c.row and x.column == c.column)
                or x.row <= min(3, c.row - 1)
                and x.column == 1
            )
        ]
    )


def driver(w, c):
    # Restrict the upstream proof to a literal or a chain of exact single-cell links.
    seen = set()
    while c.data_type == "f":
        if HISTORY.search(context(c)) or UNSAFE.search(context(c)):
            return
        m = re.fullmatch(
            r"=(?:(?:'([^']+)'|([\w ]+))!)?(" + REF + r")", str(c.value), re.I
        )
        if not m or key(c) in seen:
            return
        seen.add(key(c))
        s = m[1] or m[2] or c.parent.title
        if s not in w.sheetnames:
            return
        c = w[s][m[3].replace("$", "")]
    if not io.numeric(c.value) or c.is_date or c.value < 0 or "%" in c.number_format:
        return
    s = c.parent
    if s.protection.sheet and c.protection.locked:
        return
    if any(c.coordinate in dv for dv in s.data_validations.dataValidation):
        return
    labels = context(c)
    business = " ".join(
        x.value
        for x in s._cells.values()
        if x.data_type == "s"
        and x.value
        and (
            (x.column < c.column and x.row == c.row)
            or (x.row < c.row and x.column == c.column)
        )
    )
    if not OPTION.search(business):
        return
    if (
        re.search(r"\b(?:19|20)\d{2}\s*(?:actual|A)\b", labels, re.I)
        or HISTORY.search(labels)
        or UNSAFE.search(labels)
        or not PLAN.search(labels)
        or not OPTION.search(labels)
    ):
        return
    return key(c)


def zero_plan(w, g, grid):
    omitted = {t.omitted: grid.get(t.omitted) for t in g}
    edits = {}
    reasons = set()
    choices = []
    for t in g:
        v = omitted[t.omitted]
        if not io.numeric(v):
            reasons.add("missing_or_nonnumeric")
            continue
        k = driver(w, io.get(w, t.omitted))
        if k:
            choices.append((t, k))
        if v != 0:
            if not k:
                reasons.add("unproven_zero_driver")
            else:
                edits[k] = 0
    if len(edits) > 2:
        reasons.add("too_many_edits")
    if not choices:
        reasons.add("no_legal_expose_driver")
    native = all(v == 0 for v in omitted.values())
    result = dict(
        passed=not reasons,
        reasons=sorted(reasons),
        omitted_default=omitted,
        v0_source=(
            "default_native_zero"
            if native
            else "counterfactual_zero" if not reasons else "unavailable"
        ),
        driver_count=0 if reasons else len(edits),
        absolute_edit=0 if reasons else sum(abs(grid[k]) for k in edits),
    )
    if reasons:
        return result, None
    t, k = choices[0]
    scale = abs(grid[t.target] - grid[t.omitted])
    if not scale:
        scale = max([abs(grid[a.target] - grid[a.omitted]) for a in g] + [1])
    steps = [max(1, round(scale * q)) for q in (0.01, 0.2, 0.4)]
    if not (
        0 < steps[0] <= 0.05 * scale
        and steps[0] < steps[1] < steps[2]
        and steps[1] >= 0.1 * scale
    ):
        result.update(passed=False, reasons=["no_feasible_ladder"])
        return result, None
    result.update(expose_driver=k, scale=scale)
    return result, [{**edits, k: v} for v in [0] + steps]


def safe(grid, baseline):
    return all(
        not io.numeric(v)
        or v >= 0
        or (io.numeric(baseline.get(k)) and baseline[k] == v)
        for k, v in grid.items()
    )


def diff(a, b, exact=False):
    return [
        k
        for k in a.keys() | b.keys()
        if a.get(k) != b.get(k)
        and (
            exact
            or not (
                io.numeric(a.get(k))
                and io.numeric(b.get(k))
                and math.isclose(a[k], b[k], rel_tol=1e-12, abs_tol=1e-9)
            )
        )
    ]


def digest(grid):
    return io.sha(json.dumps(grid, sort_keys=True, allow_nan=False).encode())


def pid(calc):
    for p in Path("/proc").glob("[0-9]*/comm"):
        try:
            if (
                p.read_text().strip() == "soffice.bin"
                and os.getsid(int(p.parent.name)) == calc.p.pid
            ):
                return int(p.parent.name)
        except OSError:
            pass
    raise RuntimeError("Calc PID not observed")


def grid_record(f, g, ts):
    changes = diff(f, g, True)
    return dict(
        F=digest(f),
        G=digest(g),
        changed=len(changes),
        cells=len(f),
        target_delta=[f[t.target] - g[t.target] for t in ts],
        omitted=[f.get(t.omitted) for t in ts],
    )


def overfit(t, values):
    return (
        "=IF(OR("
        + ",".join(t.end + "=" + str(v) for v in values)
        + "),"
        + t.full[1:]
        + ","
        + t.mutant[1:]
        + ")"
    )


def replay(clean, boxes, g, vectors, base, scale, folder):
    # May depend on public vectors only. Driver links are identities.
    gold = {t.target: t.full for t in g}
    bad = {t.target: t.mutant for t in g}
    eq = {t.target: t.equivalent for t in g}
    w = io.book(clean)
    memo = {}
    for t in g:
        link = driver(w, io.get(w, t.omitted))
        memo[t.target] = overfit(t, [v.get(link, 0) for v in vectors[:3]])
    files = {}
    for name, v in zip(io.VERS, vectors):
        f = io.patch(clean, v)
        m = io.patch(f, bad)
        files[name] = dict(
            gold=f,
            input=m,
            original=io.patch(m, gold),
            equivalent=io.patch(m, eq),
            memorizer=io.patch(m, memo),
        )
    runs = []
    for _ in range(2):
        evidence = {}
        with io.Calc() as calc:
            for name in reversed(io.VERS):
                grids = {k: calc.grid(b, boxes) for k, b in files[name].items()}
                f = grids["gold"]
                m = grids["input"]
                if not all(
                    safe(grids[k], base)
                    for k in ("gold", "input", "original", "equivalent", "memorizer")
                ):
                    raise ValueError("negative_balance")
                r = grid_record(f, m, g)
                if not all(
                    io.numeric(v) and math.isclose(d, v, abs_tol=1e-9)
                    for d, v in zip(r["target_delta"], r["omitted"])
                ):
                    raise ValueError("delta_identity")
                for k in ("original", "equivalent", "memorizer"):
                    r[k] = dict(grid=digest(grids[k]), changed=len(diff(f, grids[k])))
                    if (r[k]["changed"] == 0) != (
                        k != "memorizer" or name != io.VERS[-1]
                    ):
                        raise ValueError("repair_check")
                evidence[name] = r
            runs.append(dict(bridge=calc.p.pid, calc=pid(calc), probes=evidence))
    assert runs[0]["probes"] == runs[1]["probes"] and runs[0]["calc"] != runs[1]["calc"]
    zero, low, mid, high = [
        max(map(abs, evidence[name]["target_delta"])) for name in io.VERS
    ]
    if not (
        evidence[io.VERS[0]]["changed"] == 0
        and zero == 0
        and 0 < low <= 0.05 * scale
        and low < mid < high
        and mid >= 0.1 * scale
    ):
        raise ValueError("ladder")
    for name, variants in files.items():
        for k, b in variants.items():
            assert not io.privacy(b)
            out = (
                folder
                / ("public" if k == "input" and name != io.VERS[-1] else "private")
                / name
            )
            out.mkdir(parents=True, exist_ok=True)
            (out / (k + ".xlsx")).write_bytes(b)
    return dict(
        runs=runs,
        vectors=vectors,
        scale=scale,
        repairs=dict(original=gold, equivalent=eq, memorizer=memo),
    )


def inspect_book(raw, folder):
    w = io.book(raw)
    clean = io.sanitize(raw)
    boxes = io.dims(w)
    assert not io.contacts(w) and not io.privacy(clean)
    groups = list(blocks(w))
    rows = []
    passes = []
    for g in groups:
        edits = {t.target: t.mutant for t in g}
        rows.append(
            dict(
                targets=list(edits),
                F={t.target: t.full for t in g},
                G=edits,
                terms=[t.omitted for t in g],
                phi_hide="all omitted == 0",
                phi_expose="any omitted != 0",
                formula_stealth=formula_gate(w, g, edits),
                default_runs=[],
            )
        )
    for _ in range(2):
        with io.Calc() as calc:
            base = calc.grid(clean, boxes)
            assert not diff(base, calc.grid(raw, boxes), True)
            proc = pid(calc)
            for g, r in zip(groups, rows):
                try:
                    v = grid_record(base, calc.grid(io.patch(clean, r["G"]), boxes), g)
                except ValueError:
                    v = dict(error="formula_error")
                r["default_runs"].append(dict(calc=proc, grid=v))
    for idx, (g, r) in enumerate(zip(groups, rows)):
        a, b = r["default_runs"]
        assert a["grid"] == b["grid"] and a["calc"] != b["calc"]
        r["inclusion"] = inclusion(w, g, base)
        r["zero_observed"] = all(base.get(t.omitted) == 0 for t in g)
        r["zero"], vectors = zero_plan(w, g, base)
        r["value_stealth"] = dict(
            default_exact=a["grid"].get("changed") == 0, v0_exact=None
        )
        c = r["formula_stealth"]
        status = (
            "Reject_HardLeak"
            if c["hard_leaks"]
            else (
                "Reject_C"
                if not c["passed"]
                else (
                    "Reject_B"
                    if not r["inclusion"]["passed"]
                    else "Reject_A" if not r["zero"]["passed"] else "eligible"
                )
            )
        )
        if r["zero"]["v0_source"] == "default_native_zero":
            r["value_stealth"]["v0_exact"] = r["value_stealth"]["default_exact"]
        if status == "eligible":
            try:
                pack = replay(
                    clean,
                    boxes,
                    g,
                    vectors,
                    base,
                    r["zero"]["scale"],
                    folder / str(idx),
                )
            except ValueError as e:
                status = "Reject_dynamic"
                r["failure"] = str(e).split(" ")[0]
            else:
                status = "qualified"
                r["value_stealth"]["v0_exact"] = True
                passes.append(dict(block=idx, **pack))
        r["status"] = status
    return dict(boxes=boxes, blocks=rows, packages=passes)


def run(inputs):
    from flip_tests import control

    meta = json.loads((D / "precommit.json").read_text())
    assert io.sha(LOCK.read_bytes()) == meta["lock_before"]
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    with (D / "run_start.json").open("x") as f:
        json.dump(
            dict(
                precommit=io.sha((D / "precommit.json").read_bytes()),
                engine=io.sha(Path(__file__).read_bytes()),
                new_calls=0,
                version=version,
                utc=io.datetime.datetime.now(io.datetime.timezone.utc).isoformat(),
            ),
            f,
        )
    results = {}
    qualified = []
    ledger = []
    for item in meta["inputs"]:
        raw = (inputs / item["sha256"]).read_bytes()
        assert io.sha(raw) == item["sha256"]
        i = item["id"]
        data = inspect_book(raw, D / "packages" / i)
        results[i] = data
        for p in data["packages"]:
            qualified.append(dict(id=i, block=p["block"]))
        rows = data["blocks"]
        ledger.append(
            dict(
                id=i,
                pool=item["pool"],
                sha256=item["sha256"],
                blocks=len(rows),
                cells=sum(len(b["targets"]) for b in rows),
                default_exact=sum(b["value_stealth"]["default_exact"] for b in rows),
                A=sum(b["zero"]["passed"] for b in rows),
                B=sum(b["inclusion"]["passed"] for b in rows),
                C=sum(b["formula_stealth"]["passed"] for b in rows),
                hard_leaks=sum(bool(b["formula_stealth"]["hard_leaks"]) for b in rows),
                qualified=len(data["packages"]),
                new_calls=0,
            )
        )
        print(ledger[-1], flush=True)
    with (D / "pilot5_ledger.csv").open("x") as f:
        out = csv.DictWriter(f, fieldnames=ledger[0])
        out.writeheader()
        out.writerows(ledger)
    io.save(D / "qualified_packages.json", qualified)
    io.save(
        D / "replay.json",
        dict(
            real=results,
            control=control(D / "control"),
            new_calls=0,
            lock_after=io.sha(LOCK.read_bytes()),
        ),
    )


if __name__ == "__main__":
    warnings.simplefilter("ignore", UserWarning)
    run(Path(sys.argv[1]))
