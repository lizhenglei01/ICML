import json
from statistics import mean
from openpyxl import load_workbook
from run_6way_ablation import ROOT, SEEDS, TARGET, METHODS, evaluate
from selectors_6way import scan, trace, bounds, select


def test_suite():
    data = json.loads((ROOT / "ablation_6way_results.json").read_text())
    cases, jobs = data["cases"], data["jobs"]
    books = [load_workbook(ROOT / a["file"]) for a in cases]
    old = ROOT.parent / "v28_a3_multihop_ablation"
    archive = json.loads((old / "multihop_ablation_results.json").read_text())
    positions = {}
    assert len(cases) == 36
    for i, (a, w) in enumerate(zip(cases, books)):
        d = int(a["regime"][1:])
        positions.setdefault(a["regime"], []).append(a["row"] - 2)
        orig = archive["baseline"][i % 12]["case"]
        assert all(a[k] == orig[k] for k in ("x", "y", "id", "valid"))
        ref = load_workbook(old / orig["file"])
        assert list(w["Inputs"].values) == list(ref["Inputs"].values)
        if not d:
            assert all(list(ws.values) == list(ref[ws.title].values) for ws in w)
        base = jobs[i]
        assert base["index"] == i and base["observed"] == base["expected"] == 70
        x, y = a["x"], a["y"]
        inputs = {x, y}
        if a["id"] == "equal_decoy":
            inputs.add("B17")
        reachable = (
            inputs - {y} if a["id"] in ("local_constant", "equal_decoy") else inputs
        )
        assert set(trace(w, TARGET)) == reachable
        assert len(a["chains"]) == len(base["sums"]) == d
        for z, total in zip(a["chains"], base["sums"]):
            r = z["row"]
            pair = {z["a"], z["b"]}
            assert len(pair) == 2 and not inputs & pair
            inputs.update(pair)
            assert set(trace(w, f"Calc!G{r}")) == pair
            for col, fn, n, sign in [
                ("D", "MIN", "cap", 1),
                ("E", "MAX", "floor", -1),
                ("F", "IF", "limit", 1),
            ]:
                f = w["Calc"][f"{col}{r}"].value
                assert f.startswith("=" + fn + "(")
                assert bounds(f) == [
                    (("C" if col == "E" else "B") + str(r), z[n], sign)
                ]
            assert w["Calc"][f"G{r}"].value.startswith("=SUM(")
            u, v = [w["Inputs"][z[k]].value for k in ("a", "b")]
            assert total == min(u, z["cap"]) + max(v, z["floor"]) + (
                v if u > z["limit"] else 0
            )
        assert set(scan(w)[0]) == inputs
    for d, p in positions.items():
        assert len(p) == 12 and set(p) == set(range(int(d[1:]) + 1))
    lookup = {(s["regime"], s["k"], s["method"]): s for s in data["summary"]}
    assert len(lookup) == len(data["summary"]) == 48
    count = 0
    for d in positions:
        for k in (2, 3):
            for m in METHODS:
                s = lookup[d, k, m]
                assert [r["seed"] for r in s["runs"]] == (
                    SEEDS if m in ("M0", "M1", "M4_rand", "M5_rand") else [None]
                )
                for r in s["runs"]:
                    hits = []
                    for i, a in enumerate(cases):
                        if a["regime"] != d:
                            continue
                        selected = [jobs[t] for t in r["probes"][a["id"]]]
                        count += len(selected)
                        assert (
                            len(selected)
                            == len({j["probe"]["cell"] for j in selected})
                            == k
                        )
                        assert all(
                            j["index"] == i
                            and j["mismatch"] == (j["expected"] != j["observed"])
                            for j in selected
                        )
                        if any(j["mismatch"] for j in selected):
                            assert not a["valid"]
                            hits.append(a["id"])
                    assert hits == r["hits"] and len(hits) * 10 == r["tpr_pct"]
                    assert not r["false_positives"] and r["fpr_pct"] == 0
                assert s["fpr_pct"] == 0 and s["tpr_pct"] == mean(
                    r["tpr_pct"] for r in s["runs"]
                )
    for k in (2, 3):
        assert lookup["D0", k, "M5_doc"]["tpr_pct"] == 90
    for j in archive["results"]:
        s = lookup["D0", j["k"], "M" + str(j["method"])]
        run = next(r for r in s["runs"] if r["seed"] == j["seed"])
        saved = [jobs[t] for t in run["probes"][j["case"]["id"]]]
        assert any(
            all(p[f] == j[f] for f in ("probe", "expected", "observed", "mismatch"))
            for p in saved
        )
    zeros = evaluate(cases, books, [dict(index=i, zero=True) for i in range(36)])
    assert all(
        j["mismatch"] and j["observed"] == 0 and j["expected"] == 70 for j in zeros
    )
    w = books[0]
    w["Summary"]["B2"] = "=Calc!D2+Inputs!B9"
    w["Calc"]["B2"] = "=Inputs!B4"
    for source, n in [("B8", 75), ("B14", 75), ("B14", 450)]:
        w["Calc"]["C2"] = "=Inputs!" + source
        w["Calc"]["D2"] = f"=B2-MIN(C2,{n})"
        assert trace(w, TARGET) == ["B4", source, "B9"]
        p = select(w, TARGET, 2, "M3")[0]
        assert (p["cell"], p["to"]) == (source, n + 1)
    w["Calc"]["D2"] = "=C2-MIN(B2,450)"
    assert select(w, TARGET, 2, "M3")[0]["cell"] == "B4"
    result = dict(
        passed=True,
        baseline_70=36,
        positions_zero_based=positions,
        chains_checked=108,
        archive_matches=len(archive["results"]),
        probe_count=count,
        unique_probes=len(jobs) - 36,
        false_positives=0,
        link_threshold_swap=True,
        zero_mutants=zeros,
    )
    (ROOT / "mutation_selftest.json").write_text(json.dumps(result, indent=2))
    print("PASS", count, len(jobs) - 36, positions)


if __name__ == "__main__":
    test_suite()
