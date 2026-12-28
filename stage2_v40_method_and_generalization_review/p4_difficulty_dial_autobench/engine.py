from os import environ
import tempfile, subprocess, os, signal, io, zipfile, math, re
from pathlib import Path
from lxml import etree as E

R = Path(__file__).resolve().parent
N = "{http\x3a//schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheets(z):
    rel = {
        n.get("Id"): n.get("Target").lstrip("/")
        for n in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    for s in E.fromstring(z.read("xl/workbook.xml")).find(N + "sheets"):
        t = rel[
            s.get(
                "{http\x3a//schemas.openxmlformats.org/officeDocument/2006/relationships}id"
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
                        if isinstance(x, str):
                            E.SubElement(c, N + "f").text = x[1:]
                        else:
                            E.SubElement(c, N + "v").text = str(x)
                data = E.tostring(root)
            out.writestr(zipfile.ZipInfo(n), data, compress_type=8, compresslevel=1)
        assert not left
    return buf.getvalue()


def calc(batch, force=True):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="dial-lo-") as t:
        p = Path(t)
        u = p / "profile"
        out = p / "out"
        out.mkdir()
        if force:
            (u / "user").mkdir(parents=True)
            (u / "user/registrymodifications.xcu").write_text(
                '<oor:items xmlns:oor="http\x3a//openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>'
            )
        files = []
        for i, b in enumerate(batch):
            f = p / f"b{i}_asset"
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
            env=dict(environ, MAX_CONCURRENCY="2"),
        )
        try:
            assert proc.wait(timeout=120 + 10 * len(files)) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        return [values((out / f.name).read_bytes()) for f in files]


def diff(a, b):
    return {
        k
        for k in a.keys() | b.keys()
        if k not in a or k not in b or not abs(a[k] - b[k]) <= 1e-9
    }
