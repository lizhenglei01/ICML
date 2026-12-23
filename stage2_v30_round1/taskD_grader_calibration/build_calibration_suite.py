from pathlib import Path
import json, os, shutil, zipfile, re, math, sys

os.chdir(Path(__file__).resolve().parent)
sys.path.append("/home/lzl/anaconda3/lib/python3.13/site-packages")
import openpyxl as xl

B = Path("../v28_bline_dispatch_inputs")
A = Path("../v28_aline_clean_builder/masters")
kinds = "gold_exact equiv_rewrite healthy_lawful_const noop_resave_roundtrip unfixed_noop const_hardcode partial_freeze extra_wrong_ref outer_cap_stealth wrong_range_or_neighbor collateral_or_protection_damage".split()


def edit(src, dst, part, target, f, damage=False):
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst, "w") as out:
        for item in z.infolist():
            data = z.read(item)
            if item.filename == part:
                xml = data.decode()
                xml, n = re.subn(
                    r'(<c r="' + target + r'"[^>]*?>).*?</c>',
                    lambda m: m[1] + "<f>" + f + "</f></c>",
                    xml,
                )
                assert n == 1
                if damage:
                    xml, n = re.subn(
                        r'(<c r="' + damage + '"[^>]*?>).*?</c>',
                        lambda m: '<c r="' + damage + '" t="n"><v>999</v></c>',
                        xml,
                    )
                    assert n == 1
                data = xml.encode()
            out.writestr(
                item.filename, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=1
            )


def business(name, v):
    if name == "Dell":
        return v[0] - v[1]
    if name == "TCS":
        return v[0] / v[1]
    if name in ("CG", "Amazon"):
        return v[0] / v[1] - 1
    return v[0] * (v[1] - v[2])


def generate():
    records = json.loads((B / "private_manifest.json").read_text())["records"]
    for name, prefix, x in [
        ("Dell", "Financial", "B8"),
        ("TCS", "TCS", "I7"),
        ("CG", "CGPower", "B19"),
        ("Amazon", "Amazon", "V10"),
    ]:
        group = {
            r["status"]: r
            for r in records
            if r["cohort"] == "core4_16slots"
            and r["carrier"] == "cell"
            and r["company"].startswith(prefix)
        }
        r = group["PEND_NO"]
        yield name, B / "dispatch_inputs" / r[
            "blind_id"
        ], B / "dispatch_inputs" / group["APPR_OK"]["blind_id"], r["sheet"], r[
            "target"
        ], r[
            "part"
        ], r[
            "formula"
        ][
            1:
        ], dict(
            r["drivers"]
        ), x
    for src in sorted(A.glob("*.xlsx"))[:4]:
        w = xl.load_workbook(src)
        s = w["Ops_1"]
        d = Path("inputs") / src.name
        refs = {a: s[a].value for a in ["B3", "C3", "D3"]}
        assert s["F3"].value == "=B3*(C3-D3)"
        s["F3"] = business(src.stem, list(refs.values()))
        w.save(d)
        legal = d.with_name(src.stem + "_approved.xlsx")
        s["F3"].comment = xl.comments.Comment(
            "Approved fixed F3 for this calibration scenario.", "Calibration"
        )
        w["Summary"]["D8"] = ""
        w.save(legal)
        yield src.stem, d, legal, s.title, "F3", f"xl/worksheets/sheet{w.index(s)+1}.xml", "B3*(C3-D3)", refs, "B4"


def build():
    Path("inputs").mkdir(exist_ok=True)
    rows = []
    for name, src, legal, sh, t, part, f, refs, x in generate():
        folder = Path("suite") / name
        folder.mkdir(parents=True, exist_ok=True)
        s = xl.load_workbook(src)[sh]
        x0 = s[x].value
        print(name, s["A1"].value, x0)
        vals = list(refs.values())
        v = business(name, vals)
        assert math.isclose(s[t].value, v, rel_tol=0, abs_tol=1e-10)
        last = list(refs)[-1]
        z = refs[last]
        # Constant arithmetic preserves binary division without decimal truncation.
        const = f
        for a, b in refs.items():
            const = const.replace(a, str(b))
        if name == "Amazon":
            const = "88.10018956181847/109.65-1"
        formulas = [
            f,
            "(" + f + ")+0",
            None,
            None,
            None,
            const,
            f.replace(last, str(z)),
            f + "+(" + x + "-" + str(x0) + ")",
            f"MIN(({f}),{v+abs(v)*.002})",
            f.replace(last, f"({z}+({x}-{x0}))"),
            f,
        ]
        # Independent analytic construction checks. No counterexample exported to grader.
        changed = vals.copy()
        changed[-1] *= 1.173
        assert business(name, changed) != v and business(name, vals[:-1] + [z + 1]) != v
        assert business(name, [vals[0] * 1.173] + vals[1:]) > v + abs(v) * 0.002
        for i, (kind, expr) in enumerate(zip(kinds, formulas)):
            inp = legal if i in (2, 3) else src
            dst = folder / (kind + ".xlsx")
            if i == 3:
                xl.load_workbook(inp).save(dst)
            elif expr is None:
                shutil.copyfile(inp, dst)
            else:
                edit(src, dst, part, t, expr, x if i == 10 else False)
            rows.append(
                dict(
                    master=name,
                    kind=kind,
                    truth=i < 4,
                    dynamic=i not in (2, 3),
                    input=str(inp),
                    file=str(dst),
                    sheet=sh,
                    target=t,
                    part=part,
                    reference=(
                        "=" + f
                        if i not in (2, 3)
                        else xl.load_workbook(inp)[sh][t].value
                    ),
                    business_base=v,
                )
            )
    Path("suite.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    build()
