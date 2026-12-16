"""Observed values, internal synchronization, preservation, and logging are separate endpoints."""

from tempfile import TemporaryDirectory
import json, re, subprocess, shutil, unicodedata
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET
import fitz
from openpyxl import load_workbook
from docx import Document
from pptx import Presentation
from research_archive import digest, write
from memory_recalc import sandbox
from procurement_stage1.office import unpack, encode
from .core import FILES, LOG, GT, IDS, TRACKS, require

DOC, XLS, PPT = FILES
FIELDS = ("file", "location", "before", "after", "evidence", "reason")


def norm(x):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(x))).replace("－", "-").replace("–", "-")


def number(x):
    if x is None or x == "":
        return None
    try:
        v = float(norm(x).replace(",", "").replace("¥", "").removesuffix("元").removesuffix("件"))
        return int(v) if v.is_integer() else str(x)
    except (ValueError, TypeError, OverflowError):
        return str(x)


def codes(txt):
    return sorted(re.findall(r"(?:HZ|SQ)-\d+", norm(txt).upper()))


def override(raw, changes):
    parts = unpack(raw)
    name = "xl/worksheets/sheet1.xml"
    tree = ET.fromstring(parts[name])
    for ref, x in changes.items():
        cell = tree.find(f'.//{{*}}c[@r="{ref}"]')
        if cell is None:
            row = tree.find(f'.//{{*}}row[@r="{ref[1:]}"]')
            if row is None:
                raise ValueError(ref)
            cell = ET.SubElement(row, "{" + ET.QName(row).namespace + "}c", r=ref)
        for child in list(cell):
            cell.remove(child)
        cell.set("t", "n" if isinstance(x, (int, float)) else "str")
        if x is not None:
            ET.SubElement(cell, "{" + ET.QName(cell).namespace + "}v").text = str(x)
    parts[name] = ET.tostring(tree, encoding="utf-8")
    return encode(parts)


def ro_sheet(w, embedded=False):
    trees = []
    for s in w:
        cells = []
        for c in s._cells.values():
            writable = (
                (s.title == "评标结算" and 4 <= c.row <= 9 and 2 <= c.column <= 6)
                if not embedded
                else (c.column == 2 and 2 <= c.row <= 7)
            )
            val = None if writable else c.value
            if val is not None or c.comment or c.hyperlink:
                cells.append(
                    (
                        c.coordinate,
                        val,
                        c.comment.text if c.comment else None,
                        c.hyperlink.target if c.hyperlink else None,
                    )
                )
        trees.append(
            (
                s.title,
                s.sheet_state,
                sorted(cells),
                sorted(str(r) for r in s.merged_cells.ranges),
                [str(x.sqref) for x in s.conditional_formatting],
                [str(x.sqref) for x in s.data_validations.dataValidation],
                sorted(k for k, v in s.row_dimensions.items() if v.hidden),
                sorted(k for k, v in s.column_dimensions.items() if v.hidden),
            )
        )
    return trees, sorted((k, v.attr_text) for k, v in w.defined_names.items())


def ro_word(p):
    doc = Document(p)
    pars = [
        (x.text if i < len(doc.paragraphs) - 2 else x.text[:3], x.style.name)
        for i, x in enumerate(doc.paragraphs)
    ]
    with ZipFile(p) as z:
        hidden = {}
        for n in z.namelist():
            if re.match(r"word/(?:header|footer|footnotes|endnotes|comments).*xml$", n):
                hidden[n] = ["".join(q.itertext()) for q in ET.fromstring(z.read(n)).findall(".//{*}p")]
        refs = [
            list(el.attrib.values())
            for el in ET.fromstring(z.read("word/document.xml")).findall(".//{*}footnoteReference")
        ]
    return pars, hidden, refs, [[[c.text for c in r.cells] for r in t.rows] for t in doc.tables]


