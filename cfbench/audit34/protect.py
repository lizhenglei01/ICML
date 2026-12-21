from .common import *
from openpyxl.formula.tokenizer import Tokenizer
from functools import lru_cache
import types, importlib.util
from unittest.mock import patch


def norm(x):
    if not isinstance(x, str) or not x.startswith("="):
        return x
    try:
        tokens = Tokenizer(x).items
    except Exception:
        return x
    out = []
    for token in tokens:
        v = token.value
        if token.subtype == "RANGE":
            v = re.sub(r"^'([a-zA-Z_][a-zA-Z_0-9.]*)'!", r"\1!", v)
            m = re.fullmatch(
                r"((?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z_0-9.]*)!)?(\$?[A-Za-z]{1,3}\$?[1-9]\d*)",
                v,
            )
            if m:
                v = (m[1] or "") + m[2].replace("$", "").upper()
        out.append(v)
    if len(tokens) == 2 and out[0] == "+" and tokens[1].subtype == "RANGE":
        out = out[1:]
    return "=" + "".join(out)


def legacy(p, allowed):
    # Execute the original fingerprints() under a private module name. Adapt only the permission mask.
    pkg = R / "cfbench/package.py"
    b = pkg.read_bytes()
    assert (
        hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
        == "005c8b3afe00085e856328ae52d56402e9ca44bc"
    )
    mod = types.ModuleType("audit_old.upstream")
    mod.FILES = [p.name, "ignored.docx"]
    mod.patcher = lambda: types.SimpleNamespace(_xlsx_sheet_paths=sheets)
    mod.sha256 = lambda b: hashlib.sha256(b).hexdigest()
    spec = importlib.util.spec_from_file_location("audit_old.package", pkg)
    old = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"audit_old.upstream": mod}):
        spec.loader.exec_module(old)

    class Files(list):
        def __iter__(self):
            return iter(self[:1])

    old.FILES = Files(mod.FILES)
    normalize = old.normalized_part

    def mask(name, data, filename, paths, editable):
        if name not in paths.values():
            return data
        if allowed and paths.get(allowed[0]) == name:
            root = E.fromstring(data)
            c = root.find(".//" + NS + "c[@r='%s']" % allowed[1])
            if c is not None:
                c.attrib.pop("t", None)
                for el in list(c):
                    if el.tag in {NS + "f", NS + "v", NS + "is"}:
                        c.remove(el)
            data = E.tostring(root)
        return normalize(
            name, data, filename, {**paths, "Approval": "__none__"}, editable
        )

    old.normalized_part = mask
    return {k.split(":", 1)[1]: v for k, v in old.fingerprints(p.parent, []).items()}


