"""Checks are computed from the pinned original workbook, never from an edited target."""

from native import *
from candidates import CASES
from openpyxl.formula.tokenizer import Tokenizer
from functools import lru_cache

Funnel = next(P.glob("p173*/scanner_funnel.csv"))


@lru_cache(None)
def lineage():
    a = rows(Funnel)
    assert len(index()) == 153 and sum(r["reason"] == "unselected" for r in a) == 407
    selected = {}
    for t, (sheet, block, *_) in CASES.items():
        (row,) = [
            r for r in a if (r["id"], r["sheet"], r["block"]) == (t, sheet, block)
        ]
        assert (
            row["sha256"] == index()[t]["sha256"]
            and row["sibling_boundary_templates"] == "0"
        )
        assert row["reason"] in ("selected", "unselected") and row["historical"] == "0"
        selected[t] = row["reason"]
    assert Counter(selected.values()) == {"selected": 3, "unselected": 2}
    return selected


def strip(f):
    # Only remove the enclosing guard(s). Copy the exact captured substring.
    dividend = re.fullmatch(r"=-MIN\(MAX\(([^(),]+),0\),MAX\(([^(),]+),0\)\)", f)
    if dividend:
        return "=-" + dividend[1]
    m = re.fullmatch(r"(=[^()]*?)MAX\((?:0,([^(),]+)|([^(),]+),0)\)([^()]*)", f)
    assert m, f
    expr = m[2] or m[3]
    if ("-" in expr or "+" in expr) and (m[1] != "=" or m[4]):
        expr = "(" + expr + ")"
    return m[1] + expr + m[4]


def shape(f):
    return "".join(
        "R" if tok.subtype == "RANGE" else tok.value.upper()
        for tok in Tokenizer(f).items
        if tok.type != "WHITE-SPACE"
    )


GUARD = re.compile(r"\b(?:IF|MAX|MIN)\s*\(", re.I)


def scan(raw, s, keys, topic):
    a, b = (rc(k.rsplit("!", 1)[1]) for k in (keys[0], keys[-1]))
    patterns = {shape(raw[k][1])[1:] for k in keys}
    shared_ops = {v.split("(")[0].upper() for v in GUARD.findall(raw[keys[0]][1])}
    siblings = []
    twins = []
    scanned = Counter()
    for k, (ty, x) in raw.items():
        if ty != "f" or k in keys:
            continue
        sh, p = k.rsplit("!", 1)
        y, j = rc(p)
        if sh != s:
            scanned[sh] += 1
        if not GUARD.search(x):
            continue
        match = any(pattern in shape(x) for pattern in patterns)
        label = " ".join(
            str(raw.get(f"{sh}!{col(i)}{y}", ("", ""))[1])
            for i in range(1, min(j, 6))
            if raw.get(f"{sh}!{col(i)}{y}", ("",))[0] == "s"
        )
        same_role = bool(topic.search(label)) and not re.fullmatch(
            r'=IF\([^,]+="",NA\(\),[^,]+\)', x
        )
        if sh != s:
            if match or same_role:
                twins.append(k)
        elif a[0] - 15 <= y <= b[0] + 15 and a[1] - 3 <= j <= b[1] + 3:
            if (
                match
                or same_role
                or shared_ops & {v.split("(")[0].upper() for v in GUARD.findall(x)}
            ):
                siblings.append(k)
    return siblings, twins, dict(scanned)


def gate(t, raw, keys, formulas):
    topic = re.compile(
        r"dividend|distribution" if t == "B5_027" else r"\btax(?:es)?\b|impuestos?",
        re.I,
    )
    for k in keys:
        f, g, h = formulas(t, k)
        assert f == raw[k][1] and strip(f) == g and not GUARD.search(g), (k, f, g)
    siblings, twins, scanned = scan(raw, CASES[t][0], keys, topic)
    assert not siblings and not twins, (t, siblings, twins)
    assert sum(scanned.values()) == sum(
        typ == "f" and k.rsplit("!", 1)[0] != CASES[t][0] for k, (typ, v) in raw.items()
    )
    return dict(
        pure_branch_strip=1,
        cross_sheet_scenario_twins=len(twins),
        other_sheet_formulas_scanned=scanned,
        source_pool=lineage()[t],
    )


def regression():
    from openpyxl import load_workbook

    for i, s, p in [("B10_043", "Base", "F2"), ("B7_024", "Base", "C11")]:
        w = load_workbook(source(i))
        raw = {
            sh.title + "!" + a.coordinate: (a.data_type, a.value)
            for sh in w
            for a in sh._cells.values()
            if a.value is not None
        }
        _, twins, _ = scan(raw, s, [s + "!" + p], re.compile("(?!)"))
        assert len({k.rsplit("!", 1)[0] for k in twins}) >= 2
