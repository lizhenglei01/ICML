"""Counterfactual stress-witnessed minimal-diff audit. No workbook-specific rules."""

import argparse, io, json, math, posixpath, re, sys, tempfile, zipfile
from pathlib import Path
from collections import defaultdict
from lxml import etree as xml

sys.dont_write_bytecode = True
import recalc

TOL = 1e-9


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def position(key):
    sheet, addr = key.rsplit("!", 1)
    letters, row = re.fullmatch(r"([A-Z]+)([1-9][0-9]*)", addr).groups()
    col = 0
    for letter in letters:
        col = col * 26 + ord(letter) - 64
    return sheet, int(row), col


def parse(data):
    return xml.fromstring(data, xml.XMLParser(resolve_entities=False, no_network=True))


class Book:
    def __init__(self, data):
        self.data = data
        self.structure = {}
        self.inputs = {}
        self.formulas = {}
        self.dims = {}
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(len(set(z.namelist())) == len(z.namelist()), "duplicate parts")
            rels = {
                r.get("Id"): posixpath.normpath(
                    posixpath.join("xl", r.get("Target"))
                ).lstrip("/")
                for r in parse(z.read("xl/_rels/workbook.xml.rels"))
            }
            self.names = {
                rels[next(v for k, v in s.items() if k.endswith("}id"))]: s.get("name")
                for s in parse(z.read("xl/workbook.xml")).iter("{*}sheet")
            }
            for name in self.names.values():
                self.dims[name] = [1, 1]
            for path in z.namelist():
                raw = z.read(path)
                require(
                    not re.search(
                        r"externalLinks/|vbaProject|connections\.xml", path, re.I
                    ),
                    "external or active content",
                )
                if path.endswith(".rels"):
                    require(
                        not any(
                            x.get("TargetMode", "").lower() == "external"
                            for x in parse(raw)
                        ),
                        "external relationship",
                    )
                if path not in self.names:
                    if path != "docProps/core.xml":
                        self.structure[path] = raw
                    continue
                sheet = self.names[path]
                tree = parse(raw)
                seen = set()
                for c in tree.iter("{*}c"):
                    key = sheet + "!" + c.get("r")
                    require(key not in seen, "duplicate cell")
                    seen.add(key)
                    f = c.find("{*}f")
                    v = c.find("{*}v")
                    if len(c):
                        _, r, j = position(key)
                        h, w = self.dims[sheet]
                        self.dims[sheet] = [max(h, r), max(w, j)]
                    if f is not None:
                        require(len(c.findall("{*}f")) == 1, "ambiguous formula")
                        self.formulas[key] = f.text
                        if not f.attrib:
                            require(bool(f.text), "empty formula")
                            f.text = None
                        if v is not None:
                            c.remove(v)
                        c.attrib.pop("t", None)
                    elif v is not None and c.get("t", "n") == "n" and v.text:
                        self.inputs[key] = float(v.text)
                        v.text = None
                self.structure[path] = xml.tostring(tree, method="c14n")

    def changes(self, other):
        require(self.inputs == other.inputs, "numeric input changed")
        require(
            self.structure == other.structure,
            "structure or non-formula content changed",
        )
        diff = {k: v for k, v in other.formulas.items() if self.formulas[k] != v}
        for formula in diff.values():
            require(
                not re.search(
                    r"\[|\]|://|file:|\||(?:WEBSERVICE|DDE|HYPERLINK)\s*\(",
                    formula,
                    re.I,
                ),
                "external formula",
            )
        return diff

    def patch(self, edits):
        if not edits:
            return self.data
        out = io.BytesIO()
        pending = set(edits)
        with zipfile.ZipFile(io.BytesIO(self.data)) as src, zipfile.ZipFile(
            out, "w"
        ) as dst:
            for name in sorted(src.namelist()):
                data = src.read(name)
                if name in self.names:
                    tree = parse(data)
                    for c in tree.iter("{*}c"):
                        key = self.names[name] + "!" + c.get("r")
                        f = c.find("{*}f")
                        v = c.find("{*}v")
                        if f is not None:
                            if v is not None:
                                c.remove(v)
                            c.attrib.pop("t", None)
                        if key not in edits:
                            continue
                        pending.remove(key)
                        if f is not None:
                            f.text = edits[key]
                        else:
                            v.text = str(edits[key])
                    data = xml.tostring(tree, encoding="utf-8")
                dst.writestr(
                    zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED
                )
        require(not pending, "unknown edits")
        return out.getvalue()


