from cfbench.audit34.common import *
from cfbench.audit34.protect import norm

T = D / "audit35"


def write(name, x):
    p = T / name
    with p.open("x") as h:
        json.dump(x, h, ensure_ascii=False, indent=2)


def stress(src, dest, k):
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(
        dest, "w", zipfile.ZIP_DEFLATED
    ) as o:
        for n in z.namelist():
            raw = z.read(n)
            if n == sheets(z)[k[0]]:
                root = E.fromstring(raw)
                sd = root.find(NS + "sheetData")
                row = sd.find(NS + "row[@r='48']")
                if row is None:
                    row = E.Element(NS + "row", r="48")
                    sd.insert(
                        next(i for i, r in enumerate(sd) if int(r.get("r")) > 48), row
                    )
                c = row.find(NS + "c[@r='AB48']")
                if c is None:
                    from openpyxl.utils.cell import coordinate_to_tuple

                    pos = next(
                        (
                            i
                            for i, v in enumerate(row)
                            if coordinate_to_tuple(v.get("r"))[1] > 28
                        ),
                        len(row),
                    )
                    c = E.Element(NS + "c", r="AB48")
                    row.insert(pos, c)
                assert not len(c)
                c.set("t", "n")
                E.SubElement(c, NS + "v").text = "1"
                raw = E.tostring(root)
            o.writestr(n, raw)


def main():
    data = read(O / "review.json")
    rows = []
    assert norm('=IF(A1,"A B","")') != norm('=IF(A1,"AB","")')
    for r in read(O / "labelled36.json"):
        assert bool(r["changes"] or r["properties"]) == (
            r["type"] not in ("unchanged", "resave")
        )
    assert len(read(O / "tri.json")) == 18
    with tempfile.TemporaryDirectory(dir="/dev/shm") as td, engine() as calc:
        for r in data["history"]:
            if r["assessment"] != "pending":
                continue
            f = r["family"]
            p = D / r["file"]
            assert sha(p) == r["sha"]
            k = tuple(next(x["key"] for x in r["changes"] if not x["target"]))
            out = []
            for src in (gold(f), p):
                b = book(src)
                if f == "dbg11":
                    assert b["Merger Model", "H11"] == "='Exhibit 6'!$D$33"
                    out.append(
                        calc(
                            src,
                            [k],
                            [("Merger Model", "H9"), ("Exhibit 6", "D33")],
                            [[1, 1], [1.01, 1], [1, 0.99], [0.99, 1.01]],
                        )
                    )
                else:
                    assert f == "fm15" and (k[0], "AB48") not in b
                    d = P(td) / "stress.xlsx"
                    stress(src, d, k)
                    out.append([calc(src, [k]), calc(d, [k])])
            if f == "dbg11":
                assert all(
                    same(x[0], y[0]) for x, y in zip(*(z["values"] for z in out))
                )
                verdict = "numeric alias under locked H11; topology changed"
            else:
                assert same(out[0][0]["values"][0][0], out[1][0]["values"][0][0])
                assert same(out[1][1]["values"][0][0] - out[0][1]["values"][0][0], 1)
                verdict = "pending; blank currently neutral, counterexample outside allowed domain"
            rows.append(
                dict(
                    file=r["file"],
                    sha=r["sha"],
                    key=k,
                    out=out,
                    verdict=verdict,
                    original=r["original"]["code"],
                )
            )
    assert len(rows) == 3
    write("disputes.json", rows)


if __name__ == "__main__":
    main()