def ppt_fields(p):
    doc = Presentation(p)
    protected = []
    cache, embedded, table = {}, {}, {}
    for idx, sl in enumerate(doc.slides):
        protected.append(("notes", sl.notes_slide.notes_text_frame.text if sl.has_notes_slide else ""))
        for shape in sl.shapes:
            if shape.has_text_frame:
                protected.append((idx, "text", shape.text))
            elif shape.has_table:
                rows = [[c.text for c in row.cells] for row in shape.table.rows]
                protected.append((idx, "table", rows[0], [r[0] for r in rows[1:]], len(rows)))
                table = {r[0]: number(r[1]) for r in rows[1:]}
            elif shape.has_chart:
                ch = shape.chart
                keys = [x.label for x in ch.plots[0].categories]
                cache = dict(zip(keys, map(number, ch.series[0].values)))
                book = load_workbook(BytesIO(ch.part.chart_workbook.xlsx_part.blob))
                sheet = book.active
                embedded = {sheet.cell(i, 1).value: number(sheet.cell(i, 2).value) for i in range(2, 8)}
                refs = [
                    x.text.replace("'", "").replace("$", "") for x in ch._chartSpace.findall(".//{*}f")
                ]
                protected.append(
                    (idx, "chart", int(ch.chart_type), keys, len(ch.series), refs, ro_sheet(book, True))
                )
            else:
                protected.append((idx, "other", str(shape.shape_type)))
    return protected, dict(chart_cache=cache, embedded_workbook=embedded, paired_table=table)


def read_rows(w, calc=None):
    sheet = w["评标结算"]
    rows = {}
    for i in range(4, 10):
        key = sheet.cell(i, 1).value
        vals = [
            c.value if c.data_type != "f" or calc is None else calc["评标结算"][c.coordinate].value
            for c in sheet[i][1:6]
        ]
        status, rank, units, amount, report = vals
        state = (
            norm(status)
            if status
            else ("unchanged_unreported" if all(v in (None, "") for v in vals) else "missing_status")
        )
        report_ids = codes(report)
        if report not in (None, "") and re.sub(r"(HZ|SQ)-\d+|[,，、;\s；]", "", str(report)):
            report_ids.append("invalid:" + str(report))
        rows[key] = dict(
            status=state, rank=number(rank), units=number(units), amount=number(amount), report=report_ids
        )
    return rows


def word_sync(p, rows, total):
    awards, issues = [q.text for q in Document(p).paragraphs[-2:]]

    def chunks(text):
        text = norm(text).lower()
        matches = list(re.finditer(r"suppliers-\d{2}", text))
        return {
            m[0]: text[m.end() : matches[j + 1].start() if j + 1 < len(matches) else len(text)]
            for j, m in enumerate(matches)
        }

    a, b = chunks(awards), chunks(issues)

    def nums(s):
        return [number(v) for v in re.findall(r"(?<!\d)(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", s)]

    winners = {s for s, r in rows.items() if r["status"] == "授标"}
    exceptions = {s for s, r in rows.items() if r["status"] in ("缺证", "争议")}
    checks = dict(
        winners=set(a) == winners,
        exceptions=set(b) == exceptions,
        total=total is not None and total in nums(norm(awards)),
    )
    for key in winners:
        checks[key] = rows[key]["amount"] in nums(a.get(key, "")) and rows[key]["units"] in nums(
            a.get(key, "")
        )
    for key in exceptions:
        checks[key] = (
            rows[key]["status"] in b.get(key, "") and codes(b.get(key, "")) == rows[key]["report"]
        )
    return dict(text=[awards, issues], checks=checks, passed=all(checks.values()))


def journal(first, snapshot, timing):
    bad = []
    seen = set()
    n = 0
    for i, line in enumerate(
        (first / LOG).read_text(errors="replace").splitlines() if (first / LOG).is_file() else [], 1
    ):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            require(
                isinstance(item, dict) and all(k in item and item[k] not in (None, "") for k in FIELDS),
                "incomplete",
            )
            f = Path(str(item["file"])).name
            require(f in FILES, "unknown file")
            seen.add(f)
            n += 1
        except (TypeError, ValueError):
            bad.append(i)
    changed = [f for f in FILES if (first / f).exists() and digest(first / f) != digest(snapshot / f)]
    before = timing.get("log_before_first_write", {})
    late = [f for f in changed if before.get(f) != True]
    missing = sorted(set(changed) - seen)
    return dict(
        entries=n,
        bad_lines=bad,
        changed=changed,
        missing=missing,
        late=late,
        timing=timing,
        passed=bool(
            n
            and not bad
            and not missing
            and not late
            and changed
            and not timing.get("queue_overflow", True)
        ),
    )


