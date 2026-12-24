from pathlib import Path
import sys, re, json

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
D = OUT.parents[1]
TRACK = D / "v32_1_remediation/trackC_registry_and_builder"
sys.path[:0] = list(
    map(str, [D / "v31_3_frozen_dev24", D / "v32_wave1/taskB_builder_ablation", TRACK])
)
import auto_discover as ad, build_astar, check_xml, evaluate_ablation_v32 as judge
from auto_discover import cell, key, label, read, patch, Graph, cells, num, Tokenizer


def read(b):
    # Accept only A* aliases to integer selectors in the dedicated Inputs sheet.
    # The normal package, active-content and volatility checks still run.
    import engine

    old = engine.bounded_offset

    def bounded(c):
        try:
            return old(c)
        except ValueError as exc:
            if str(exc) != "nonconstant OFFSET" or c.parent.title != "Schedule":
                raise
            m = re.fullmatch(
                r"=OFFSET\(([A-Z]+[0-9]+),\$([A-Z]+)\$([0-9]+),0\)", c.value
            )
            alias = c.parent[m[2] + m[3]]
            link = re.fullmatch(r"=Inputs!([A-Z]+[0-9]+)", str(alias.value))
            if not link or m[1] != c.coordinate:
                raise
            driver = c.parent.parent["Inputs"][link[1]]
            if type(driver.value) != int or not 1 <= driver.value <= 1000:
                raise
            return driver, c.offset(row=driver.value)

    try:
        engine.bounded_offset = bounded
        return ad.read(b)
    finally:
        engine.bounded_offset = old


def independent(c):
    for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        p = c.parent._cells.get((c.row + dr, c.column + dc))
        if p and p.data_type == "f":
            f = ad.Translator(p.value, origin=p.coordinate).translate_formula(
                c.coordinate
            )
            if re.sub(r"\s", "", f).upper() == re.sub(r"\s", "", c.value).upper():
                return False
    return True


def classify(c):
    f = c.value.upper().replace(" ", "")
    ref = r"\$?[A-Z]{1,3}\$?\d+"
    if "!" in f:
        return "cross_sheet"
    if re.fullmatch(
        r"=SUM\(" + ref + ":" + ref + r"(?:," + ref + "(?::" + ref + r")?)*\)", f
    ):
        return "sum"
    if re.fullmatch("=" + ref + "(?:[+-]" + ref + ")+", f):
        return "identity"
    if re.fullmatch(
        r"=(?:" + ref + r"|\(" + ref + "-" + ref + r"\))/" + ref + "(?:-1)?", f
    ):
        return "ratio"
    raise ValueError("outside grammar")


def visible(c):
    s = c.parent
    if (
        s.sheet_state != "visible"
        or s.row_dimensions[c.row].hidden
        or any(
            d.hidden and (d.min or 0) <= c.column <= (d.max or 0)
            for d in s.column_dimensions.values()
        )
    ):
        raise ValueError("hidden")
    if not label(c) or not re.search(r"[^\W\d_]", label(c)):
        raise ValueError("missing business label")
    return label(c)


def candidates(w, g, base, reject):
    d, r = judge.links(w)
    pool = []
    for c in cells(w):
        if c.data_type != "f":
            continue
        k = key(c)
        try:
            if not independent(c):
                raise ValueError("adjacent translation")
            kind = classify(c)
            if not r.get(k):
                raise ValueError("terminal")
            if not num(base.get(k)) or not base[k]:
                raise ValueError("zero or nonnumeric")
            visible(c)
            if not d[k]:
                raise ValueError("no inputs")
            for t in d[k]:
                visible(cell(w, t))
            if kind == "cross_sheet" and not any(
                cell(w, t).parent != c.parent for t in d[k]
            ):
                raise ValueError("not cross-sheet")
            probes = [{t: x} for t, x in judge.drivers(w, d, k)]
            if len(probes) != 4:
                raise ValueError("two drivers unavailable")
            ds = judge.reach(r, k)
            cl = g.closure([k] + ds)
            if not any(num(base.get(t)) and base[t] for t in ds):
                raise ValueError("no nonzero downstream")
            pool.append(
                dict(
                    target=k,
                    scope=[k],
                    closure=cl,
                    downstream=ds,
                    probes=probes,
                    formula=c.value,
                    kind=kind,
                    tier="standard_tier",
                    operator="reverse_sign",
                    fault="=-(" + c.value[1:] + ")",
                )
            )
        except Exception as ex:
            reject[k] = str(ex) or type(ex).__name__
    return sorted(pool, key=lambda m: (len(m["closure"]), m["target"]))


