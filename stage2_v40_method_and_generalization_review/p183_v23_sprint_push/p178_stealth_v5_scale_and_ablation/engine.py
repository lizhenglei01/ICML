import sys

sys.dont_write_bytecode = True
import tempfile, os, subprocess, datetime, io, math
from concurrent.futures import ThreadPoolExecutor
import openpyxl as xl
import openpyxl.cell._writer as _writer
from openpyxl.compat import safe_string

# Avoid openpyxl rounding source numeric literals at 16 significant digits.
_writer.safe_string = lambda x: (
    repr(x) if type(x) is float and math.isfinite(x) else safe_string(x)
)
from native import (
    D,
    P,
    P166,
    source,
    index,
    rc,
    col,
    ET,
    Counter,
    re,
    json,
    hashlib,
    zipfile,
    Path,
)
from functools import lru_cache
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import range_boundaries

VER = ["V0_Hidden", "V1_Math", "V2_Symptom", "V3_Stress"]


def get(w, k):
    s, p = k.rsplit("!", 1)
    return w[s][p]


def calc(jobs):
    with tempfile.TemporaryDirectory(prefix="p178-run-") as td:
        env = dict(
            os.environ,
            HOME=td,
            TMPDIR=td,
            XDG_CONFIG_HOME=td,
            XDG_CACHE_HOME=td,
            MAX_CONCURRENCY="1",
            LC_ALL="C.UTF-8",
            TZ="Asia/Shanghai",
            SAL_USE_VCLPLUGIN="svp",
        )
        result = json.loads(
            subprocess.check_output(
                ["<SYSTEM_BIN>/python3", "-B", str(D / "lo_grid.py")],
                input=json.dumps(jobs).encode(),
                env=env,
            )
        )
    return {
        k: {
            f"{s}!{col(j)}{i}": x
            for s, grid in g.items()
            for i, row in enumerate(grid, 1)
            for j, x in enumerate(row, 1)
        }
        for k, g in result.items()
    }


TASK_HASH = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"
ATOL = 1e-9


def digest(b):
    return hashlib.sha256(b).hexdigest()


def clean(w, t):
    w.properties.creator = None
    w.properties.lastModifiedBy = None
    w.properties.created = datetime.datetime(2000, 1, 1)
    w._external_links = []
    for sheet in w:
        sheet._images = []
    for s in w:
        for a in list(s._cells.values()):
            if a.comment:
                a.comment = None
            if a.hyperlink:
                a.hyperlink = None
            if a.data_type == "s" and re.fullmatch(r"https?://\S+", a.value):
                a.value = None

    return w


def encode(w):
    raw = io.BytesIO()
    w.save(raw)
    out = io.BytesIO()
    with zipfile.ZipFile(raw) as z, zipfile.ZipFile(out, "w") as dest:
        for name in sorted(z.namelist()):
            b = z.read(name)
            if name == "docProps/core.xml" or name.startswith(
                ("xl/worksheets/sheet", "xl/charts/")
            ):
                tree = ET.fromstring(b)
                for el in tree.xpath(
                    '//*[local-name()="creator" or local-name()="lastModifiedBy" or local-name()="modified" or local-name()="numCache" or local-name()="strCache" or local-name()="multiLvlStrCache"]'
                ):
                    el.getparent().remove(el)
                for cell in tree.iter("{*}c"):
                    if cell.find("{*}f") is not None:
                        for val in cell.findall("{*}v"):
                            cell.remove(val)
                b = ET.tostring(tree, encoding="utf-8")
            if name == "xl/workbook.xml" and b"'Summary'!$C$2:$O$19" in b:
                b = b.replace(b"'Summary'!$C$2:$O$19", b"Summary!$C$2:$O$19")
            dest.writestr(zipfile.ZipInfo(name), b, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def privacy(b):
    hits = []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for name in z.namelist():
            assert name.endswith((".xml", ".rels")), name
            if re.search("externalLinks|comments|customXml|vbaProject", name, re.I):
                hits.append(name)
            tree = ET.fromstring(z.read(name))
            for el in tree.iter():
                key = ET.QName(el).localname
                if (
                    key
                    in (
                        "creator",
                        "lastModifiedBy",
                        "author",
                        "authors",
                        "numCache",
                        "strCache",
                        "multiLvlStrCache",
                        "externalReference",
                        "hyperlink",
                    )
                    or el.get("TargetMode") == "External"
                ):
                    hits.append((name, key))
                if (
                    key == "c"
                    and el.find("{*}f") is not None
                    and el.find("{*}v") is not None
                ):
                    hits.append((name, el.get("r")))
                for value in [el.text or "", *el.attrib.values()]:
                    if value.startswith(
                        (
                            "http://schemas.",
                            "http://purl.org/",
                            "http://www.w3.org/",
                            "http://schemas.microsoft.",
                        )
                    ) and key in ("Relationship", "graphicData"):
                        continue
                    if LEAK.search(value):
                        hits.append((name, key, value[:70]))
    assert not hits, hits[:5]
    return len(hits)


LEAK = re.compile(
    r"(?i)(?:[a-z]:[\\/]|/(?:home|media|Users|mnt|tmp|var|opt|root|Volumes|private)/|https?://|file:[\\/]|mailto:|[\w.+-]+@[\w.-]+\.\w+|shujaat raza|fin-model-edits|gold\.xlsx|p17[35]_|V[0123]_(?:hidden|math|symptom|stress)|answer.key|ground.truth|buggy|fault.inject)"
)


def mapping(w):
    return {
        s.title + "!" + a.coordinate: (a.data_type, a.value)
        for s in w
        for a in s._cells.values()
        if a.value is not None
    }


def version():
    with tempfile.TemporaryDirectory(prefix="p178-version-") as temp:
        s = subprocess.check_output(
            [
                "libreoffice",
                "-env:UserInstallation=" + Path(temp).as_uri(),
                "--version",
            ],
            text=True,
        ).strip()
    assert "LibreOffice 7.3.7.2 " in s
    return "LibreOffice 7.3.7.2"


def residual():
    import time

    for _ in range(50):
        rows = _residual()
        if not rows:
            return []
        time.sleep(0.1)
    return _residual()


def _residual():
    return [
        p
        for p in subprocess.check_output(["ps", "-eo", "args="], text=True).splitlines()
        if re.match(r"^\S*(?:soffice(?:\.bin)?|oosplash|libreoffice)\s", p)
        and "p178-" in p
    ]


def dims(w):
    return {
        s.title: [
            max((a.row for a in s._cells.values() if a.value != None), default=1),
            max((a.column for a in s._cells.values() if a.value != None), default=1),
        ]
        for s in w
    }


def xml_names(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return sorted(
            (sorted(x.attrib.items()), x.text)
            for x in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}definedName")
        )


def loadbook(p):
    return xl.load_workbook(io.BytesIO(p.read_bytes()))
