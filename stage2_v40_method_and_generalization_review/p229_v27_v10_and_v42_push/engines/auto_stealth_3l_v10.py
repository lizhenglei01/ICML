#!/usr/bin/env python3
"""AutoStealth-3L tenth generation. Discover guards, orient margins and solve with local Calc only."""
import os, sys, subprocess, uuid, time, json, tempfile, re, signal, select, math, hashlib, zipfile, io, datetime, argparse, traceback
from pathlib import Path
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

D = Path(__file__).resolve().parent
SCRIPT = Path(__file__).resolve()


def bridge():
    import uno
    from com.sun.star.beans import PropertyValue

    def prop(k, v):
        p = PropertyValue()
        p.Name = k
        p.Value = v
        return p

    pipe = "pipe,name=" + uuid.uuid4().hex + ";urp;"
    proc = subprocess.Popen(
        [
            "libreoffice",
            "-env:UserInstallation=" + Path.cwd().as_uri(),
            "--headless",
            "--norestore",
            "--nofirststartwizard",
            "--accept=" + pipe,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    desktop = doc = None
    try:
        ctx = uno.getComponentContext()
        resolver = ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", ctx
        )
        for _ in range(300):
            try:
                remote = resolver.resolve("uno:" + pipe + "StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise TimeoutError("Calc startup")
        desktop = remote.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.Desktop", remote
        )
        for msg in sys.stdin:
            req = json.loads(msg)
            if "load" in req:
                if doc:
                    doc.close(True)
                doc = desktop.loadComponentFromURL(
                    Path(req["load"]).as_uri(),
                    "_blank",
                    0,
                    tuple(
                        prop(k, v)
                        for k, v in dict(
                            Hidden=True,
                            ReadOnly=True,
                            MacroExecutionMode=0,
                            UpdateDocMode=0,
                        ).items()
                    ),
                )
                if not doc:
                    raise ValueError("Calc import")
                doc.enableAutomaticCalculation(False)
                sheets = {s: doc.Sheets[s] for s in doc.Sheets.ElementNames}
                assert list(sheets) == req["sheets"]
                cells = {}
                areas = {}
            for s, c, r, v in req.get("edits", []):
                if (s, c, r) not in cells:
                    cells[s, c, r] = sheets[s].getCellByPosition(c, r)
                cells[s, c, r].Value = float(v)
            doc.calculateAll()
            errors = []
            if req["audit"]:
                for s, sh in sheets.items():
                    err = sh.queryFormulaCells(4).getRangeAddressesAsString()
                    if err:
                        errors.append(err[:180])
            data = []
            for s, x, y, u, v in req["areas"]:
                key = s, x, y, u, v
                if key not in areas:
                    areas[key] = sheets[s].getCellRangeByPosition(x, y, u, v)
                data.append(areas[key].DataArray)
            print(json.dumps([errors, data], allow_nan=False), flush=True)
    finally:
        try:
            if doc:
                doc.close(True)
            if desktop:
                desktop.terminate()
        finally:
            try:
                proc.wait(6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__" and sys.argv[1:] == ["--pipe"]:
    bridge()
    sys.exit()

import openpyxl as xl
from openpyxl.cell.cell import MergedCell
from openpyxl.utils import (
    coordinate_to_tuple as rc,
    get_column_letter as col,
    range_boundaries,
    quote_sheetname,
)
from openpyxl.formula.tokenizer import Tokenizer
import openpyxl.cell._writer as writer
from openpyxl.compat import safe_string
from lxml import etree as ET

writer.safe_string = lambda x: (
    repr(x) if type(x) == float and math.isfinite(x) else safe_string(x)
)
VERS = ["V0_Hidden", "V1_Math", "V2_Symptom", "V3_Stress"]
PROMPT = hashlib.sha256((D / "TASK.md").read_bytes()).hexdigest()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, x):
    t = p.with_suffix(".part")
    t.write_text(json.dumps(x, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
    t.replace(p)


def addr(k):
    s, a = k.rsplit("!", 1)
    r, c = rc(a)
    return s, c - 1, r - 1


def key(s, c, r):
    return s + "!" + col(c + 1) + str(r + 1)


def numeric(x):
    return type(x) in (int, float) and math.isfinite(x)


def get(w, k):
    s, a = k.rsplit("!", 1)
    return w[s][a]


def cell_value(c):
    return getattr(c, "value", None)


def cell_date(c):
    return bool(getattr(c, "is_date", False))


def cell_format(c):
    return getattr(c, "number_format", None) or ""


def book(b):
    try:
        return xl.load_workbook(io.BytesIO(b))
    except ValueError as exc:
        if "Max value is 52" not in str(exc.__cause__ or exc):
            raise
        # Drop only invalid optional drawing font attributes in memory.
        dest = io.BytesIO()
        changed = False
        with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(
            dest, "w", zipfile.ZIP_DEFLATED
        ) as out:
            for n in z.namelist():
                data = z.read(n)
                if n.endswith(".xml") and b"pitchFamily" in data:
                    root = ET.fromstring(data)
                    for elem in root.iter():
                        if (
                            "pitchFamily" in elem.attrib
                            and int(elem.get("pitchFamily")) > 52
                        ):
                            del elem.attrib["pitchFamily"]
                            changed = True
                    data = ET.tostring(root)
                out.writestr(n, data)
        if not changed:
            raise
        w = xl.load_workbook(io.BytesIO(dest.getvalue()))
        w._drawing_fallback = True
        return w


def dims(w):
    boxes = {}
    for s in w:
        pts = [
            (c.column, c.row)
            for c in s._cells.values()
            if cell_value(c) not in (None, "")
            and (c.column <= 1024 or c.data_type != "s")
        ]
        boxes[s.title] = [
            max((x for x, y in pts), default=1),
            max((y for x, y in pts), default=1),
        ]
    return boxes


class Calc:
    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="stealth-lo-second-")
        td = self.tmp.name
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
        self.p = subprocess.Popen(
            ["/usr/bin/python3", "-B", str(SCRIPT), "--pipe"],
            cwd=td,
            env=env,
            start_new_session=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        return self

    def __exit__(self, *a):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except (subprocess.TimeoutExpired, BrokenPipeError):
            pass
        finally:
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.p.wait()
            self.tmp.cleanup()

    def run(self, areas, edits=None, load=None, audit=True):
        req = dict(
            areas=areas,
            edits=[[*addr(k), v] for k, v in (edits or {}).items()],
            audit=audit,
        )
        if load:
            b, boxes = load
            path = Path(self.tmp.name) / (uuid.uuid4().hex + ".xlsx")
            path.write_bytes(b)
            req.update(load=str(path), sheets=list(boxes))
        self.p.stdin.write((json.dumps(req) + "\n").encode())
        self.p.stdin.flush()
        if not select.select([self.p.stdout], [], [], 60)[0]:
            raise TimeoutError("Calc request")
        raw = self.p.stdout.readline()
        if not raw:
            raise RuntimeError("Calc bridge exited")
        return json.loads(raw)

    def grid(self, b, boxes):
        areas = [[s, 0, 0, c - 1, r - 1] for s, (c, r) in boxes.items()]
        err, arr = self.run(areas, load=(b, boxes))
        if err:
            raise ValueError("formula_errors " + str(err[:2]))
        return {
            key(s, x, y): v
            for (s, *_), g in zip(areas, arr)
            for y, row in enumerate(g)
            for x, v in enumerate(row)
            if v != ""
        }


LEAK = re.compile(
    r"(?i)(?:\b[a-z]:[\\/]|/(?:home|media|Users|mnt|tmp|var|opt|root|Volumes|private)/|https?://|file:[\\/]|mailto:|[\w.+-]+@[\w.-]+\.\w+|answer.key|ground.truth|buggy|fault.inject|(?:gold|input)\.xlsx|V[0-3]_(?:hidden|math|symptom|stress))"
)


def privacy(b):
    hits = []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for name in z.namelist():
            if not name.endswith((".xml", ".rels")) or re.search(
                "externalLinks|comments|customXml|vbaProject|pivotCache|connections",
                name,
                re.I,
            ):
                hits.append(name)
                continue
            for e in ET.fromstring(z.read(name)).iter():
                if not isinstance(e.tag, str):
                    hits.append(name)
                    continue
                tag = ET.QName(e).localname
                if (
                    tag
                    in (
                        "author",
                        "creator",
                        "lastModifiedBy",
                        "authors",
                        "numCache",
                        "strCache",
                        "multiLvlStrCache",
                        "externalReference",
                        "hyperlink",
                    )
                    or e.get("TargetMode") == "External"
                    or (
                        tag == "c"
                        and e.find("{*}f") is not None
                        and e.find("{*}v") is not None
                    )
                ):
                    hits.append(tag)
                for v in [e.text or "", *e.attrib.values()]:
                    if tag in ("Relationship", "graphicData") and v.startswith(
                        ("http://schemas.", "http://purl.org/", "http://www.w3.org/")
                    ):
                        continue
                    if LEAK.search(v):
                        hits.append(name + " " + tag)
    return hits


import posixpath


def resolve(base, target):
    return posixpath.normpath(posixpath.join(base, target)).lstrip("/")


def sheet_paths(z):
    rel = {
        e.get("Id"): resolve("xl", e.get("Target"))
        for e in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    return {
        s.get("name"): rel[next(v for k, v in s.attrib.items() if k.endswith("}id"))]
        for s in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}sheet")
    }


CONTACT = re.compile(r"(?:[\w.+-]+@[\w.-]+\.\w+|(?:\+?\d[ .()/\-]*)?\(?\d{3}\)?[ ./\-]+\d{3}[ .\-]+\d{4})", re.I)


def contacts(w):
    """Mask only plain string fields in contact records. Never touch formula code."""
    result = {}
    for sh in w:
        records = {c.row for c in sh._cells.values() if c.data_type=="s"
                   and CONTACT.search(str(cell_value(c)))}
        for c in sh._cells.values():
            if c.row in records and c.data_type=="s" and cell_value(c):
                result[sh.title+"!"+c.coordinate] = cell_value(c)
    return result


def sanitize(raw, pii=None):
    redact = set((pii or {}).values())
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(out, "w") as dest:
        drop = {
            n
            for n in z.namelist()
            if n == "xl/metadata" or n.endswith("/")
            or re.search(
                r"^(docProps/|customXml/|xl/(media/|printerSettings/|persons/|threadedComments/|comments|calcChain))|\.vml$|/comments\d*\.xml$",
                n,
                re.I,
            )
        }
        removed = defaultdict(set)
        data = {}
        for n in z.namelist():
            if n in drop or not n.endswith(".rels"):
                continue
            base = posixpath.dirname(posixpath.dirname(n))
            owner = posixpath.join(base, posixpath.basename(n)[:-5])
            if owner in drop:
                drop.add(n)
                continue
            root = ET.fromstring(z.read(n))
            for e in list(root):
                if resolve(base, e.get("Target")) in drop or e.get("Type", "").endswith(
                    "/hyperlink"
                ):
                    removed[owner].add(e.get("Id"))
                    root.remove(e)
            if removed[owner]:
                data[n] = ET.tostring(root)
        for n in z.namelist():
            if n in drop:
                continue
            val = data.get(n, z.read(n))
            if n.endswith(".xml"):
                root = ET.fromstring(val)
                changed = False
                if n == "xl/workbook.xml":
                    for node in list(root.iter("{*}absPath")):
                        parent = node.getparent()
                        parent.remove(node)
                        changed = True
                        while ET.QName(parent).localname in ("Choice", "Fallback", "AlternateContent"):
                            if any(ET.QName(child).localname != "Fallback" or len(child) for child in parent):
                                break
                            container = parent.getparent()
                            container.remove(parent)
                            parent = container
                for e in list(root.iter()):
                    if not isinstance(e.tag, str):
                        continue
                    tag = ET.QName(e).localname
                    if tag == "c" and e.find("{*}f") is not None:
                        for v in e.findall("{*}v"):
                            e.remove(v)
                            changed = True
                    if tag in ("t", "v") and re.fullmatch(
                        r"https?://\S+", e.text or ""
                    ):
                        e.text = None
                        changed = True
                    if tag == "t" and e.text in redact:
                        e.text = "[redacted]"
                        changed = True
                    if tag == "pageSetup":
                        for k, v in list(e.attrib.items()):
                            if k.endswith("}id") and v in removed[n]:
                                del e.attrib[k]
                                changed = True
                    if (
                        tag
                        in (
                            "hyperlinks",
                            "hyperlink",
                            "legacyDrawing",
                            "legacyDrawingHF",
                            "numCache",
                            "strCache",
                            "multiLvlStrCache",
                            "author",
                            "authors",
                            "creator",
                            "lastModifiedBy",
                            "oleObjects",
                            "controls",
                        )
                        or tag == "Override"
                        and e.get("PartName", "").lstrip("/") in drop
                        or tag == "Default"
                        and e.get("Extension") in ("vml", "bin", "png", "jpeg", "emf")
                        or tag.endswith("Anchor")
                        and e.find(".//{*}pic") is not None
                        or any(
                            k.endswith(("}id", "}embed", "}link")) and v in removed[n]
                            for k, v in e.attrib.items()
                        )
                    ):
                        if e.getparent() is not None:
                            e.getparent().remove(e)
                            changed = True
                if changed:
                    val = ET.tostring(root, encoding="utf-8")
            dest.writestr(zipfile.ZipInfo(n), val, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def encode(w):
    extra = {
        s.title + "!" + c.coordinate: c.value
        for s in w
        for c in s._cells.values()
        if c.data_type == "f" and c.row > w._ends[s.title]
    }
    return patch(w._clean, extra, True)


def attach(w, b):
    w._clean = b
    w._ends = {s.title: s.max_row for s in w}


def patch(b, edits, append=False):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(out, "w") as dest:
        paths = sheet_paths(z)
        groups = defaultdict(dict)
        for k, v in edits.items():
            s, a = k.rsplit("!", 1)
            groups[paths[s]][a] = v
        for n in z.namelist():
            data = z.read(n)
            if n in groups:
                root = ET.fromstring(data)
                cells = {c.get("r"): c for c in root.iter("{*}c")}
                ns = "{" + ET.QName(root).namespace + "}"
                if append:
                    table = root.find("{*}sheetData")
                    rows = {int(row.get("r")): row for row in table}
                    for a, v in sorted(groups[n].items(), key=lambda item: rc(item[0])):
                        i, j = rc(a)
                        assert a not in cells and isinstance(v, str)
                        if i not in rows:
                            rows[i] = ET.SubElement(table, ns + "row", r=str(i))
                        c = ET.SubElement(rows[i], ns + "c", r=a)
                        ET.SubElement(c, ns + "f").text = v[1:]
                    dim = root.find("{*}dimension")
                    if dim is not None:
                        root.remove(dim)
                else:
                    shared = defaultdict(list)
                    for a, c in cells.items():
                        f = c.find("{*}f")
                        if f is not None and f.get("t") == "shared":
                            shared[f.get("si")].append((a, f))
                    for a, v in groups[n].items():
                        c = cells[a]
                        f = c.find("{*}f")
                        if isinstance(v, str):
                            assert v.startswith("=") and f is not None
                            if f.get("t") == "shared":
                                group = shared[f.get("si")]
                                origin, master = next(
                                    (p, t) for p, t in group if t.text
                                )
                                tr = Translator("=" + master.text, origin=origin)
                                for p, t in group:
                                    t.attrib.clear()
                                    t.text = tr.translate_formula(p)[1:]
                            assert f.get("t", "normal") == "normal"
                            f.text = v[1:]
                            for cache in c.findall("{*}v"):
                                c.remove(cache)
                        else:
                            assert c.get("t", "n") == "n" and f is None
                            c.find("{*}v").text = repr(v)
                data = ET.tostring(root, encoding="utf-8")
            dest.writestr(zipfile.ZipInfo(n), data, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


POLICY = re.compile(
    r"""(?ix)
\b(?:only\s+(?:appl(?:y|ies)\s+)?(?:to|on|if|when|for)\s+(?:a\s+)?(?:positive|non[- ]?negative|available)|positive\s+\w+\s+only|capped\s+(?:at|by)|cannot\s+(?:exceed|be\s+negative)|must\s+not\s+exceed|(?:floor|minimum)\s+(?:of|at)\s+(?:zero|0)|not\s+less\s+than|up\s+to\s+available\s+cash|no\s+negative\s+tax|limited\s+to|(?:lower|lesser)\s+of|no\s+\w+\s+before\s+(?:launch|start)|only\s+after\s+(?:launch|start)|zero\s+(?:before|until)\s+(?:launch|start)|no\s+puede\s+(?:exceder|superar)|(?:solo|sólo|únicamente)\s+(?:se\s+aplica\s+)?(?:a|si|sobre|cuando).{0,40}positiv|limitad[oa]\s+a|mínimo\s+de\s+(?:cero|0)|ne\s+peut\s+(?:pas\s+)?dépasser|plafonn[ée]+\s+à|limit[ée]+\s+à|plancher\s+(?:de|à)\s+(?:zéro|0)|(?:uniquement|seulement)\s+(?:sur|si|aux).{0,45}positif)
|不得超过|不能超过|上限为|封顶于|不低于|不得低于|下限为|以零为下限|仅对.{0,15}正|仅在.{0,16}为正|不得为负|不超过可用现金"""
)
GUARD = re.compile(r"\b(IFERROR|IF|MIN|MAX)\s*\(", re.I)
LEX = re.compile(
    r""""(?:[^"]|"")*"|'(?:[^']|'')*'|\[[^\]]*\]|\b(?:IFERROR|IF|MIN|MAX)\s*\(|>=|<=|<>|[<>=(),{}]""",
    re.I,
)


def split_guard(f):
    """Return the outer guard and exact source slices. Quoted delimiters are opaque."""
    for m in LEX.finditer(f):
        start = GUARD.fullmatch(m[0])
        if not start:
            continue
        depth = 0
        args = []
        i = m.end()
        for tok in LEX.finditer(f, i):
            t = tok[0]
            if t.endswith("(") or t == "{":
                depth += 1
            if t in (")", "}"):
                depth -= 1
            if depth < 0 or (depth == 0 and t == ","):
                args.append(f[i : tok.start()])
                i = tok.end()
                if depth < 0:
                    op = start[1].upper()
                    if len(args) != (3 if op == "IF" else 2):
                        return
                    pre, post = f[: m.start()], f[i:]
                    # A single guard inside an arithmetic context is also removable.
                    wrap = pre + "@" + post
                    if GUARD.search(wrap) or re.search(r"[\w.]\s*\(|[,<>=&]",wrap):
                        return

                    return op, pre, post, args
        return


def comparison(cond):
    depth = 0
    for m in LEX.finditer(cond):
        t = m[0]
        if t.endswith("("):
            depth += 1
        elif t == ")":
            depth -= 1
        elif not depth and t in (">=", ">", "<", "<="):
            a, b = cond[: m.start()], cond[m.end() :]
            if t.startswith("<"):
                a, b = b, a
            return a, b, len(t) == 2


def priority(op):
    if op in ("+", "-"):
        return 2
    if op in ("*", "/"):
        return 3
    if op == "^":
        return 4
    if op == "%":
        return 5
    return 0


def splice(pre, expr, post):
    """Drop grouping around a branch, preserving Excel precedence and right operands."""
    pre, post = pre.rstrip(), post.lstrip()
    while pre.endswith("(") and post.startswith(")"):
        pre, post = pre[:-1].rstrip(), post[1:].lstrip()
    expr = expr.strip()
    while True:
        tokens = Tokenizer("=" + expr).items
        depth, close, rank = 0, None, 9
        for pos, token in enumerate(tokens):
            if token.subtype == "OPEN":
                depth += 1
            elif token.subtype == "CLOSE":
                depth -= 1
                if not depth and close is None:
                    close = pos
            elif not depth and token.type == "OPERATOR-INFIX":
                rank = min(rank, priority(structure(None, token)) or 1)
            elif not depth and token.type == "OPERATOR-POSTFIX":
                rank = min(rank, 5)
        if expr.startswith("(") and close == len(tokens) - 1:
            expr = expr[1:-1].strip()
        else:
            break
    left = 6 if pre[-1:] in ("+", "-") else priority(pre[-1:])
    right = priority(post[:1])
    if rank < max(left, right) or rank == left and pre[-1:] in ("/", "^"):
        expr = "(" + expr + ")"
    return pre + expr + post


from openpyxl.formula.translate import Translator

LIMIT = re.compile(
    r"\b(?:positive\s+(?:pre[ -]?tax|net income|ebt)|(?:when|if) positive|never goes negative|minimum cash|revolver funds|capped at|floored at|floor|ceiling)\b",
    re.I,
)
MIXED = re.compile(r"\b(?:ltm|ttm|ytd|actuals?|historical|prior)\b", re.I)
ASSET = re.compile(
    r"\b(?:(?:ending|closing) (?:cash|debt|balance|net pp\s*&\s*e)|cash balance|net (?:pp\s*&\s*e|fixed assets)|(?:enterprise|equity) value|(?:cash|debt|pp\s*&\s*e)\W+(?:ending|closing)|free cash flow before debt paydown)\b",
    re.I,
)


def nearest_label(w,k):
    sheet,x,y=addr(k)
    for j in range(x,0,-1):
        c=w[sheet]._cells.get((y+1,j))
        if c and c.data_type=="s" and str(c.value).strip():
            return header_text(str(c.value))
    return ""


def movement(w,k,t,formula):
    if re.search(r"\b(?:changes? (?:in|of)|delta|difference|movements?|net working capital|cash flows?|growth|variance|checks?|ties)\b|变动|差额|增减",t,re.I):
        return True
    sheet,x,y=addr(k)
    context=header_text(sheet)
    if not re.search(r"\b(?:cf|cfs|cash ?flows?)\b|现金流",context,re.I):
        return False
    if re.search(r"\b(?:balance|closing|ending|opening|beginning|net pp|inventory|inventories)\b",t,re.I):
        return False
    depth=0
    for token in tokens(formula):
        if token.subtype=="OPEN":
            depth+=1
        elif token.subtype=="CLOSE":
            depth-=1
        elif not depth and token.type=="OPERATOR-INFIX" and token.value=="-":
            return True
    return False


def finance(w):
    limits = {}
    for k,formula in extract(w).items():
        t = nearest_label(w,k)
        if movement(w,k,t,formula):
            continue
        if ASSET.search(t) or re.fullmatch(r"(?i)\s*(?:total |net |current |gross )?(?:assets?|cash(?: (?:and|&) (?:cash )?equivalents)?|inventory|inventories|pp\s*&\s*e|ppe|资产合计)\s*",t) or (
            re.search(
                r"\b(?:p\s*p\s*(?:&|and)?\s*e|property\W+plant|non[ -]?current assets?|fixed assets?|tangible assets?|net book value|net carrying (?:value|amount)|long[ -]term assets?)\b",
                t,
                re.I,
            )
            and not re.search(
                r"\b(?:depreciation|disposals?|additions?|turnover|capex|sales|ratio|movements?|purchases?|percent|proceeds)\b|%",
                t,
                re.I,
            )
        ):
            limits[k] = 0
        elif re.search(
            r"\b(?:x?irr|internal rate of return)\b", t, re.I
        ) and not re.search(r"cash flows?|function|at target|for target", t, re.I):
            limits[k] = -1
    return limits


def unsafe(limits, grid):
    return next(
        (
            (k, grid[k])
            for k, v in limits.items()
            if numeric(grid.get(k)) and grid[k] < v - 1e-8
        ),
        None,
    )


def uniform(g):
    origin = next(iter(g)).rsplit("!", 1)[1]
    return (
        len(
            {
                tuple(
                    (
                        t.type,
                        t.subtype,
                        t.value if t.subtype == "TEXT" else t.value.upper(),
                    )
                    for t in tokens(
                        Translator(f, origin=k.rsplit("!", 1)[1]).translate_formula(
                            origin
                        )
                    )
                )
                for k, f in g.items()
            }
        )
        == 1
    )


def seeded(block, formulas, graph):
    """Permit one anchored opening input instead of the previous state."""
    if len(block) < 3 or not uniform({k: formulas[k] for k in block[1:]}):
        return False
    first, second = block[:2]
    sheet, x, y = addr(first)
    _, u, v = addr(second)
    if abs(x-u)+abs(y-v)!=1:
        return False
    first_addr = first.rsplit("!",1)[1]
    translated = Translator(formulas[second],origin=second.rsplit("!",1)[1]).translate_formula(first_addr)
    left, right = tokens(formulas[first]), tokens(translated)
    if len(left)!=len(right):
        return False
    mismatch = [(i,a,b) for i,(a,b) in enumerate(zip(left,right)) if a.value!=b.value]
    if len(mismatch)!=1:
        return False
    i, a, b = mismatch[0]
    if a.subtype!="RANGE" or b.subtype!="RANGE" or a.value.count("$")!=2:
        return False
    initial = graph.refs(first,"="+a.value)
    if len(initial)!=1 or not numeric(cell_value(get(graph.w,next(iter(initial))))):
        return False
    prior = tokens(formulas[second])[i].value
    if "!" in prior or "$" in prior or ":" in prior:
        return False
    state = sheet+"!"+prior
    _, px, py = addr(state)
    return (px==x if u!=x else py==y) and first in graph.closure([state])


def mixed(w, k):
    s, x, y = addr(k)
    for i in range(1, y + 2):
        c = header_cell(w[s], i, x + 1)
        if c and c.data_type == "s" and MIXED.search(header_text(str(c.value))):
            return True
    return (s, y + 1) in w._mixed_notes or any(
        (s, i, j) in w._mixed_comments for i in range(y, y + 3) for j in range(x, x + 3)
    )


def notes(w):
    w._mixed_notes = set()
    w._mixed_comments = set()
    w._policy_rows = set()
    for s in w:
        for c in s._cells.values():
            if c.comment and MIXED.search(c.comment.text):
                w._mixed_comments.add((s.title, c.row, c.column))
            for t in (
                c.value if c.data_type == "s" else None,
                c.comment.text if c.comment else None,
            ):
                if isinstance(t, str):
                    if MIXED.search(header_text(t)) and (
                        c.comment or len(t.split()) > 3
                    ):
                        w._mixed_notes.add((s.title, c.row))
                    if LIMIT.search(header_text(t)):
                        w._policy_rows.add((s.title, c.row))


def restricted(w, k):
    s, x, y = addr(k)
    return (s, y + 1) in w._policy_rows or bool(
        re.search(
            r"\b(?:diluted shares|shares outstanding|share count|outstanding shares)\b",
            label(w, k),
            re.I,
        )
    )


def parse(f):
    """Depth-first guard tree. Each witness contracts exactly one node."""
    # Use token depth, so commas inside functions and quoted text remain opaque.
    stack = []
    for token in Tokenizer("="+f).items:
        if token.subtype=="OPEN":
            if GUARD.fullmatch(token.value):
                break
            stack.append((token.value, False))
        elif token.subtype=="CLOSE":
            stack.pop()
        elif token.type=="SEP" and stack:
            stack[-1]=(stack[-1][0],True)
    else:
        return []
    if any(val!="(" for val,_ in stack):
        # Only the primary argument of transparent functions is eligible.
        if any(sep or not re.fullmatch(r"(?:ROUND(?:UP|DOWN)?|INT|ABS|CEILING|FLOOR)?\(",val,re.I)
               for val,sep in stack):
            return []
        start=next(m.start() for m in LEX.finditer(f) if GUARD.fullmatch(m[0]))
        depth=0
        for t in LEX.finditer(f,start):
            if t[0].endswith("("):
                depth+=1
            elif t[0]==")":
                depth-=1
                if not depth:
                    pre,post=f[:start],f[t.end():]
                    if GUARD.search(post):
                        return []
                    out=[]
                    for expr,m,cond,kind,wrappers in parse(f[start:t.end()]):
                        # Retain grouping, including around compound operands.
                        inner=expr if pre.rstrip().endswith("(") and post.lstrip().startswith((",",")")) else "("+expr+")"
                        out.append((pre+inner+post,m,cond,"numeric/"+kind,wrappers))
                    return out
        return []
    node = split_guard(f)
    if not node:
        return []
    op, pre, post, args = node
    variants = []
    if op == "IFERROR":
        indices = (0,)
    elif op == "IF":
        indices = (1, 2)
    else:
        indices = (0, 1)
    if not all(t.strip() for t in args):
        return []
    # A non-contractible parent can still carry a numeric child.
    def allow_self():
        if op != "IFERROR":
            left, right = args[-2:]
            if op == "IF":
                condition = args[0]
                if re.search(r'"|\b(?:TRUE|FALSE)\b',condition,re.I) or not re.search(r"[<>=]",condition):
                    return
                test = comparison(condition)
                if (re.search(r"\bIS(?:TEXT|ERROR|NA|NUMBER|BLANK|ERR|LOGICAL)\s*\(|[&]",condition,re.I)
                    or all(t.strip() in ("0","1","TRUE","FALSE") for t in args[1:])
                    or any(re.search(r"\b(?:TEXT|CONCATENATE|LEFT|RIGHT|MID|TRUE|FALSE)\s*\(|&",t,re.I) for t in args[1:])):
                    return
                if not test and re.fullmatch(r"[^<>=]+(?:=|<>)(?:0|1)",condition.replace(" ","")):
                    return
                if not test:
                    test = ("IF("+condition+",1,-1)", "0", False)
            else:
                if any((":" in x and "(" not in x) or re.fullmatch(r"TRUE|FALSE",x.strip(),re.I) for x in args):
                    return
                test = (right, left, True) if op == "MIN" else (left, right, True)
            if test and not any(t.subtype == "TEXT" for z in args for t in tokens("=" + z)):
                a,b,inclusive = test
                raw = "(" + a + ")-(" + b + ")"
                for j, branch in enumerate((left,right)):
                    orient = raw if not j else "-(" + raw + ")"
                    allowed = inclusive if not j else (op != "IF" or not inclusive)
                    cond = [("(" + orient + ")" + (">=" if allowed else ">") + "0", True)]
                    if op=="IF":
                        cond=[(condition,not j),("ISNUMBER("+left+")",True),("ISNUMBER("+right+")",True)]
                        if test[0].startswith("IF(") and test[1]=="0":
                            sides=re.split(r"<>|(?<![<>])=",condition)
                            if len(sides)==2 and all(z.count("(")==z.count(")") for z in sides):
                                cond.extend(("ISNUMBER("+z+")",True) for z in sides)
                    if op!="IF" or comparison(condition):
                        cond.extend(("ISNUMBER("+z+")",True) for z in (a,b))
                    variants.append((splice(pre,branch,post),orient,cond,op,[]))
    allow_self()
    recurse_children = indices
    for i in recurse_children:
        if not GUARD.search(args[i]):
            continue
        predicate = None
        if op == "IF":
            predicate = "("+args[0]+")" if i==1 else "NOT("+args[0]+")"
        if op == "IFERROR":
            predicate = "NOT(ISERROR("+args[0]+"))"
        for x,m,conds,kind,wrappers in parse(args[i]):
            changed=args.copy()
            changed[i]=x
            result=pre+op+"("+",".join(changed)+")"+post
            extra=[predicate] if predicate else []
            if op=="IFERROR":
                extra.append("NOT(ISERROR("+x+"))")
            variants.append((result,m,[(p,True) for p in extra]+conds,op+"/"+kind,extra+wrappers))
    return variants


def tokens(f):
    return [t for t in Tokenizer(f).items if t.type != "WHITE-SPACE"]


def structure(f, t=None):
    if t is not None:
        return t.value
    return " ".join(
        (
            "REF"
            if t.subtype == "RANGE"
            else "NUM" if t.subtype == "NUMBER" else t.value.upper()
        )
        for t in tokens(f)
    )


def label(w, k):
    s, x, y = addr(k)
    return " ".join(
        str(cell_value(c))
        for j in range(1, min(x + 1, 20))
        if (c := w[s]._cells.get((y + 1, j))) and c.data_type == "s" and cell_value(c)
    )[:180]


def extract(w):
    return {
        s.title + "!" + a.coordinate: cell_value(a)
        for s in w
        for a in s._cells.values()
        if a.data_type == "f" and isinstance(cell_value(a), str)
    }


class Graph:
    def __init__(self, w, f, roots=None):
        self.w = w
        self.dims = dims(w)
        self.titles = {s.casefold(): s for s in w.sheetnames}
        self.names = {
            (None, n.casefold()): v.attr_text for n, v in w.defined_names.items()
        }
        for s in w:
            self.names.update(
                {
                    (s.title, n.casefold()): v.attr_text
                    for n, v in s.defined_names.items()
                }
            )
        self.unsupported = set()
        self.deps = {}
        edges=0
        self.local = roots is not None
        pending = deque(f if roots is None else roots)
        self.ranges = {}
        while pending:
            k = pending.popleft()
            if k in self.deps:
                continue
            self.deps[k] = self.ranges[k] if k in self.ranges else self.refs(k, f[k])
            if self.local:
                pending.extend(p for p in self.deps[k] if (p in f or p in self.ranges) and p not in self.deps)
            edges+=len(self.deps[k])
            if edges>1800000:
                raise OverflowError("dependency_budget")
        self.used = Counter(p for deps in self.deps.values() for p in deps)

    def refs(self, k, f, visited=()):
        sheet = k.rsplit("!", 1)[0]
        result = set()
        try:
            ts = tokens(f)
        except Exception:
            self.unsupported.add(k)
            return result
        for t in ts:
            if t.subtype != "RANGE":
                continue
            ref = t.value
            if ref.count("!") == 2 and ":" in ref:
                lhs, rhs = ref.split(":", 1)
                if "!" in lhs and "!" in rhs:
                    first, start = lhs.rsplit("!", 1)
                    last, end = rhs.rsplit("!", 1)
                    if first.strip("'").casefold() == last.strip("'").casefold():
                        ref = first + "!" + start + ":" + end
            s, a = ref.rsplit("!", 1) if "!" in ref else (sheet, ref)
            s = self.titles.get(s.strip("'").replace("''", "'").casefold())
            name = a.casefold()
            definition = self.names.get((s, name), self.names.get((None, name)))
            if definition and name not in visited:
                result.update(self.refs(k, "=" + definition, visited + (name,)))
                continue
            try:
                x, y, u, v = range_boundaries(a)
                if not s:
                    raise ValueError()
                width, height = self.dims[s]
                x = x or 1
                y = y or 1
                u = u or width
                v = v or height
                # Intern large rectangles once. Keep every populated cell, including
                # formulas with unresolved precedents. Never sample a range.
                area = (u - x + 1) * (v - y + 1)
                if self.local and area > 512:
                    region = (s, x, y, u, v)
                    if region not in self.ranges:
                        self.ranges[region] = {
                            s + "!" + c.coordinate for c in self.w[s]._cells.values()
                            if x <= c.column <= u and y <= c.row <= v and cell_value(c) is not None
                        }
                    result.add(region)
                elif area > 100000:
                    result.update(
                        s + "!" + c.coordinate
                        for c in self.w[s]._cells.values()
                        if cell_value(c) is not None
                        and x <= c.column <= u
                        and y <= c.row <= v
                    )
                else:
                    result.update(
                        s + "!" + col(i) + str(j)
                        for j in range(y, v + 1)
                        for i in range(x, u + 1)
                    )
            except (ValueError, TypeError):
                self.unsupported.add(k)
        return result

    def leaves(self, block):
        seen = set(block)
        q = deque((k, 0) for k in block)
        while q:
            k, n = q.popleft()
            for p in sorted(self.deps.get(k, ()), key=str):
                if p in seen:
                    continue
                seen.add(p)
                if p in self.deps:
                    q.append((p, n + 1))
                else:
                    s, x, y = addr(p)
                    cell = self.w[s]._cells.get((y + 1, x + 1))
                    if cell and numeric(cell_value(cell)):
                        yield p, n + 1

    def lost(self, changes):
        remaining = Counter()
        for k, x in changes.items():
            remaining.subtract(self.deps[k])
            remaining.update(self.refs(k, x))
        orphan, placeholder = [], []
        for k, n in sorted(remaining.items(), key=lambda item:str(item[0])):
            if k in self.ranges:
                if self.used[k] + n == 0:
                    orphan.extend(sorted(self.ranges[k]))
                continue
            if self.used[k] + n or k in self.deps:
                continue
            v = cell_value(get(self.w, k))
            # A labelled zero-valued business constraint is still a parameter.
            semantic = re.search(
                r"\b(?:limit|cap|floor|ceiling|useful life|remaining life|threshold|rate|margin|growth|maximum|minimum)\b|上限|下限|年限|利率|增长",
                label(self.w, k),
                re.I,
            )
            neutral = v is None or v == "" or numeric(v) and v == 0 and not semantic
            (placeholder if neutral else orphan).append(k)
        return orphan, placeholder

    def closure(self, block):
        seen = set(block)
        pending = list(block)
        while pending:
            for k in self.deps.get(pending.pop(), ()):
                if k not in seen:
                    pending.append(k)
                    seen.add(k)
        return seen.difference(self.ranges)


def discover(w, f):
    shapes = {}
    options = {}
    for k, x in f.items():
        if not GUARD.search(x):
            continue
        try:
            shapes[k] = structure(x)
            p = parse(x[1:])
            if p:
                options[k] = p
        except Exception:
            continue
    # Split each connected series along its longest contiguous axis.
    pool = set(options)
    blocks = []
    for k in sorted(options, key=addr):
        if k not in pool:
            continue
        s, x, y = addr(k)
        runs = []
        for dx, dy in ((1, 0), (0, 1)):
            group = [k]
            while True:
                j = len(group)
                q = key(s, x + dx * j, y + dy * j)
                if q not in pool:
                    break
                # A recurrence may lack a prior-period term in the first period.
                if shapes[q] != shapes[group[-1]] and not (
                    j == 1
                    and any(
                        a[3] == b[3]
                        and "REF" in structure("=" + a[0])
                        and structure("=" + a[0]) == structure("=" + b[0])
                        for a in options[k]
                        for b in options[q]
                    )
                ):
                    break
                group.append(q)
            runs.append(group)
        block = max(runs, key=len)
        blocks.append(block)
        pool.difference_update(block)
    # Join interrupted copies only along a single axis and only if translating
    # every source formula to the same origin gives identical tokens.
    for axis in (1, 2):
        fragments = defaultdict(list)
        for b in blocks:
            s, x, y = addr(b[0])
            if all(addr(k)[axis] == addr(b[0])[axis] and shapes[k] == shapes[b[0]] for k in b):
                fragments[s, addr(b[0])[axis], shapes[b[0]]].append(b)
        merged = {}
        for parts in fragments.values():
            if len(parts) < 2 or sum(map(len, parts)) > 512:
                continue
            run = sorted(sum(parts, []), key=addr)
            try:
                if not uniform({k:f[k] for k in run}):
                    continue
            except Exception:
                continue
            for b in parts:
                merged[b[0]] = run if b is parts[0] else []
        blocks = [merged.get(b[0], b) for b in blocks if merged.get(b[0], b)]
    return shapes, options, blocks


# A literal guard is self-disclosing, even on a dependency sheet with no shared nouns.
LITERAL = re.compile(r"(?<![a-z0-9_])(?:max|min|if)\s*\(", re.I)


def rules(w):
    hits = defaultdict(list)
    for sheet in w:
        for cell in sheet._cells.values():
            for t in (
                cell_value(cell) if cell.data_type != "f" else None,
                cell.comment.text if cell.comment else None,
            ):
                if not isinstance(t, str):
                    continue
                t = " ".join(t.split())
                if (
                    LITERAL.search(t)
                    or LIMIT.search(header_text(t))
                    or POLICY.search(t)
                    or re.search(
                        r"(?:must be (?:positive|non.negative)|never (?:exceed|negative)|higher of|greater of|capped (?:to|by)|no more than|not to exceed|ne doit pas dépasser|no superar|不得高于|不能为负|取较小值|取较大值|ne peut être négatif|no puede ser negativ|不得为负)",
                        t,
                        re.I,
                    )
                ):
                    hits[sheet.title].append((cell.coordinate, t))
    return hits


def topics(t):
    words = re.findall(r"[^\W\d_]{3,}", t.casefold())
    stop = set(
        "the with for and less more from than year only total net value case base after before period month forecast sur les des une pour par del con los las año años exercice".split()
    )
    tokens = {x.rstrip("s") for x in words if x not in stop}
    tokens.update(re.findall(r"(?=([㐀-鿿]{2}))", t))
    return tokens


def column_label(w, k):
    s, x, y = addr(k)
    result = []
    for i in range(y, 0, -1):
        c = w[s]._cells.get((i, x + 1))
        if c and c.data_type == "s" and cell_value(c):
            result.append(cell_value(c))
            if len(result) == 3:
                break
    return result


def policy(w, graph, block, hits=None):
    hits = rules(w) if hits is None else hits
    if not hits:
        return []
    direct = set(block).union(*(graph.deps.get(k, ()) for k in block))
    for region in list(direct.intersection(graph.ranges)):
        direct.remove(region)
        direct.update(graph.ranges[region])
    evidence = [k for k in sorted(direct) if restricted(w, k)]
    if evidence:
        return evidence
    here = addr(block[0])[0]
    scope = {addr(k)[0] for k in graph.closure(block)}
    terms = topics(
        " ".join(t for k in block for t in [label(w, k), *column_label(w, k)])
    )
    return [
        s + "!" + a
        for s in sorted(scope)
        for a, t in hits.get(s, ())
        if (s == here and not LIMIT.search(t)) or LITERAL.search(t) or terms & topics(t)
    ]


def semantics(t):
    t = re.sub(r"\btax(?:able|es|ation)?\b", "tax", t.lower())
    return set(re.findall(r"[a-z]{3,}", t)) - set(
        "the and net total after before less for from".split()
    )


def guards(shape):
    return set(re.findall(r"\b(?:MIN|MAX|IFERROR|IF)\(", shape.replace(" ", "")))


def neighbors(block, shapes, w):
    sheet = addr(block[0])[0]
    b = set(block)
    pts = [addr(k)[1:] for k in block]
    patterns = {shapes[k] for k in b}
    meaning = semantics(label(w, block[0]))
    ops = guards(shapes[block[0]])
    near = twin = 0
    for k, shape in shapes.items():
        if k in b:
            continue
        other = addr(k)[0]
        if ops & guards(shape) and meaning:
            terms = semantics(label(w, k))
            common = terms & meaning
            if common and (
                terms == meaning
                or len(common) >= 2
                or "tax" in common
                or (
                    other != sheet
                    and re.search("sensitivity|scenario|table", other, re.I)
                )
            ):
                if other != sheet:
                    twin += 1
                else:
                    near += 1
                continue
        if not any(p in shape for p in patterns):
            continue
        s, x, y = addr(k)
        if s != sheet:
            twin += 1
        elif any(abs(x - u) <= 3 and abs(y - v) <= 15 for u, v in pts):
            near += 1
    return near, twin


def checks(w, f, grid):
    result = {}
    for k, x in f.items():
        v = grid.get(k, "")
        s = addr(k)[0]
        l = label(w, k)
        marked = re.search(
            r"\b(?:checks?|tie[- ]?out|reconciliation|balance difference|control de balance|écart)\b|校验|检查|平衡差",
            l,
            re.I,
        )
        section = re.search(
            r"\b(?:checks?|controls?|reconciliations?)\b|校验|检查", s, re.I
        )
        if (
            re.search(
                r"balance sheet balanced|assets (?:minus|less) liabilities|balance sheet gap|balance sheet difference|配平|是否平衡",
                l,
                re.I,
            )
            and v != ""
        ):
            if numeric(v) and abs(v) <= 1e-6:
                result[k] = 0
            elif str(v).upper() in (
                "YES",
                "TRUE",
                "OK",
                "PASS",
                "BALANCED",
                "1.0",
                "1",
            ):
                result[k] = v
            else:
                raise ValueError("baseline_check_failed " + k)
        elif (not marked and not section and
              re.search(r"\bcovenant\b.*\b(?:breach|compliance)\b",l,re.I)
              and re.fullmatch(r'=IF\([^"]+,"BREACH","OK"\)',re.sub(r"\s","",x),re.I)
              and v in ("BREACH","OK")):
            # A reported covenant outcome must stay invariant in all scenarios.
            result[k] = v
        elif (not marked and not section and
              re.fullmatch(r'=IF\([^"]+,"(?:BREACH|COMPLIANT)","(?:BREACH|COMPLIANT)"\)',re.sub(r"\s","",x),re.I)
              and re.search(r"\b(?:shortfall|guarantee|breach|sla|contract)\b",header_text(s+" "+" ".join(column_label(w,k))),re.I)):
            # Contract outcomes are observable business states, never repair targets.
            continue
        elif re.search(
            r'"(?:ALL OK|OK|PASS|FAIL|BREACH|NO BREACH|ERROR|UNBALANCED|BALANCED|CHECK)"',
            x,
            re.I,
        ):
            if re.fullmatch("FAIL|ERROR|CHECK|BREACH|UNBALANCED", str(v), re.I):
                raise ValueError("baseline_check_failed " + k)
            result[k] = v
        elif (marked or section) and str(v).upper() in (
            "YES",
            "TRUE",
            "PASS",
            "OK",
            "BALANCED",
        ):
            result[k] = v
        elif numeric(v) and (
            marked or section or re.fullmatch(r"\s*Balance\s*", l, re.I)
        ):
            if abs(v) <= 1e-6:
                result[k] = 0
            elif (
                marked
                and re.search(
                    r"\b(?:balance sheet check|balance check|check|tie[- ]?out)\b",
                    l,
                    re.I,
                )
                and abs(v) > 1e-6
            ):
                if v == 1 and re.search("[=<>]", x[1:]):
                    result[k] = v
                elif l.strip().lower() in (
                    "check",
                    "balance check",
                    "balance sheet check",
                ):
                    raise ValueError("baseline_check_failed " + k)
    return result


def valid(check, grid):
    return all(
        (
            (numeric(grid.get(k)) and abs(grid[k] - v) <= 1e-6)
            if numeric(v)
            else v == grid.get(k, "")
        )
        for k, v in check.items()
    )


HISTORY = re.compile(
    r"\b(?:actuals?|act|hist|histor(?:ical|ic|y)|hist[oó]rico|réalisé|reported|prior\s+year)\b|(?:fy\s*)?\d{2,4}\s*\(?a\)?\b|历史|实际",
    re.I,
)
FORECAST = re.compile(
    r"forecast|projection|estimate|budget|(?:fy\s*)?\d{2,4}\s*[efp]\b|预测|预估", re.I
)
PERIOD = re.compile(
    r"(?:fy|q[1-4]|year|yr|month|period|año|年|月)?\s*\d{1,4}(?:[aefp]|年|月)?", re.I
)


REPORT = re.compile(
    r"\b(?:report(?:ing|ed)?\s+date|period\s+end(?:ed)?)\b|报告期", re.I
)


def header_text(t):
    return " ".join(t.replace("_", " ").split())


def header_cell(sheet, i, j):
    c = sheet._cells.get((i, j))
    if isinstance(c, MergedCell):
        for area in sheet.merged_cells.ranges:
            if area.min_row <= i <= area.max_row and area.min_col <= j <= area.max_col:
                return sheet._cells.get((area.min_row, area.min_col))
    return c


def numeric_history(w, sheet, j, row):
    if not hasattr(w, "_first_prediction"):
        forecast = []
        for sh in w:
            for c in sh._cells.values():
                if c.data_type != "s":
                    continue
                match = re.search(
                    r"\b(?:fy\s*)?(\d{4})\s*(?:[efp]|est\.?|forecast|projected)\b",
                    str(c.value),
                    re.I,
                )
                if match and 1900 <= int(match[1]) <= 2200:
                    forecast.append(int(match[1]))
        w._first_prediction = min(forecast, default=None)

    def year(i, col):
        value = cell_value(sheet._cells.get((i, col)))
        if numeric(value) and int(value) == value:
            return int(value)
        if re.fullmatch(r"\d{4}", str(value).strip()):
            return int(value)

    for i in sheet._column_rows[j]:
        if i >= row:
            continue
        v = year(i, j)
        if not v or not 1900 <= v <= 2200:
            continue
        if year(i, j - 1) != v - 1 and year(i, j + 1) != v + 1:
            continue
        if w._first_prediction and v < w._first_prediction:
            return True
        if re.search(
            r"\b(?:raw|reported|historical|actuals?|annual report)\b",
            header_text(sheet.title),
            re.I,
        ):
            return True
        for other in range(j + 1, j + 26):
            if year(i, other) != v + other - j:
                break
            if getattr(sheet._cells.get((row, other)), "data_type", None) == "f":
                return True
            if any(
                re.fullmatch(
                    r"(?:est\.?|[efp]|forecast|projected|estimates?)",
                    str(cell_value(header_cell(sheet, t, other))).strip(),
                    re.I,
                )
                for t in range(max(1, i - 2), i + 3)
            ):
                return True
    return False


def recorded(sheet):
    return bool(re.search(r"\b(?:raw data|transaction log|sales ledger|observations)\b",header_text(sheet),re.I))


def historical(w, k):
    s, x, y = addr(k)
    sheet = w[s]
    if recorded(s):
        return True
    row = " ".join(str(cell_value(c))+" "+(c.comment.text if c.comment else "") for j in range(1,sheet.max_column+1) if (c:=sheet._cells.get((y+1,j))) and (c.data_type=="s" or c.comment or cell_date(c)))
    if HISTORY.search(header_text(row)) or re.search(r"\b(?:close|closing price|spot price|last traded|as of|market quote|trading price)\b|收盘价",row,re.I):
        return True
    if HISTORY.search(header_text(s)):
        return True
    # Read local rows in document order. Neither blank rows nor nearer
    # forecast legends may override explicit historical evidence.
    local = []
    for i in range(max(1, y - 14), y + 1):
        h = header_cell(sheet, i, x + 1)
        v = cell_value(h)
        if (
            isinstance(v, str)
            and h.data_type != "f"
            or numeric(v)
            and 1900 <= v <= 2200
        ):
            local.append(str(v))
    if HISTORY.search(header_text(" ".join(local))):
        return True
    # Retain long-range period headers on tall statements. Scan the sparse
    # column once per sheet/column, including report-date row labels.
    memo = getattr(sheet, "_period_headers", None)
    if memo is None:
        memo = sheet._period_headers = {}
        columns = sheet._column_rows = defaultdict(list)
        for i, j in sheet._cells:
            columns[j].append(i)
    if numeric_history(w, sheet, x + 1, y + 1):
        return True
    if x not in memo:
        markers = []
        valuation = []
        for c in sheet._cells.values():
            if (
                c.row <= 10
                and isinstance(cell_value(c), datetime.date)
                and re.search(
                    r"valuation date|as of|cut.off|估值日",
                    label(w, s + "!" + c.coordinate),
                    re.I,
                )
            ):
                valuation.append((c.row, cell_value(c)))
        j = x + 1
        for i in sheet._column_rows[j]:
            h = header_cell(sheet, i, j)
            v = cell_value(h)
            if v is None or h.data_type == "f":
                continue
            if isinstance(v, str):
                t = header_text(v)
                if HISTORY.search(t):
                    markers.append(i)
                    continue
            if isinstance(v, (datetime.date, str)) or numeric(v):
                if REPORT.search(header_text(label(w, s + "!" + h.coordinate))):
                    markers.append(i)
                    continue
            if isinstance(v, datetime.date):
                if any(
                    row < i and v.toordinal() <= d.toordinal() for row, d in valuation
                ):
                    markers.append(i)
            elif (
                numeric(v)
                and 1900 <= v <= 2200
                or isinstance(v, str)
                and re.fullmatch(r"(?:FY\s*)?\d{4}", v.strip(), re.I)
            ) and any(
                FORECAST.search(str(cell_value(sheet._cells.get((i, jj)))))
                for jj in range(x + 2, x + 26)
            ):
                markers.append(i)
        memo[x] = min(markers, default=None)
    return memo[x] is not None and memo[x] <= y


def counter(w, k, value, row_label, column_head):
    """Protect time and ordinal labels, and contiguous unit-step indices."""
    if int(value) != value:
        return False
    for text in (row_label, column_head):
        text = re.sub(r"[_-]+", " ", text.lower()).strip()
        if re.search(r"\b(?:years?|periods?|months?|quarters?|cycles?|steps?|horizon|duration|index|ordinal|sequence|shift (?:no|number|id)|week (?:no|number|index))\b|年次|年份|年序|期间|周期|期次|班次|序号|编号|步长|时段", text):
            return True
    sheet, x, y = addr(k)
    for dx, dy in ((1, 0), (0, 1)):
        for start in range(-2, 1):
            if all(cell_value(w[sheet]._cells.get((y+1+i*dy, x+1+i*dx))) == value+i
                   for i in range(start, start+3)):
                return True
    return False


def bounds(w, k):
    c = get(w, k)
    v = cell_value(c)
    s, x, y = addr(k)
    if not numeric(v) or cell_date(c) or (1900 <= v <= 2200 and int(v) == v):
        return
    l = dynamic_label(w, k).lower().strip()
    heads = column_label(w, k)
    head=header_text(heads[0]).lower() if heads else ""
    # A rate denominator on the left is not the time index of a
    # neighbouring quantity table. Keep actuals and all unit-step guards.
    if re.search(r"\b(?:demand|quantity|units)\b",head):
        l=re.sub(r"\bper (?:month|quarter|year)\b","",l)
    if counter(w, k, v, l, head):
        return
    if re.search(r"\b(?:switch|flag|toggle|selector|date|status|identifier|serial|scenario|period|id)\b|开关|日期",head):
        return
    if re.search(r"\b(?:guaranteed|capacity|reorder|on hand|inbound|backorders?|reserved|lead time|stock|shortfall|overtime|available|sla|threshold|units|hours worked)\b",head) and not HISTORY.search(header_text(l)):
        l=head
    if int(v)==v and (
        any(re.fullmatch(r"he|hour ending|time slot|时段",h.strip(),re.I) for h in heads[:1])
        or any(re.search(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|holiday|weekday|weekend)\b",str(cell_value(w[s]._cells.get((j,x+1)))),re.I)
               for j in range(y+2,y+5))
    ):
        return
    if re.fullmatch(r"(?i)he|hours?|hour ending|time slot|时段",l):
        return
    if not l or PERIOD.fullmatch(l) or re.fullmatch(r"\d{4}[-/]\d\d?[-/]\d\d?", l):
        l = next((t.lower() for t in heads if not PERIOD.fullmatch(t.strip())), "")
    if re.fullmatch(r"he|hour ending|time slot|时段",l,re.I):
        return
    if (
        not l
        or historical(w, k)
        or HISTORY.search(l)
        or any(
            re.fullmatch(
                r"\s*(?:id|serial|index|identifier|date|sequence|no\.?|#|日期|序号|编号|year|month|period)\s*",
                h,
                re.I,
            )
            for h in heads[:1]
        )
    ):

        return
    if re.fullmatch(
        r"\s*(?:year|month|period|quarter|fy|año|年|月|no\.?|#)\s*#?\s*", l
    ) or re.search(
        r"end of year|year #|period #|fiscal period|year number|\b(?:date|year end|fiscal year|flag|switch|toggle|scenario|escenario|scénario|selector|index|case|status|month number|id|identifier|serial|sequence|rank|fecha)\b|日期|开关|年份|序号|编号",
        l,
    ):
        return
    if re.fullmatch(r"base|bajo|alto|bear|bull|low|high|downside|upside", l):
        for j in range(y, max(0, y - 6), -1):
            head = label(w, key(s, x, j - 1)).strip().lower()
            if head and not re.fullmatch(
                r"base|bajo|alto|bear|bull|low|high|downside|upside", head
            ):
                l = re.sub(r"\b(?:fy)?\d{2,4}[efa]\b", "", head).strip() + " " + l
                break
    growth = bool(
        re.search(
            r"growth|change|inflation|margin|margem|crecim|margen|增长|增速|利润率|variation|croissance",
            l,
        )
    )
    life = bool(
        re.search(r"useful life|remaining life|term in years|vida útil|年限|durée", l)
    )
    interest = bool(
        re.search(
            r"interest rate|interés|margin per year|spread|debt rate|利率|利差", l
        )
    )
    pct = "%" in cell_format(c) or "%" in l
    if v in (0, 1, -1) and not (v == 0 and growth and pct or v == 1 and re.search(r"start|launch|useful life|first month|first year",l)):
        return
    rate = (
        "%" in cell_format(c)
        or abs(v) < 1
        and (
            pct or growth or interest or bool(re.search(r"rate|ratio|tasa|taux|率", l))
        )
    )
    business = bool(
        re.search(
            r"requirement|availability|overtime|reorder|on hand|inbound|backorders?|reserved|lead time|stock|guaranteed|threshold|sla|usage|consumption|output|demand|fee|production|salary|wage|staff|commission|discount|units|quantity|inventory|capacity|start|life|launch|cost|price|capex|volume|expense|rate|sales|revenue|multiple|ebitda|yield|pay.?out|dividend|amorti|deprec|税|成本|单价|销量|折旧|派息|prix|taux|precio|tasa|múltiplo",
            l,
        )
    )
    integer = (
        not rate
        and int(v) == v
        and bool(
            re.search(
                r"requirement|availability|reorder|stock|on hand|inbound|backorders?|reserved|lead time|boxes|pieces|workers|guaranteed energy|useful life|units|headcount|number of|# of|quantity|employees|# |first (?:year|month|period)|month #|start(?:ing)? (?:year|month|period)|launch|duration|启动|人数|数量",
                l,
            )
        )
    )
    if rate:
        if growth and not interest:
            lo, hi = -0.5, 0.95
        else:
            lo, hi = sorted((v * 0.05, v * 5))
            lo, hi = max(-1, lo), min(1, hi)
            if interest:
                hi = min(hi, 0.35)
            if re.search(r"tax rate|tipo impositivo|税率", l):
                hi = min(hi, 0.5)
    elif life:
        lo, hi = max(1, v * 0.05), min(100, v * 5)
    else:
        lo, hi = sorted((v * 0.05, v * 5))
    if integer and re.search(r"start|launch|first month|first year",l):
        lo, hi = 1, hi
    if integer:
        lo, hi = math.ceil(lo), math.floor(hi)
    if not lo <= v <= hi or hi <= lo:
        return
    return dict(
        base=v,
        low=lo,
        high=hi,
        integer=integer,
        rate=rate,
        semantic=l,
        priority=int(business or growth or life) * 3
        + int(rate)
        + int(any(FORECAST.search(t) for t in heads)) * 2,
    )


def series(w, drive):
    """Maximal adjacent runs of equivalent units and labels, by either time axis."""
    buckets = defaultdict(list)
    for k, c in drive.items():
        s, x, y = addr(k)
        unit = c["rate"], c["integer"], cell_format(get(w, k))
        if not any(
            re.fullmatch(
                r"(?:base case|base|downside|upside|bear|bull|scenario\s*\d+)",
                h.strip(),
                re.I,
            )
            for h in column_label(w, k)
        ):
            buckets[s, 0, y, c["semantic"], unit].append((x, k))
        axis = w[s]._cells.get((y + 1, x))
        if axis and (
            cell_date(axis)
            or PERIOD.fullmatch(str(cell_value(axis)).strip())
            or re.fullmatch(r"\d{4}[-/]\d\d?[-/]\d\d?", str(cell_value(axis)))
        ):
            buckets[s, 1, x, c["semantic"], unit].append((y, k))
    for vals in buckets.values():
        run = []
        for pos, k in sorted(vals):
            if run and pos != prev + 1:
                if len(run) > 1:
                    yield run
                run = []
            run.append(k)
            prev = pos
        if len(run) > 1:
            yield run


def edit_window(group):
    return group[:16] if len(group)>36 else group


def group_directions(group, drive):
    cs = [drive[k] for k in group]
    if cs[0]["rate"] or any(not c["base"] for c in cs):
        for step in (
            max(c["low"] - c["base"] for c in cs),
            min(c["high"] - c["base"] for c in cs),
        ):
            if step:
                yield {k: drive[k]["base"] + step for k in group}
    else:
        ratios = [sorted((c["low"] / c["base"], c["high"] / c["base"])) for c in cs]
        for ratio in (max(r[0] for r in ratios), min(r[1] for r in ratios)):
            if ratio != 1:
                yield {k: drive[k]["base"] * ratio for k in group}


def equivalent_cell(a, b):
    return (
        a == b
        if numeric(a) and numeric(b)
        else type(a) == type(b) and a == b
    )


def wrapper_formula(tests):
    return "=IFERROR(IF(AND(" + ",".join(tests) + "),1,0),0)" if tests else "=1"


def scratch_row(sheet, height):
    return (
        max(
            height,
            sheet.max_row,
            max(
                (m.max_row for m in sheet.merged_cells.ranges if m.min_col <= 4),
                default=0,
            ),
        )
        + 2
    )


def inspect_options(calc, w, boxes, options, blocks):
    """Evaluate all branch predicates natively, in the same sheet as their formula."""
    rows = {s: scratch_row(w[s], r) for s, (c, r) in boxes.items()}
    starts = rows.copy()
    pos = {}
    for block in blocks:
        for k in block:
            s = addr(k)[0]
            pos[k] = []
            for expr, m, conditions, kind, wrappers in options[k]:
                pred = ",".join(
                    ("(" + c + ")" if flag else "NOT(" + c + ")")
                    for c, flag in conditions
                )
                w[s].cell(rows[s], 1, "=IFERROR(IF(AND(" + pred + "),1,0),0)")
                pos[k].append(rows[s] - starts[s])
                rows[s] += 1
    areas = [[s, 0, starts[s] - 1, 0, r - 2] for s, r in rows.items() if r > starts[s]]
    _, data = calc.run(areas, load=(encode(w), boxes), audit=False)
    result = {a[0]: g for a, g in zip(areas, data)}
    for s, r in rows.items():
        for j in range(starts[s], r):
            del w[s]._cells[j, 1]
    return {
        k: [i for i, j in enumerate(p) if result[addr(k)[0]][j][0] == 1]
        for k, p in pos.items()
    }


def choose(block, options, active):
    if not all(active[k] for k in block):
        return
    freq = Counter(i for k in block for i in active[k])
    common = {i for i,n in freq.items() if n==len(block)}
    if any("IF" in opt[3].split("/") for k in block for opt in options[k]):
        common={i for i in common if len({(options[k][i][3],tuple(flag for _,flag in options[k][i][2])) for k in block})==1}
    if not common:
        return
    selected = {}
    for k in block:

        def rank(i):
            x = options[k][i][0]
            return ("REF" in structure("=" + x), freq[i], not GUARD.search(x), -i)

        selected[k] = options[k][max(common or active[k], key=rank)]
    return selected


def trial_areas(check):
    areas = []
    for s in sorted({addr(k)[0] for k in check}):
        points = [addr(k)[1:] for k in check if addr(k)[0] == s]
        x, y = zip(*points)
        areas.append([s, min(x), min(y), max(x), max(y)])
    return areas


def violations(rows):
    return [i for i, (m, d, v) in enumerate(rows) if m <= 1e-10 and abs(d) > 1e-8]


def light_sign(base, total):
    return abs(base) <= 1e-8 or base * total > 0


def symptom(light, strong, count, scale, middle=False, step=0):
    # Only a continuous midpoint gets half the endpoint materiality floor.
    if middle and not step:
        scale /= 2
    return strong > light and (
        count >= 2 or strong >= max(5 * light, scale * 0.05, 1e-6)
    )


def quantum(formula):
    # Only a terminal rounding operation (possibly inside a transparent wrapper).
    x=formula.lstrip("=+- ").strip()
    m=re.fullmatch(r"(ROUND(?:UP|DOWN)?|INT|ABS|IF|IFERROR)\((.*)\)",x,re.I)
    if not m:
        return 0
    op=m[1].upper()
    args=[]
    pos=depth=0
    for t in LEX.finditer(m[2]):
        if t[0].endswith("("):
            depth+=1
        elif t[0]==")":
            depth-=1
            if depth<0:
                return 0
        elif not depth and t[0]==",":
            args.append(m[2][pos:t.start()].strip())
            pos=t.end()
    args.append(m[2][pos:].strip())
    if op=="INT":
        return 1
    if op.startswith("ROUND") and len(args)==2 and re.fullmatch(r"-?\d+",args[-1]) and abs(int(args[-1]))<=12:
        return 10**(-int(args[-1]))
    if op in ("ABS","IFERROR"):
        return quantum(args[0])
    if op=="IF":
        quanta=[quantum(a) for a in args[1:] if a not in ('""','0')]
        return min(quanta,default=0)
    return 0


def resolution(w,block,rec,rows,drive,graph):
    step=min(quantum(f) for f in rec["F"].values())
    if not step and all(float(r[2]).is_integer() for r in rows) and re.search(
        r"\b(?:headcount|employees|units|boxes|stock|inventory|workers|pieces|hours|mw)\b|人数|件数|工时",rec["label"]+" "+" ".join(column_label(w,block[0])[:1]),re.I):
        step=1
    # An all-zero clipped series has no intrinsic magnitude. Use typical direct
    # business operands, excluding period codes, controls and historical inputs.
    operands=sorted(abs(c["base"]) for c in drive.values() if c["depth"]==1 and c["priority"]>=3 and not c["rate"])
    typical=operands[len(operands)//2] if operands else 0
    peak=max(abs(r[2]) for r in rows)
    magnitude=max(peak,typical) if step else peak
    return step,magnitude


def light_ok(rec,delta):
    q=rec["quantum"]
    if delta<=1e-8 or delta>rec["light_limit"]+1e-8:
        return False
    if not q:
        return True
    return abs(delta/q-round(delta/q))<1e-6 and delta>=q-1e-8 and delta<=rec["business_scale"]*0.1+1e-8


def ladder(light,middle,extreme,step=0):
    if not 1e-8 < light < middle < extreme:
        return False
    return not step or (min(middle-light, extreme-middle) >= step*(1-1e-6)
                        and all(abs(d/step-round(d/step)) < 1e-6 for d in (light,middle,extreme)))


def regimes(block,options,active,f):
    # A single copied numeric guard may change branch along a time axis.
    # Contract the entire template and require independent hits on both sides.
    try:
        copied=uniform({k:f[k] for k in block})
    except Exception:
        return
    if not copied or not all(
        len(active[k])==1 and len(options[k])==2 and
        options[k][0][3].split("/")[-1] in ("IF","MIN","MAX") for k in block):
        return
    groups=[[k for k in block if active[k]==[i]] for i in range(2)]
    if not all(len(g)>=2 for g in groups):
        return
    return groups


def legal_hidden(edits,drive,groups):
    if not edits or not set(edits)<=set(drive):
        return False
    ratios=[]
    for k,v in edits.items():
        c=drive[k]
        if not (numeric(v) and c["priority"]>=3 and c["base"] and c["low"]<=v<=c["high"]):
            return False
        if c["integer"] and int(v)!=v:
            return False
        if re.search(r"\b(actuals?|historical|date|switch|flag|sequence|index|serial|identifier|id)\b",c["semantic"],re.I):
            return False
        ratios.append(v/c["base"])
    if any(abs(r-1)>0.120000001 for r in ratios):
        return False
    return len(edits)<=2 or (len(edits)<=12 and any(set(edits)==set(g) for g in groups)
                             and max(ratios)-min(ratios)<1e-9)


def hidden_search(probe,drive,order,groups,stats):
    # Search in small, legal proportional directions. Shrink a feasible
    # crossing to the nearest sampled one-sided state, then verify natively.
    def feasible(q):
        return q and q["ok"] and q["delta"]==0 and min(r[0] for r in q["rows"])>=0
    def point(group,scale):
        edits={}
        for k,sign in group:
            c=drive[k]
            v=c["base"]*(1+sign*scale)
            if c["integer"]:
                v=round(v)
            if v!=c["base"]:
                edits[k]=v
        if legal_hidden(edits,drive,groups):
            stats["hidden_trials"]+=1
            return probe(edits)
    def directions():
        for g in groups:
            if 2<len(g)<=12:
                for sign in (-1,1):
                    yield [(k,sign) for k in g]
        singles=[k for k in order if drive[k]["priority"]>=3][:16]
        for k in singles:
            for sign in (-1,1):
                yield [(k,sign)]
        for i,k in enumerate(singles[:5]):
            for j in singles[i+1:6]:
                for left in (-1,1):
                    for right in (-1,1):
                        yield [(k,left),(j,right)]
    for group in directions():
        # Rounding independently can destroy the common ratio of a count
        # series. Search whole percentage steps without relaxing equality.
        steps=[j/100 for j in range(1,13)] if len(group)>2 else (0.12,0.05)
        for upper in steps:
            best=point(group,upper)
            if not feasible(best):
                continue
            lower=0
            for _ in range(12):
                mid=(lower+upper)/2
                q=point(group,mid)
                if feasible(q):
                    upper,best=mid,q
                else:
                    lower=mid
            return best


def alternatives(block,options,active,f):
    native=choose(block,options,active)
    if native:
        yield "default_native",native,None
        return
    if not all(active[k] for k in block):
        return
    for i in range(min(len(options[k]) for k in block)):
        chosen={k:options[k][i] for k in block}
        if not any(i in active[k] for k in block):
            continue
        if len({(p[3],tuple(flag for _,flag in p[2])) for p in chosen.values()})!=1:
            continue
        yield "counterfactual_v0",chosen,None
    groups=regimes(block,options,active,f)
    if groups:
        yield "mixed_branch",{k:options[k][active[k][0]] for k in block},groups


def naturalness(source):
    if source=="mixed_branch":
        return "mixed_branch_ablation"
    if source=="counterfactual_v0":
        return "unified_counterfactual_v0"
    assert source=="default_native"
    return "unified_default"


def solve(calc, w, boxes, check, block, chosen, graph, rec, deadline):
    leaves = list(graph.leaves(block))
    rec["numeric_leaves"] = len(leaves)
    rec["historical_leaves"] = [
        k for k, n in leaves if recorded(addr(k)[0]) or mixed(w, k) or historical(w, k) or restricted(w, k)
    ]
    rejected = set(rec["historical_leaves"])
    drive = {
        k: dict(c, depth=n)
        for k, n in leaves
        if not isinstance(get(w, k), MergedCell)
        and k not in rejected
        and (c := bounds(w, k))
    }
    order = sorted(
        drive, key=lambda k: (drive[k]["depth"] * 2 - drive[k]["priority"], addr(k))
    )
    rec["eligible_drivers"] = len(order)
    groups = sorted(
        series(w, drive), key=lambda g: (min(drive[k]["depth"] for k in g), -len(g), g)
    )[:16]
    # Bound the number of simultaneous edits in a public overfit formula.
    # Always strip and replay the complete output block.
    groups = [edit_window(g) for g in groups]
    rec["series_groups"] = groups
    order = order[:36] + [k for k in order[36:] if drive[k]["priority"] >= 3][:36]
    rec["tested_drivers"] = list(dict.fromkeys(order + [k for g in groups for k in g]))
    if not order:
        return "no_legal_driver"
    s = addr(block[0])[0]
    start = scratch_row(w[s], boxes[s][1])
    for i, k in enumerate(block):
        x, m, _, _, wrappers = chosen[k]
        p = k.rsplit("!", 1)[1]
        for j, expr in enumerate((m, "(" + x + ")-(" + p + ")", p), 1):
            w[s].cell(start + i, j, "=" + expr)
        w[s].cell(start + i, 4, wrapper_formula(wrappers))
    scratch = encode(w)
    for i in range(len(block)):
        for j in range(1, 5):
            del w[s]._cells[start + i, j]
    areas = [[s, 0, start - 1, 3, start + len(block) - 2]] + trial_areas(
        set(check) | set(w._limits)
    )
    stats = Counter()
    previous = {}

    def probe(edits, init=False):
        if time.monotonic() > deadline:
            raise TimeoutError("search_budget")
        stats["probes"] += 1
        reset = {k: drive[k]["base"] for k in previous}
        previous.clear()
        previous.update(edits)
        err, data = calc.run(
            areas,
            dict(reset, **edits),
            load=(scratch, boxes) if init else None,
            audit=True,
        )
        if err:
            stats["formula_rejects"] += 1
            return
        if any(row[3] != 1 for row in data[0]):
            stats["wrapper_rejects"] += 1
            return
        rows = [row[:3] for row in data[0]]
        if not all(numeric(z) for row in rows for z in row):
            stats["undefined"] += 1
            return
        grid = {
            key(a[0], a[1] + j, a[2] + i): v
            for a, g in zip(areas[1:], data[1:])
            for i, row in enumerate(g)
            for j, v in enumerate(row)
        }
        violation = unsafe(w._limits, grid)
        if violation:
            stats["finance_rejects"] += 1
            rec.setdefault("finance_example", violation)
            return
        ok = valid(check, grid)
        if not ok:
            stats["check_rejects"] += 1
            return
        return dict(
            inputs=edits,
            rows=rows,
            ok=ok,
            hit=violations(rows),
            delta=max(abs(row[1]) for row in rows),
            total=sum(row[1] + row[2] for row in rows),
        )

    rec["search"] = stats
    base = probe({}, True)
    hidden={}
    if rec["v0_source"]=="counterfactual_v0":
        base=hidden_search(probe,drive,order,groups,stats)
        if not base:
            return "no_legal_hidden"
        hidden=base["inputs"].copy()
        rec["v0_edited_drivers_count"]=len(hidden)
        rec["v0_max_rel_shift"]=max(abs(v/drive[k]["base"]-1) for k,v in hidden.items())
        # Every exposed state starts at the same counterfactual anchor.
        raw_probe=probe
        def anchored(edits):
            return raw_probe(dict(hidden,**edits))
        probe=anchored
        for k,c in drive.items():
            v=hidden.get(k,c["base"])
            radius=abs(c["base"])*0.25
            drive[k]=dict(c,native_base=c["base"],base=v,
                          low=max(c["low"],c["base"]-radius),
                          high=min(c["high"],c["base"]+radius))
    if (
        not base
        or not base["ok"]
        or base["delta"] > 1e-8
        or min(r[0] for r in base["rows"]) < -1e-8
    ):
        return "scratch_baseline"
    scale = max(1, max(abs(r[2]) for r in base["rows"]))
    step,magnitude=resolution(w,block,rec,base["rows"],drive,graph)
    rec.update(quantum=step,business_scale=magnitude,light_limit=max(scale*0.05,step))

    def vector(direction, t):
        ans = {}
        for k, end in direction.items():
            c = drive[k]
            x = c["base"] * (1 - t) + end * t
            ans[k] = (
                max(math.ceil(c["low"]), min(math.floor(c["high"]), round(x)))
                if c["integer"]
                else max(c["low"], min(c["high"], x))
            )
        return ans

    rows_by_part = [{block.index(k) for k in p} for p in (rec.get("regimes") or rec.get("parts", [block]))]
    def triggered(q):
        if not q or not q["ok"] or not q["hit"] or min(q["hit"]) >= len(block)-1:
            return False
        if not all(indices.intersection(q["hit"]) for indices in rows_by_part):
            stats["incomplete_joint"]+=1
            return False
        return True

    ranked = []
    for k in order:
        c = drive[k]
        for end in (c["low"], c["high"]):
            if end == c["base"]:
                continue
            t = min(1, max(0.05, 1 / abs(end - c["base"]))) if c["integer"] else 0.05
            q = probe(vector({k: end}, t))
            if not q:
                continue
            score = (
                max(
                    (r[0] - u[0]) / max(1e-6, abs(r[0]))
                    for r, u in zip(base["rows"][:-1], q["rows"][:-1])
                )
                / t
            )
            if score <= 1e-9 and (any("IF" in item[3].split("/") for item in chosen.values())
                                 or rec["domain"] in ("inventory_capacity","operations","manufacturing","energy_power")):
                # Equality and compound predicates can have a flat local derivative.
                far = probe(vector({k: end}, 1))
                if far:
                    score=max((r[0]-u[0])/max(1e-6,abs(r[0])) for r,u in zip(base["rows"][:-1],far["rows"][:-1]))
            if score > 1e-9:
                ranked.append((score, k, end))
    ranked.sort(reverse=True)
    rec["sensitivity"] = [dict(key=k, limit=end, score=sc) for sc, k, end in ranked]
    directions = [{k: end} for _, k, end in ranked[:8]]
    pairs = [
        {k: e, j: d}
        for i, (_, k, e) in enumerate(ranked[:5])
        for _, j, d in ranked[i + 1 : 6]
        if k != j
    ]
    joint = []
    for group in groups:
        for direction in group_directions(group, drive):
            joint.append(("row_group", direction))
    rec["joint_directions"] = len(joint)
    candidates = (
        joint + [("single", d) for d in directions] + [("pair", d) for d in pairs[:6]]
    )
    # A cumulative cap can bind in the terminal period first. Reduce the final
    # flow while moving the contiguous prefix, to isolate earlier crossings.
    for group in groups:
        if len(group) >= 3 and all(
            drive[k]["base"] > 0 and not drive[k]["rate"] for k in group
        ):
            for d in group_directions(group[:-1], drive):
                if d[group[0]] > drive[group[0]]["base"]:
                    d[group[-1]] = drive[group[-1]]["low"]
                    candidates.append(("row_group_tail", d))
    if rec.get("seeded"):
        initial = graph.closure(block[:1])
        edges = [(k,end) for _,k,end in ranked if k in initial]
        candidates.extend(("opening_pair", {k:e, j:d}) for i,(k,e) in enumerate(edges[:5])
                          for j,d in edges[i+1:6] if k!=j)
    if rec.get("regimes"):
        # Calibrate independent directions at their own first crossing, then
        # superpose them. Recheck all constraints and both branches jointly.
        hits=[]
        for indices in rows_by_part:
            for _,k,end in ranked:
                base_value=drive[k]["base"]
                radius=abs(base_value)*0.25
                end=max(base_value-radius,min(base_value+radius,end))
                def crosses(t):
                    v=probe(vector({k:end},t))
                    return v and indices.intersection(v["hit"])
                if crosses(1):
                    lo,hi=0,1
                    for _ in range(18):
                        mid=(lo+hi)/2
                        if crosses(mid):
                            hi=mid
                        else:
                            lo=mid
                    hits.append((k,end,hi))
                    break
        if len(set(k for k,_,_ in hits))==2:
            candidates=[("paired_crossings",{k:end for k,end,_ in hits})]
    best = None
    partial = False
    light_seen = False
    attenuated = set()
    for mode, direction in candidates:
        if best and time.monotonic() > deadline - 5:
            break
        stats[mode] += 1

        def point(t):
            edits = vector(direction, t)
            if mode=="paired_crossings":
                for k,end,start_at in hits:
                    edits[k]=vector({k:end},start_at+(1-start_at)*t)[k]
            if mode == "row_group_tail":
                last = next(reversed(direction))
                edits[last] = direction[last]
            return edits

        samples = []
        endpoint=False
        for t in (1, 0.75, 0.5, 0.25):
            q = probe(point(t))
            if t==1: endpoint=bool(q)
            if triggered(q):
                samples.append((t, q))
        if not samples and endpoint:
            continue
        if not samples:
            # Search along the feasible edge when the endpoint violates financial constraints.
            left,right=0,1
            for _ in range(8):
                mid=(left+right)/2
                q=probe(point(mid))
                if q:
                    left=mid
                    if triggered(q):
                        samples.append((mid,q))
                else:
                    right=mid
                if left==0 and right<1e-8:
                    break
            if not samples:
                continue
        partial = True
        hi, strong = max(samples, key=lambda z: (len(z[1]["hit"]), z[1]["delta"]))
        left = 0
        right = hi
        light = strong
        for _ in range(18):
            mid = (left + right) / 2
            q = probe(point(mid))
            if triggered(q):
                right = mid
                light = q
            else:
                left = mid
        if mode=="paired_crossings":
            first=probe(point(0))
            if triggered(first):
                light=first
        rec["min_crossing_delta"]=min(light["delta"],rec.get("min_crossing_delta",light["delta"]))

        if min(light["hit"]) == len(block) - 1:
            continue
        # A discrete activation jumps by an entire payment. At the first
        # crossing, jointly scale the upstream amount for a light violation.
        if (
            mode == "single"
            and not light_ok(rec,light["delta"])
            and drive[next(iter(direction))]["integer"]
            and next(iter(direction)) not in attenuated
        ):
            attenuated.update(direction)
            for other in order:
                c = drive[other]
                if other in direction or c["integer"] or c["rate"]:
                    continue
                value = min((c["low"], c["high"]), key=abs)
                stats["pair_attenuated"] += 1
                q = probe(dict(light["inputs"], **{other: value}))
                if (
                    q
                    and q["hit"] == light["hit"]
                    and light_ok(rec,q["delta"])
                    and light_sign(base["total"], q["total"])
                ):
                    light = q
                    mode = "pair_attenuated"
                    direction = dict(direction, **{other: c["base"]})
                    break
        if (
            not light_sign(base["total"], light["total"])
            or not light_ok(rec,light["delta"])
        ):
            continue
        light_seen = True
        if not symptom(light["delta"], strong["delta"], len(strong["hit"]), scale):
            continue
        stress = probe(point((right + hi) / 2))
        if (
            not triggered(stress)
            or stress["inputs"] in (light["inputs"], strong["inputs"])
        ):
            continue
        # The furthest feasible point is private. Require an intermediate
        # public symptom with smaller measured error, including discrete jumps.
        if not ladder(light["delta"],stress["delta"],strong["delta"],step) or not symptom(light["delta"],stress["delta"],len(stress["hit"]),scale,True,step):
            continue
        strong,stress=stress,strong
        score = (-len(light["hit"]), len(strong["hit"]), strong["delta"])
        if best is None or score > best[0]:
            best = score, [base, light, strong, stress], direction, mode
        if len(light["hit"]) == 1 and len(strong["hit"]) >= 2:
            break
    if not best:
        return (
            "light_without_symptom_or_stress"
            if light_seen
            else ("crossing_without_light" if partial else "unreachable_or_checks")
        )
    _, samples, direction, rec["direction"] = best
    direction=dict(hidden,**direction)
    rec["bounds"] = {k: drive[k] for k in direction}
    rec["vectors"] = [
        {k: q["inputs"].get(k, drive[k]["base"]) for k in direction} for q in samples
    ]
    rec["trials"] = [{k: v for k, v in q.items() if k != "inputs"} for q in samples]


def shadow(b, rec, boxes):
    # Private instrument only. Compare the protected rule and margin on the same state.
    w = book(b)
    attach(w, b)
    sheet = addr(rec["target"][0])[0]
    r = scratch_row(w[sheet], boxes[sheet][1])
    for i, k in enumerate(rec["target"]):
        w[sheet].cell(r + i, 1, rec["F"][k])
        w[sheet].cell(r + i, 2, "=" + rec["margin"][k])
        w[sheet].cell(r + i, 3, wrapper_formula(rec["wrappers"][k]))
    return encode(w), [sheet, 0, r - 1, 2, r + len(rec["target"]) - 2]


def testpacks(files, rec, boxes, check):
    """Evaluate each scenario from disk bytes. A lookup-table repair must fail privately."""
    f = rec["F"]
    g = rec["G"]
    vectors = rec["vectors"]

    def literal(k):
        s, a = k.rsplit("!", 1)
        return quote_sheetname(s) + "!" + a

    cond = (
        "OR("
        + ",".join(
            "AND("
            + ",".join(
                "ABS(" + literal(k) + "-(" + repr(v) + "))<1E-9" for k, v in vec.items()
            )
            + ")"
            for vec in vectors[:3]
        )
        + ")"
    )
    over = {k: "=IF(" + cond + "," + x[1:] + "," + g[k][1:] + ")" for k, x in f.items()}
    equivalent = {k: "=(" + x[1:] + ")+0" for k, x in f.items()}
    limits = finance(book(files[0][0]))
    instruments = [
        (shadow(gold, rec, boxes), shadow(inp, rec, boxes)) for gold, inp in files
    ]

    def replay(_):
        results = {}
        with Calc() as c:
            for v in (3, 2, 1, 0):
                gold, inp = files[v]
                fg = c.grid(gold, boxes)
                gg = c.grid(inp, boxes)
                if unsafe(limits, fg) or not valid(check, fg):
                    raise ValueError("gold_checks")
                if any(fg.get(k)!=gg.get(k) or k in fg for k in rec.get("blank_controls",[])):
                    raise ValueError("blank_regression")
                if (fg == gg) != (v == 0):
                    raise ValueError("unexpected_whole_grid_difference")
                if c.grid(patch(inp, f), boxes) != fg:
                    raise ValueError("transplant")
                if c.grid(patch(inp, equivalent), boxes) != fg:
                    raise ValueError("equivalent_repair")
                if (c.grid(patch(inp, over), boxes) == fg) != (v != 3):
                    raise ValueError("overfit_probe")
                diff = {
                    k: gg[k] - fg[k]
                    for k in f
                    if numeric(gg.get(k))
                    and numeric(fg.get(k))
                    and abs(gg[k] - fg[k]) > 1e-8
                }
                if bool(diff) != (v != 0):
                    raise ValueError("target_difference")
                same_state = []
                for grid, (blob, area) in zip((fg, gg), instruments[v]):
                    errors, data = c.run([area], load=(blob, boxes))
                    if errors:
                        raise ValueError("instrument_error")
                    same_state.append(data[0])
                direct = {}
                for k, (protected, margin, active_f), (policy, gm, active_g) in zip(
                    f, *same_state
                ):
                    if (
                        not all(map(numeric, (protected, margin, policy, gm)))
                        or abs(protected - fg[k]) > 1e-8
                        or active_f != 1
                        or active_g != 1
                    ):
                        raise ValueError("instrument_drift")
                    if k in diff and abs(gg[k] - policy) > 1e-8 and gm <= 1e-10:
                        direct[k] = [gm, gg[k] - policy]
                if bool(direct) != (v != 0):
                    raise ValueError("no_direct_violation")
                if v == 1 and (
                    len(direct) > len(rec["trials"][v]["hit"])
                    or not any(
                        k in direct
                        for part in rec.get("parts", [list(f)])
                        for k in part[:-1]
                    )
                ):
                    raise ValueError("light_direct")
                scale = max(1, max(abs(row[2]) for row in rec["trials"][0]["rows"]))
                total = sum(gg[k] for k in f)
                if v == 1 and (
                    not light_sign(rec["trials"][0]["total"], total)
                    or not any(k in diff for k in list(f)[:-1])
                ):
                    raise ValueError("light_aggregate")
                if v == 1 and not light_ok(rec,max(map(abs, diff.values()))):
                    raise ValueError("light_magnitude")
                omitted = []
                for part in rec.get("regimes") or rec.get("parts", []):
                    repaired = c.grid(patch(inp, {k: f[k] for k in f if k not in part}), boxes)
                    omitted.append([k for k in part if numeric(repaired.get(k))
                                    and numeric(fg.get(k)) and abs(repaired[k] - fg[k]) > 1e-8])
                results[VERS[v]] = dict(
                    omitted=omitted,
                    grid_F=sha(json.dumps(fg, sort_keys=True).encode()),
                    grid_G=sha(json.dumps(gg, sort_keys=True).encode()),
                    diff=diff,
                    direct=direct,
                    total_G=total,
                    local_sign_violation=any((fg[k]>=0 and gg[k]<0) or (fg[k]<0 and gg[k]>0) for k in diff),
                    checks=len(check),
                    wrappers_active=True,
                    equivalent=True,
                    overfit_matches=v != 3,
                )
        light = results[VERS[1]]
        strong = results[VERS[2]]
        if not ladder(*(max(map(abs,results[v]["diff"].values())) for v in VERS[1:]),step=rec["quantum"]):
            raise ValueError("nonmonotone_grid")
        if not symptom(
            max(map(abs, light["diff"].values())),
            max(abs(d) for _, d in strong["direct"].values()),
            len(strong["direct"]),
            scale, True, rec["quantum"],
        ):
            raise ValueError("symptom_direct")
        return results

    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(replay, range(2))
    if a != b:
        raise ValueError("process_disagreement")
    rec["replay_hashes"]=[sha(json.dumps(v,sort_keys=True).encode()) for v in (a,b)]
    if rec.get("regimes") or rec.get("parts"):
        rec["omissions"] = {v: probe["omitted"] for v, probe in a.items()}
        if any(not all(a[v]["omitted"]) or not all(set(p).intersection(a[v]["direct"]) for p in (rec.get("regimes") or rec["parts"])) for v in VERS[1:]) or any(a[VERS[0]]["omitted"]):
            raise ValueError("partial_repair_reject")
    return a


def freeze(out, clean, rec, boxes, check):
    task = (D / "TASK.md").read_bytes()
    assert sha(task) == PROMPT
    files = [
        (patch(clean, vec), patch(clean, {**vec, **rec["G"]})) for vec in rec["vectors"]
    ]
    if any(privacy(b) for pair in files for b in pair):
        raise ValueError("privacy_reject")
    rec["probes"] = testpacks(files, rec, boxes, check)
    rec["v1_local_sign_violation"]=rec["probes"][VERS[1]]["local_sign_violation"]
    rec["v2_symptom_triggered"]=True  # testpacks requires the direct symptom predicate
    for i, (gold, inp) in enumerate(files):
        private = out / "private" / VERS[i]
        private.mkdir(parents=True, exist_ok=True)
        public = private if i == 3 else out / "frozen_inputs" / VERS[i]
        public.mkdir(parents=True, exist_ok=True)
        (private / "gold.xlsx").write_bytes(gold)
        (public / "input.xlsx").write_bytes(inp)
        (public / "TASK.md").write_bytes(task)
    rec["package"] = out.name


def names(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return Counter(
            (e.get("name"), e.get("localSheetId"))
            for e in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}definedName")
        )


def texts(w):
    return {
        s.title + "!" + a.coordinate: cell_value(a)
        for s in w
        for a in s._cells.values()
        if a.data_type == "s"
        and cell_value(a)
        and not re.fullmatch(r"https?://\S+", str(cell_value(a)))
    }


CONTEXT = re.compile(r"\b(?:min(?:imum)?|max(?:imum)?|positive|negative|floor|cap|capped|ceiling|limit|threshold|until|shortfall|excess|sweep|lower of|greater of|only if|trigger|starts?|launch|tiers?|band)\b|上限|下限|封顶|启动",re.I)

def dynamic_label(w,k):
    base=label(w,k)
    if base or not hasattr(w,"_native"):
        return base
    s,x,y=addr(k)
    return " ".join(v for i in range(min(x,20)) if isinstance(
        (v:=w._native.get(key(s,i,y))),str))[:180]


ENERGY=re.compile(r"\b(?:electricity|electric|power usage|energy|dispatch|megawatt|mwh|kwh|grid load|peak load|power generation)\b|电力|能源|电量|用电",re.I)


def business(w,k):
    for t in (dynamic_label(w,k),header_text(addr(k)[0]),*(header_text(h) for h in column_label(w,k)[:1])):
        if ENERGY.search(t):
            return "energy_power"
        if re.search(r"\b(?:usage|quantity|load|day ahead|generation)\b",t,re.I) and any(
            c.data_type=="s" and ENERGY.search(str(cell_value(c))) for c in w[addr(k)[0]]._cells.values()):
            return "energy_power"
        for domain,pattern in (
            ("dividend_equity",r"dividend|equity distribution|dividendo|payout|分红|派息"),
            ("manufacturing",r"manufactur|factory|throughput|production units|assembly|制造|生产线"),
            ("operations",r"operating hours|operations|utilization|service volume|operating cost|运营|工时"),
            ("payroll_headcount",r"\bot (?:cost|demand)\b|overtime|compensation|payroll|salar|wage|headcount|employee|staff|bonus|工资|人员"),
            ("inventory_capacity",r"reorder|stockout|inventor|stock level|capacity|warehouse|库存|产能"),
            ("tax",r"\btax|cash tax|income tax|imposto|impuesto|税"),
            ("debt_cash",r"debt|revolv|borrow|loan|repay|paydown|sweep|draw|funding|facility|mandatory amort|interest|liquidity|现金|贷款"),
            ("depreciation_amortization",r"deprec|amorti[sz]|net book|折旧|摊销"),
            ("project_timing",r"launch|start|ramp|timeline|phase|initiative|project timing|启动"),
            ("revenue_discount_sales",r"sales volume|orders|revenue|sales|pricing|commission|discount(?! rate| period| factor)|turnover|churn|折扣|佣金|销售"),
            ("debt_cash",r"cash|balance|working capital|distribution"),
            ("dividend_equity",r"equity|share|dilut|warrant")):
            if re.search(pattern,t,re.I):
                return domain
    return "other"


def context_words(w,k):
    heads=column_label(w,k)
    return semantics(header_text(" ".join([nearest_label(w,k),*heads[:1]]))) - set(
        "base baseline recommended scenario actual forecast current units days years".split())

def role(w,k):
    head=column_label(w,k)
    return semantics(header_text(head[0] if head else nearest_label(w,k))) - set(
        "baseline recommended current projected actual planned units".split())

def signature(formula):
    return tuple("REF" if t.subtype=="RANGE" else t.value.upper() for t in tokens(formula))

def same_bound(w,j,k,f,graph):
    # A zero floor nested below an identical named cap does not hide the cap.
    if not graph.deps.get(j,set()).intersection(graph.deps.get(k,set())):
        return False
    pair=[split_guard(f[c][1:]) for c in (j,k)]
    if not all(p and p[0]=="MIN" and not p[1] and not p[2] for p in pair):
        return False
    first,second=[p[3] for p in pair]
    if first[0].strip()!=second[0].strip() or not role(w,j).intersection(role(w,k)):
        return False
    def interior(t):
        p=split_guard(t)
        if p and p[0]=="MAX" and not p[1] and not p[2] and "0" in p[3]:
            t=p[3][1-p[3].index("0")]
        return signature("="+t)
    return interior(first[1])==interior(second[1])


def credible_twin(w,j,k,f,graph):
    # Keep thresholds and operators. Exact translated copies are conclusive.
    try:
        if uniform({j:f[j],k:f[k]}):
            return "translated"
    except Exception:
        pass
    a,b=signature(f[j]),signature(f[k])
    if not any(b[i:i+len(a)]==a for i in range(len(b)-len(a)+1)):
        return
    sj,x,y=addr(j)
    sk,u,v=addr(k)
    units=lambda c: ("%" in cell_format(get(w,c)),cell_date(get(w,c)))
    if units(j)!=units(k):
        return
    overlap=context_words(w,j)&context_words(w,k)
    same=role(w,j)==role(w,k) and bool(role(w,j))
    related=graph.deps.get(j,set()) & graph.deps.get(k,set())
    if (same and (overlap or related)) or (overlap and related and sj==sk and (x==u or y==v)):
        return "parallel_business_rule"

def explicit_rules(w,b,graph,f):
    # A narrative specifying the actual bound AND its operands is an answer,
    # including when it is printed on a separate instruction sheet.
    j=b[0]
    if not re.search(r"\b(?:MIN|MAX)\s*\(",f[j],re.I):
        return []
    names=[context_words(w,k) for k in graph.deps.get(j,()) if k not in graph.ranges]
    if len(names)<2:
        return []
    hits=[]
    for sheet in w:
        for c in sheet._cells.values():
            for t in (cell_value(c) if c.data_type=="s" else None,c.comment.text if c.comment else None):
                if not isinstance(t,str) or not POLICY.search(t):
                    continue
                words=semantics(t)
                n=sum(bool(words & q) for q in names)
                if n>=min(len(names),3) and len(words.intersection(set.union(*names)))>=3:
                    hits.append(sheet.title+"!"+c.coordinate)
    return hits


def classify(w,graph,b,shapes,f,hits):
    if not hasattr(w,"_cue_cache"):
        cues=defaultdict(list)
        for sheet in w:
            for c in sheet._cells.values():
                for t in (cell_value(c) if c.data_type=="s" else None,c.comment.text if c.comment else None):
                    if isinstance(t,str) and (CONTEXT.search(t) or POLICY.search(t) or LITERAL.search(t)):
                        cues[sheet.title].append((c.coordinate,bool(LITERAL.search(t))))
        w._cue_cache=cues
    s=addr(b[0])[0]
    scope={addr(k)[0] for k in graph.closure(b)}
    targets=set(b)
    scope.update(addr(k)[0] for k,deps in graph.deps.items() if k not in graph.ranges and targets.intersection(deps))
    literal=[sh+"!"+p for sh in sorted(scope) for p,yes in w._cue_cache[sh] if yes]
    outside=[sh+"!"+p for sh in w._cue_cache if sh not in scope for p,yes in w._cue_cache[sh] if yes]
    explicit=explicit_rules(w,b,graph,f)
    background=[]
    reasons={}
    representatives={}
    for k in b:
        representatives.setdefault((shapes[k],signature(f[k])),k)
    natural=[sh+"!"+p for sh in sorted(scope) for p,yes in w._cue_cache[sh] if not yes]
    block=set(b)
    patterns={shapes[k] for k in b}
    twins=[]
    adjacent=[]
    for k,shape in shapes.items():
        if k in block:
            continue
        sh,x,y=addr(k)
        if sh==s:
            adjacent.append(k)
        if same_bound(w,b[0],k,f,graph):
            twins.append(k)
            reasons[k]="same_cap"
            continue
        if not any(p in shape for p in patterns):
            continue
        for j in representatives.values():
            why=credible_twin(w,j,k,f,graph)
            if why:
                twins.append(k)
                reasons[k]=why
                break
        else:
            background.append(k)
    policy_hits=policy(w,graph,b,hits)
    near,twin=neighbors(b,shapes,w)
    tier="Reject_HardLeak" if literal or twins or explicit else (
        "Tier_1_NaturalContext" if natural or adjacent or background or policy_hits or near or twin else "Tier_0_ZeroCue")
    return dict(tier=tier,domain=business(w,b[0]),literal=literal,twins=twins,natural=natural,
                outside_literal=outside,background_guards=background,explicit_rules=explicit,twin_reasons=reasons,same_sheet_guards=len(adjacent),policy_evidence=policy_hits,
                sibling_boundary_templates=near,cross_sheet_scenario_twins=twin)


def siblings(rows, shapes, w, f, graph, hits):
    groups=defaultdict(list)
    for r in rows:
        b=r["target"]
        if r.get("twins") and not r["literal"]:
            groups[addr(b[0])[0],shapes[b[0]]].append(r)
    for (s,pattern),members in groups.items():
        if len(members)<2 or re.search("sensitivity|scenario",s,re.I):
            continue
        parts=[r["target"] for r in members]
        b=sum(parts,[])
        if len(b)>512 or min(map(len,parts))<2:
            continue
        try:
            if not all(uniform({k:f[k] for k in p}) for p in parts):
                continue
        except Exception:
            continue
        meta=classify(w,graph,b,shapes,f,hits)
        if meta["twins"] or meta["literal"]:
            continue
        yield dict(target=b,parts=parts,status="not_evaluated",**meta)


def layout(sheets, formulas):
    if sheets >= 2 and formulas >= 50:
        return "multi_sheet"
    if sheets == 1 and formulas >= 80:
        return "single_sheet_80plus"


def generate(raw, out, log):
    try:
        w = book(raw)
    except Exception as exc:
        log["detail"] = str(exc.__cause__ or exc)[:300]
        return "parse_failure"
    notes(w)
    log["drawing_fallback"] = getattr(w, "_drawing_fallback", False)
    boxes = dims(w)
    log["overflow_text"] = [
        key(sh.title, c.column - 1, c.row - 1)
        for sh in w
        for c in sh._cells.values()
        if c.column > 1024 and c.data_type == "s" and cell_value(c)
    ]
    f = extract(w)
    log.update(sheets=len(boxes), formulas=len(f), boxes=boxes)
    log["layout_tier"] = layout(len(boxes), len(f))
    if any(width > 1024 for width, height in boxes.values()):
        return "unsupported_calc_width"
    if not log["layout_tier"]:
        return "size"
    shapes, options, blocks = discover(w, f)
    log["native_boundary"] = bool(shapes)
    w._limits = finance(w)
    log["limits"] = w._limits
    rows = log["blocks"] = [dict(target=b, status="not_evaluated") for b in blocks]
    rule_cells = rules(w)
    log.update(
        guard_formulas=len(shapes), policy_hits=sum(map(len, rule_cells.values()))
    )
    if any(a.data_type == "e" for s in w for a in s._cells.values()):
        return "source_errors"
    if w._external_links:
        return "external_links"
    if not shapes:
        return "no_boundary"
    if sum(c * r for c, r in boxes.values()) > 1800000:
        return "grid_budget"
    deadline = time.monotonic() + 210
    with Calc() as calc:
        try:
            original = calc.grid(raw, boxes)
        except ValueError as e:
            log["detail"] = str(e)
            return "source_errors"
        try:
            check = checks(w, f, original)
        except ValueError as e:
            log["detail"] = str(e)
            return "baseline_checks"
        log["checks"] = check
        source_text = texts(w)
        pii = contacts(w)
        log["contact_fields"] = len(pii)
        for k in pii:
            source_text[k] = "[redacted]"
        clean = sanitize(raw, pii)
        attach(w, clean)
        if privacy(clean):
            log["privacy_reasons"] = Counter(privacy(clean))
            return "privacy_reject"
        log["eligible"] = True
        if len(blocks) > 3000:
            return "block_budget"
        rebuilt = book(clean)
        new_text = texts(rebuilt)
        added = sum((names(clean) - names(raw)).values())
        text_diff = sum(
            source_text.get(k) != new_text.get(k)
            for k in source_text.keys() | new_text.keys()
        )
        if added or text_diff or f != extract(rebuilt):
            return "sanitization_drift"
        del rebuilt
        try:
            native = calc.grid(clean, boxes)
        except ValueError as e:
            log["detail"]=str(e)
            return "sanitized_formula_errors"
        drift = [
            k for k in original.keys() | native.keys()
            if not equivalent_cell(native.get(k), original.get(k))
            and not (k in pii and original.get(k)==pii[k] and native.get(k)=="[redacted]")
            and not re.fullmatch(r"https?://\S+", str(original.get(k)))
        ]
        if drift:
            log.update(drift_cells=len(drift), iterative=bool(w.calculation and w.calculation.iterate))
            return "sanitization_drift"
        w._native = native
        try:
            roots = [k for b in blocks if 2 <= len(b) <= 512 for k in b]
            local = len(f) > 512 * 8 or not roots
            graph = Graph(w, f, roots if local else None)
            log.update(local_graph=local, graph_nodes=len(graph.deps), shared_ranges=len(graph.ranges))
        except OverflowError:
            return "graph_budget"
        log["unresolved_formulas"] = len(graph.unsupported)
        pool = []
        for rec in rows:
            b = rec["target"]
            if len(b)<2:
                rec["status"]="singleton_terminal"
                continue
            if len(b)>512:
                rec["status"] = "block_length_budget"
                continue
            rec.update(classify(w,graph,b,shapes,f,rule_cells))
            if rec["tier"]=="Reject_HardLeak":
                rec["status"]="hard_leak"
            elif re.search(r"\b(?:checks?|validation|status|sensitivity|indicator|flag|tie[- ]?out|reconciliation)\b|校验|检查",header_text(addr(b[0])[0]+" "+label(w,b[0])),re.I):
                rec["status"]="diagnostic_or_sensitivity"

            else:
                pool.append(b)
        joint = []  # Never merge disjoint targets to bypass a hard leak.
        rows.extend(joint)
        pool.extend(r["target"] for r in joint)
        if not pool:
            return "no_stealth_block"
        active = inspect_options(calc, w, boxes, options, pool)
        privacy_hits = privacy(clean)
        plans=[]
        original_rows=list(rows)
        for rec in original_rows:
            if rec["status"]!="not_evaluated":
                continue
            b=rec["target"]
            blanks=[k for k in b if k not in native and not active[k] and any(x[4] for x in options[k])]
            if blanks:
                rec["blank_controls"]=blanks
                b=rec["target"]=[k for k in b if k not in blanks]
            if len(b)<2:
                rec["status"]="insufficient_active"
                continue
            choices=list(alternatives(b,options,active,f))
            if not choices:
                rec["status"]="inactive_or_undefined"
                continue
            for j,(source,chosen,parts) in enumerate(choices):
                row=dict(rec) if j else rec
                if j:
                    rows.append(row)
                plans.append((rows.index(rec) if not j else len(rows)-1,row,chosen,source,parts))
        solved=set()
        for i,rec,chosen,source,parts in plans:
            block=rec["target"]
            rec.update(v0_source=source,formula_naturalness=naturalness(source),
                       v0_edited_drivers_count=0,v0_max_rel_shift=0)
            if parts:
                rec["regimes"]=parts
            if tuple(block) in solved:
                rec["status"]="superseded_by_unified"
                continue
            if time.monotonic()>deadline:
                rec["status"]="timeout"
                continue
            g = {k: "=" + x[0] for k, x in chosen.items()}
            try:
                consistent = all(
                    uniform({k: g[k] for k in part})
                    for part in rec.get("regimes") or rec.get("parts", [block])
                )
                if not parts and any("REF" not in structure(v) for v in g.values()):
                    rec["status"]="constant_branch"
                    continue
                consistent = (
                    consistent
                    and (bool(rec.get("regimes")) or len({structure(v) for v in g.values()}) == 1)
                    and all(splice("", v[1:], "") == v[1:] for v in g.values())
                )
                if rec.get("parts"):
                    consistent = (
                        consistent and len({x[3] for x in chosen.values()}) == 1
                    )
            except Exception:
                consistent = False
            if not consistent:
                rec["status"] = "nonuniform_branch"
                continue
            lost, rec["zero_placeholder_lost"] = graph.lost(g)
            if lost:
                rec.update(status="orphan_param", lost=lost)
                continue
            if any(len(GUARD.findall(g[k])) >= len(GUARD.findall(f[k])) for k in block):
                rec["status"] = "if_stub"
                continue
            if graph.unsupported.intersection(graph.closure(block)):
                rec["status"] = "unsupported_reference"
                continue
            rec.update(
                F={k: f[k] for k in block},
                G=g,
                margin={k: x[1] for k, x in chosen.items()},
                kind=chosen[block[0]][3],
                wrappers={k: x[4] for k, x in chosen.items()},
                label=label(w, block[0]),
            )
            try:
                if source!="counterfactual_v0" and calc.grid(patch(clean, g), boxes) != native:
                    rec["status"] = "baseline_drift"
                    continue
                rec["gates"] = dict(
                    pure_branch_strip=int(
                        all(
                            any("=" + p[0] == g[k] for p in parse(f[k][1:]))
                            for k in block
                        )
                    ),
                    defined_names_added=added,
                    non_url_text_edits=text_diff,
                    remaining_if=sum(
                        bool(re.search(r"\bIF(?:ERROR)?\s*\(", x, re.I))
                        for x in g.values()
                    ),
                    orphan_param=len(lost),
                    sibling_boundary_templates=rec["sibling_boundary_templates"],
                    cross_sheet_scenario_twins=rec["cross_sheet_scenario_twins"],
                    policy_note_leak=len(rec["policy_evidence"]),
                )
                if rec["gates"]["pure_branch_strip"] != 1:
                    raise ValueError("branch witness")
                if privacy_hits:
                    rec["status"] = "privacy_reject"
                    continue
                fail = solve(calc, w, boxes, check, block, chosen, graph, rec, deadline)
                if fail:
                    rec["status"] = fail
                    continue
                freeze(out / ("block_%04d" % i), clean, rec, boxes, check)
                rec["status"] = "success"
                solved.add(tuple(block))
            except TimeoutError:
                rec["status"] = "timeout"
            except Exception as e:
                rec.update(status="partial_repair_reject" if str(e) == "partial_repair_reject" else "probe_or_solver_error", detail=str(e)[:250])
            print(out.name, i, rec["status"], rec.get("detail", ""), flush=True)
    states = Counter(r["status"] for r in rows)
    return next(
        (
            x
            for x in (
                "success",
                "timeout",
                "probe_or_solver_error",
                "partial_repair_reject",
                "light_without_symptom_or_stress",
                "crossing_without_light",
                "unreachable_or_checks",
                "no_legal_driver",
                "privacy_reject",
                "scratch_baseline",
            )
            if states[x]
        ),
        "no_stealth_block",
    )


def worker(args):
    path, expected, root = args
    raw = path.read_bytes()
    h = sha(raw)
    assert not expected or h == expected
    out = root / h
    out.mkdir(exist_ok=False)
    log = dict(sha256=h, new_calls=0, blocks=[])
    try:
        log["status"] = generate(raw, out, log)
    except Exception as e:
        traceback.print_exc()
        log.update(
            status="timeout" if isinstance(e, TimeoutError) else "engine_error",
            detail=str(e)[:300],
        )
    log["passed"] = sum("gates" in r for r in log["blocks"])
    log["solved"] = sum(r["status"] == "success" for r in log["blocks"])
    log["reasons"] = Counter(r["status"] for r in log["blocks"])
    save(out / "diagnostics.json", log)
    print(h[:10], log["status"], log["reasons"], flush=True)
    return {k: v for k, v in log.items() if k not in ("blocks", "checks", "boxes")}


def inputs(paths):
    for p in map(Path, paths):
        if p.is_dir():
            for q in sorted(p.rglob("*")):
                if q.suffix.lower() == ".xlsx" and not q.name.startswith("~"):
                    yield q, None
        elif p.suffix.lower() == ".json":
            obj = json.loads(p.read_text())
            items = obj["inputs"] if isinstance(obj, dict) else obj
            for x in items:
                if isinstance(x, str):
                    x = {"path": x}
                yield p.parent / x["path"], x.get("sha256")
        else:
            yield p, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    code = sha(SCRIPT.read_bytes())
    seen = set()
    jobs = []
    for p, h in inputs(args.inputs):
        actual = sha(p.read_bytes())
        assert not h or h == actual
        if actual not in seen:
            jobs.append((p, actual, args.out))
            seen.add(actual)
    meta = dict(
        new_calls=0, version=version, engine_sha256=code, inputs=[h for _, h, _ in jobs]
    )
    save(args.out / "started.json", meta)
    with ProcessPoolExecutor(min(4, len(jobs) or 1)) as pool:
        meta["results"] = list(pool.map(worker, jobs))
    assert sha(SCRIPT.read_bytes()) == code
    save(args.out / "ledger.json", meta)


if __name__ == "__main__":
    main()
