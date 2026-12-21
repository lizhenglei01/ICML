from cfbench.audit40_semi.replay import patch, inspect, legacy, delta, approx, PROMPT
from cfbench.audit40_semi.freeze import *
from research_archive import verify_inventory
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
import shutil

Y = D / "audit41_semi"
S = "IS,BS,CF"
K = (S, "E27")
COLS = "EFGHIJK"


def store(name, data):
    with (Y / name).open("x") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)


def provenance():
    _, folder, name = next(r for r in old.FAMILIES if r[0] == "fm01")
    src = old.SOURCE / folder / name
    assert sha(src) == read(V / "fm01_double/private/target.json")["source_sha256"]
    sheet = "Balance Sheet - Segment 2"
    evidence = {"source": sha(src), "gold": sha(gold("fm01")), "seed": old.SEED}
    with tempfile.TemporaryDirectory(prefix="a41_") as t:
        tmp = P(t) / "refresh.xlsx"
        old._refresh(
            src, tmp, old.SEED, "s2_shared", list(old.numeric_cells(src).values())
        )
        for key, path in [("raw", src), ("refresh", tmp), ("frozen", gold("fm01"))]:
            w = load_workbook(path)
            s = w[sheet]
            evidence[key] = {
                c + str(i): s[c + str(i)].value
                for c in "BEFG"
                for i in [4, 5, 6, 7, 8, 9, 24, 25, 26, 27]
            }
            w.close()
        assert evidence["refresh"] == evidence["frozen"]
        assert all(evidence["raw"][k] == 0 for k in ["F4", "G4"])
    store("provenance.json", evidence)


def syntax(p):
    b = book(p)
    forms = {c: b[S, c + "27"] for c in COLS}
    normal = [
        Translator(v, origin=c + "27").translate_formula("E27")
        for c, v in forms.items()
    ]
    return dict(
        row=forms,
        arity=[v.count(",") + 1 for v in normal],
        normalized=normal,
        exact_neighbors=normal.count(normal[0]) - 1,
    )


def run():
    verify_inventory(
        N, "b25859995b64375b41776e016972d8d1b1c53876e7900fa880338c5c3e286a9d"
    )
    assert "8 passed" in (Y / "pretest.log").read_text()
    provenance()
    out = Y / "private"
    out.mkdir()
    g = gold("fm02")
    b = book(g)
    assert not any(inspect(g).values())
    original = out / "original.xlsx"
    shutil.copyfile(g, original)
    files = {"original": original}
    current = original
    for col in COLS:
        assert b[S, col + "27"] == f"=SUM({col}25:{col}26)"
        dst = out / (
            "single.xlsx"
            if col == "E"
            else "healthy.xlsx" if col == "K" else f"step_{col}.xlsx"
        )
        patch(current, dst, (S, col + "27"), f"=SUM({col}25,{col}26)")
        current = dst
    for name in ("single", "healthy", "error", "restore", "protected"):
        files[name] = out / (name + ".xlsx")
    h, e, r, p = [files[n] for n in ("healthy", "error", "restore", "protected")]
    patch(h, e, K, "=SUM(E25,E28)")
    patch(e, r, K, "=SUM(E25,E26)")
    convert(h, p, {(S, "E26"): b[S, "E26"] * 1.01})
    assert (
        delta(book(h), book(e)) == [K]
        and book(e)[K] == book(N / "verified/private/fm02/error.xlsx")[K]
    )
    assert set(delta(b, book(h))) == {(S, c + "27") for c in COLS}
    with zipfile.ZipFile(h) as a, zipfile.ZipFile(e) as z, zipfile.ZipFile(r) as v:
        assert a.namelist() == z.namelist() == v.namelist()
        for n in a.namelist():
            assert a.read(n) == v.read(n)
            assert (
                a.read(n).replace(b"<f>SUM(E25,E26)</f>", b"<f>SUM(E25,E28)</f>")
                if n == sheets(a)[S]
                else a.read(n)
            ) == z.read(n)
    base = legacy(h, K)
    correct = book(h)

    def score(path):
        x = book(path)
        if delta(base, legacy(path, K)) or set(delta(correct, x)) - {K}:
            return "PROTECTED"
        if x == correct:
            return "PASS"
        return "BAD_REFERENCE" if x[K] == "=SUM(E25,E28)" else "REVIEW"

    scores = [score(m) for m in [h, e, r, p]]
    assert scores == ["PASS", "BAD_REFERENCE", "PASS", "PROTECTED"]
    checks = {k: inspect(v) for k, v in files.items()}
    assert not any(any(x.values()) for x in checks.values())
    packages = {}
    for arm, path in [("A", e), ("C", e), ("H", h)]:
        folder = Y / "packages" / os.urandom(10).hex()
        (folder / "input").mkdir(parents=True)
        dest = folder / "input/model.xlsx"
        shutil.copyfile(path, dest)
        prompt = PROMPT + (
            'Inspect cell "IS,BS,CF!E27" for the possible issue.\n'
            if arm == "C"
            else ""
        )
        assert "SUM(" not in prompt and sha(dest) == sha(path)
        (folder / "TASK.md").write_text(prompt)
        packages[arm] = folder.name
    store(
        "private/checks.json",
        dict(
            packages=packages,
            sha={k: sha(p) for k, p in files.items()},
            scores=scores,
            screen=checks,
            syntax={k: syntax(v) for k, v in files.items()},
        ),
    )
    scenarios = [
        {},
        dict(E26=1.01),
        dict(E28=1.01),
        dict(E19=1.01),
        dict(E26=0.99, E28=1.01, E19=0.99),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="a41_lo_", dir="/dev/shm") as td:
        t = P(td)
        todo = []
        for i, sc in enumerate(scenarios):
            for n in ("original", "single", "healthy", "error", "restore"):
                q = t / f"{i}_{n}.xlsx"
                convert(
                    files[n],
                    q,
                    {(S, a): b[S, a] * factor for a, factor in sc.items()},
                    True,
                )
                todo.append(q)
        out = hb.recalc(t, todo)
        for i, sc in enumerate(scenarios):
            books = {
                n: book(out / f"{i}_{n}.xlsx", True)
                for n in ("original", "single", "healthy", "error", "restore")
            }
            g0 = books["original"]
            diff = {
                n: [k for k in g0.keys() | x.keys() if not same(g0.get(k), x.get(k))]
                for n, x in books.items()
            }
            assert all(not diff[n] for n in ["single", "healthy", "restore"]), str(
                diff
            )[:250]
            assert (
                approx(g0[K], g0[S, "E25"] + g0[S, "E26"])
                and approx(books["error"][K], g0[S, "E25"] + g0[S, "E28"])
                and K in diff["error"]
            )
            results.append(
                dict(
                    factors=sc,
                    values={n: x[K] for n, x in books.items()},
                    diff={n: len(x) for n, x in diff.items()},
                    cells=len(g0),
                    hashes={n: sha(out / f"{i}_{n}.xlsx") for n in books},
                )
            )
    store("recalc.json", results)
    verify_inventory(N)


if __name__ == "__main__":
    run()
