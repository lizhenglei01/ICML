import io, zipfile, hashlib, subprocess, tempfile, re, math, json, time
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import quote_sheetname
from openpyxl.worksheet.views import Selection
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime


def digest(b):
    return hashlib.sha256(b).hexdigest()


def key(c):
    return c.parent.title + "!" + c.coordinate


def cell(w, k):
    s, a = k.rsplit("!", 1)
    return w[s][a]


def cells(w):
    return [c for s in w for c in list(s._cells.values()) if c.value is not None]


def num(v):
    return type(v) in (int, float) and math.isfinite(v)


def close(x, y):
    return x == y or (
        num(x) and num(y) and math.isclose(x, y, rel_tol=0, abs_tol=1e-10)
    )


def read(b, data=False):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        if sum(i.file_size for i in z.infolist()) > 50000000 or len(
            set(z.namelist())
        ) != len(z.namelist()):
            raise ValueError("package size/duplicate")
        for p in z.namelist():
            if re.search(
                "vba|externalLinks|embeddings|connections.xml|activeX|macrosheet",
                p,
                re.I,
            ) or (
                p.endswith(".rels")
                and re.search(b'TargetMode=["\x27]External', z.read(p), re.I)
            ):
                raise ValueError("external or active content " + p)
    w = load_workbook(io.BytesIO(b), data_only=data)
    if not data:
        for c in cells(w):
            if c.data_type == "f" and (
                not isinstance(c.value, str)
                or re.search(
                    r"(?i)\b(RAND\w*|NOW|TODAY|OFFSET|INDIRECT|CELL|INFO|WEBSERVICE|DDE|HYPERLINK|RTD|FILTERXML)\s*\(|\[|\|",
                    c.value,
                )
            ):
                raise ValueError("unsafe/volatile " + key(c))
    return w


def pack(w):
    w.properties.creator = w.properties.lastModifiedBy = None
    w.properties.created = datetime(2000, 1, 1)
    w.properties.revision = None
    w.active = 0
    for s in w:
        for v in s.views.sheetView:
            v.topLeftCell = None
            v.tabSelected = None
            for sel in v.selection:
                sel.activeCell = "A1"
                sel.sqref = "A1"
                sel.activeCellId = None
        for c in s._cells.values():
            if c.comment:
                c.comment.author = "Reviewer"
    a = io.BytesIO()
    w.save(a)
    out = io.BytesIO()
    with zipfile.ZipFile(a) as src, zipfile.ZipFile(out, "w") as z:
        for n in sorted(src.namelist()):
            d = src.read(n)
            if n == "docProps/core.xml":
                d = re.sub(rb"\d{4}-\d\d-\d\dT[^<]+", b"2000-01-01T00:00:00Z", d)
            if n.startswith("xl/worksheets/"):
                d = re.sub(
                    rb"(<mergeCells [^>]*>)(.*?)(</mergeCells>)",
                    lambda m: m[1]
                    + b"".join(sorted(re.findall(rb"<mergeCell [^>]+/>", m[2])))
                    + m[3],
                    d,
                )
            z.writestr(zipfile.ZipInfo(n), d, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def patch(b, edits):
    w = read(b)
    for k, v in edits.items():
        cell(w, k).value = v
    return pack(w)


def cold(b):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "in.xlsx").write_bytes(b)
        r = subprocess.run(
            [
                "libreoffice",
                "-env:UserInstallation=" + (p / "profile").as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(p / "out"),
                str(p / "in.xlsx"),
            ],
            capture_output=True,
            timeout=60,
        )
        if r.returncode or not (p / "out/in.xlsx").exists():
            raise ValueError("LO conversion " + str(r.returncode))
        w = load_workbook(p / "out/in.xlsx", data_only=True)
        errors = {key(c): c.value for c in cells(w) if c.data_type == "e"}
        if errors:
            raise ValueError("LO errors " + str(errors))
        return {key(c): c.value for c in cells(w)}


class Engine:
    def __init__(self):
        self.log = []
        self.cache = {}
        assert "7.3.7.2" in subprocess.check_output(
            ["libreoffice", "--version"], text=True
        )

    def run(self, bs, fresh=False):
        def calc(b):
            item = {"sha": digest(b)}
            self.log.append(item)
            try:
                v = cold(b)
                item.update(exit=0, errors=0)
                self.cache[item["sha"]] = v
                return v
            except Exception as e:
                item.update(error=str(e))
                return e

        with ThreadPoolExecutor(4) as pool:
            results = list(
                pool.map(
                    calc,
                    (
                        bs
                        if fresh
                        else list(
                            {
                                digest(b): b for b in bs if digest(b) not in self.cache
                            }.values()
                        )
                    ),
                )
            )
        for v in results:
            if isinstance(v, Exception):
                raise v
        return results if fresh else [self.cache[digest(b)] for b in bs]


def preserve_text(w, b):
    from xml.etree import ElementTree as ET
    from openpyxl.comments import Comment
    import posixpath

    n = 0
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for i, s in enumerate(w, 1):
            p = f"xl/worksheets/_rels/sheet{i}.xml.rels"
            if p not in z.namelist():
                continue
            for link in ET.fromstring(z.read(p)):
                if not link.get("Type").endswith("/drawing"):
                    continue
                path = posixpath.normpath(
                    posixpath.join("xl/worksheets", link.get("Target"))
                ).lstrip("/")
                for anchor in ET.fromstring(z.read(path)):
                    text = "\n".join(
                        "".join(t.text or "" for t in para.findall(".//{*}t"))
                        for para in anchor.findall(".//{*}p")
                    ).strip()
                    if not text:
                        continue
                    c = s.cell(
                        1 + int(anchor.findtext("{*}from/{*}row")),
                        1 + int(anchor.findtext("{*}from/{*}col")),
                    )
                    c.comment = Comment(
                        (c.comment.text + "\n" if c.comment else "") + text, "Reviewer"
                    )
                    n += 1
    return n