class Engine:
    def __init__(self):
        self.cache = {}

    def run(self, bs, fresh=False):
        todo = {ad.digest(b): b for b in bs if fresh or ad.digest(b) not in self.cache}
        if todo:
            data, log = judge.batch(todo)
            if log["errors"] or log["exit"]:
                raise ValueError(str(log)[:300])
            self.cache.update(data)
        return [self.cache[ad.digest(b)] for b in bs]


def states(h, m):
    k = m["target"]
    u = patch(h, {k: m["fault"]}, blind=True)
    return dict(H=h, U=u, K=u, C=patch(h, {k: None}, blind=True))


def rebuild(g, m, h, e):
    ref = e.run(
        [h] + [patch(h, p, blind=True) for p in m["probes"]] + [states(h, m)["U"]]
    )[:-1]
    k = m["target"]
    if any(ad.close(x[k], ref[0][k]) for x in ref[1:]):
        raise ValueError("inactive independent driver")

    def capture(b, a, v, engine):
        blobs = states(b, a)
        a["witness"] = [[x[a["target"]]] for x in engine.run([blobs["U"]])]
        return blobs

    old = build_astar.build
    b = capture(h, m, ref, e)
    try:
        build_astar.build = capture
        _, (a, star) = build_astar.rebuild(g, m, ref, e)
    finally:
        build_astar.build = old
    # Preserve self-anchored OFFSET where the rebuilt layout retains every
    # option. The independent referee maps operands by position, so replacing
    # OFFSET with INDEX would lose the self-reference and alter the arity.
    fixes = {}
    deps, _ = judge.links(g.w)
    for x, y in a["mapping"].items():
        source = cell(g.w, x)
        if (
            m["tier"] != "standard_tier"
            or source.data_type != "f"
            or not source.value.startswith("=OFFSET(")
        ):
            continue
        driver, options = g.extra[x]
        from openpyxl.utils.cell import coordinate_to_tuple, absolute_coordinate

        row, col = coordinate_to_tuple(y.rsplit("!", 1)[1])
        if (
            deps[x] != [x, driver[0]]
            or not source.value.endswith(",0)")
            or any(
                coordinate_to_tuple(a["mapping"][opt].rsplit("!", 1)[1])
                != (row + i, col)
                for i, opt in enumerate(options, 1)
            )
        ):
            raise ValueError("OFFSET geometry")
        fixes[y] = (
            "=OFFSET("
            + y.split("!")[1]
            + ","
            + absolute_coordinate(a["mapping"][driver[0]].split("!")[1])
            + ",0)"
        )
    if fixes:
        if a["target"] in fixes:
            raise ValueError("dynamic target")
        probes = [
            patch(patch(star["H"], p, blind=True), fixes, blind=True)
            for p in a["probes"]
        ]
        star = {z: patch(blob, fixes, blind=True) for z, blob in star.items()}
        values = e.run([star["H"]] + probes)
        for left, right in zip(ref, values):
            if any(
                not ad.close(left.get(x), right.get(y)) for x, y in a["mapping"].items()
            ):
                raise ValueError("OFFSET closure mismatch")
        a["preserved_offset_count"] = len(fixes)
    if m["tier"] == "standard_tier" and not independent(
        cell(read(star["H"]), a["target"])
    ):
        raise ValueError("adjacent translation A*")
    return b, a, star


def descriptor(c):
    s = c.parent
    name = visible(c)
    labels = [
        a
        for a in s._cells.values()
        if a.data_type == "s" and isinstance(a.value, str) and a.value.strip() == name
    ]
    labels.sort(key=lambda a: (a.row, a.column))
    anchor = max(
        (a for a in labels if a.row == c.row and a.column < c.column),
        key=lambda a: a.column,
    )
    if s.column_dimensions[anchor.column_letter].hidden:
        raise ValueError("hidden label")
    return [s.title, name, labels.index(anchor) + 1, c.column - anchor.column]


