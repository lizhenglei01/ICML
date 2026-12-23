"""Independent solver for the public internal-consistency prompt."""

from io import BytesIO
import re
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.formula import Tokenizer

NAME = "B4_PromptScopedRule"


def shift(c, d):
    if c is None or c.data_type != "f" or not isinstance(c.value, str):
        return None
    try:
        return Translator(c.value, origin=c.coordinate).translate_formula(d.coordinate)
    except (TranslatorError, ValueError, IndexError):
        return None


def dotted(w, ws, f):
    m = re.fullmatch(r"=(?:(.+)!)?(\$?[A-Za-z]{1,3}\$?\d+)", f)
    if not m:
        return False
    tab = (m[1] or ws.title).strip("'").replace("''", "'")
    return tab in w.sheetnames and w[tab][m[2].replace("$", "")].value == "."


def shape(f):
    return tuple(
        "REF" if t.subtype == "RANGE" else t.value.upper()
        for t in Tokenizer(f).items
        if t.type != "WHITE-SPACE"
    )


def solve_scoped(blob, prompt):
    if not all(
        t in prompt.lower()
        for t in ("internal consistency", "both sides", "row headings", "single dot")
    ):
        raise ValueError("Unsupported audit instructions")
    w = load_workbook(BytesIO(blob))
    choices = {}
    for ws in w:
        cells = {
            p: c
            for p, c in ws._cells.items()
            if type(c.value) in (int, float)
            or (c.data_type == "f" and isinstance(c.value, str))
        }
        labels = {}
        for (r, k), c in sorted(ws._cells.items()):
            if c.data_type == "s" and isinstance(c.value, str) and c.value.strip():
                labels.setdefault(r, []).append((k, c.value.strip()))

        def heading(c):
            return tuple(v for k, v in labels.get(c.row, []) if k < c.column)

        for (r, k), c in cells.items():
            for dr, dc in [(0, 1), (1, 0)]:
                left, right = cells.get((r - dr, k - dc)), cells.get((r + dr, k + dc))
                if left is None or right is None:
                    continue
                if dr and not heading(left) == heading(c) == heading(right):
                    continue
                f = shift(left, c)
                if not f or f != shift(right, c) or f == c.value:
                    continue
                if c.value == 0 and dotted(w, ws, f):
                    continue
                expected = shape(f)
                if "REF" not in expected:
                    continue
                if c.data_type == "f":
                    actual = shape(c.value)
                    if "REF" in actual and expected != actual:
                        continue
                    if any(
                        shift(cells.get((r + i, k + j)), c) == c.value
                        for i, j in [(0, -1), (0, 1), (-1, 0), (1, 0)]
                    ):
                        continue
                choices[(ws.title + "!" + c.coordinate, f)] = (
                    f"{left.coordinate} and {right.coordinate} translate to the same formula inside the series"
                )
    if len(choices) == 1:
        (((key, f), reason),) = choices.items()
        return {key: f}, dict(action="repair", first_cell=key, evidence=[reason])
    return {}, dict(
        action="ambiguous" if choices else "preserve",
        first_cell=None,
        evidence=[f"{len(choices)} in-scope deviations"],
    )