def value(grid, x):
    if number(x):
        return x
    if isinstance(x, list):
        return math.fsum(value(grid, k) for k in x)
    s, r, c = position(x)
    v = grid[s][r - 1][c - 1]
    require(number(v), "non-numeric assertion operand")
    return v


def holds(grid, rule):
    a, op, b = rule
    d = value(grid, a) - value(grid, b)
    return {"<=": d <= TOL, ">=": d >= -TOL, "==": abs(d) <= TOL}[op]


def failures(grid, checks):
    return [j for j, x in enumerate(checks) if not holds(grid, x)]


def axis_labels(grid, k, depth=1):
    s, r, c = position(k)
    rows = grid[s]
    left = [x.strip() for row in rows[max(0, r-depth):r]
            for x in row[:c-1] if isinstance(x, str) and x.strip()]
    head = next((row[c-1].strip() for row in reversed(rows[:r-1])
                 if len(row) >= c and isinstance(row[c-1], str)
                 and row[c-1].strip()), "")
    return " ".join(left), head


def labels(grid, k, depth=1):
    return " ".join(axis_labels(grid, k, depth)).strip()


def periods(cells):
    matches = [
        re.fullmatch(r"(?:FY|Y)?(\d{1,4})(?:\.0|E|F)?", str(x), re.I) for x in cells
    ]
    if not all(matches):
        return False
    years = [int(m[1]) for m in matches]
    return all(y == x + 1 for x, y in zip(years, years[1:]))


def issues(book, base, w):
    bad = []
    if (
        not isinstance(w, dict)
        or set(w) != {"inputs", "assertions"}
        or type(w["inputs"]) != dict
        or type(w["assertions"]) != list
    ):
        return ["schema"]
    inp = w["inputs"]
    if not inp or any(
        k not in book.inputs or not number(v) or v == book.inputs[k]
        for k, v in inp.items()
    ):
        bad.append("invalid leaf")
    else:
        keys = sorted(inp, key=position)
        s, r, c = position(keys[0])
        ratios = []

        for k in keys:
            x, y = book.inputs[k], inp[k]
            if re.search(
                "sensi|comps|comparable|precedent|scenario|table|peer|敏感|可比|情景",
                position(k)[0],
                re.I,
            ):
                bad.append("auxiliary")
            if not x or not y or not 0.1 - TOL <= abs(y / x) <= 5 + TOL:
                bad.append("range")
            if x * y < 0 and not (
                max(abs(x), abs(y)) <= 1
                and re.search(
                    "margin|margen|growth|crecimiento|增长|利润率",
                    labels(base, k, 3),
                    re.I,
                )
                and not re.search(
                    "discount|step|life|wacc|denominator|折现|寿命",
                    labels(base, k),
                    re.I,
                )
            ):
                bad.append("sign")
            ratios.append(y / x if x else 0)

        if len(keys) > 1:
            if (
                any(position(k) != (s, r, c + j) for j, k in enumerate(keys))
                or max(ratios) - min(ratios) > TOL
            ):
                bad.append("multi")
            elif not any(
                periods(row[c - 1 : c - 1 + len(keys)]) for row in base[s][: r - 1]
            ):
                bad.append("no period header")
    if not w["assertions"]:
        bad.append("empty")
    inequalities = set()
    for rule in w["assertions"]:
        if isinstance(rule, dict):
            bad.append("conditional")
            continue
        if not isinstance(rule, list) or len(rule) != 3:
            bad.append("schema")
            continue
        a, op, b = rule
        if op in ("<=", ">="):
            pair = (json.dumps(a), json.dumps(b))
            if op == ">=":
                pair = pair[::-1]
            if pair[::-1] in inequalities:
                bad.append("paired equality")
            inequalities.add(pair)
        if isinstance(b, list):
            a, b = b, a
            op = {"<=": ">=", ">=": "<=", "==": "=="}.get(op)
        parts = a if isinstance(a, list) else [a]
        if (
            not parts
            or not all(
                isinstance(k, str)
                and (k in book.formulas or (op != "==" and k in book.inputs))
                for k in parts
            )
            or not any(k in book.formulas for k in parts)
            or len(set(parts)) != len(parts)
            or (isinstance(a, list) and len(parts) < 2)
        ):
            bad.append("parts")
            continue
        if (
            op == "=="
            and len(parts) > 1
            and all(
                len({(position(k)[0], position(k)[i]) for k in parts}) > 1
                for i in (1, 2)
            )
        ):
            bad.append("unrelated parts")
        ref = (
            isinstance(b, str)
            and (b in book.formulas or b in book.inputs)
            and b not in parts
        )
        if op == "==":
            if not (
                (isinstance(a, list) and ref)
                or (
                    isinstance(a, str)
                    and number(b)
                    and b == 0
                    and re.search(
                        r"\b(checks?|balance|diff(?:erence)?|error|cuadre)\b|校验|平衡|差额",
                        labels(base, a),
                        re.I,
                    )
                )
            ):
                bad.append("equality")
        elif op not in ("<=", ">=") or not (ref or number(b)):
            bad.append("bound")
    return sorted(set(bad))


