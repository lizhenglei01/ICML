import os

os.environ.setdefault("MAX_CONCURRENCY", "1")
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


def exact_equal(x, y):
    return isinstance(x, bool) == isinstance(y, bool) and x == y


def close(x, y):
    if isinstance(x, bool) != isinstance(y, bool):
        return False
    return exact_equal(x, y) or (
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
                    r"(?i)\b(RAND\w*|NOW|TODAY|INDIRECT|CELL|INFO|WEBSERVICE|DDE|HYPERLINK|RTD|FILTERXML)\s*\(|\[|\|",
                    c.value,
                )
            ):
                raise ValueError("unsafe/volatile " + key(c))
            if c.data_type == "f" and re.search(r"(?i)\bOFFSET\s*\(", c.value):
                bounded_offset(c)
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
            d = src.read(n).replace(b"Microsoft Yi Baiti", b"Yi Baiti")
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

        with ThreadPoolExecutor(1) as pool:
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


def bounded_offset(c):
    m = re.fullmatch(r"=OFFSET\(([A-Z]+[0-9]+),\$([A-Z]+)\$([0-9]+),0\)", c.value)
    if not m:
        raise ValueError("dynamic OFFSET")
    driver = c.parent[m[2] + m[3]]
    if type(driver.value) != int or abs(driver.value) > 1000:
        raise ValueError("nonconstant OFFSET")
    return driver, c.parent[m[1]].offset(row=driver.value)


from lxml import etree as ET
import posixpath


def patch(b, edits, blind=False):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as src, zipfile.ZipFile(out, "w") as z:
        rel = {
            x.get("Id"): posixpath.normpath(
                posixpath.join("xl", x.get("Target"))
            ).lstrip("/")
            for x in ET.fromstring(src.read("xl/_rels/workbook.xml.rels"))
        }
        sheets = {
            rel[next(v for k, v in x.attrib.items() if k.endswith("}id"))]: x.get(
                "name"
            )
            for x in ET.fromstring(src.read("xl/workbook.xml")).findall(".//{*}sheet")
        }
        found = set()
        if blind:
            w = read(b)
        for n in sorted(src.namelist()):
            d = src.read(n).replace(b"Microsoft Yi Baiti", b"Yi Baiti")
            if blind and n == "xl/calcChain.xml":
                continue
            if blind and (
                n.endswith(".rels")
                or n == "[Content_Types].xml"
                or n.startswith("docProps/")
                or n == "xl/workbook.xml"
                or re.search("comments.*xml$", n, re.I)
            ):
                xml = ET.fromstring(d)
                if n.startswith("docProps/"):
                    xml.clear()
                for a in list(xml.iter()):
                    if "calcChain" in (a.get("Type", "") + a.get("PartName", "")):
                        a.getparent().remove(a)
                    if a.tag.endswith("}author"):
                        a.text = "Reviewer"
                    if a.tag.endswith("}workbookView"):
                        a.set("activeTab", "0")
                    if a.tag.endswith("}calcPr"):
                        a.set("fullCalcOnLoad", "1")
                        a.set("calcMode", "auto")
                d = ET.tostring(xml)
            if n in sheets and (
                blind or any(k.rsplit("!", 1)[0] == sheets[n] for k in edits)
            ):
                xml = ET.fromstring(d)
                ns = xml.tag.split("}")[0] + "}"
                if blind:
                    for a in xml.findall(".//{*}selection"):
                        a.set("activeCell", "A1")
                        a.set("sqref", "A1")
                        a.attrib.pop("activeCellId", None)
                    for a in xml.findall(".//{*}sheetView"):
                        a.attrib.pop("tabSelected", None)
                        a.attrib.pop("topLeftCell", None)
                for a in xml.iter(ns + "c"):
                    k = sheets[n] + "!" + a.get("r")
                    f = a.find(ns + "f")
                    if blind and f is not None:
                        if f.get("t") == "shared":
                            f.clear()
                            f.text = cell(w, k).value[1:]
                        v = a.find(ns + "v")
                        if v is not None:
                            a.remove(v)
                    if k in edits:
                        found.add(k)
                        x = edits[k]
                        a.attrib.pop("t", None)
                        for child in list(a):
                            if child.tag in [ns + "f", ns + "v", ns + "is"]:
                                a.remove(child)
                        if x is not None:
                            tag, val = (
                                ("f", x[1:])
                                if isinstance(x, str) and x.startswith("=")
                                else ("v", str(x))
                            )
                            node = ET.Element(ns + tag)
                            node.text = val
                            a.insert(0, node)
                d = ET.tostring(xml)
            z.writestr(zipfile.ZipInfo(n), d, zipfile.ZIP_DEFLATED)
    if found != set(edits):
        raise ValueError("missing patch cell")
    return out.getvalue()