def semantic(p):
    data = {}
    attrs = {}
    parts = {}
    with zipfile.ZipFile(p) as z:
        ids = {v: k for k, v in sheets(z).items()}
        strings = (
            [
                "".join(x.itertext())
                for x in E.fromstring(z.read("xl/sharedStrings.xml"))
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        for name in z.namelist():
            if name in (
                "xl/sharedStrings.xml",
                "docProps/core.xml",
                "docProps/app.xml",
            ):
                continue
            b = z.read(name)
            if name not in ids and name != "xl/workbook.xml":
                parts[name] = hashlib.sha256(b).hexdigest()
                continue
            t = E.fromstring(b)
            if name in ids:
                for c in t.iter(NS + "c"):
                    k = (ids[name], c.get("r"))
                    v = c.findtext(NS + "v")
                    typ = c.get("t", "n")
                    fx = c.find(NS + "f")
                    if fx is not None:
                        v = "=" + (fx.text or "")
                    elif typ == "s":
                        v = strings[int(v)]
                    elif typ == "inlineStr":
                        v = "".join(c.itertext())
                    elif typ == "n" and v:
                        v = float(v)
                    elif typ != "n":
                        v = (typ, v)
                    if v is not None:
                        data[k] = v
                    if c.get("s", "0") != "0":
                        attrs[("style", *k)] = c.get("s")
                    if fx is not None and fx.attrib:
                        attrs[("formula_meta", *k)] = dict(fx.attrib)
                for row in t.iter(NS + "row"):
                    if len(row.attrib) > 1:
                        attrs[("row", ids[name], row.get("r"))] = dict(row.attrib)
                t.remove(t.find(NS + "sheetData"))
            else:
                for s in t.find(NS + "sheets"):
                    attrs[("visibility", s.get("name"))] = s.get("state", "visible")
            parts[name] = hashlib.sha256(E.tostring(t, method="c14n")).hexdigest()
    return data, attrs, parts


def delta(a, b):
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def examine(ref, p, k):
    orig, fps, (a, att, parts) = ref
    sub = book(p)
    current = hb.grade(orig, sub, k, "double")
    diff = delta(fps, legacy(p, k))
    b, attr, pt = semantic(p)
    changes = [
        dict(
            key=x,
            old=a.get(x),
            new=b.get(x),
            eq=norm(a.get(x)) == norm(b.get(x)),
            target=x == k,
            formula=any(str(d.get(x)).startswith("=") for d in [a, b]),
        )
        for x in delta(a, b)
    ]
    return dict(
        current=current,
        fp=diff,
        changes=changes,
        properties=delta(att, attr),
        object_alerts=delta(parts, pt),
        collision=[
            x
            for x in changes
            if not x["eq"]
            and old.normalize_range_formula(x["old"])
            == old.normalize_range_formula(x["new"])
        ],
    )


def examples(f):
    g = gold(f)
    k = target(f)
    base = book(g)
    s = next(
        key
        for key, v in base.items()
        if isinstance(v, str) and v.strip() and not v.startswith("=") and len(v) > 3
    )
    amt = dep.prepare("old" + f)[4][0]
    fx = next(
        key
        for key, v in base.items()
        if key != k and str(v).startswith("=") and len(v) > 4
    )
    folder = O / "samples" / f
    folder.mkdir(parents=True, exist_ok=True)
    for kind in ["unchanged", "resave", "text", "hidden", "amount", "broken"]:
        path = folder / (kind + ".xlsx")
        if kind in ["hidden", "resave"]:
            with zipfile.ZipFile(g) as z, zipfile.ZipFile(
                path, "w", zipfile.ZIP_DEFLATED
            ) as out:
                for name in z.namelist():
                    b = z.read(name)
                    if kind == "hidden" and name == "xl/workbook.xml":
                        t = E.fromstring(b)
                        visible = [
                            x
                            for x in t.find(NS + "sheets")
                            if x.get("state", "visible") == "visible"
                        ]
                        assert len(visible) > 1
                        visible[-1].set("state", "hidden")
                        b = E.tostring(t)
                    if kind == "resave" and name in sheets(z).values():
                        t = E.fromstring(b)
                        for c in t.iter(NS + "c"):
                            if c.get("t") == "n":
                                c.attrib.pop("t")
                        b = E.tostring(t)
                    out.writestr(name, b)
        elif kind == "unchanged":
            path.write_bytes(g.read_bytes())
        else:
            convert(
                g,
                path,
                {
                    "amount": {amt: base[amt] * 1.01},
                    "text": {s: "CHANGED"},
                    "broken": {fx: 0},
                }[kind],
            )
        yield kind, path


def main():
    assert read(O / "leaks.json")["cases"]
    samples = []
    rows = []
    tri = []
    for f in F:
        g = gold(f)
        base = book(g)
        k = target(f)
        sem = semantic(g)
        ref = base, legacy(g, k), sem
        for kind, path in examples(f):
            d = examine(ref, path, k)
            assert bool(d["changes"] or d["properties"]) == (
                kind not in ("unchanged", "resave")
            )
            samples.append(
                dict(
                    family=f,
                    type=kind,
                    sha=sha(path),
                    original_scope=(
                        "formula_violation"
                        if kind == "broken"
                        else (
                            "not_explicit"
                            if kind in ("amount", "hidden", "text")
                            else "legal"
                        )
                    ),
                    **d
                )
            )
        for arm in arms:
            p = V / (f + "_" + arm) / "public/input/model.xlsx"
            r = hb.grade(base, book(p), k, arm)
            assert r == arm.upper() and hb.grade(base, base, k, arm) == "PASS"
            tri.append([f, arm, r, "PASS"])
        off = read(O / (f + ".baseline.json"))
        for r, p in history():
            if r["family"] != f:
                continue
            h = r["condition"] == "H"
            d = examine((base, legacy(g, None), sem) if h else ref, p, None if h else k)
            non = [x for x in d["changes"] if not x["target"]]
            for x in non:
                i = off["keys"].index(list(x["key"]))
                x["lo"] = [off["outputs"][sha(b)]["values"][0][i] for b in [g, p]]
                x["numeric_difference"] = not same(*x["lo"])
            is_target = not h and not r["fixed"]
            vio = any(x["formula"] and not x["eq"] for x in non)
            damage = any(x["numeric_difference"] for x in non)
            attr = (
                "both"
                if is_target and vio
                else (
                    "target_only"
                    if is_target
                    else "non_target_only" if vio else "neither"
                )
            )
            pending = bool(
                (set(d["object_alerts"]) - {"xl/workbook.xml"})
                or d["properties"]
                or any(not x["eq"] and not x["numeric_difference"] for x in non)
            )
            rows.append(
                dict(
                    model=r["model"],
                    family=f,
                    arm=r["kind"],
                    condition=r["condition"],
                    file=str(p.relative_to(D)),
                    sha=sha(p),
                    original={
                        k0: r.get(k0)
                        for k0 in [
                            "passed",
                            "review_pass",
                            "fixed",
                            "collateral",
                            "reviewed",
                            "code",
                            "values",
                        ]
                    },
                    any_non_target=bool(non or d["properties"]),
                    violation=vio,
                    numeric_difference=damage,
                    attribution=attr,
                    pending=pending,
                    **d
                )
            )
        print(f, len(rows), flush=True)
    assert len(rows) == 90
    for name, x in [("history", rows), ("samples", samples), ("tri", tri)]:
        dump(O / (name + ".json"), x)


if __name__ == "__main__":
    main()
