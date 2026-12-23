"""License-independent smoke example. Run in a new directory."""

from pathlib import Path
from openpyxl import Workbook
from run import config, seed, discover_and_build
from engine import digest
import json

w = Workbook()
s = w.active
s.title = "Annual"
s.append(["Period", 2021, 2022, 2023, 2024])
s.append(["Receipts", 150, 180, 210, 240])
s.append(["Expense", 30, 40, 50, 60])
s.append(["Margin"] + [f"={u}2-{u}3" for u in "BCDE"])
s.append(["Share"] + [f"={u}4/{u}2" for u in "BCDE"])
p = Path("anonymous.xlsx")
if p.exists():
    raise FileExistsError(p)
w.save(p)
r, products = discover_and_build(p, config, seed)
assert r["generated"], r
for src, (m, states) in products.items():
    for arm, (b, prompt) in states.items():
        d = Path("demo", src, arm)
        d.mkdir(parents=True, exist_ok=True)
        (d / "input.xlsx").write_bytes(b)
        (d / "prompt.txt").write_bytes(prompt)
    Path("demo", src, "key.json").write_text(json.dumps(m, indent=2))
print(r["target"], r["astar"], r["lo_calls"])
