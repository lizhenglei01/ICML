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
    if type(x) is bool or type(y) is bool:
        return False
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
                    r"(?i)\b(RAND\w*|NOW|TODAY|INDIRECT|CELL|INFO|WEBSERVICE|DDE|HYPERLINK|RTD|FILTERXML)\s*\(|\[|\|",
                    c.value,
                )
            ):
                raise ValueError("unsafe/volatile " + key(c))
            if c.data_type == "f" and re.search(r"(?i)\bOFFSET\s*\(", c.value):
                # Match only the builder's single bounded, constant-driver OFFSET.
                match = re.fullmatch(
                    r"=OFFSET\(([A-Z]+[0-9]+),\$([A-Z]+)\$([0-9]+),0\)", c.value
                )
                if not match:
                    raise ValueError("dynamic OFFSET")
                driver = c.parent[match[2] + match[3]].value
                if type(driver) is not int or abs(driver) > 1000:
                    raise ValueError("nonconstant OFFSET")
                c.parent[match[1]].offset(row=driver)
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
    # Change only requested cells. Avoid round-tripping unrelated numeric inputs,
    # drawing objects, and comment metadata through openpyxl.
    import posixpath
    from lxml import etree as ET

    def parse(data):
        return ET.fromstring(
            data, parser=ET.XMLParser(resolve_entities=False, no_network=True)
        )

    found = set()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as src, zipfile.ZipFile(out, "w") as z:
        paths = {
            x.get("Id"): posixpath.normpath(
                posixpath.join("xl", x.get("Target"))
            ).lstrip("/")
            for x in parse(src.read("xl/_rels/workbook.xml.rels"))
        }
        sheets = {
            paths[
                next(v for k, v in sheet.attrib.items() if k.endswith("}id"))
            ]: sheet.get("name")
            for sheet in parse(src.read("xl/workbook.xml")).findall(".//{*}sheet")
        }
        for name in sorted(src.namelist()):
            data = src.read(name)
            if name in sheets and any(
                k.rsplit("!", 1)[0] == sheets[name] for k in edits
            ):
                tree = parse(data)
                ns = tree.tag.split("}")[0] + "}"
                for node in tree.iter(ns + "c"):
                    k = sheets[name] + "!" + node.get("r")
                    if k not in edits:
                        continue
                    found.add(k)
                    value = edits[k]
                    node.attrib.pop("t", None)
                    for child in list(node):
                        if child.tag in (ns + "v", ns + "f", ns + "is"):
                            node.remove(child)
                    if isinstance(value, str) and value.startswith("="):
                        tag, text = "f", value[1:]
                    elif num(value):
                        tag, text = "v", str(value)
                    else:
                        raise ValueError("invalid probe value")
                    child = ET.Element(ns + tag)
                    child.text = text
                    node.insert(0, child)
                data = ET.tostring(tree)
            z.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED)
    if found != set(edits):
        # Legacy blank completion targets may have no serialized cell.
        if not all(
            isinstance(edits[k], str) and edits[k].startswith("=") or num(edits[k])
            for k in set(edits) - found
        ):
            raise ValueError("invalid missing cell")
        w = read(b)
        for k, v in edits.items():
            cell(w, k).value = v
        return pack(w)
    return out.getvalue()


class FormulaErrors(ValueError):
    """Successful LO conversion with spreadsheet errors in the result."""

    def __init__(self, errors):
        self.formula_errors = [
            {"cell": k, "error": v} for k, v in sorted(errors.items())
        ]
        super().__init__("LO errors " + str(errors))


def cold(b):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p / "in.xlsx").write_bytes(b)
        r = subprocess.run(
            [
                "flock","-x","/tmp/icml_v32_lo.lock","libreoffice",
                "-env:UserInstallation=" + (p / "profile").as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(p / "out"),
                str(p / "in.xlsx"),
            ],
            capture_output=True,
            timeout=600,
        )
        if r.returncode or not (p / "out/in.xlsx").exists():
            raise ValueError("LO conversion " + str(r.returncode))
        w = load_workbook(p / "out/in.xlsx", data_only=True)
        errors = {key(c): c.value for c in cells(w) if c.data_type == "e"}
        # Some Calc exports encode Err:522 as a cached string. Ignore literal labels.
        codes = {
            key(c): c.value
            for c in cells(w)
            if isinstance(c.value, str) and re.fullmatch(r"Err:\s*\d+", c.value)
        }
        if codes:
            formulas = load_workbook(p / "out/in.xlsx", data_only=False)
            errors.update(
                {k: v for k, v in codes.items() if cell(formulas, k).data_type == "f"}
            )
        if errors:
            raise FormulaErrors(errors)
        return {key(c): c.value for c in cells(w)}


class Engine:
    def __init__(self):
        self.log = []
        self.cache = {}
        assert "7.3.7.2" in subprocess.check_output(
            ["flock","-x","/tmp/icml_v32_lo.lock","libreoffice", "--version"], text=True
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
            except FormulaErrors as e:
                item.update(
                    exit=0,
                    errors=len(e.formula_errors),
                    formula_errors=e.formula_errors,
                )
                return e
            except Exception as e:
                item.update(error=str(e))
                return e

        with ThreadPoolExecutor(2) as pool:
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
