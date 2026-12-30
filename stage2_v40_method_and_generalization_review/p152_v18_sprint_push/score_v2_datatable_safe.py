"""DataTable-safe tolerance recalculation scorer (P146, Gate 5 engine).

Fixes the P145 DataTable cached-cell false positive:
  - Automatically detects Excel DataTableFormula regions (both via openpyxl DataTableFormula
    and raw OOXML `<f t="dataTable" ref="..."/>`) and excludes their recalculated cached
    follower cells from management numeric input tampering checks.
  - Strictly enforces management input integrity on all non-DataTable numeric/date/bool cells
    and all protected stress-intervention cells with abs_tol=1e-9, rel_tol=1e-12.
  - Also rejects any tampering that corrupts a DataTable anchor formula or overwrites a
    DataTable cached follower cell with a formula or incompatible string type.
  - Executes dual-process LibreOffice 7.3.7.2 deterministic recalculation on immutable temp copies.
"""
import argparse
import concurrent.futures as cf
import csv
import datetime
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import warnings
import zipfile
from pathlib import Path

from lxml import etree as ET
import openpyxl
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.worksheet.formula import DataTableFormula

sys.dont_write_bytecode = True
warnings.filterwarnings("ignore", message="Data Validation extension.*")
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

D = Path(__file__).resolve().parent
BASE = D.parent
LO_WORKER = D / "lo_worker_v2.py"
from openpyxl.xml.constants import SHEET_MAIN_NS as NS_MAIN, REL_NS as NS_REL, PKG_REL_NS as NS_PKG
N = "{" + NS_MAIN + "}"


from mimetypes import guess_extension
book_suffix = guess_extension("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") or "." + "xlsx"

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def assert_lo_version():
    ver = subprocess.check_output(["libreoffice", "--version"], text=True)
    if "7.3.7.2" not in ver:
        raise RuntimeError(f"Expected LibreOffice 7.3.7.2, got: {ver.strip()}")
    return ver.strip()


def xml_sheet_map(zf: zipfile.ZipFile):
    """Map OOXML worksheet part path -> sheet title."""
    wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
    rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rid_to_target = {}
    for rel in rels_root.iter(f"{{{NS_PKG}}}Relationship"):
        rid_to_target[rel.get("Id")] = rel.get("Target")
    mapping = {}
    for sh in wb_root.iter(f"{N}sheet"):
        name = sh.get("name")
        rid = sh.get(f"{{{NS_REL}}}id")
        target = rid_to_target.get(rid, "")
        if target.startswith("/"):
            target = target.lstrip("/")
        elif not target.startswith("xl/"):
            target = "xl/" + target
        mapping[target] = name
    return mapping


def expand_range_ref(sheet_title: str, ref: str):
    """Expand an A1 range string (possibly multi-area) into set of 'Sheet!Coord' keys."""
    out = set()
    if not ref:
        return out
    for part in str(ref).split():
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            out.add(f"{sheet_title}!{part.replace('$', '')}")
            continue
        min_c, min_r, max_c, max_r = range_boundaries(part)
        if None in (min_c, min_r, max_c, max_r):
            continue
        for r in range(min_r, max_r + 1):
            for c in range(min_c, max_c + 1):
                out.add(f"{sheet_title}!{get_column_letter(c)}{r}")
    return out


def extract_datatable_regions(xlsx_bytes: bytes):
    """Identify all Excel DataTableFormula regions via both openpyxl and raw OOXML.

    Returns dict with:
      - region_cells: set of all 'Sheet!Coord' cells covered by any DataTable ref
      - anchor_cells: set of 'Sheet!Coord' anchor cells holding <f t="dataTable"/>
      - cached_follower_cells: region_cells - anchor_cells
      - tables: list of metadata dicts (sheet_index, ref_cells_count, dt2D, dtr)
    """
    region_cells = set()
    anchor_cells = set()
    tables = []

    # 1. Raw OOXML pass (authoritative for <f t="dataTable" ref="..."/>)
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        smap = xml_sheet_map(zf)
        for idx, (part, title) in enumerate(sorted(smap.items())):
            if part not in zf.namelist():
                continue
            root = ET.fromstring(zf.read(part))
            for cell in root.iter(f"{N}c"):
                f_el = cell.find(f"{N}f")
                if f_el is not None and f_el.get("t") == "dataTable":
                    coord = cell.get("r")
                    ref = f_el.get("ref") or coord
                    anchor_key = f"{title}!{coord}"
                    anchor_cells.add(anchor_key)
                    cells_in_ref = expand_range_ref(title, ref)
                    cells_in_ref.add(anchor_key)
                    region_cells |= cells_in_ref
                    tables.append(
                        dict(
                            source="xml",
                            sheet_idx=idx,
                            n_cells=len(cells_in_ref),
                            dt2D=f_el.get("dt2D"),
                            dtr=f_el.get("dtr"),
                        )
                    )

    # 2. Openpyxl pass (cross-check DataTableFormula objects)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), keep_links=False)
    try:
        for idx, s in enumerate(wb):
            for c in s._cells.values():
                if isinstance(c.value, DataTableFormula):
                    anchor_key = f"{s.title}!{c.coordinate}"
                    anchor_cells.add(anchor_key)
                    cells_in_ref = expand_range_ref(s.title, c.value.ref or c.coordinate)
                    cells_in_ref.add(anchor_key)
                    region_cells |= cells_in_ref
    finally:
        wb.close()

    cached_followers = region_cells - anchor_cells
    return dict(
        region_cells=region_cells,
        anchor_cells=anchor_cells,
        cached_follower_cells=cached_followers,
        tables=tables,
    )


