from engine import *
import csv, json, hashlib, collections

V = R.parent


def repository():
    return list(
        csv.DictReader(
            next(V.parent.glob("v37*/taskO*/taskO_screening_ledger.csv")).open()
        )
    )


pref = "B5_006 C030 G019 B4_012 B5_030 B8_008 B4_013 B8_060 B8_014 B10_016 G003 B10_054".split()


def src(i):
    if i == "SB01":
        with zipfile.ZipFile(
            next(
                Path("CATALOG_ROOT").glob(
                    "*/catalog/spreadsheetbench-v2-verified.archive"
                )
            )
        ) as z:
            return z.read(
                next(n for n in z.namelist() if n.endswith("/01_Education_golden.workbook"))
            )
    x = next(x for x in repository() if x["family"] == i)
    b = (V.parents[1] / x["local_file"]).read_bytes()
    assert hashlib.sha256(b).hexdigest() == x["file_sha256"]
    return b


def pool():
    for x in sorted(repository(), key=lambda x: x["family"] not in pref):
        if x["spdx_license"] == "MIT":
            yield x["family"], x["repo"], x["sheet_formula_structural_signature"], src(
                x["family"]
            )
    with zipfile.ZipFile(
        next(
            Path("CATALOG_ROOT").glob(
                "*/catalog/spreadsheetbench-v2-verified.archive"
            )
        )
    ) as z:
        for n in z.namelist():
            if "/Financial_Model/" in n and n.endswith("_golden.workbook"):
                yield "SB" + Path(n).name[:2], Path(n).name, Path(n).name, z.read(n)


selected = {
    "SB01": "M1 first franchise cohort",
    "B9_029": "M1 cumulative origin",
    "B4_012": "M2 revenue growth CHOOSE",
    "B8_014": "M2 hydrology INDEX, detached CSV import",
    "B5_006": "M3 tax burden",
    "B8_008": "M3 unit price",
}


def decision(i, reason):
    if i in selected:
        assert reason != "duplicate"
        return "selected " + selected[i] + " | clean double recalc"
    if i in ["SB05", "SB11", "SB14"]:
        return "excluded prior SB template"
    if reason.startswith("reserve"):
        return "reserve only, native signature prefilter, paired slots filled before full qualification"
    return reason


def scan():
    seen = set()
    with (R / "screening_ledger.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow(
            "id source template sha256 sheets formulas errors links tables locked_refs selectors multi reason".split()
        )
        for i, s, t, b in pool():
            h = hashlib.sha256(b).hexdigest()
            try:
                z = zipfile.ZipFile(io.BytesIO(b))
                ns = list(sheets(z))
                d = b" ".join(z.read(n) for n, _ in ns)
            except Exception:
                w.writerow([i, s, t, h] + [""] * 8 + ["invalid package"])
                continue
            fs = re.findall(rb"<f(?: [^>]*)?>([^<]+)</f>", d)
            count = len(re.findall(rb"<f[ >]", d))
            e = d.count(b't="e"')
            l = sum(n.startswith("xl/externalLinks/") for n in z.namelist())
            dt = d.count(b't="dataTable"')
            groups = [
                [x for x in fs if re.search(p, x, re.I)]
                for p in (
                    rb"\$[A-Z]+\$?\d+",
                    rb"\b(?:IF|CHOOSE|INDEX)\(",
                    rb"\d+[-+*/]\$?[A-Z]+\$?\d+",
                )
            ]
            reason = (
                "duplicate"
                if h in seen or t in seen
                else (
                    "excluded SB provenance not independently cleared"
                    if i.startswith("SB")
                    else (
                        "links/errors/table"
                        if l + e + dt
                        else (
                            "outside scale"
                            if i not in pref and not 500 <= count <= 2000
                            else "reserve, signatures only"
                        )
                    )
                )
            )
            seen.update([h, t])
            w.writerow(
                [
                    i,
                    s,
                    t,
                    h,
                    len(ns),
                    count,
                    e,
                    l,
                    dt,
                    *map(len, groups),
                    decision(i, reason),
                ]
            )
            f.flush()
            if reason.startswith("reserve"):
                print(
                    i,
                    count,
                    *[len(g) for g in groups],
                    list(
                        dict.fromkeys(x.decode() for x in groups[0] if b"AVERAGE" in x)
                    )[:2],
                    list(
                        dict.fromkeys(
                            x.decode()
                            for x in groups[1]
                            if b"CHOOSE" in x or re.search(rb"IF\(\$.*?=", x)
                        )
                    )[:2],
                    flush=True
                )


if __name__ == "__main__":
    scan()