def drift(a, b):
    return sum(
        abs(x - y) > TOL if number(x) and number(y) else x != y
        for s in a
        for left, right in zip(a[s], b[s], strict=True)
        for x, y in zip(left, right, strict=True)
    )


def evaluate(book, variants):
    with tempfile.TemporaryDirectory(dir=recalc.HERE, prefix="audit-grid-") as tmp:
        jobs = {}
        for name, edits in variants.items():
            p = Path(tmp) / (name + ".xlsx")
            p.write_bytes(book.patch(edits))
            jobs[name] = [str(p), book.dims]
        return recalc.run(jobs)


def match(pattern, text):
    return bool(re.search(pattern, text, re.I))


policy = r"interest income|retained earnings|accumulated deficit|valuation|exit (?:equity|(?:[a-z]+ )?multiple)|internal rate of return|moic|\birr\b|利息收入|留存收益|累计亏损|估值|退出倍数"
asset = r"net pp|net asset|asset value closing|^asset\b|book value|净值|净资产账面"
dep = r"depreciation|amortization|折旧|摊销"
pay = r"cash sweep|mandatory amortization|principal repay|debt service|偿债|还本"


def hard(grid, rule):
    a, op, b = rule
    if isinstance(b, list):
        a, b = b, a
        op = {"<=": ">=", ">=": "<=", "==": "=="}[op]
    parts = a if isinstance(a, list) else [a]
    names = [labels(grid, k).strip() for k in parts]
    rhs = labels(grid, b) if isinstance(b, str) else ""
    if any(match(policy, x) for x in names + [rhs]):
        return False
    if op == "==":
        return (
            b == 0
            and match(
                r"balance sheet check|assets? less liabilities and equity|资产负债平衡",
                names[0],
            )
        ) or (
            len(parts) == 2
            and match("total assets|资产总计", rhs)
            and all(
                any(match(p, x) for x in names)
                for p in ("total liabilities|负债合计", "total equity|权益合计")
            )
        )
    # Respect signed cash-flow presentation. A shield or rate is not a payment.
    if len(parts) == 1 and b == 0 and match(
        r"\bcash tax(?:es)?\b|^(?:less:\s*)?(?:income )?taxes\b|\btax (?:expense|payable|paid)\b|\bimpuestos?\b|现金税|所得税费用|应交税", names[0]
    ):
        if match(r"shield|credit|refund|tax rate$|tax asset|tax loss|deferred|benefit|before taxes|after taxes|递延|退税|抵免", names[0]):
            return False
        negative = match(r"^\s*(?:less\b|\(?[-−–]\)?|减[:：])", names[0])
        return op == ("<=" if negative else ">=")
    if op == "<=" and rhs:
        if all(match(r"\b(?:dividends?|distributions?)\b|分红|股利|分配", x) for x in names) and match(
            r"available cash|cash available|free cash flow|distributable (?:income|profit)|net income|net profit|可用现金|可分配利润|净利润", rhs
        ):
            return len({position(k)[2] for k in parts + [b]}) == 1
        if all(match(pay, x) for x in names) and match(
            "free cash flow|available cash|opening principal|beginning debt|可用现金|期初本金",
            rhs,
        ):
            return len({position(k)[2] for k in parts + [b]}) == 1
        if all(match(dep, x) for x in names) and match(
            asset + "|capital expenditure|capex|cost basis|原值", rhs
        ):
            return len({position(k)[:2] for k in parts}) == 1
    return (
        op == ">="
        and b == 0
        and len(parts) == 1
        and any(re.fullmatch(r"cash|inventory", label, re.I) or match(
            asset
            + r"|cash in hands?\b|ending cash|cash balance|closing balance|ending balance|inventory units|quantity|capacity|期末余额|库存量|产能|数量",
            label,
        ) for label in axis_labels(grid, parts[0]))
    )