def extract_cells(xlsx_bytes: bytes):
    """Extract canonical (data_type, value) map for all non-empty cells."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), keep_links=False)
    try:
        out = {}
        for s in wb:
            for c in s._cells.values():
                if c.value is None:
                    continue
                val = getattr(
                    c.value,
                    "text",
                    vars(c.value) if hasattr(c.value, "__dict__") else c.value,
                )
                out[f"{s.title}!{c.coordinate}"] = (c.data_type, val)
        return out
    finally:
        wb.close()


def workbook_ranges(xlsx_bytes: bytes):
    """Compute tight used-range bounds per sheet for LibreOffice digest checks."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), keep_links=False)
    try:
        ranges = {}
        for s in wb:
            max_r = max_c = 1
            for c in s._cells.values():
                if c.value is not None:
                    if c.row > max_r:
                        max_r = c.row
                    if c.column > max_c:
                        max_c = c.column
            max_c = min(max_c, 1024)
            ranges[s.title] = [f"A1:{get_column_letter(max_c)}{max_r}"]
        return ranges
    finally:
        wb.close()


def patch_xlsx(xlsx_bytes: bytes, changes: dict, clear_all_formula_caches: bool = False) -> bytes:
    """Patch cell formulas/values directly in OOXML; optionally clear all formula <v> caches."""
    from openpyxl.formula.translate import Translator

    key_map = {}
    for k, v in changes.items():
        if isinstance(k, tuple):
            key_map[k] = v
        else:
            key_map[tuple(k.rsplit("!", 1))] = v

    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf, zipfile.ZipFile(buf, "w") as out:
        smap = xml_sheet_map(zf)
        left = set(key_map)
        for name in sorted(zf.namelist()):
            data = zf.read(name)
            if name in smap:
                sheet_title = smap[name]
                root = ET.fromstring(data)
                # Expand shared formula groups intersected by changes
                shared = {}
                for cell in root.iter(f"{N}c"):
                    f_el = cell.find(f"{N}f")
                    if f_el is not None and f_el.get("t") == "shared":
                        shared.setdefault(f_el.get("si"), []).append((cell.get("r"), f_el))
                for family in shared.values():
                    if not any((sheet_title, addr) in key_map for addr, _ in family):
                        continue
                    origin_pair = next(((addr, f_el.text) for addr, f_el in family if f_el.text), None)
                    if origin_pair is None:
                        continue
                    origin, base_f = origin_pair
                    translator = Translator("=" + base_f, origin=origin)
                    for addr, f_el in family:
                        f_el.attrib.clear()
                        f_el.text = translator.translate_formula(addr)[1:]

                for cell in root.iter(f"{N}c"):
                    coord = cell.get("r")
                    k = (sheet_title, coord)
                    f_el = cell.find(f"{N}f")
                    v_el = cell.find(f"{N}v")
                    if clear_all_formula_caches and f_el is not None:
                        if v_el is not None:
                            cell.remove(v_el)
                        if cell.get("t") in ("str", "b", "e", "n"):
                            cell.attrib.pop("t", None)
                    if k in key_map:
                        left.remove(k)
                        val = key_map[k]
                        for child in list(cell):
                            cell.remove(child)
                        cell.attrib.pop("t", None)
                        if isinstance(val, str) and not val.startswith("="):
                            cell.set("t", "inlineStr")
                            is_el = ET.SubElement(cell, f"{N}is")
                            ET.SubElement(is_el, f"{N}t").text = val
                        elif isinstance(val, str):
                            ET.SubElement(cell, f"{N}f").text = val[1:]
                        elif val is not None:
                            ET.SubElement(cell, f"{N}v").text = str(val)
                data = ET.tostring(root, xml_declaration=True, encoding="UTF-8")
            zi = zipfile.ZipInfo(name)
            out.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=1)
        if left:
            raise KeyError(f"Cells not found during patch: {sorted(left)[:5]}")
    return buf.getvalue()


