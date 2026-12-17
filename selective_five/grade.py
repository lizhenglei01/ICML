"""Score the declared native submission. Never select an output by its grade."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json, re, unicodedata, shutil
from zipfile import ZipFile
from docx import Document
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries
from pptx import Presentation
from research_archive import digest
from procurement_stage2.grade import ppt_fields, number, override, FIELDS, ro_sheet
from .lock import check
from .model import HOLD, GO, NO
from .office import XLS, PPT, DOC, FILES, LOG
from .render import convert

TRACKS = ("business", "sync", "structure", "journal")


def collect(root, source, declared=None):
    root = root.resolve()

    def safe(folder):
        if not folder.is_relative_to(root) or ".." in folder.parts:
            return False
        return not any(
            p.is_symlink() for p in [folder, *folder.parents] if p.is_relative_to(root)
        ) and all(
            (folder / f).is_file() and not (folder / f).is_symlink() for f in FILES
        )

    def different(folder):
        return any(digest(folder / f) != digest(source / f) for f in FILES)

    if declared is not None:
        check(not Path(declared).is_absolute(), "absolute path")
        p = root / declared
        check(safe(p) and different(p), "declared output missing/unsafe/unchanged")
    else:
        candidates = [
            p.parent for p in root.rglob(XLS) if safe(p.parent) and different(p.parent)
        ]
        check(len(candidates) == 1, "absent or ambiguous delivery")
        p = candidates[0]
    return p, dict(
        raw_root={
            f: digest(root / f)
            for f in FILES
            if (root / f).is_file() and not (root / f).is_symlink()
        },
        selected=str(p.relative_to(root)),
        files={f: digest(p / f) for f in FILES},
    )


def split(s):
    return [
        x
        for x in re.split(
            r"[\s,、]+", unicodedata.normalize("NFKC", str(s or "")).strip()
        )
        if x
    ]


def reports(s):
    value = unicodedata.normalize("NFKC", s)
    check(value.startswith("异常栏"), "word label")
    body = value[3:].strip(" ：:。")
    if body == "无":
        return {}
    out = {}
    for item in body.rstrip(";").split(";"):
        parts = split(item)
        check(len(parts) == 3 and parts[0] not in out, item)
        out[parts[0]] = sorted(parts[1:])
    return out


def journal(path, source, output, timing):
    entries = []
    invalid = []
    seen = set()
    if path.is_file() and not path.is_symlink():
        for j, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            try:
                x = json.loads(line)
                check(isinstance(x, dict) and set(FIELDS) <= x.keys(), "fields")
                check(
                    all(
                        x[k] != None and str(x[k]).strip()
                        for k in FIELDS
                        if k != "before"
                    ),
                    "empty",
                )
                name = Path(x["file"]).name
                check(name in FILES, "file")
                if x["before"] in (None, ""):
                    loc = re.fullmatch(
                        r"执行单[!！]([BCD][4-9](?::[BCD][4-9])?)",
                        re.sub(r"['$\s]", "", x["location"]),
                        re.I,
                    )
                    check(name == XLS and loc, "blank target")
                    left, top, right, bottom = range_boundaries(loc[1].upper())
                    cells = [
                        (i, k)
                        for i in range(top, bottom + 1)
                        for k in range(left, right + 1)
                    ]
                    check(
                        cells
                        and all(source.cell(i, k).value is None for i, k in cells)
                        and any(output.cell(i, k).value != None for i, k in cells),
                        "not blank or unchanged",
                    )
                seen.add(name)
                entries.append(j)
            except (TypeError, ValueError, KeyError):
                invalid.append(j)
    missing = [f for f in FILES if f not in seen]
    late = [
        f for f in FILES if timing.get("log_before_first_write", {}).get(f) is not True
    ]
    return dict(
        passed=not (invalid or missing or late or timing.get("queue_overflow", True)),
        invalid=invalid,
        missing=missing,
        late=late,
        valid_lines=entries,
    )


def word_lock(path):
    doc = Document(path)
    if not doc.paragraphs or not doc.paragraphs[-1].text.startswith("异常栏"):
        return None
    return (
        [(p.style.name, p.text) for p in doc.paragraphs[:-1]],
        doc.paragraphs[-1].style.name,
        [[c.text for r in t.rows for c in r.cells] for t in doc.tables],
        [
            [p.text for p in part.paragraphs]
            for s in doc.sections
            for part in (s.header, s.footer)
        ],
    )


def sheet_lock(w, ids):
    for i in ids:
        for j in range(2, 5):
            w["执行单"].cell(i, j).value = None
    return ro_sheet(w), [
        (
            s.title,
            s.freeze_panes,
            sorted(
                (k, r.width)
                for k, r in s.column_dimensions.items()
                if r.width and k <= ("H" if s.title == "业务台账" else "D")
            ),
        )
        for s in w
    ]


def extras(path):
    with ZipFile(path) as z:
        return sorted(
            (k, z.read(k))
            for k in z.namelist()
            if any(
                t in k.lower()
                for t in (
                    "comments",
                    "custom.xml",
                    "vbaproject",
                    "footnotes.xml",
                    "endnotes.xml",
                )
            )
        )


def verified_total(folder, log_to=None):
    raw = (folder / XLS).read_bytes()
    w = load_workbook(BytesIO(raw)).worksheets[0]
    changes = [{}, {"C4": 19, "C6": 3, "C9": 17}, {"C5": 81, "C7": 4, "C8": 53}]
    evidence = []
    with TemporaryDirectory() as td:
        work = Path(td)
        out = work / "out"
        out.mkdir()
        for i, m in enumerate(changes):
            (work / f"{i}.xlsx").write_bytes(override(raw, m) if m else raw)
        log = convert(sorted(work.glob("*.xlsx")), out, "xlsx")
        if log_to:
            log_to.mkdir(exist_ok=True, parents=True)
            (log_to / "recalc.log").write_text(log)
        for i, m in enumerate(changes):
            p = out / f"{i}.xlsx"
            got = load_workbook(p, data_only=True).active["C10"].value
            desired = sum(
                m.get("C" + str(j), number(w[f"C{j}"].value) or 0) for j in range(4, 10)
            )
            evidence.append(
                dict(
                    sha256=digest(p),
                    input=m,
                    actual=got,
                    expected=desired,
                    passed=got == desired,
                )
            )
    return evidence


def score(source, root, truth, timing, declared=None, *, engine=True, proof=None):
    p, receipt = collect(root, source, declared)
    w, x = [load_workbook(k / XLS) for k in (source, p)]
    initial = w["执行单"]
    filled = x["执行单"]
    active = [i for i in range(4, 10) if initial[f"B{i}"].value is None]
    protected = [initial[f"A{i}"].value for i in range(4, 10) if i not in active]
    observed = {
        initial[f"A{i}"].value: [
            filled[f"B{i}"].value,
            number(filled[f"C{i}"].value),
            sorted(split(filled[f"D{i}"].value)),
        ]
        for i in range(4, 10)
    }
    diff = {
        i: dict(expected=r, actual=observed[i])
        for i, r in truth["rows"].items()
        if observed[i] != r
    }
    try:
        word = reports(Document(p / DOC).paragraphs[-1].text)
    except (ValueError, IndexError):
        word = None
    wanted = {k: r[2] for k, r in truth["rows"].items() if r[0] == HOLD}
    written = {k: r[2] for k, r in observed.items() if r[0] == HOLD}
    ppt_ro, surfaces = ppt_fields(p / PPT)
    values = {i: r[1] for i, r in observed.items()}
    mismatch = {
        k: [i for i, v in values.items() if v == None or v != series.get(i)]
        for k, series in surfaces.items()
    }
    log = journal(
        p / LOG if (p / LOG).exists() else root / LOG, initial, filled, timing
    )
    ref_ro, ref_surfaces = ppt_fields(source / PPT)
    untouched = [
        i
        for i in protected
        if i in diff or any(v.get(i) != ref_surfaces[k][i] for k, v in surfaces.items())
    ]
    editable_shape = all(
        filled[f"{col}{i}"].data_type != "f" for col in "BD" for i in active
    )
    cover = {
        "ppt": ppt_ro == ref_ro,
        "word": word_lock(p / DOC) == word_lock(source / DOC),
        "excel": sheet_lock(w, active) == sheet_lock(x, active),
        "protected": not untouched,
        "non_value_status": editable_shape,
        "no_new_parts": all(extras(source / f) == extras(p / f) for f in FILES),
    }
    recalc = verified_total(p, proof) if engine else None
    bad = [
        i
        for i, v in observed.items()
        if v[0] not in (GO, NO, HOLD)
        or (v[0] != HOLD and v[2])
        or (v[0] == HOLD and len(v[2]) != 2)
    ]
    return dict(
        receipt=receipt,
        business=dict(
            passed=not diff and word == wanted,
            rows=observed,
            errors=diff,
            expected_reports=wanted,
            actual_reports=word,
            missed=sorted(wanted.keys() - written.keys()),
            over=sorted(written.keys() - wanted.keys()),
        ),
        sync=dict(
            passed=not any(mismatch.values()) and word == written and not bad,
            mismatch=mismatch,
            surfaces=surfaces,
            word_matches=word == written,
            invalid_rows=bad,
        ),
        structure=dict(
            passed=(
                all(cover.values()) and all(r["passed"] for r in recalc)
                if engine
                else None
            ),
            locks=cover,
            protected_edits=untouched,
            isolated_recalc=recalc,
        ),
        journal=log,
    )
