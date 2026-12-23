"""Standalone public schema. Pending exceptions must use a live formula."""

from pathlib import Path
from openpyxl import load_workbook
from zipfile import BadZipFile
from openpyxl.utils.exceptions import InvalidFileException

OPS = [f"Ops_{i}" for i in range(1, 6)]
CODES = {"APPR_OK", "PEND_NO"}
EMPTY = "-------"
PREFIX = "Approval status: "


def parse(path: Path) -> dict:
    fail = {"status": "AMBIGUOUS", "records": [], "target_key": None}
    try:
        w = load_workbook(path)
    except (OSError, ValueError, BadZipFile, KeyError, InvalidFileException):
        return fail
    try:
        if set(w.sheetnames) != set(OPS + ["ApprovalLedger", "Summary"]):
            return fail
        ledger = w["ApprovalLedger"]
        if (
            ledger.max_row != 26
            or ledger.max_column != 2
            or any(w[n].max_row != 7 or w[n].max_column not in (8, 9) for n in OPS)
        ):
            return fail
        loc = {w[n].cell(r, 1).value: (n, r) for n in OPS for r in range(3, 8)}
        rows = {ledger.cell(r, 1).value: r for r in range(2, 27)}
        if (
            len(loc) != 25
            or rows.keys() != loc.keys()
            or any(
                not isinstance(k, str) or not k.strip() or k != k.strip() for k in loc
            )
        ):
            return fail
        comments = {
            (s.title, c.coordinate) for s in w for row in s for c in row if c.comment
        }
        used = set()
        modes = set()
        records = []
        invalid = []
        for key, (n, r) in loc.items():
            decision = w[n].cell(r, 8)
            if decision.data_type not in ("f", "n") or decision.value is None:
                return fail
            central = ledger.cell(rows[key], 2)
            local = w[n].cell(r, 9)
            sources = []
            if central.value != EMPTY:
                sources.append(("centralized_cell", central.value))
            if local.value is not None:
                sources.append(("dispersed_cell", local.value))
            for cell, mode in [
                (central, "centralized_comment"),
                (decision, "dispersed_comment"),
            ]:
                if cell.comment:
                    used.add((cell.parent.title, cell.coordinate))
                    txt = cell.comment.text
                    if not txt.startswith(PREFIX):
                        return fail
                    sources.append((mode, txt[len(PREFIX) :]))
            if len(sources) != 1 or sources[0][1] not in CODES:
                return fail
            mode, code = sources[0]
            modes.add(mode)
            records.append((key, code))
            if code == "PEND_NO" and decision.data_type != "f":
                invalid.append(key)
        if used != comments or len(modes) != 1 or len(invalid) > 1:
            return fail
        return dict(
            status="BAD" if invalid else "HEALTHY",
            target_key=invalid[0] if invalid else None,
            records=records,
            carrier=modes.pop(),
        )
    finally:
        w.close()
