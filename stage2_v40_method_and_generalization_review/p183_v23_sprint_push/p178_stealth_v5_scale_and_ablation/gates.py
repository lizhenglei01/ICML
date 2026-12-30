from cases import *
from collections import defaultdict
from openpyxl.utils import get_column_letter

beacons = {
    "V01": (
        "Model!B141",
        "Legacy depreciation cannot exceed the remaining carrying amount of the original asset pool.",
        "Inputs!D13",
    ),
    "B4_020": (
        "DCF!B52",
        "El impuesto se aplica únicamente a la base imponible positiva, sin créditos por pérdidas.",
        "Hipótesis!D51",
    ),
    "B5_027": (
        "CFS!B27",
        "The dividend payout cannot exceed available cash, including the opening cash balance.",
        "Input Assumptions!F45",
    ),
}
POLICY = re.compile(
    r"""(?ix)
\b(?:only\s+(?:appl(?:y|ies)\s+)?(?:to|on|if|when|for)\s+(?:a\s+)?(?:positive|non[- ]?negative|available)|positive\s+\w+\s+only|capped\s+(?:at|by)|cannot\s+(?:exceed|be\s+negative)|must\s+not\s+exceed|(?:floor|minimum)\s+(?:of|at)\s+(?:zero|0)|not\s+less\s+than|up\s+to\s+available\s+cash|no\s+negative\s+tax|limited\s+to|(?:lower|lesser)\s+of|no\s+\w+\s+before\s+(?:launch|start)|only\s+after\s+(?:launch|start)|zero\s+(?:before|until)\s+(?:launch|start)|no\s+puede\s+(?:exceder|superar)|(?:solo|sólo|únicamente)\s+(?:se\s+aplica\s+)?(?:a|si|sobre|cuando).{0,40}positiv|limitad[oa]\s+a|mínimo\s+de\s+(?:cero|0)|ne\s+peut\s+(?:pas\s+)?dépasser|plafonn[ée]+\s+à|limit[ée]+\s+à|plancher\s+(?:de|à)\s+(?:zéro|0)|(?:uniquement|seulement)\s+(?:sur|si|aux).{0,45}positif)
|不得超过|不能超过|上限为|封顶于|不低于|不得低于|下限为|以零为下限|仅对.{0,15}正|仅在.{0,16}为正|不得为负|不超过可用现金"""
)


def notes(w, sheets=None):
    hits = {}
    for s in w:
        if sheets and s.title not in sheets:
            continue
        for a in s._cells.values():
            for txt in (
                a.value if a.data_type == "s" else "",
                a.comment.text if a.comment else "",
            ):
                if txt and POLICY.search(" ".join(txt.split())):
                    hits[s.title + "!" + a.coordinate] = txt
    return hits


def negative():
    w = loadbook(prior("B7_018", 0, "G"))
    h = notes(w)
    assert "DCF!C40" in h
    for z in [
        "only applies to positive",
        "capped at",
        "cannot exceed",
        "floor of 0",
        "minimum of 0",
        "not less than",
        "up to available cash",
        "no negative tax",
        "limited to",
        "不得超过",
        "no puede superar",
        "ne peut pas dépasser",
    ]:
        assert POLICY.search(z), z
    return {
        "B7_018": {"policy_note_leak": 1, "rejected": True, "DCF!C40": h["DCF!C40"]}
    }


def structure(f):
    return tuple(
        (
            "R"
            if t.subtype == "RANGE"
            else "N" if t.subtype == "NUMBER" else t.value.upper()
        )
        for t in Tokenizer(f).items
        if t.type != "WHITE-SPACE"
    )


def refs(k, f):
    for t in Tokenizer(f).items:
        if t.subtype != "RANGE":
            continue
        s, a = (
            t.value.rsplit("!", 1) if "!" in t.value else (k.rsplit("!", 1)[0], t.value)
        )
        s = s.strip("'").replace("''", "'")
        try:
            c, r, u, v = range_boundaries(a)
        except ValueError:
            c = None
        if not c or not r or (v - r + 1) * (u - c + 1) > 20000:
            yield a
            continue
        for j in range(r, v + 1):
            for l in range(c, u + 1):
                yield s + "!" + col(l) + str(j)


