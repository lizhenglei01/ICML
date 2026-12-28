# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from pathlib import Path
import json, subprocess, tempfile, os, hashlib, sys, math, re, zipfile
from concurrent.futures import ThreadPoolExecutor
from pack.build_local import sheets, NS, et, sha

D = Path(__file__).resolve().parent
P = D / "private"
L = P / "local_pairs"
F = P / "recalculated_forced"


def read(p):
    return json.loads(p.read_bytes())


def save(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2, default=str))


R = {x["task"][:2]: x for x in read(D / "pack/recipes.json")}


def calc(p, out, forced=True):
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        t = Path(tmp)
        u = t / "profile/user"
        u.mkdir(parents=True)
        if forced:
            (u / "registrymodifications.xcu").write_text(
                '<oor:items xmlns:oor="urn:archive:openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>'
            )
        a = subprocess.run(
            [
                "libreoffice",
                "-env:UserInstallation=" + u.parent.as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(out),
                str(p),
            ],
            cwd=t,
            env=dict({}, TMPDIR=tmp, HOME=tmp, SAL_USE_VCLPLUGIN="svp"),
            capture_output=True,
            timeout=150,
            check=True,
        )
        assert (out / p.name).exists(), a
    return out / p.name


if __name__ == "__main__" and "--calc" in sys.argv:
    assert "7.3.7.2" in subprocess.check_output(["libreoffice", "--version"], text=True)
    with ThreadPoolExecutor(6) as pool:
        list(
            pool.map(
                lambda a: calc(*a),
                [
                    (p, d, d.name != "default")
                    for d in [F, P / "forced2", P / "default"]
                    for p in sorted(L.glob("*.workbook"))
                ],
            )
        )
    subprocess.run(
        [sys.executable, "-B", D / "pack/check_recalculated.py", F], check=True
    )