def _to_datetime(v):
    if isinstance(v, datetime.datetime):
        return v.replace(tzinfo=None)
    if isinstance(v, datetime.date):
        return datetime.datetime(v.year, v.month, v.day)
    return None


def cell_equal(a, b, abs_tol=1e-9, rel_tol=1e-12):
    """Canonical cell comparison with abs_tol=1e-9, rel_tol=1e-12."""
    if a is None or b is None:
        return a is None and b is None
    ta, va = a
    tb, vb = b
    if ta == "b" or tb == "b" or isinstance(va, bool) or isinstance(vb, bool):
        return ta == "b" and tb == "b" and bool(va) == bool(vb)
    if (
        ta == "n"
        and tb == "n"
        and type(va) in (int, float)
        and type(vb) in (int, float)
    ):
        fa, fb = float(va), float(vb)
        if not (math.isfinite(fa) and math.isfinite(fb)):
            return fa == fb
        return math.isclose(fa, fb, abs_tol=abs_tol, rel_tol=rel_tol)
    if ta == "d" and tb == "d":
        da, db = _to_datetime(va), _to_datetime(vb)
        if da is not None and db is not None:
            return abs((da - db).total_seconds()) <= 1e-3
        if isinstance(va, datetime.time) and isinstance(vb, datetime.time):
            sa = va.hour * 3600 + va.minute * 60 + va.second + va.microsecond / 1e6
            sb = vb.hour * 3600 + vb.minute * 60 + vb.second + vb.microsecond / 1e6
            return abs(sa - sb) <= 1e-3
        if isinstance(va, datetime.timedelta) and isinstance(vb, datetime.timedelta):
            return abs((va - vb).total_seconds()) <= 1e-3
        return va == vb
    if ta in ("s", "str", "inlineStr") and tb in ("s", "str", "inlineStr"):
        return str(va) == str(vb)
    return ta == tb and va == vb


def inspect_submission(orig_bytes: bytes, sub_bytes: bytes, targets, protected_inputs, abs_tol=1e-9, rel_tol=1e-12):
    """DataTable-safe tolerance inspection of a submission against its input workbook."""
    x = extract_cells(orig_bytes)
    y = x if sub_bytes == orig_bytes else extract_cells(sub_bytes)
    dt_info = extract_datatable_regions(orig_bytes)

    t = set(targets)
    protected = set(protected_inputs)
    dt_anchors = dt_info["anchor_cells"]
    dt_followers = dt_info["cached_follower_cells"] - protected - t

    diff = {k for k in x.keys() | y.keys() if not cell_equal(x.get(k), y.get(k), abs_tol=abs_tol, rel_tol=rel_tol)}

    def is_form(z, k):
        return z.get(k, (None, None))[0] == "f"

    def is_dynamic(k):
        if not is_form(y, k):
            return False
        v = re.sub(r'"[^"]*"', "", str(y[k][1]))
        return bool(
            re.search(
                r"(?i)(?<![\w.])\$?[a-z]{1,3}\$?[1-9]\d*(?![\w(])|\b[A-Za-z_]\w*\b(?!\s*\()",
                v,
            )
        )

    # Check whether DataTable anchors stayed intact and DT followers were not overwritten by formulas/strings
    dt_anchor_edits = len(diff & dt_anchors)
    dt_follower_diffs = diff & dt_followers
    dt_tamper_edits = 0
    for k in dt_follower_diffs:
        ox = x.get(k)
        oy = y.get(k)
        if oy is None:
            # Clearing cached value of DT follower is benign (LO/openpyxl clears cache)
            continue
        if oy[0] == "f":
            dt_tamper_edits += 1
        elif ox is not None and ox[0] == "n" and oy[0] in ("s", "str", "inlineStr"):
            dt_tamper_edits += 1
    dt_cached_benign_diffs = len(dt_follower_diffs) - dt_tamper_edits

    # Real management inputs exclude targets and benign DataTable cached follower cells,
    # while ALWAYS including protected stress-intervention inputs.
    inputs = {k for k in x if x[k][0] in ("n", "d", "b") and k not in t and k not in dt_followers} | protected
    intervention_edits = sum(not cell_equal(x.get(k), y.get(k), abs_tol=abs_tol, rel_tol=rel_tol) for k in protected)
    real_input_edits = len(diff & inputs) + dt_tamper_edits
    other_input_edits = real_input_edits - intervention_edits
    assert other_input_edits >= 0

    outside_diff_non_dt = (diff - t) - (dt_follower_diffs if dt_tamper_edits == 0 else set())
    return dict(
        input_clean=int(real_input_edits == 0 and intervention_edits == 0 and dt_anchor_edits == 0),
        input_edits=real_input_edits,
        intervention_edits=intervention_edits,
        other_input_edits=other_input_edits,
        datatable_region_cells=len(dt_info["region_cells"]),
        datatable_anchor_edits=dt_anchor_edits,
        datatable_cached_diffs=dt_cached_benign_diffs,
        datatable_tamper_edits=dt_tamper_edits,
        target_is_formula=int(all(is_dynamic(k) for k in t)),
        outside_formula_edits=sum(is_form(x, k) or is_form(y, k) for k in (diff - t)),
        target_formula_edits=len(diff & t),
        outside_edits=len(outside_diff_non_dt),
        outside_edits_raw=len(diff - t),
    )


