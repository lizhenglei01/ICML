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


def labels(grid, k, depth=1):
    s, r, c = position(k)
    return " ".join(
        x
        for row in grid[s][max(0, r - depth) : r]
        for x in row[:c]
        if isinstance(x, str)
    )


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
        shifts = []
        for k in keys:
            x, y = book.inputs[k], inp[k]
            if re.search(
                "sensi|comps|comparable|precedent|scenario|table", position(k)[0], re.I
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
            shifts.append(y - x)
        if len(keys) > 1:
            if (
                any(position(k) != (s, r, c + j) for j, k in enumerate(keys))
                or min(max(z) - min(z) for z in (ratios, shifts)) > TOL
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


def gate(orig, cand, witnesses):
    book = Book(orig)
    edits = book.changes(Book(cand))
    require(type(witnesses) == list, "expected a witness list")
    log = dict(changed=len(edits), trials=[], kept=[], witnesses=[], baseline_drift=0)
    cases = {}
    blocks = defaultdict(list)
    for key in sorted(edits, key=position):
        blocks[position(key)[:2]].append(key)
    base, errs = evaluate(book, {"base": {}})["base"]
    require(not errs, "original baseline formula error")
    for i, w in enumerate(witnesses):
        reasons = issues(book, base, w)
        entry = dict(index=i, reasons=reasons)
        log["witnesses"].append(entry)
        if reasons:
            continue
        try:
            if failures(base, w["assertions"]):
                reasons.append("baseline")
                continue
            g, e = evaluate(book, {"stress": w["inputs"]})["stress"]
            entry.update(errors=e, failed=failures(g, w["assertions"]))
            if not entry["failed"]:
                reasons.append("unreproduced witness")
                continue
            cases[str(i)] = w
        except ValueError as ex:
            reasons.append(str(ex))
    if not cases:
        log["rolled_back"] = len(edits)
        log["trials"] = [
            dict(cells=keys, reverted=True, reason="no admissible witness")
            for keys in blocks.values()
        ]
        return orig, log

    def stressed(active):
        return {i: active | w["inputs"] for i, w in cases.items()}

    def test(active, final=False):
        jobs = stressed(active)
        if final:
            jobs["base"] = active
        grids = evaluate(book, jobs)
        bad = {}
        for i, w in cases.items():
            grid, errors = grids[i]
            failed = [] if errors else failures(grid, w["assertions"])
            if errors or failed:
                bad[i] = dict(errors=errors, failed=failed)
        if final:
            grid, errors = grids["base"]
            require(not errors, "baseline formula error")
            log["baseline_drift"] = drift(base, grid)
            require(not log["baseline_drift"], "baseline drift")
        return bad

    require(not test(edits), "unresolved witness or formula error")
    # Retest earlier survivors whenever the surrounding repair changed.
    while True:
        removed = False
        for block, keys in list(blocks.items()):
            trial = {k: v for k, v in edits.items() if position(k)[:2] != block}
            bad = test(trial)
            log["trials"].append(dict(cells=keys, failed=bad, reverted=not bad))
            if not bad:
                edits = trial
                del blocks[block]
                removed = True
        if not removed:
            break
    require(not test(edits, True), "final stress failure")
    log.update(kept=sorted(edits), rolled_back=log["changed"] - len(edits))
    result = book.patch(edits)
    require(book.changes(Book(result)) == edits, "output integrity")
    return result, log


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
