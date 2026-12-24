from run_m2plus_v328 import f
import sanitizer_v328 as s
import io, zipfile
from lxml import etree as ET


def book(url=None, formula="=A1*2"):
    w = f.openpyxl.Workbook()
    ws = w.active
    ws["A1"] = 21
    ws["B1"] = formula
    ws["C1"] = "visible label"
    if url:
        ws["C1"].hyperlink = url
    buf = io.BytesIO()
    w.save(buf)
    return buf.getvalue()


def inject(raw, name, body):
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(buf, "w") as out:
        for n in z.namelist():
            out.writestr(n, z.read(n))
        out.writestr(name, body)
    return buf.getvalue()


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("unsafe input passed")


def controls():
    raw = book("https://example.com")
    for target in (
        "http://example.com",
        "mailto:test@example.com",
        "https://example.com",
    ):
        r = {}
        clean = s.strip_links(book(target), r)
        assert r == dict(stripped=1, removed_nodes=1)
        with zipfile.ZipFile(io.BytesIO(clean)) as z:
            assert b"hyperlinks" not in z.read("xl/worksheets/sheet1.xml")
            assert b"External" not in z.read("xl/worksheets/_rels/sheet1.xml.rels")
        w = f.san.read(clean)
        assert [c.value for c in w.active[1]] == [21, "=A1*2", "visible label"]
    negative = [
        book(formula="=[other.xlsx]Sheet1!A1"),
        book(formula="=cmd|'dummy'!A1"),
        book("file:///other.xlsx"),
        book("../other.xlsx"),
        book("ftp://example.com"),
        inject(raw, "xl/vbaProject.bin", b"example"),
        inject(raw, "xl/embeddings/object.bin", b"example"),
        inject(raw, "xl/externalLinks/externalLink1.xml", b"<externalLink/>"),
        inject(raw, "xl/object.xml", b"<oleObject/>"),
        inject(raw, "xl/dde.xml", b"<ddeLink/>"),
    ]
    for kind in ("externalLink", "image", "oleObject"):
        negative.append(
            inject(
                raw,
                "xl/_rels/test.xml.rels",
                f'<Relationships xmlns="{s.PKG}"><Relationship Id="rId1" TargetMode="External" Type="{s.REL}/{kind}" Target="https://example.com"/></Relationships>',
            )
        )
    for b in negative:
        reject(s.strip_links, b, {})
    baseline = {"Sheet!A1": "#REF!"}
    for observed in ({}, {"Sheet!A1": "#N/A"}, {"Sheet!A2": "#REF!"}):
        reject(
            f.judge.check_batch,
            {"B": False},
            {"B": {}},
            {"B": observed},
            baseline,
            {"Sheet!B1"},
        )
    reject(
        f.judge.check_batch,
        {"A": True},
        {"A": {}},
        {"A": baseline},
        baseline,
        {"Sheet!B1"},
    )
    data, log = f.judge.batch(dict(linked=raw, stripped=clean))
    assert log["exit"] == 0 and log["errors"] == dict(linked={}, stripped={})
    assert data["linked"] == data["stripped"] and data["linked"]["Sheet!B1"] == 42
    print(
        "PASS web controls, recalculation 42, rejected",
        len(negative),
        "unsafe packages",
    )