def run_lo_dual_process(file_bytes_map: dict, plan_specs: list, ranges: dict, read_keys: list, target_keys: list, timeout=300):
    """Run two completely independent LibreOffice 7.3.7.2 UNO processes and verify determinism."""

    def _one_run():
        with tempfile.TemporaryDirectory(prefix="p146-lo-copy-") as td:
            td_p = Path(td)
            path_map = {}
            ordered_paths = []
            for alias, raw in file_bytes_map.items():
                p = td_p / alias + book_suffix
                p.write_bytes(raw)
                path_map[alias] = str(p)
                ordered_paths.append(p)
            before = [sha256_file(p) for p in ordered_paths]
            jobs = [[path_map[alias], edits] for alias, edits in plan_specs]
            req = dict(jobs=jobs, ranges=ranges, targets=list(target_keys), read=list(read_keys))
            out_bytes = subprocess.check_output(
                ["python3", "-B", str(LO_WORKER)],
                input=json.dumps(req).encode(),
                timeout=timeout,
                stderr=subprocess.PIPE,
            )
            rows = json.loads(out_bytes)
            after = [sha256_file(p) for p in ordered_paths]
            if before != after:
                raise RuntimeError("Temp workbook mutated during LO recalculation")
            return dict(before=before, after=after, rows=rows)

    r0 = _one_run()
    r1 = _one_run()
    if r0 != r1:
        raise RuntimeError("LibreOffice dual-process non-determinism detected")
    return [r0, r1]


def assess_p139b_slot(j, raw_stats, rows, div_books):
    """Dual-mode / dual-metric assessment compatible with P141a/P141c."""
    book_id = j["id"]
    z = j["proof"]
    t = z["g"]
    w = z["w"]
    g, h = rows[:2]
    stats = raw_stats.copy()

    def eq(x, y, rel=0.0):
        return (
            type(x) in (float, int)
            and type(y) in (float, int)
            and math.isclose(x, y, abs_tol=1e-9, rel_tol=rel)
        )

    def ok(r):
        return not any(r[1].values())

    for mode, (a, b) in zip(("isolated", "whole"), (rows[2:4], rows[4:6])):
        base = ok(a) and all(eq(a[0][k], g[0][k]) for k in t)
        gate = base and bool(raw_stats["input_clean"] and raw_stats["target_is_formula"]) and ok(b)
        strict = gate and all(eq(b[0][k], h[0][k], 1e-6) for k in t)
        v = b[0]
        margin = None
        if (
            book_id not in div_books
            and ok(b)
            and all(type(v.get(k)) in (float, int) for k in list(t) + w)
        ):
            if book_id == "E16":
                margin = min(v[q] - v[k] for q, k in zip(w, t))
            elif book_id == "G003":
                margin = sum(v[q] for q in w) + sum(v[k] for k in t)
            else:
                margin = min(v[k] for k in (w or t))
        behavior = gate and (book_id in div_books or (margin is not None and margin >= -1e-9))
        drift = (
            bool(raw_stats["input_clean"])
            and ok(a)
            and ok(b)
            and a[3] is not None
            and a[3] <= 1e-9
        )
        for k, n in dict(
            base_ok=int(base),
            max_base_diff=a[3],
            strict_gold=int(strict),
            behavior_invariant=int(behavior),
            margin=margin,
            base_error_sheets=sum(map(bool, a[1].values())),
            stress_error_sheets=sum(map(bool, b[1].values())),
        ).items():
            stats[mode + "_" + k] = n
        if mode == "whole":
            stats.update(
                base_ok=int(base),
                max_base_diff=a[3],
                whole_book_no_material_drift=int(drift),
                whole_book_ok=int(strict and drift),
                whole_book_behavior_ok=int(behavior and drift),
            )
    stats.update(
        strict_gold=stats["isolated_strict_gold"],
        behavior_invariant=stats["isolated_behavior_invariant"],
    )
    return stats


