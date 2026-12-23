from pathlib import Path
import sys

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parent))
from evaluate import Cached, patch, R, M, save, vg, digest, clock

assert (R / "first_run_results.json").exists() and not (P / "results.json").exists()
start = clock()
jobs = []
cases = []
for i in vg.load(M)["items"]:
    sd = R / "slots" / i["id"]
    b = (sd / "first_submission/output.xlsx").read_bytes()
    ref = patch((sd / "workdir/workbook.xlsx").read_bytes(), {"Fin!C2": i["gold"]})
    a, y = [vg.read(b).active[k].value for k in ["A2", "B2"]]
    interventions = [{"Fin!A2": -a - 0.25, "Fin!B2": y + 1}, {"Fin!A2": 4 * a}]
    pairs = [[patch(z, q) for z in (b, ref)] for q in interventions]
    cases.append(
        dict(
            id=i["id"],
            label=i["label"],
            queries=interventions,
            hashes=[list(map(digest, p)) for p in pairs],
        )
    )
    for pair in pairs:
        jobs.extend(pair)
e = Cached()
e.warm(jobs)
for c in cases:
    c["pass"] = all(
        vg.close(e.cache[x][k], e.cache[y][k])
        for x, y in c["hashes"]
        for k in ("Fin!C2", "Fin!D2")
    )
save(
    P / "results.json",
    dict(records=cases, values=e.cache, batches=e.batches, elapsed=clock() - start),
)
