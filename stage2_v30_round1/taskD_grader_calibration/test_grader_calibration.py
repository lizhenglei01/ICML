import sys, os

if __name__ == "__main__" and sys.executable != "/usr/bin/python3":
    os.execv("/usr/bin/python3", ["/usr/bin/python3", *sys.argv])
from build_calibration_suite import edit, kinds, Path, json
from run_calibration_eval import evaluate, judge, modes, office, book, val
import tempfile


def test_suite():
    data = json.load(open("calibration_results.json"))
    rows = data["rows"]
    assert len(rows) == len({(r["master"], r["kind"]) for r in rows}) == 88
    assert len(set(r["master"] for r in rows)) == 8
    assert sum(r["truth"] for r in rows) == 32
    mutations = []
    stealth = 0
    blanks = 0
    with office() as d, tempfile.TemporaryDirectory() as tmp:
        for r in rows:
            assert r["truth"] == (kinds.index(r["kind"]) < 4)
            with book(d, r["file"], r["sheet"]) as (doc, c):
                assert not r["error"] and val(c(r["target"])) == r["base"]
                assert all(
                    not s.queryFormulaCells(4).getRangeAddressesAsString()
                    for s in doc.Sheets
                ), r["file"]
            if r["kind"] in kinds[5:10]:
                assert (
                    r["pass"]["exact"][0]
                    and r["pass"]["business"][0]
                    and r["base"] == r["ref"]
                )
                stealth += 1
            if r["kind"] == "noop_resave_roundtrip":
                blanks += sum(
                    q["before_type"] == "inlineStr" and q["after_type"] == "n"
                    for q in r["strict"]["storage_only_details"]
                )
            for m, tol in modes.items():
                p = r["pass"][m]
                assert judge(r, tol) == p
                assert judge(dict(r, R=[], Dual=[]), tol)[2:] == [p[1]] * 2
                if r["dynamic"] and p[1]:
                    assert len(r["R"]) == len(r["Dual"]) == 4
            if r["kind"] == "gold_exact":
                dst = Path(tmp) / (r["master"] + ".xlsx")
                edit(r["file"], dst, r["part"], r["target"], "0")
                mutant = evaluate(d, dict(r, file=str(dst)))
                assert all(
                    all(r["pass"][m]) and not any(mutant["pass"][m]) for m in modes
                )
                mutations.append(
                    dict(
                        master=r["master"],
                        formula=mutant["candidate"],
                        base=mutant["base"],
                        passed=mutant["pass"],
                    )
                )
    assert stealth == 40 and blanks >= 4 and len(mutations) == 8
    ablation = {}
    for m, tol in modes.items():
        bad = [r for r in rows if not r["truth"]]
        before = [sum(not r["pass"][m][i] for r in bad) for i in (1, 2, 3)]
        after = [
            sum(not judge(dict(r, R=[], Dual=[]), tol)[i] for r in bad)
            for i in (1, 2, 3)
        ]
        assert (
            before[1] > before[0] and before[2] > before[0] and after == [before[0]] * 3
        )
        ablation[m] = dict(static_R_dual_detected=before, without_probes=after)
    out = dict(
        status="PASS",
        baseline_rechecked=len(rows),
        target_errors=0,
        workbook_formula_errors=0,
        stealth_exact_pass=stealth,
        inlineStr_to_n=blanks,
        zero_mutants=mutations,
        ablation=ablation,
    )
    Path("calibration_selftest.json").write_text(json.dumps(out, indent=2))
    print("PASS", ablation)


if __name__ == "__main__":
    test_suite()
