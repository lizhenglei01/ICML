from score import *


# Precompute only immutable intervention bytes under the same LO lock.
def warm():
    jobs = {}
    for d in sorted(M.glob("slots/*")):
        if (M / "annotations" / (d.name + ".json")).exists() or not (
            d / "first_submission/output.xlsx"
        ).exists():
            continue
        r = load(d / "record.json")
        m = load(keypath(r))
        b = (d / "workdir/workbook.xlsx").read_bytes()
        o = (d / "first_submission/output.xlsx").read_bytes()
        ref = patch(b, {m["target"]: m["formula"]})
        leaves = list(dict.fromkeys(k for q in m["probes"] for k in q))
        base = [cell(read(b), k).value for k in leaves]
        qs = [dict(zip(leaves, q)) for q in [base] + select(base, ["real"] * 2, 6)]
        for data in (
            [o]
            + [patch(o, q) for q in m["probes"]]
            + [patch(x, q) for q in qs for x in [o, ref]]
        ):
            if not (M / "cache" / (digest(data) + ".json")).exists():
                jobs[digest(data)] = data
    print(len(jobs), flush=True)
    with tempfile.TemporaryDirectory(dir="/tmp") as td:
        tempfile.tempdir = td
        locked.ROOT = Path(td)
        for i in range(0, len(jobs), 10):
            batch = list(jobs.values())[i : i + 10]
            try:
                vs = locked.calc(batch)
            except vg.FormulaErrors:
                continue
            for b, v in zip(batch, vs):
                dest = M / "cache" / (digest(b) + ".json")
                if not dest.exists():
                    dump(dest, v)
            print(i, flush=True)


if __name__ == "__main__":
    warm()