def values(p):
    d = {}
    with zipfile.ZipFile(p) as z:
        ss = (
            [
                "".join(x.itertext())
                for x in et.fromstring(z.read("xl/sharedStrings.xml"))
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        for s, f in sheets(z).items():
            for c in et.fromstring(z.read(f)).iter(NS + "c"):
                v = c.findtext(NS + "v")
                t = c.get("t", "n")
                if t == "inlineStr":
                    v = "".join(c.itertext())
                    t = "str"
                if v is None:
                    continue
                if t == "s":
                    v = ss[int(v)]
                    t = "str"
                if t == "n" and v:
                    v = float(v)
                d[s + "!" + c.get("r")] = (t, v)
    return d


def same(x, y):
    return x == y or (
        x
        and y
        and x[0] == y[0] == "n"
        and math.isclose(x[1], y[1], abs_tol=1e-6, rel_tol=1e-8)
    )


def diff(a, b):
    return sorted(k for k in a.keys() | b.keys() if not same(a.get(k), b.get(k)))


if __name__ == "__main__" and "--compare" in sys.argv:
    for p in sorted(F.glob("*.workbook")):
        a = values(p)
        b = values(P / "forced2" / p.name)
        c = values(P / "default" / p.name)
        print(p.name, len(a), a == b, len(diff(a, c)), diff(a, c)[:30], flush=True)


def health(n):
    p = L / (n + "_control.workbook")
    a = values(F / p.name)
    pattern = {
        "05": "BS![A-Z]+36$",
        "11": "BS![A-Z]+40$",
        "14": "Balance sheet![A-Z]+64$",
    }[n]
    balance = {
        k: v - (a[k[:-2] + "20"][1] if n == "11" else 0)
        for k, (t, v) in a.items()
        if re.fullmatch(pattern, k) and t == "n"
    }
    with zipfile.ZipFile(p) as z:
        wb = et.fromstring(z.read("xl/workbook.xml"))
        comments = []
        hidden = {}
        tables = []
        for path in z.namelist():
            if re.search("comments[0-9]*.xml$", path, re.I):
                comments.extend(
                    [
                        (c.get("ref"), "".join(c.itertext())[:160])
                        for c in et.fromstring(z.read(path)).iter(NS + "comment")
                    ]
                )
        for s, f in sheets(z).items():
            root = et.fromstring(z.read(f))
            hidden[s] = {
                tag: sum(x.get("hidden") in ("1", "true") for x in root.iter(NS + tag))
                for tag in ["row", "col"]
            }
            tables.extend(
                [
                    (s, dict(x.attrib))
                    for x in root.iter(NS + "f")
                    if x.get("t") == "dataTable"
                ]
            )
        return dict(
            sheets=len(sheets(z)),
            balance_deltas=balance,
            max_abs=max(map(abs, balance.values())),
            external_links=len(list(wb.iter(NS + "externalReference"))),
            hidden_sheets=[
                x.get("name")
                for x in wb.iter(NS + "sheet")
                if x.get("state", "visible") != "visible"
            ],
            hidden_names=[
                x.get("name")
                for x in wb.iter(NS + "definedName")
                if x.get("hidden") == "1"
            ],
            hidden=hidden,
            comments=comments,
            data_tables=tables,
            markers=[
                k
                for k, (t, v) in a.items()
                if t == "str"
                and re.search(
                    r"\b(omitted|control arm|golden response|ground truth)\b", v, re.I
                )
            ],
        )


if __name__ == "__main__" and "--audit" in sys.argv:
    from mega3_grader import targets, inputs

    history = read(P / "history.json")
    archives = [
        next(D.parent.glob("p0_external_sb*/external_source_cache/dec3.archive")),
        Path(
            "inputs/spreadsheetbench-v2-verified.archive"
        ),
    ]
    prefix = "spreadsheetbench-v2-verified/Financial_Model/"
    audit = dict(
        history=history,
        engine=subprocess.check_output(["libreoffice", "--version"], text=True).strip(),
        OOXMLRecalcMode=0,
        archives=[
            dict(
                name=p.name,
                sha256=sha(p.read_bytes()),
                dataset=prefix + "dataset.json" in zipfile.ZipFile(p).namelist(),
            )
            for p in archives
        ],
        checker=(P / "check.log").read_text(),
        pairs={},
    )
    assert audit["checker"].count("workbook errors 0 key output mismatches []") == 6
    for n, r in R.items():
        with zipfile.ZipFile(archives[1]) as z:
            (row,) = [
                x
                for x in json.loads(z.read(prefix + "dataset.json"))
                if x["id"] == r["task"]
            ]
            assert sha(z.read(prefix + row["golden_response_path"])) == r["sha256"]
        h = history["checks"][n]
        ok = not h["duplicates"] and not h["hash_hits"]
        a, b, c = [
            [
                values(folder / (n + "_" + arm + ".workbook"))
                for arm in ["control", "omitted"]
            ]
            for folder in (F, P / "forced2", P / "default")
        ]
        outputs = set(diff(*a))
        drift = set(diff(a[0], c[0])) | set(diff(a[1], c[1]))
        direct = set(inputs(n))
        if n == "11":
            direct.update(["BS!H29", "BS!H35"])
        if n == "14":
            direct.update(
                r["sheet"] + "!" + x + str(i) for x in "HIJKLMNO" for i in range(17, 22)
            )
        if n == "05":
            direct.update(
                k for k in a[0] if re.fullmatch("IRR Calculation![A-Z]+[6789]", k)
            )
        evidence = {
            k: dict(
                forced=[d.get(k) for d in a],
                default=[d.get(k) for d in c],
                target=k in targets(n),
                upstream=k in direct,
                downstream=k in outputs - targets(n),
            )
            for k in sorted(drift)
        }
        audit["pairs"][n] = dict(
            task="Financial_Model_" + r["task"],
            source_sha256=r["sha256"],
            health=health(n),
            dedup=ok,
            deterministic=a == b,
            forced_changes=len(outputs),
            default_changes=len(diff(*c)),
            drift=evidence,
            eligible=ok
            and a == b
            and not drift.intersection(outputs | direct | targets(n)),
        )
    save(D / "preflight_audit.json", audit)
