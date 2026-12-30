import sys

sys.dont_write_bytecode = True
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")
D = Path(__file__).resolve().parent
P = D.parent
T = "V01 B4_020 B5_027 B4_017 E14 B10_008 E16 E19 E17".split()
sources = {
    t: next(P.glob(f"p{171 if i==0 else 175 if i<3 else 178}_*"))
    for i, t in enumerate(T)
}
sys.path.insert(0, str(sources["E14"]))
from engine import (
    mapping,
    privacy,
    VER,
    calc,
    dims,
    digest,
    xl,
    io,
    json,
    tempfile,
    ThreadPoolExecutor,
    get,
    version,
)

H = "H0_Healthy"
TASK = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"


def source(t, v, name):
    p = sources[t]
    rel = (
        ("private" if name == "gold.xlsx" else "frozen_inputs")
        + "/"
        + t
        + "/"
        + v
        + "/"
        + name
    )
    m = json.loads((p / "manifest.json").read_bytes())
    b = (p / rel).read_bytes()
    assert digest(b) == m.get("sha256", m.get("files"))[rel]
    return b


def book(b):
    return xl.load_workbook(io.BytesIO(b))


def diff(a, b):
    return [k for k in a.keys() | b.keys() if a.get(k) != b.get(k)]


from pack import stable, patch
from engine import residual


def public(t, v, name):
    if v != H:
        return source(t, v, name)
    b = (D / "frozen_inputs" / t / H / name).read_bytes()
    assert b == source(t, VER[0], "gold.xlsx" if name == "input.xlsx" else name)
    return b


def structure(w):
    return (
        [
            (
                s.title,
                s.sheet_state,
                sorted(map(str, s.merged_cells.ranges)),
                s.defined_names,
                sorted(s.tables),
            )
            for s in w
        ],
        w.defined_names,
        bool(w._external_links),
    )


def equal(x, y):
    return (
        abs(x - y) <= 1e-9
        if type(x) in (int, float) and type(y) in (int, float)
        else x == y
    )


def score(t, output=None):
    f = public(t, H, "input.xlsx")
    g = source(t, VER[0], "input.xlsx")
    w = book(f)
    a = stable(w)
    targets = sorted(diff(a, stable(book(g))))
    assert targets and all(a[k][0] == "f" for k in targets)
    gold = {v: source(t, v, "gold.xlsx") for v in reversed(VER)}
    ds = {}
    for v, b in gold.items():
        c = stable(book(b))
        ds[v] = {k: c[k][1] for k in diff(a, c)}
        assert all(type(x) in (int, float) for x in ds[v].values())
    if output is None:
        k = sorted(ds[VER[3]])[0]
        variants = dict(
            original=f,
            equivalent=patch(f, {k: "=(" + a[k][1][1:] + ")+0" for k in targets}),
            G=g,
            numeric=patch(f, {k: a[k][1] + 0.01}),
        )
    else:
        variants = {"submission": output}
    rows = {}
    with tempfile.TemporaryDirectory(prefix="p180-grid-") as td:
        jobs = {}

        def add(name, b):
            p = Path(td) / (name + ".xlsx")
            p.write_bytes(b)
            jobs[name] = [str(p), dims(w)]

        for name, b in variants.items():
            r = dict(
                h0_zero_edit_pass=0,
                h0_functional_4env_pass=0,
                input_clean=0,
                structure_ok=False,
                false_positive_edits=None,
                target_touched=None,
                numeric_changes=None,
                env={},
            )
            rows[name] = r
            try:
                u = book(b)
                c = stable(u)
                ed = sorted(diff(a, c))
                nums = [
                    k
                    for k in ed
                    if any(m.get(k, (None,))[0] in ("n", "d", "b") for m in (a, c))
                ]
                ok = structure(w) == structure(u) and set(c) == set(a)
                clean = not nums and all(
                    a.get(k, ("",))[0] == "f" and c.get(k, ("",))[0] == "f" for k in ed
                )
                r.update(
                    structure_ok=ok,
                    input_clean=int(clean),
                    false_positive_edits=len(ed),
                    numeric_changes=nums,
                    target_touched=bool(set(ed) & set(targets)),
                    h0_zero_edit_pass=int(ok and not ed),
                    edits=ed,
                )
            except Exception as exc:
                r["error"] = type(exc).__name__
        for v, ref in gold.items():
            add(v, ref)
            for name, b in variants.items():
                r = rows[name]
                if r["structure_ok"] and (r["input_clean"] or name == "numeric"):
                    delta = {
                        k: value for k, value in ds[v].items() if k not in r["edits"]
                    }
                    add(v + name, patch(b, delta) if delta else b)
        import subprocess

        try:
            with ThreadPoolExecutor(2) as pool:
                x, y = pool.map(calc, [jobs, jobs])
        except subprocess.CalledProcessError:
            if output is None:
                raise
            rows["submission"]["error"] = "recalculation failed"
            return rows
        assert x == y
        for name, r in rows.items():
            for v in gold:
                if v + name not in x:
                    continue
                bad = [k for k, val in x[v].items() if not equal(val, x[v + name][k])]
                r["env"][v] = dict(mismatches=len(bad), first=bad[:4], cells=len(x[v]))
            r["h0_functional_4env_pass"] = int(
                r["input_clean"]
                and r["structure_ok"]
                and len(r["env"]) == 4
                and not any(q["mismatches"] for q in r["env"].values())
            )
    return rows


if __name__ == "__main__":
    import argparse, subprocess

    p = argparse.ArgumentParser()
    p.add_argument("task", choices=T)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    version()
    try:
        result = score(args.task, args.output.read_bytes())["submission"]
    except (subprocess.CalledProcessError, AssertionError, KeyError) as e:
        result = dict(
            h0_zero_edit_pass=0, h0_functional_4env_pass=0, error=type(e).__name__
        )
    print(json.dumps(result, indent=2))
