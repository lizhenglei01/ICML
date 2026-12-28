from defs import *


def cells(b):
    d = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        strings = (
            [
                "".join(a.itertext())
                for a in E.fromstring(z.read("xl/sharedStrings.xml"))
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        for n, s in sheets(z):
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                k = s + "!" + c.get("r")
                f = c.find(N + "f")
                v = c.findtext(N + "v")
                t = c.get("t", "n")
                if f is not None:
                    d[k] = (
                        "formula",
                        "=" + (f.text or ""),
                        tuple(sorted(f.attrib.items())),
                    )
                elif t == "inlineStr":
                    d[k] = ("text", "".join(c.itertext()))
                elif t == "s":
                    d[k] = ("text", strings[int(v)])
                elif v is not None:
                    d[k] = (
                        ("constant", float(v))
                        if t == "n"
                        else ("constant" if t == "b" else "text", v)
                    )
    return d


def equal(a, b):
    if a == b:
        return True
    return bool(
        a
        and b
        and a[0] == b[0] == "n"
        and a[1]
        and b[1]
        and math.isclose(float(a[1]), float(b[1]), rel_tol=1e-10, abs_tol=1e-9)
    )


def compare(g, b, targets, ref, out):
    edits = collections.Counter()
    for k in (g.keys() | b.keys()) - set(targets):
        if g.get(k) != b.get(k):
            for typ in {x[0] for x in (g.get(k), b.get(k)) if x}:
                edits[typ] += 1
    preserved = not (edits["constant"] + edits["text"])
    reg = []
    err = []
    passes = []
    vals = []
    for a, d in zip(ref, out, strict=True):
        err.append(sum(t == "e" for t, v in d.values()))
        reg.append(
            sum(
                not equal(a.get(k), d.get(k))
                for k in (a.keys() | d.keys()) - set(map(key, targets))
                if any(x and x[0] == "n" for x in [a.get(k), d.get(k)])
            )
        )
        passes.append(all(equal(a[key(k)], d.get(key(k))) for k in targets))
        vals.append([d.get(key(k), ("", None))[1] for k in targets])
    return dict(
        target_dynamic_pass=all(passes),
        strict_workbook_pass=all(passes) and not any(err + reg) and preserved,
        text_and_inputs_preserved=preserved,
        nontarget_formula_edits=edits["formula"],
        nontarget_constant_edits=edits["constant"],
        nontarget_text_edits=edits["text"],
        errors=err,
        regressions=reg,
        passes=passes,
        values=vals,
    )


def twice(batch):
    a = calc(batch)
    b = calc(batch)
    if a != b:
        raise ValueError("unstable double recalc")
    return a


def grade(task, submission):
    m = json.loads((R / "manifest.json").read_text())
    x = m["tasks"][task]
    g = (R / x["gold"]).read_bytes()
    b = Path(submission).read_bytes()
    p = x["probes"]
    d = twice([change(w, c) for w in (g, b) for c in p])
    return compare(cells(g), cells(b), x["targets"], d[: len(p)], d[len(p) :])


if __name__ == "__main__":
    import sys

    print(json.dumps(grade(*sys.argv[1:])))
