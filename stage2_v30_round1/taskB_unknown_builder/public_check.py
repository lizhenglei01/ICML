"""Mechanical check using just the published prompt and workbook. No answer keys."""

from pathlib import Path
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
import json, re

out = {}
for d in sorted(Path("public").iterdir()):
    t = (d / "prompt.txt").read_text()
    s, row, years = re.search(
        r"schedule on '(.*)', row (\d+), for fiscal periods (.*?), in the units", t
    ).groups()
    sheet = load_workbook(d / "input.xlsx")[s]
    row = int(row)
    x, dx, op, y, dy = re.search(
        r"amount (\d+) row\(s\) (above|below) ([a-z ]+) the amount (\d+) row\(s\) (above|below)",
        t,
    ).groups()
    a = row + int(x) * (-1 if dx == "above" else 1)
    b = row + int(y) * (-1 if dy == "above" else 1)
    sym = {"plus": "+", "minus": "-", "times": "*", "divided by": "/"}[op]
    candidates = []
    sig = []
    for c in sheet[row]:
        u = c.column_letter if hasattr(c, "column_letter") else None
        if not u:
            continue
        if not any(
            str(sheet.cell(i, c.column).value) in years.split(", ")
            for i in range(1, row)
        ):
            continue
        expected = f"={u}{a}{sym}{u}{b}"
        if c.value == expected:
            sig.append(c)
    for c in sheet[row]:
        if not hasattr(c, "column_letter") or not any(
            abs(c.column - j.column) == 1 for j in sig
        ):
            continue
        if not any(
            str(sheet.cell(i, c.column).value) in years.split(", ")
            for i in range(1, row)
        ):
            continue
        if c not in sig:
            candidates.append(s + "!" + c.coordinate)
    out[d.name] = dict(matching=len(sig), suspects=candidates)
Path("public_check.json").write_text(json.dumps(out, indent=2))
