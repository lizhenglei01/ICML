"""Generate a blocked hyperlink and a dynamic two-sheet financial model."""

import json
from pathlib import Path
from openpyxl import Workbook


def make(folder):
    folder.mkdir(exist_ok=True, parents=True)
    bad = Workbook()
    bad.active["A1"] = "blocked"
    bad.active["A1"].hyperlink = "file:///example.invalid/blocked.xlsx"
    bad.save(folder / "bad.xlsx")
    w = Workbook()
    s = w.active
    s.title = "Fin"
    s.append(["Period"])
    s.append(["Revenue", 31, 33, 35, 38, 40])
    s.append(["Costs", 10, 12, 14, 16, 18])
    s["A4"] = "Total"
    s["A5"] = "After"
    t = w.create_sheet("Overview")
    t["A1"] = "Annual"
    t["B1"] = "=SUM(Fin!B5:F5)"
    for col in "BCDEF":
        s[col + "4"] = f"=SUM({col}2:{col}3)"
        s[col + "5"] = f"={col}4*2"
    w.save(folder / "good.xlsx")
    (folder / "manifest.json").write_text(
        json.dumps(
            [
                dict(family_id="EN01", path="bad.xlsx"),
                dict(family_id="EN02", path="good.xlsx"),
            ]
        )
    )


if __name__ == "__main__":
    import sys

    make(Path(sys.argv[1]))
