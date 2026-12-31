from pathlib import Path
import sys, json, csv, io, math, traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from measure import v, H, formulas, cases, P, D, rows
from grade import snap, book, layout


def load(p):
    return json.loads(p.read_text())


def dump(p, z):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(z, ensure_ascii=False, indent=1, allow_nan=False))


def design(lo, g, ts):
    def dual(files, jobs, keys):
        lo.load(files)
        return lo.run(jobs, keys)

    v.dual = dual
    w = v.Book(g)
    keys = w.upstream(ts)
    extras = [k for k in sorted(w.inputs) if k not in keys]
    tests = []
    for scale in (0.94, 1.07, 0.87, 1.14, 1.03, 0.98):
        edit = {}
        for k in (keys or extras)[:30]:
            a = w.bound(k)
            x = w.inputs[k]
            for y in [
                x * scale,
                x + (1 if scale > 1 else -1),
                a.median,
                0.02,
                0.03,
                0.04,
            ]:
                y = round(y) if a.discrete else y
                if a.credible(y):
                    edit[k] = y
                    break
        if edit and edit not in tests:
            tests.append(edit)
    if len(tests) < 3:
        for k in keys + extras:
            a = w.bound(k)
            for y in [a.x * 0.95, a.x * 1.05, a.x * 1.1, a.median, 1, 2, 4, 12]:
                y = round(y) if a.discrete else y
                if a.credible(y) and {k: y} not in tests:
                    tests.append({k: y})
            if len(tests) >= 4:
                break
    return tests[:6], len(keys)


def plan(lo, r):
    t = r["task"]
    g = P / r["gold_path"]
    b = P / r["fault_path"]
    assert H(g) == r["gold_sha"] and H(b) == r["fault_sha"]
    F, G = formulas(g), formulas(b)
    ts = sorted(k for k in F if F[k] != G.get(k))
    assert len(ts) == int(r["width"])
    if r["pool"] == "three":
        original = snap(book(g))
        edits = []
        n = None
        for p in sorted(g.parent.parent.glob("V*/gold.xlsx")):
            y = snap(book(p))
            e = {
                k: y[k][1]
                for k in y.keys() | original.keys()
                if y.get(k) != original.get(k)
            }
            assert all(
                y[k][0] == original[k][0] == "n" and v.number(z) for k, z in e.items()
            )
            edits.append(e)
        assert len(edits) == 4 and edits[1] == {}
    else:
        edits, n = design(lo, g, ts)
        edits = [{}] + edits
    return dict(
        task=t, targets=ts, probes=edits, upstream=n, gold=r["gold_path"], sha=H(g)
    )


if __name__ == "__main__":
    with v.Twin() as lo:
        for i, r in enumerate([r for r in cases() if r["arm"] == "U"]):
            p = HERE / "private" / (r["task"] + ".json")
            if i % 2 != int(sys.argv[1]) or p.exists():
                continue
            try:
                z = plan(lo, r)
                dump(p, z)
                print(r["task"], len(z["probes"]), z["upstream"], flush=True)
            except Exception:
                traceback.print_exc()
