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


def failures(grid, checks):
    def operand(x):
        if number(x):
            return x
        if isinstance(x, list) and x:
            return math.fsum(operand(k) for k in x)
        sheet, row, col = position(x)
        value = grid[sheet][row - 1][col - 1]
        require(number(value), "non-numeric assertion operand")
        return value

    bad = []

    def holds(check):
        lhs, op, rhs = check
        delta = operand(lhs) - operand(rhs)
        return {"<=": delta <= TOL, ">=": delta >= -TOL, "==": abs(delta) <= TOL}[op]

    for idx, rule in enumerate(checks):
        if isinstance(rule, dict):
            require(set(rule) == {"when", "then"}, "invalid conditional")
            if not holds(rule["when"]):
                continue
            rule = rule["then"]
        if not holds(rule):
            bad.append(idx)
    return bad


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
    if not witnesses:
        log["rolled_back"] = len(edits)
        return orig, log
    cases = {}
    for i, w in enumerate(witnesses):
        require(
            set(w) == {"inputs", "assertions"}
            and type(w["inputs"]) == dict
            and w["inputs"]
            and type(w["assertions"]) == list,
            "invalid witness",
        )
        for k, v in w["inputs"].items():
            require(
                k in book.inputs and number(v) and book.inputs[k] != v,
                "expected a changed numeric leaf",
            )
        cases[str(i)] = w

    def stressed(active):
        return {i: active | w["inputs"] for i, w in cases.items()}

    refs = evaluate(book, {"base": {}, **stressed({})})
    base, errs = refs["base"]
    require(not errs, "original baseline formula error")
    for i, w in cases.items():
        grid, errors = refs[i]
        checks = w["assertions"]
        require(not failures(base, checks), "invalid baseline assertion")
        broken = [] if errors else failures(grid, checks)
        require(errors or broken, "unreproduced witness")
        log["witnesses"].append(dict(failed=broken, errors=errors))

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
    blocks = defaultdict(list)
    for key in sorted(edits, key=position):
        blocks[position(key)[:2]].append(key)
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