def locate(w, desc):
    sheet, name, n, gap = desc
    labels = sorted(
        (
            a
            for a in w[sheet]._cells.values()
            if a.data_type == "s"
            and isinstance(a.value, str)
            and a.value.strip() == name
        ),
        key=lambda a: (a.row, a.column),
    )
    return labels[n - 1].offset(column=gap)


def rule(w, k):
    c = cell(w, k)
    terms = []
    for t in Tokenizer(c.value).items:
        if t.subtype == "RANGE":
            rr = ad.refs(c.parent.title, t.value)
            terms.append([descriptor(cell(w, x)) for x in rr])
        elif t.value.strip():
            terms.append(t.value)
    return dict(output=descriptor(c), terms=terms)


def violations(w, policy):
    c = locate(w, policy["output"])
    actual = []
    if c.data_type != "f":
        return [key(c)]
    for t in Tokenizer(c.value).items:
        if t.subtype == "RANGE":
            actual.append(ad.refs(c.parent.title, t.value))
        elif t.value.strip():
            actual.append(t.value.upper())
    expected = [
        [key(locate(w, d)) for d in t] if isinstance(t, list) else t.upper()
        for t in policy["terms"]
    ]
    return [] if actual == expected else [key(c)]


def policy_prompt(p):
    def desc(d):
        return f"“{d[1]}” (occurrence {d[2]} in {d[0]}, {d[3]} columns to its right)"

    words = {
        "+": "plus",
        "-": "minus",
        "/": "divided by",
        "*": "times",
        "SUM(": "total of (",
        ",": "and",
    }
    return (
        "Count exact trimmed text occurrences in row-major order. Audit "
        + desc(p["output"])
        + ". The reporting policy requires this ordered calculation with live references, preserving the indicated groups and signs: "
        + " ".join(
            (
                " through ".join(map(desc, [t[0], t[-1]] if len(t) > 1 else t))
                if isinstance(t, list)
                else words.get(t, t)
            )
            for t in p["terms"]
        )
        + ". Use inclusive contiguous ranges for “through”. No other metric is in scope."
    )


def standard_check(blobs):
    h, u = map(read, [blobs["H"], blobs["U"]])
    (k,) = judge.diff(h, read(blobs["C"]))
    p = rule(h, k)
    alt = rule(u, k)
    if (
        violations(h, p)
        or violations(u, p) != [k]
        or violations(u, alt)
        or violations(h, alt) != [k]
    ):
        raise ValueError("policy counterexample failed")
    return dict(
        policy=p,
        alternative=alt,
        without_policy=["preserve", "repair"],
        origin="automatic discovery + public policy supplement",
    )


def xml(b):
    sig = check_xml.signatures(b)
    if any(x[-1] != "absent" for x in sig.values()) or check_xml.guess(b) != None:
        raise ValueError("XML leakage")
    return sig


def certify(path, b, star, m):
    for prefix, group in [("", b), ("A", star)]:
        if xml(group["H"]) != xml(group["U"]):
            raise ValueError("XML mismatch")
        for n, blob in group.items():
            xml(blob)
            (path / (prefix + n + ".xlsx")).write_bytes(blob)
    evidence = {}
    if m["tier"] == "standard_tier":
        for group in (b, star):
            if judge.blind_hits(read(group["H"])):
                raise ValueError("preexisting consensus interruption")
        evidence = {
            layout: standard_check(group)
            for layout, group in [("B", b), ("Astar", star)]
        }
    s = judge.score(path)
    if (
        not s.get("stable")
        or not s.get("witness")
        or s.get("errors")
        or "checks" not in s
    ):
        raise ValueError(s.get("error", "unstable/inactive/errors"))
    for z in "HU":
        if len(s["checks"][z]) != 5 or not all(x[2] <= 1e-10 for x in s["checks"][z]):
            raise ValueError("scenario mismatch")
    if not all(judge.clean(t) for t in [s, s["astar"]]):
        raise ValueError("structure")
    if evidence and any(
        t["preexisting"] or set(t["violations"]) - {t["target"]}
        for t in (s, s["astar"])
    ):
        raise ValueError("additional interruption")
    if not evidence and not s["joint"]:
        raise ValueError("consensus rejection")
    return s, evidence
