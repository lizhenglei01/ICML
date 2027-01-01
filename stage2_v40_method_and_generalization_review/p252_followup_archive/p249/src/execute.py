from pathlib import Path
import json, sys, os, tempfile, traceback, time, contextlib, csv, re
import run as v
import grade_dynamic as gd

D = Path(__file__).resolve().parent
C = D.parent / "v11_3_cross_source"
A = D.parent / "v11_3_auto"
sys.path.insert(0, str(D.parent.parent / "p241_five_source_hard_expand"))
import freeze as f

assert __debug__ and Path(v.__file__).resolve() == D / "run.py"


def save(p, obj):
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    t.replace(p)


def write(name, rows):
    with (D / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as fp:
        c = csv.DictWriter(fp, list(rows[0]))
        c.writeheader()
        c.writerows(rows)


orig = {x["sha256"]: v.st.source(x) for x in v.xs.values()}
L = {x["sha256"]: x for x in f.rows(C / "selection.csv")}
O = {x["sha256"]: x for x in f.rows(A / "ledger.csv")}
assert (
    set(orig) == set(O)
    and len(O) == 46
    and len(L) == 60
    and not set(O) & set(L)
    and all(x["split"] == "dev" for x in L.values())
)
M = f.paths()
v.xs.clear()
v.D = D
for h, x in {**O, **L}.items():
    v.xs[h] = dict(
        id=h,
        sha256=h,
        domain=x.get("business", x.get("domain")),
        sheets=int(x["sheets"]),
    )


@contextlib.contextmanager
def source(h):
    assert h in v.xs
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "source.xlsx"
        raw = orig[h].read_bytes() if h in orig else f.raw(M[h])
        assert f.sha(raw) == h
        path.write_bytes(raw)
        old = v.st.source
        v.st.source = lambda x: path
        try:
            yield v.xs[h]
        finally:
            v.st.source = old


def work(pair):
    mode, h = pair
    q = D / mode / (h + ".json")
    if q.exists():
        return
    t = time.monotonic()
    with source(h) as x:
        basis = D / "basis" / (h + ".json")
        if not basis.exists():
            b = v.foundation(x)
            save(basis, b)
        else:
            b = f.read(basis)
        if b["stable"]:
            o = v.run(h)
        else:
            o = dict(status="unstable", sha=h, new_calls=0)
    o["seconds"] = round(time.monotonic() - t, 2)
    save(q, o)
    print(
        h[:8],
        o["status"],
        o.get("result", {}).get("vectors"),
        o.get("reject"),
        flush=True,
    )


pilot = [
    next(h for h in v.xs if h.startswith(i))
    for i in ("0919a", "5abb3", "76cd0", "92a34", "f824d")
]
if __name__ == "__main__":
    mode = sys.argv[1]
    assert mode in ("pilot", "full")
    (D / mode).mkdir(exist_ok=True)
    (D / "basis").mkdir(exist_ok=True)
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(5) as pool:
        list(
            pool.map(
                work,
                [
                    (mode, h)
                    for h in (
                        pilot
                        if mode == "pilot"
                        else sorted(
                            v.xs,
                            key=lambda h: -f.read(
                                D.parent
                                / "v11_5_post_live_fix"
                                / "full"
                                / (h + ".json")
                            )["seconds"],
                        )
                    )
                ],
            )
        )
