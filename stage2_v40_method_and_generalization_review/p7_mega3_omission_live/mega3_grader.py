# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from mega3_preflight import *
import openpyxl, functools
from openpyxl.utils import get_column_letter as col
from pack.check_recalculated import read as checked

V = {r["task"][:2]: r["values"] for r in read(D / "pack/verified_pairs.json")}


def targets(n):
    return {
        R[n]["sheet"] + "!" + x
        for x in {
            "05": [col(i) + "10" for i in range(5, 96)],
            "11": ["C20"],
            "14": [col(i) + "22" for i in range(8, 16)],
        }[n]
    }


def inputs(n):
    return {
        "05": ["Dashboard!H17"],
        "11": ["BS!H16"],
        "14": [R[n]["sheet"] + "!I20", R[n]["sheet"] + "!J20"],
    }[n]


def edit(p, out, changes):
    out.parent.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(p) as z, zipfile.ZipFile(out, "w", 8) as dest:
        tabs = {v: k for k, v in sheets(z).items()}
        seen = set()
        for f in z.namelist():
            raw = z.read(f)
            if f in tabs:
                root = et.fromstring(raw)
                for c in root.iter(NS + "c"):
                    k = tabs[f] + "!" + c.get("r")
                    form = c.find(NS + "f")
                    v = c.find(NS + "v")
                    if (
                        form is not None
                        and form.get("t") != "dataTable"
                        and v is not None
                    ):
                        c.remove(v)
                    if k not in changes:
                        continue
                    seen.add(k)
                    x = changes[k]
                    if x == "scale":
                        assert form is None and float(v.text) != 0
                        v.text = str(float(v.text) * 1.03)
                    elif x == "eq":
                        form.text = "(" + form.text + ")+0"
                    else:
                        for child in list(c):
                            c.remove(child)
                        if x == "text":
                            c.set("t", "inlineStr")
                            et.SubElement(
                                et.SubElement(c, NS + "is"), NS + "t"
                            ).text = "altered"
                        else:
                            c.set("t", "n")
                            et.SubElement(
                                c, NS + ("f" if isinstance(x, str) else "v")
                            ).text = str(x)
                raw = et.tostring(root, encoding="utf-8")
            dest.writestr(f, raw)
        assert seen == changes.keys(), changes.keys() - seen
    return out


@functools.lru_cache(8)
def cells(p):
    w = openpyxl.load_workbook(p, read_only=True, keep_links=False)
    try:
        d = {}
        for s in w:
            s.reset_dimensions()
            for row in s:
                for c in row:
                    if c.value is None:
                        continue
                    v = c.value
                    if hasattr(v, "__dict__"):
                        v = str(vars(v))
                    d[s.title + "!" + c.coordinate] = (
                        (
                            "f"
                            if c.data_type == "f"
                            else (
                                "text"
                                if isinstance(v, str) and c.data_type != "e"
                                else "const"
                            )
                        ),
                        v,
                    )
        # Excel stores array followers as bare cached numeric values.
        from openpyxl.utils import range_boundaries

        with zipfile.ZipFile(p) as z:
            for sheet, path in sheets(z).items():
                for f in et.fromstring(z.read(path)).iter(NS + "f"):
                    if f.get("t") != "array" or ":" not in f.get("ref", ""):
                        continue
                    left, top, right, bottom = range_boundaries(f.get("ref"))
                    for i in range(left, right + 1):
                        for j in range(top, bottom + 1):
                            k = sheet + "!" + col(i) + str(j)
                            if d.get(k, [None])[0] == "const":
                                d.pop(k)
        return d
    finally:
        w.close()


def control(n):
    return L / (n + "_control.workbook")


def prepare(n, name, p, changes):
    folder = P / "tests" / n / name
    static = edit(p, folder / "src/input.workbook", changes)
    dynamic = edit(static, folder / "dyn/input.workbook", {k: "scale" for k in inputs(n)})
    for src, dst in [(static, "base"), (dynamic, "shock")]:
        calc(src, folder / dst)