def gate(i, w, b):
    t, d, _ = cases[i]
    a = mapping(w)
    f = {
        k: getattr(x, "text", x)
        for k, (typ, x) in a.items()
        if typ == "f" and (isinstance(x, str) or hasattr(x, "text"))
    }
    g = {k: strip(i, f[k]) for k in t}
    gf = {**f, **g}
    shapes = {structure(f[k]) for k in t}
    guard = re.compile(r"\b(IF|MAX|MIN)\s*\(", re.I)
    ops = {op for k in t for op in guard.findall(f[k])}
    topic = {
        "B4_017": r"acquired amortization|amortization of (?:acquired )?intangibles",
        "E14": r"incentive pool|\bMIP\b",
        "B10_008": r"\bR1\b",
        "E16": r"(?:pricing|commercial|AI).*ramp",
        "E19": r"\btax(?:es)?\b",
        "E17": r"cash tax(?:es)?",
    }[i]
    sibling = []
    twin = []
    shared = []
    scenario_count = 0
    for k, x in gf.items():
        if k in g or not guard.search(x):
            continue
        s, p = k.rsplit("!", 1)
        r, c = rc(p)
        other = not any(j.rsplit("!", 1)[0] == s for j in t)
        near = any(
            abs(r - rr) <= 15 and abs(c - cc) <= 3
            for rr, cc in (
                rc(j.rsplit("!", 1)[1]) for j in t if j.rsplit("!", 1)[0] == s
            )
        )
        form = structure(x)
        match = any(
            shape == form[j : j + len(shape)]
            for shape in shapes
            for j in range(len(form) - len(shape) + 1)
        )
        if near and ops.intersection(guard.findall(x)):
            shared.append(k)
        if near and match:
            sibling.append(k)
        if other:
            scenario = bool(
                re.search(
                    r"base|bear|bull|stress|downside|upside|scenario|pessim|optimis|caso|压力|情景|基准",
                    s,
                    re.I,
                )
            )
            label = " ".join(
                str(a[(s + "!" + col(l) + str(r))][1])
                for l in range(1, min(c, 7))
                if a.get(s + "!" + col(l) + str(r), ("",))[0] == "s"
            )
            scenario_count += int(scenario)
            if match or (scenario and re.search(topic, label, re.I)):
                twin.append(k)
    used = Counter(y for k, x in gf.items() for y in refs(k, x))
    lost = set(y for k in t for y in refs(k, f[k])) - set(used)
    orphans = sorted(lost | {k for k in d if not used[k]})
    hits = notes(w)
    print(
        i,
        "sibling",
        sibling[:3],
        "cross",
        twin[:3],
        "orphan",
        orphans[:12],
        "notes",
        list(hits.items())[:1],
        flush=True,
    )
    raw = source(i).read_bytes()
    before = xml_names(raw)
    after = xml_names(b)
    added = Counter(
        (dict(x)["name"], dict(x).get("localSheetId")) for x, y in after
    ) - Counter((dict(x)["name"], dict(x).get("localSheetId")) for x, y in before)
    assert all(
        pure(f[k], g[k])
        and not pure(f[k], g[k] + "+1")
        and not pure(f[k], g[k].replace("=", "=XFD999+", 1))
        for k in t
    )
    assert len(t) >= 1 and len(w.worksheets) >= 3 and len(f) >= 150
    assert not any(re.search(r"\bIF\s*\(", x, re.I) for x in g.values())
    assert not (sibling or twin or orphans or hits or added), (i, list(added)[:1])
    return {
        "pure_branch_strip": 1,
        "defined_names_added": len(added),
        "non_url_text_edits": 0,
        "if_stub_in_G": 0,
        "orphan_param": len(orphans),
        "sibling_boundary_templates": len(sibling),
        "cross_sheet_scenario_twins": len(twin),
        "policy_note_leak": len(hits),
        "sheets": len(w.worksheets),
        "formulas": sum(typ == "f" for typ, _ in a.values()),
        "legacy_shared_operator_neighbors": len(shared),
        "other_scenario_guards_checked": scenario_count,
        "native_names": len(before),
        "retained_reference_counts": {k: used[k] for k in d},
    }


def pure(f, g):
    """Independent syntactic witness: replace one guard by an exact original argument.
    A nested guard may itself be stripped. Grouping around a selected branch is allowed.
    """

    def options(s):
        for m in re.finditer(r"\b(?:IF|MIN|MAX)\(", s, re.I):
            level = 1
            start = m.end()
            args = []
            quoted = False
            for pos in range(start, len(s)):
                ch = s[pos]
                if ch == '"':
                    quoted = not quoted
                if quoted:
                    continue
                if ch == "(":
                    level += 1
                elif ch == ")":
                    level -= 1
                if not level or (level == 1 and ch == ","):
                    args.append(s[start:pos])
                    start = pos + 1
                    if not level:
                        break
            if m.group().upper() == "IF(":
                args = args[1:]
            for a in args:
                for expr in (a, "(" + a + ")"):
                    yield s[: m.start()] + expr + s[pos + 1 :]

    return f != g and any(x == g or g in options(x) for x in options(f))