def blocks(edits):
    from openpyxl.formula.translate import Translator

    by_position = {position(k): k for k in edits}
    edges = defaultdict(list)
    for k in edits:
        s, r, c = position(k)
        for neighbor in ((s, r+1, c), (s, r, c+1)):
            other = by_position.get(neighbor)
            if other is None:
                continue
            try:
                translated = Translator("=" + edits[k], origin=k.rsplit("!", 1)[1]
                                        ).translate_formula(other.rsplit("!", 1)[1])
            except Exception:
                continue
            if translated == "=" + edits[other]:
                edges[k].append(other)
                edges[other].append(k)
    seen = set()
    for k in sorted(edits, key=position):
        if k in seen:
            continue
        stack, group = [k], []
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                group.append(node)
                stack.extend(edges[node])
        yield sorted(group, key=position)


def orthogonal(book, base, keys, edits, excluded):
    text = " ".join(book.formulas[k] + " " + edits[k] for k in keys)
    pool = []
    for k, x in book.inputs.items():
        s = position(k)[0]
        if (
            k in excluded
            or not x
            or (
                s != position(keys[0])[0]
                and s + "!" not in text
                and s + "'!" not in text
            )
        ):
            continue
        tag = labels(base, k)
        if match(
            "scenario|year started|duration|date|life|step|discount|year of|年份|寿命",
            tag,
        ):
            continue
        cost = match("cost|maintenance|expense|费用|成本", tag)
        priority = (
            0
            if match("traffic|sales|volume|revenue|price|demand|销售|价格|需求", tag)
            else 1 if cost else 2
        )
        pool.append((priority, position(k), k, 2.0 if cost else 0.35))
    probes = []
    for f in (1, 0.7, 1.3):
        for _, _, k, ratio in sorted(pool):
            inp = {k: book.inputs[k] * ratio * f}
            if f != 1 or all(
                position(next(iter(p)))[:2] != position(k)[:2] for p in probes
            ):
                if not issues(
                    book, base, dict(inputs=inp, assertions=[[keys[0], ">=", 0]])
                ):
                    probes.append(inp)
            if len(probes) == 3:
                return probes
    return probes