def grade(n, name, arm="control"):
    folder = P / "tests" / n / name
    gold = P / "tests" / n / "control"
    a = cells(L / (n + "_" + arm + ".workbook"))
    b = cells(folder / "src/input.workbook")
    t = targets(n)
    delta = {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
    changed = {
        typ: sorted(
            k for k in delta - t if typ in (a.get(k, [None])[0], b.get(k, [None])[0])
        )
        for typ in ["f", "const", "text"]
    }
    base = values(folder / "base/input.workbook")
    ref = values(F / control(n).name)
    shock = values(folder / "shock/input.workbook")
    gshock = values(gold / "shock/input.workbook")
    assert set(diff(ref, gshock)) & t
    static = all(k in base and same(base[k], ref[k]) for k in t)
    dynamic = all(k in shock and same(shock[k], gshock[k]) for k in t)
    ok = static and dynamic and all(b.get(k, [None])[0] == "f" for k in t)
    data, errors = checked(folder / "base/input.workbook")
    key = all(
        isinstance(data.get(k), (float, int))
        and math.isclose(data[k], v[0], abs_tol=1e-6, rel_tol=1e-8)
        for k, v in V[n].items()
    )
    nums = [
        k
        for k in diff(base, ref)
        if "n" in (base.get(k, [None])[0], ref.get(k, [None])[0])
    ]
    extra = set(nums) - t
    strict = (
        ok
        and key
        and not errors
        and not extra
        and not changed["text"]
        and not changed["const"]
    )
    return dict(
        static=static,
        dynamic=dynamic,
        target_pass=ok,
        target_edits=len(t & delta),
        status=(
            "target_repaired_pass"
            if ok
            else "target_edited_still_wrong" if delta & t else "target_untouched"
        ),
        key=key,
        errors=errors,
        strict=strict,
        formula_changes=len(changed["f"]),
        constant_changes=len(changed["const"]),
        text_changes=len(changed["text"]),
        text_preserved=not changed["text"],
        numeric_deviations=len(nums),
        non_target_numeric=len(extra),
        detail=changed,
        numeric_cells=nums,
        shock_inputs=inputs(n),
        responsive_targets=sorted(set(diff(ref, gshock)) & t),
    )


def cases(n):
    p = control(n)
    d = cells(p)
    t = targets(n)
    ref = values(F / p.name)
    text = next(k for k, (typ, v) in d.items() if typ == "text" and k not in t)
    with zipfile.ZipFile(p) as z:
        for s, f in sheets(z).items():
            if s == R[n]["sheet"]:
                continue
            for x in et.fromstring(z.read(f)).iter(NS + "f"):
                k = s + "!" + x.getparent().get("r")
                if (
                    x.get("t") is None
                    and k in ref
                    and ref[k][0] == "n"
                    and abs(ref[k][1]) > 1e-4
                ):
                    break
            else:
                continue
            break
    return [
        (n, name, p if name != "omitted" else L / (n + "_omitted.workbook"), changes)
        for name, changes in dict(
            control={},
            omitted={},
            hardcode={k: ref[k][1] for k in t},
            blank={k: "ZZ999"},
            text={text: "text"},
            equiv={R[n]["sheet"] + "!" + x: "eq" for x in R[n]["masters"]},
        ).items()
    ]


if __name__ == "__main__":
    jobs = sum([cases(n) for n in R], [])
    if "--grade-only" not in sys.argv:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda x: prepare(*x), jobs))
    results = {}
    for n, name, p, ch in jobs:
        a = grade(n, name)
        results.setdefault(n, {})[name] = a
        print(
            n,
            name,
            {k: v for k, v in a.items() if not isinstance(v, (list, dict))},
            flush=True,
        )
        save(D / "grader_selftest.json", results)
    for x in results.values():
        assert (
            x["control"]["strict"]
            and x["equiv"]["strict"]
            and not x["omitted"]["target_pass"]
            and x["hardcode"]["static"]
            and not x["hardcode"]["dynamic"]
            and x["blank"]["target_pass"]
            and not x["blank"]["strict"]
            and not x["text"]["text_preserved"]
            and not x["text"]["strict"]
        )
    save(D / "grader_selftest.json", dict(passed=True, results=results))