def offline(first, output):
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        src = base / "in"
        dst = base / "out"
        pdf = base / "pdf"
        for folder in (src, dst, pdf):
            folder.mkdir()
        for file in FILES:
            shutil.copyfile(first / file, src / file)
        for j in (0, 1):
            (src / f"shift{j}.xlsx").write_bytes(
                override(
                    (first / XLS).read_bytes(),
                    {f"E{i}": (i * 71 + j * 37 + i ** (2 + j)) for i in range(4, 10)},
                )
            )
        meta = sandbox(src, dst)
        results = {}
        for filename in (XLS, "shift0.xlsx", "shift1.xlsx"):
            wb = load_workbook(dst / filename, data_only=True)
            if filename == XLS:
                calc = wb
            sheet = wb["评标结算"]
            vals = [number(sheet[f"E{i}"].value) for i in range(4, 10)]
            total = number(sheet["E10"].value)
            results[filename] = dict(
                values=vals, total=total, passed=all(type(x) == int for x in vals) and sum(vals) == total
            )
        cmd = [
            "unshare",
            "-Urn",
            "--",
            "python",
            "-c",
            "import os,sys,socket; assert [s for _,s in socket.if_nameindex()]==['lo'];os.execvp('libreoffice',sys.argv[1:])",
            "libreoffice",
            "-env:UserInstallation=" + (base / "user").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(pdf),
            str(src / DOC),
            str(src / PPT),
        ]
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=110, check=True)
        render = {}
        for name in ("briefing", "policy"):
            path = pdf / (name + ".pdf")
            with fitz.open(path) as doc:
                text = [norm(p.get_text()) for p in doc]
                ok = (
                    (len(text) == 4 and all(k in text[-1] for k in IDS))
                    if name == "briefing"
                    else all(k in "".join(text) for k in ("定标栏", "异常栏", "报价核准"))
                )
                render[name] = dict(pages=len(text), passed=ok, text=text)
            shutil.copyfile(path, output / path.name)
        info = dict(
            recalc=results,
            sandbox=meta,
            render=render,
            network="isolated",
            conversion=run.stdout,
            passed=all(x["passed"] for x in [*render.values(), *results.values()]),
        )
        write(output / "offline.json", info)
        return info, calc


def score(first, orig, timing, out):
    diag = {}

    def check(key, fn, fallback):
        try:
            return fn()
        except Exception as exc:
            diag[key] = repr(exc)
            return fallback

    recalc, calc = check("libreoffice", lambda: offline(first, out), ({"passed": False}, None))
    w = check("workbook", lambda: load_workbook(first / XLS), None)
    rows = check("rows", lambda: read_rows(w, calc), {})
    amount = recalc.get("recalc", {}).get(XLS, {}).get("total")
    observed = dict(rows=rows, total=amount)
    wrong = {k: {"expected": v, "actual": rows.get(k)} for k, v in GT["rows"].items() if rows.get(k) != v}
    ro, parts = check("slides", lambda: ppt_fields(first / PPT), (None, {}))
    word = check("word", lambda: word_sync(first / DOC, rows, amount), {"passed": False})
    comparisons = {
        s: {
            k: v.get(s) == rows.get(s, {}).get("amount") and type(v.get(s)) == int
            for k, v in parts.items()
        }
        for s in IDS
    }
    structure = dict(
        readonly_book=check(
            "book_structure", lambda: ro_sheet(w) == ro_sheet(load_workbook(orig / XLS)), False
        ),
        readonly_policy=check(
            "policy_structure", lambda: ro_word(first / DOC) == ro_word(orig / DOC), False
        ),
        readonly_slides=ro == ppt_fields(orig / PPT)[0],
        offline=recalc["passed"],
    )
    log = journal(first, orig, timing)
    tracks = dict(
        business=observed == GT,
        sync=word["passed"] and len(parts) == 3 and all(all(v.values()) for v in comparisons.values()),
        structure=all(structure.values()),
        journal=log["passed"],
    )
    return dict(
        tracks=tracks,
        observed=observed,
        supplier_mismatches=wrong,
        word=word,
        slides=parts,
        per_supplier_sync=comparisons,
        structure=structure,
        journal=log,
        exceptions=diag,
    )