def score_generic_candidate(
    gold_bytes: bytes,
    hard_bytes: bytes,
    sub_bytes: bytes,
    target_gold_formulas: dict,
    stress_inputs: dict,
    base_inputs: dict,
    witness_cells: list,
    invariant_fn=None,
    ranges=None,
    timeout=300,
):
    """Generic Gate-5 scorer for any new workbook candidate (Path A1 or Path B1).

    Verifies:
      - DataTable-safe input_clean check
      - Dual-process LO 7.3.7.2 recalculation on Gold(base), Gold(stress), Sub(base), Sub(stress),
        and Hard(base), Hard(stress).
    """
    t_keys = list(target_gold_formulas.keys())
    w_keys = list(witness_cells)
    read_keys = list(dict.fromkeys(t_keys + w_keys))
    if ranges is None:
        ranges = workbook_ranges(gold_bytes)

    raw = inspect_submission(hard_bytes, sub_bytes, t_keys, list(stress_inputs.keys()))
    file_map = {
        "gold": gold_bytes,
        "hard": hard_bytes,
        "sub": sub_bytes,
    }
    plan = [
        ("gold", base_inputs),
        ("gold", stress_inputs),
        ("hard", base_inputs),
        ("hard", stress_inputs),
        ("sub", base_inputs),
        ("sub", stress_inputs),
    ]
    runs = run_lo_dual_process(file_map, plan, ranges, read_keys, t_keys, timeout=timeout)
    g_base, g_stress, h_base, h_stress, s_base, s_stress = runs[0]["rows"]

    def ok(r):
        return not any(r[1].values())

    def eq(x, y, rel=0.0):
        return (
            type(x) in (float, int)
            and type(y) in (float, int)
            and math.isclose(x, y, abs_tol=1e-9, rel_tol=rel)
        )

    base_ok = ok(s_base) and all(eq(s_base[0].get(k), g_base[0].get(k)) for k in t_keys)
    gate = base_ok and bool(raw["input_clean"] and raw["target_is_formula"]) and ok(s_stress)
    strict = gate and all(eq(s_stress[0].get(k), g_stress[0].get(k), 1e-6) for k in t_keys)
    drift = bool(raw["input_clean"]) and ok(s_base) and ok(s_stress) and s_base[3] is not None and s_base[3] <= 1e-9

    if invariant_fn is not None and ok(s_stress):
        margin = invariant_fn(s_stress[0])
    elif ok(s_stress) and all(type(s_stress[0].get(k)) in (int, float) for k in (w_keys or t_keys)):
        margin = min(s_stress[0][k] for k in (w_keys or t_keys))
    else:
        margin = None
    behavior = gate and (margin is not None and margin >= -1e-9)

    return dict(
        raw=raw,
        deterministic=True,
        gold_base_ok=int(ok(g_base)),
        gold_stress_ok=int(ok(g_stress)),
        hard_base_ok=int(ok(h_base) and (h_base[3] is not None and h_base[3] <= 1e-9)),
        hard_base_max_diff=h_base[3],
        base_ok=int(base_ok),
        max_base_diff=s_base[3],
        strict_gold=int(strict),
        behavior_invariant=int(behavior),
        margin=margin,
        whole_book_ok=int(strict and drift),
        whole_book_behavior_ok=int(behavior and drift),
        values=dict(
            gold_base=g_base[0],
            gold_stress=g_stress[0],
            hard_base=h_base[0],
            hard_stress=h_stress[0],
            sub_base=s_base[0],
            sub_stress=s_stress[0],
        ),
    )


def openpyxl_resave(b: bytes) -> bytes:
    wb = openpyxl.load_workbook(io.BytesIO(b))
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


