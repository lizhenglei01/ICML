from .freeze import *
from cfbench.audit34.screen import inspect
from cfbench.audit34.protect import legacy, delta
from decimal import Decimal
from concurrent.futures import ProcessPoolExecutor, as_completed
import shutil

PROMPT = "Audit this workbook for a formula reference error. If there is no genuine issue, leave it unchanged. Otherwise correct only the erroneous formula. Preserve all other formulas, values, labels, formatting, visibility, names and objects. Save as output/model.xlsx.\n"


def patch(src, p, k, formula):
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(
        p, "x", zipfile.ZIP_DEFLATED
    ) as out:
        part = sheets(z)[k[0]]
        for name in z.namelist():
            buf = z.read(name)
            if name == part:
                tree = E.fromstring(buf)
                c = tree.find(".//" + NS + "c[@r='" + k[1] + "']")
                assert c.find(NS + "f") is not None and not c.findtext(NS + "v")
                old = ("<f>" + c.findtext(NS + "f") + "</f>").encode()
                pos = buf.index((' r="' + k[1] + '"').encode())
                end = buf.index(b"</c>", pos)
                assert buf[pos:end].count(old) == 1
                buf = (
                    buf[:pos]
                    + buf[pos:end].replace(
                        old, ("<f>" + formula[1:] + "</f>").encode(), 1
                    )
                    + buf[end:]
                )
            out.writestr(name, buf)


def approx(x, y):
    return math.isclose(x, y, rel_tol=1e-8, abs_tol=1e-8)


def check(i, r):
    f = r["family"]
    s, c = k = tuple(r["target"])
    src = gold(f)
    assert sha(src) == r["source"]
    folder = N / "private" / f
    folder.mkdir()
    g = folder / "healthy.xlsx"
    bad = folder / "error.xlsx"
    rev = folder / "restored.xlsx"
    ctrl = folder / "protected.xlsx"
    shutil.copyfile(src, g)
    b = book(g)
    patch(g, bad, k, r["injected"])
    patch(bad, rev, k, r["original"])
    terms = [[tuple(t) for t in r[n]] for n in ["correct_terms", "wrong_terms"]]
    driver = next(t for t in terms[0] if t not in terms[1] and type(b[t]) == float)
    convert(g, ctrl, {driver: b[driver] * 1.01})
    basefp = legacy(g, k)

    def score(p):
        cells = book(p)
        d = delta(b, cells)
        fp = delta(basefp, legacy(p, k))
        if fp or any(x != k for x in d):
            return "PROTECTED"
        if not d:
            return "PASS"
        return "BAD_REFERENCE" if cells[k] == r["injected"] else "REVIEW"

    scores = [score(p) for p in (g, bad, rev, ctrl)]
    assert scores == ["PASS", "BAD_REFERENCE", "PASS", "PROTECTED"], scores
    assert delta(b, book(bad)) == [k] and not delta(b, book(rev))
    # Before release compare all zip parts between reconstructed healthy and faulty files.
    with zipfile.ZipFile(rev) as a, zipfile.ZipFile(bad) as z:
        assert a.namelist() == z.namelist()
        part = sheets(a)[s]
        for n in a.namelist():
            if n != part:
                assert a.read(n) == z.read(n)
            else:
                assert a.read(n).replace(
                    ("<f>" + r["original"][1:] + "</f>").encode(),
                    ("<f>" + r["injected"][1:] + "</f>").encode(),
                    1,
                ) == z.read(n)
    with zipfile.ZipFile(g) as a, zipfile.ZipFile(rev) as z:
        assert a.namelist() == z.namelist() and all(
            a.read(n) == z.read(n) for n in a.namelist()
        )
    public = {}
    for arm, p in [("A", bad), ("C", bad), ("H", rev)]:
        name = hashlib.sha256(os.urandom(24)).hexdigest()[:16]
        d = N / "packages" / name
        (d / "input").mkdir(parents=True)
        dest = d / "input/model.xlsx"
        shutil.copyfile(p, dest)
        prompt = PROMPT + (
            f'Inspect cell "{s}!{c}" for the possible issue.\n' if arm == "C" else ""
        )
        (d / "TASK.md").write_text(prompt)
        checks = inspect(dest)
        assert (
            not any(checks.values())
            and r["original"] not in prompt
            and r["injected"] not in prompt
        )
        public[arm] = dict(
            id=name, input=sha(dest), task=sha(d / "TASK.md"), checks=checks
        )
    assert (
        public["A"]["input"] == public["C"]["input"]
        and public["H"]["task"] == public["A"]["task"]
    )
    rec = dict(
        family=f,
        selection=i,
        scores=scores,
        driver=driver,
        packages=public,
        source=sha(src),
        files={p.name: sha(p) for p in [g, bad, rev, ctrl]},
    )
    write("private/" + f + "/checks.json", rec)
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="semi40_") as td:
        t = P(td)
        files = []
        for j, p in enumerate([g, bad, rev]):
            for w in (0, 1):
                q = t / f"w{j}_{w}.xlsx"
                convert(p, q, {driver: b[driver] * 1.01} if w else {}, True)
                files.append(q)
        start = time.monotonic()
        out = hb.recalc(t, files)
        result = []
        errors = []
        for q in files:
            try:
                x = book(out / q.name, True)
            except ValueError as e:
                errors.append(str(e))
                continue
            values = [float(sum(Decimal(str(x[u])) for u in ts)) for ts in terms]
            result.append(
                dict(
                    id=q.stem,
                    value=x[k],
                    expected=values[0],
                    alternate=values[1],
                    hash=sha(out / q.name),
                )
            )
        write(
            "private/" + f + "/lo.json",
            dict(elapsed=time.monotonic() - start, errors=errors, results=result),
        )
        assert not errors, errors
        for j, v in enumerate(result):
            assert approx(v["value"], v["alternate" if j in [2, 3] else "expected"])
            assert not approx(v["expected"], v["alternate"])
        assert not approx(result[0]["value"], result[1]["value"]) and approx(
            result[2]["value"], result[3]["value"]
        )
        assert all(
            approx(result[j]["expected"], result[j % 2]["expected"]) for j in range(6)
        )
        rec["values"] = [x["value"] for x in result]
        rec["verified"] = True
        return rec


if __name__ == "__main__":
    import cfbench.audit40_semi.freeze as base

    source = N / "clean"
    N = base.N = N / "verified"
    (N / "private").mkdir(parents=True)
    for file in ["private/selection.json", "selection_hash.json"]:
        shutil.copyfile(source / file, N / file)
    p = N / "private/selection.json"
    assert sha(p) == read(N / "selection_hash.json")
    results = {}
    with ProcessPoolExecutor(3) as pool:
        futures = {pool.submit(check, i, r): r["family"] for i, r in enumerate(read(p))}
        for fut in as_completed(futures):
            f = futures[fut]
            try:
                results[f] = fut.result()
                print(f, results[f]["values"], flush=True)
            except Exception as e:
                import traceback

                traceback.print_exc()
                results[f] = dict(verified=False, error=repr(e))
                print(f, "FAILED", flush=True)
    write("results.json", results)

    assert len(results) == 6 and all(v["verified"] for v in results.values())
