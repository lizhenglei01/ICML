from evaluate import *

root = ROOT / "evaluation"
jobs = {}
for p in (root / "keys").glob("H_exception/*/U.json"):
    m = vg.load(p)
    b = (ROOT / m["files"]["U"]["folder"] / "input.xlsx").read_bytes()
    w = read(b)
    k = m["target"]
    f = cell(w, k)
    ref = patch(b, {k: m["formula"]})
    for plan in vg.plan(m, w, f):
        for q, expected in plan:
            for blob in [b, ref] if expected == None else [b]:
                x = patch(blob, q)
                jobs[digest(x)] = x
print(len(jobs))
calc(list(jobs.values()))
