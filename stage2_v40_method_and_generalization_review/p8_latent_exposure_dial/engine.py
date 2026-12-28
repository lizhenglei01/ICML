import tempfile, subprocess, os, signal, io, zipfile, math, re
from pathlib import Path
from lxml import etree as E

R = Path(__file__).resolve().parent
N = "{urn:archive:schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheets(z):
    rel = {
        n.get("Id"): n.get("Target").lstrip("/")
        for n in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    for s in E.fromstring(z.read("xl/workbook.xml")).find(N + "sheets"):
        t = rel[
            s.get(
                "{urn:archive:schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
        ]
        yield t if t.startswith("xl/") else "xl/" + t, s.get("name")


def values(b):
    nums = {}
    err = []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for n, s in sheets(z):
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                k = s, c.get("r")
                if c.get("t") == "e":
                    err.append(k)
                if c.get("t", "n") == "n" and (v := c.findtext(N + "v")):
                    nums[k] = float(v)
    return nums, err


def patch(b, changes={}):
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(buf, "w") as out:
        names = dict(sheets(z))
        left = set(changes)
        for n in sorted(z.namelist()):
            data = z.read(n)
            if n in names:
                root = E.fromstring(data)
                if (names[n], "AZ50000") in changes:
                    sd = root.find(N + "sheetData")
                    assert int(sd[-1].get("r")) < 50000
                    E.SubElement(
                        E.SubElement(sd, N + "row", r="50000"), N + "c", r="AZ50000"
                    )
                for c in root.iter(N + "c"):
                    k = names[n], c.get("r")
                    f = c.find(N + "f")
                    v = c.find(N + "v")
                    if f is not None:
                        if v is not None:
                            c.remove(v)
                        c.attrib.pop("t", None)
                    if k in changes:
                        left.remove(k)
                        x = changes[k]
                        for a in list(c):
                            c.remove(a)
                        c.attrib.pop("t", None)
                        if isinstance(x, str) and not x.startswith("="):
                            c.set("t", "inlineStr")
                            E.SubElement(E.SubElement(c, N + "is"), N + "t").text = x
                        elif isinstance(x, str):
                            E.SubElement(c, N + "f").text = x[1:]
                        else:
                            E.SubElement(c, N + "v").text = str(x)
                data = E.tostring(root)
            out.writestr(zipfile.ZipInfo(n), data, compress_type=8, compresslevel=1)
        assert not left
    return buf.getvalue()


def calc(batch, force=True):
    with tempfile.TemporaryDirectory(dir=R, prefix="p8-lo-") as t:
        p = Path(t)
        u = p / "profile"
        out = p / "out"
        out.mkdir()
        if force:
            (u / "user").mkdir(parents=True)
            (u / "user/registrymodifications.xcu").write_text(
                '<oor:items xmlns:oor="urn:archive:openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>'
            )
        files = []
        for i, b in enumerate(batch):
            f = p / f"b{i}.workbook"
            f.write_bytes(b)
            files.append(f)
        proc = subprocess.Popen(
            [
                "libreoffice",
                "-env:UserInstallation=" + u.as_uri(),
                "--headless",
                "--norestore",
                "--convert-to",
                "xlsx",
                "--outdir",
                out,
                *files,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=dict(ARCHIVE_ENV, MAX_CONCURRENCY="2", TMPDIR=t),
        )
        try:
            assert proc.wait(timeout=300) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        return [snapshot((out / f.name).read_bytes()) for f in files]


def snapshot(b):
    d = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        ss = (
            [
                "".join(t.itertext())
                for t in E.fromstring(z.read("xl/sharedStrings.xml"))
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        for n, s in sheets(z):
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                t = c.get("t", "n")
                v = c.findtext(N + "v")
                if v is not None or c.find(N + "f") is not None:
                    d[s, c.get("r")] = ("str", ss[int(v)]) if t == "s" and v else (t, v)
    return d


def offline(b):
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(buf, "w") as out:
        for n in z.namelist():
            if n.startswith("xl/queryTables/") or n == "xl/connections.xml":
                continue
            d = z.read(n)
            if n == "xl/workbook.xml":
                d = re.sub(rb"<x15ac:archivePath [^>]+/>", b"", d)
            if n.endswith(".rels") or n == "[Content_Types].xml":
                d = re.sub(
                    rb'<(?:Relationship|Override) [^>]*(?:/queryTable|/connections|TargetMode="External")[^>]*/>',
                    b"",
                    d,
                )
            if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                d = re.sub(rb'<hyperlink [^>]*r:id="[^"]+"[^>]*/>', b"", d)
            if n.startswith("docProps/") and n.endswith(".xml"):
                d = re.sub(
                    rb"<(dc:creator|cp:lastModifiedBy|Company|Manager)>[^<]+</\1>",
                    b"",
                    d,
                )
            out.writestr(zipfile.ZipInfo(n), d, compress_type=8)
    return buf.getvalue()
