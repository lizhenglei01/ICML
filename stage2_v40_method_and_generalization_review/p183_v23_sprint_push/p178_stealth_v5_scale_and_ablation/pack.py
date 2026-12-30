from gates import *
import copy


def read(b):
    return xl.load_workbook(io.BytesIO(b))


def repack(b, changes):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(out, "w") as dest:
        for name in sorted(z.namelist()):
            x = changes[name] if name in changes else z.read(name)
            dest.writestr(zipfile.ZipInfo(name), x, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def patch(b, edits):
    changes = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names = [
            s.get("name")
            for s in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}sheet")
        ]
        sheets = defaultdict(dict)
        for k, x in edits.items():
            s, p = k.rsplit("!", 1)
            sheets[s][p] = x
        for s, vals in sheets.items():
            path = "xl/worksheets/sheet%d.xml" % (1 + names.index(s))
            tree = ET.fromstring(z.read(path))
            cells = {a.get("r"): a for a in tree.iter("{*}c")}
            ns = "{" + ET.QName(tree).namespace + "}"
            for p, x in vals.items():
                if p in cells:
                    a = cells[p]
                    if isinstance(x, str):
                        assert x.startswith("=") and a.find("{*}f") is not None
                        a.find("{*}f").text = x[1:]
                    else:
                        assert a.get("t", "n") == "n" and a.find("{*}f") is None
                        a.find("{*}v").text = repr(x)
                else:
                    assert type(x) == str and not x.startswith("=")
                    rr, cc = rc(p)
                    dt = tree.find("{*}sheetData")
                    assert rr > max(int(r.get("r")) for r in dt)
                    a = ET.SubElement(
                        ET.SubElement(dt, ns + "row", r=str(rr)),
                        ns + "c",
                        r=p,
                        t="inlineStr",
                    )
                    ET.SubElement(ET.SubElement(a, ns + "is"), ns + "t").text = x
                    dim = tree.find("{*}dimension")
                    if dim is not None:
                        dim.set("ref", re.sub(r"\d+$", str(rr), dim.get("ref")))
            changes[path] = ET.tostring(tree, encoding="utf-8")
    return repack(b, changes)


def stable(w):
    return {
        k: (t, dict(vars(x)) if hasattr(x, "__dict__") else x)
        for k, (t, x) in mapping(w).items()
    }


excluded = set(
    "V01 E06 B9_029 B6_021 B9_045 G010 B10_005 B5_001 B7_038 B4_012 B8_003 M01 N002 N018 N019 N028 B5_011 B4_020 B5_027 B9_011 B7_018 B10_043 B7_024".split()
)


def make(write):
    idx = index()
    allrows = {x["id"]: x for x in rows(P166 / "corpus_scan_summary.csv")}
    for p in ("p169*", "p171*", "p175*"):
        assert {
            j.name for j in (next(P.glob(p)) / "frozen_inputs").iterdir()
        } <= excluded
    assert not set(cases) & excluded
    assert len({idx[i]["source"] for i in cases}) == len(cases)
    assert not {idx[i]["source"] for i in cases} & {
        v["source"]
        for i, v in allrows.items()
        if i in excluded or v["prior"] not in ("clean", "P146")
    }
    task = (prior("B4_020", 0, "G").parent / "TASK.md").read_bytes()
    assert digest(task) == TASK_HASH
    files = {}
    books = {}
    meta = {
        "algorithm": "STRICT_NATIVE_STEALTH_V5",
        "new_calls": 0,
        "excluded_ids": sorted(excluded),
        "TASK_sha256": TASK_HASH,
        "cases": {},
        "beacons": {},
        "files": files,
    }

    def put(rel, b):
        p = D / rel
        if write:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
        else:
            assert p.read_bytes() == b, rel
        files[rel] = digest(b)

    def putinput(rel, b):
        put(rel + "/input.xlsx", b)
        put(rel + "/TASK.md", task)

    for i, (targets, d, key) in cases.items():
        print("native", i, flush=True)
        raw = source(i).read_bytes()
        assert digest(raw) == idx[i]["sha256"]
        w = read(raw)
        orig = stable(w)
        base = encode(clean(read(raw), i))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            orig_names = ET.fromstring(z.read("xl/workbook.xml")).find(
                "{*}definedNames"
            )
        if orig_names is not None:
            with zipfile.ZipFile(io.BytesIO(base)) as z:
                tree = ET.fromstring(z.read("xl/workbook.xml"))
            tree.replace(tree.find("{*}definedNames"), orig_names)
            base = repack(base, {"xl/workbook.xml": ET.tostring(tree)})
        assert xml_names(base) == xml_names(raw)
        norm = stable(read(base))
        removed = set(orig) - set(norm)
        for k in removed:
            assert orig[k][0] == "s" and re.fullmatch("https?://\\S+", orig[k][1])
        assert {k: orig[k] for k in orig if k not in removed} == norm, [
            (k, str(x)[:60], str(norm.get(k))[:60])
            for k, x in orig.items()
            if k not in removed and norm.get(k) != x
        ][:3]
        gates = gate(i, w, base)
        ff = {k: orig[k][1] for k in targets}
        gg = {k: strip(i, x) for k, x in ff.items()}
        assert all(orig[k][0] == "n" for k in d)
        meta["cases"][i] = {
            "source_sha256": digest(raw),
            "family_sha256": digest(idx[i]["source"].encode()),
            "gate": gates,
            "url_removed": len(removed),
            "F": ff,
            "G": gg,
            "drivers": d,
            "aggregate": key,
        }
        for v, env in enumerate(VER):
            f = patch(base, {k: x[v] for k, x in d.items()})
            g = patch(f, gg)
            for mode, b in [("gold", f), ("input", g)]:
                privacy(b)
                put(f"private/{i}/{env}/{mode}.xlsx", b)
            if v < 3:
                putinput(f"frozen_inputs/{i}/{env}", g)
            books[i, v] = (f, g, dims(w), ff, gg, next(iter(d)), None)
    for i, (k, note, driver) in beacons.items():
        print("beacon", i, flush=True)
        for v in range(4):
            pair = [prior(i, v, x).read_bytes() for x in "FG"]
            a, b = map(read, pair)
            x, y = stable(a), stable(b)
            assert x.keys() == y.keys()
            t = [p for p in x if x[p] != y[p]]
            assert t and all(x[p][0] == y[p][0] == "f" for p in t)
            assert not notes(b) and k not in y
            f, g = [patch(z, {k: note}) for z in pair]
            for j, z in enumerate((f, g)):
                privacy(z)
                bw = read(z)
                assert stable(bw) == {**(x, y)[j], k: ("s", note)} and notes(bw) == {
                    k: note
                }
                assert xml_names(z) == xml_names(pair[j])
            books[i, v] = (
                f,
                g,
                dims(bw),
                {p: x[p][1] for p in t},
                {p: y[p][1] for p in t},
                driver,
                pair,
            )
            if not v:
                putinput(f"ablation_beacons/{i}/V0_Beacon", g)
                meta["beacons"][i] = {
                    "note_cell": k,
                    "note": note,
                    "policy_note_leak": [0, 1],
                    "changed_cells": 1,
                    "formula_edits": 0,
                    "numeric_edits": 0,
                    "V0_Hidden_sha256": digest(pair[1]),
                    "targets": t,
                }
    for top in ["frozen_inputs", "private", "ablation_beacons"]:
        assert {str(p.relative_to(D)) for p in (D / top).rglob("*") if p.is_file()} == {
            k for k in files if k.startswith(top + "/")
        }
    return books, meta


from native import rows