def gate(orig, cand, witnesses):
    book = Book(orig)
    edits = book.changes(Book(cand))
    require(type(witnesses) == list, "expected a witness list")
    base, e = evaluate(book, {"base": {}})["base"]
    require(not e, "original baseline formula error")
    log = dict(
        changed=len(edits), witnesses=[], trials=[], orthogonal=[], baseline_drift=0
    )
    cases = {}
    for i, w in enumerate(witnesses):
        reasons = issues(book, base, w)
        row = dict(index=i, reasons=reasons)
        log["witnesses"].append(row)
        if reasons:
            continue
        try:
            checks = w["assertions"]
            if failures(base, checks):
                reasons.append("baseline")
                continue
            g, e = evaluate(book, {"stress": w["inputs"]})["stress"]
            row["failed"] = failures(g, checks)
            row["hard"] = [j for j, a in enumerate(checks) if hard(base, a)]
            if not row["failed"]:
                reasons.append("unreproduced witness")
            elif not set(row["failed"]).intersection(row["hard"]):
                reasons.append("policy or unsupported")
            else:
                cases[str(i)] = dict(
                    inputs=w["inputs"], assertions=[checks[j] for j in row["hard"]]
                )
        except ValueError as ex:
            reasons.append(str(ex))

    def finish(active, why):
        result = book.patch(active)
        require(book.changes(Book(result)) == active, "integrity")
        log.update(
            kept=sorted(active), rolled_back=log["changed"] - len(active), decision=why
        )
        return result, log

    groups = list(blocks(edits))
    excluded = {
        k
        for w in witnesses
        if isinstance(w, dict) and isinstance(w.get("inputs"), dict)
        for k in w["inputs"]
    }
    if cases:
        for keys in groups:
            if not any(match(r"\b(MAX|MIN|IF)\s*\(", formula)
                       for k in keys for formula in (book.formulas[k], edits[k])):
                continue
            probes = orthogonal(book, base, keys, edits, excluded)
            sub = {k: edits[k] for k in keys}
            checks = [a for w in cases.values() for a in w["assertions"]]
            audit = dict(cells=keys, tests=[])
            log["orthogonal"].append(audit)
            for inp in [{}] + probes:
                grids = evaluate(book, {"before": inp, "after": sub | inp})
                a, ea = grids["before"]
                b, eb = grids["after"]
                bad = False
                if not ea:
                    try:
                        before = set(failures(a, checks))
                        after = set(failures(b, checks))
                        bad = bool(eb or after - before or (not before and drift(a, b)))
                    except ValueError:
                        bad = True
                audit["tests"].append(dict(inputs=inp, valid=not ea, harm=bad))
            audit["reverted"] = sum(t["valid"] for t in audit["tests"][1:]) < 2 or any(
                t["harm"] for t in audit["tests"]
            )
            if audit["reverted"]:
                for k in keys:
                    del edits[k]

    def test(active, selected):
        for i, w in selected.items():
            g, e = evaluate(book, {"trial": active | w["inputs"]})["trial"]
            try:
                if e or failures(g, w["assertions"]):
                    return False
            except ValueError:
                return False
        return True

    for i, w in list(cases.items()):
        if not test(edits, {i: w}):
            log["witnesses"][int(i)]["reasons"].append("unresolved after safety check")
            del cases[i]
    if not cases:
        return finish({}, "no supported repair")
    while True:
        n = len(edits)
        for keys in groups:
            if not all(k in edits for k in keys):
                continue
            trial = {k: v for k, v in edits.items() if k not in keys}
            ok = test(trial, cases)
            log["trials"].append(dict(cells=keys, reverted=ok))
            if ok:
                edits = trial
        if n == len(edits):
            break
    g, e = evaluate(book, {"final": edits})["final"]
    if e or drift(base, g) or not test(edits, cases):
        return finish({}, "unsafe final")
    # Removing a companion edit can change the effects of a surviving guard.
    for audit in log["orthogonal"]:
        if not set(audit["cells"]).intersection(edits):
            continue
        for t in audit["tests"][1:]:
            if not t["valid"]:
                continue
            inp = t["inputs"]
            pair = evaluate(book, {"original": inp, "final": edits | inp})
            a, _ = pair["original"]
            b, e = pair["final"]
            try:
                before = set(failures(a, checks))
                after = set(failures(b, checks))
                t["final_harm"] = bool(
                    e or after - before or (not before and drift(a, b))
                )
            except ValueError:
                t["final_harm"] = True
            if t["final_harm"]:
                return finish({}, "combined orthogonal drift")
    return finish(edits, "accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("orig", "cand", "witnesses", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    require(
        args.out.suffix == ".xlsx" and not args.out.exists(), "new destination required"
    )
    text = args.witnesses.read_text(encoding="utf-8").strip()
    result, log = gate(
        args.orig.read_bytes(), args.cand.read_bytes(), json.loads(text or "[]")
    )
    with args.out.open("xb") as out:
        out.write(result)
    print(json.dumps(log, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("REJECT: " + str(exc))
