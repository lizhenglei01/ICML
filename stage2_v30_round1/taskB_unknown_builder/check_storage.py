from grade_v30 import *
from openpyxl.utils import get_column_letter

rows = []
for p in sorted(Path("private").glob("dev_*/*/key.json")):
    m = json.loads(p.read_text())
    if "K" not in m["files"]:
        continue
    b = (Path(m["files"]["H"]["folder"]) / "input.xlsx").read_bytes()
    w = read(b)
    s = w.worksheets[0]
    c = s.cell(s.max_row + 2, 1)
    r = compare(read(b), w, [])
    assert r["preserved"] and r["storage_blank_delta"] > 0
    w = read(b)
    cell(w, m["target"]).number_format = "0.000000001"
    style = compare(read(b), w, [])
    assert not style["preserved"]
    rows.append(dict(case=str(p), empty=r, format_change=style))
Path("storage_checks.json").write_text(json.dumps(rows, indent=2))
