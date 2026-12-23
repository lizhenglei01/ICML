import json, shutil, hashlib
from pathlib import Path

m = json.load(open("../v28_bline_dispatch_inputs/private_manifest.json"))
records = {r["source"]: r for r in m["records"] if r["cohort"] == "core4_16slots"}
assert len(records) == 4
for i, (p, r) in enumerate(records.items()):
    r["copy"] = f"book{i}.xlsx"
    shutil.copyfile(p, r["copy"])
    assert (
        hashlib.sha256(Path(r["copy"]).read_bytes()).hexdigest() == r["source_sha256"]
    )
json.dump(list(records.values()), open("sources.json", "w"))
import openpyxl as xl

for r in records.values():
    t = r["sheet"]
    a = r["target"]
    f = r["formula"]
    v = r["baseline"]
    assert xl.load_workbook(r["copy"])[t][a].value == f
    assert xl.load_workbook(r["copy"], data_only=True)[t][a].value == v
    for q in m["records"]:
        if q["cohort"] != "core4_16slots" or q["source"] != r["source"]:
            continue
        p = "../v28_bline_dispatch_inputs/gold_references/" + q["blind_id"]
        if xl.load_workbook(p)[t][a].value == f:
            r["gold"] = p
            break
    assert "gold" in r
    sh, c, x, _ = r["probe"]
    ref = c if sh == t else sh + "!" + c
    b, y = r["drivers"][1]
    delta = max(abs(v) * 0.05, 0.01)
    r["cases"] = dict(
        original=f,
        equivalent=f"=({f[1:]})+0",
        const_hardcode=v,
        outer_cap=f"=MIN({f[1:]},{v+delta})",
        outer_floor=f"=MAX({f[1:]},{v-delta})",
        branch_inactive=f"=IF({ref}>{x*1.15},{v},{f[1:]})",
        partial_freeze=f.replace(b, str(y)),
        zero="=0",
    )
json.dump(list(records.values()), open("sources.json", "w"), indent=2)
