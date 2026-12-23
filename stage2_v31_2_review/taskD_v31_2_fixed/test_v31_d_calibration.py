"""Offline evidence replay. No workbook access needed."""

import sys, json

sys.dont_write_bytecode = True
from eval_v31_d import HERE, K, METHODS, TOLS, judge, extract_refs, valid_type, static


def main():
    if not __debug__:
        raise RuntimeError("run without -O")
    data = json.loads((HERE / "calibration_v31_results.json").read_text())
    rows, controls = data["rows"], data["controls"]
    assert len(rows) == 88 and sum(r["truth"] for r in rows) == 32 and data["k"] == 4
    assert len({(r["master"], r["kind"]) for r in rows}) == 88
    out = {"metrics": {}}
    for name, tol in TOLS.items():
        metrics = out["metrics"][name] = {}
        for m in ("static_only", *METHODS):
            counts = dict(TP=0, TN=0, FP=0, FN=0, stopped=0)
            for r in rows:
                score = judge(r, m, tol)
                assert score == r["scores"][name][m]
                counts["stopped"] += score["status"].startswith("stopped")
                counts[
                    (
                        ("TN" if r["truth"] else "FN")
                        if score["passed"]
                        else ("FP" if r["truth"] else "TP")
                    )
                ] += 1
                if m != "Dual_union":
                    assert (
                        score["passed"]
                        == r["v30_pass"][name][
                            {"static_only": 1, "R_only": 2, "Dual_priority": 3}[m]
                        ]
                    )
            assert (
                counts["stopped"] == 0
                and counts["FN"] == {"static_only": 40, "R_only": 8}.get(m, 0)
                and counts["FP"] == int(name == "exact")
            )
            metrics[m] = counts
    out["v30_row_mismatches"] = 0
    out["corruptions"] = {}
    stop = dict(status="stopped_missing_evidence", passed=False)
    for m in METHODS:
        for n in (0, 2):
            scores = [judge(dict(r, **{m: r[m][:n]}), m) for r in rows]
            eligible = [
                s for r, s in zip(rows, scores) if r["dynamic"] and static(r, 1e-10)
            ]
            wrong = sum(s["passed"] and not r["truth"] for r, s in zip(rows, scores))
            assert len(eligible) == 56 and eligible.count(stop) == 56 and wrong == 0
            out["corruptions"][f"{m}_{n}"] = dict(
                total=88,
                stopped=56,
                failed_static=16,
                fixed_contract_pass=16,
                wrong_accepted=wrong,
            )
        r = rows[0]
        ps = r[m]
        assert judge({**r, m: []}, "static_only")["passed"]
        assert (
            judge({**r, m: [dict(p, ref=r["ref"], candidate=r["ref"]) for p in ps]}, m)
            == stop
        )
        for bad in (ps + ps[:1], ps[::-1], None, [ps[0]] * 4):
            assert judge({**r, m: bad}, m) == stop
        for patch in [
            dict(addr="A0"),
            dict(reset_ok=False),
            dict(independent=False),
            dict(after=ps[0]["before"]),
        ] + [
            {key: value}
            for key in ("before", "after", "ref", "candidate")
            for value in (None, False, True, float("inf"), float("nan"))
        ]:
            assert judge({**r, m: [{**ps[0], **patch}] + ps[1:]}, m) == stop
        for f in ("=INDIRECT(B3)", "=[ext]S!B3", "=A1+UnknownName", "=XFE1", "=#REF!"):
            assert judge(dict(r, candidate=f), m) == stop
    out["boolean"] = []
    for b in (True, False):
        for dynamic in (True, False):
            ok = valid_type(
                b, dynamic, "f" if dynamic else "b", "=TRUE()" if dynamic else b
            )
            result = judge(
                dict(rows[0], dynamic=dynamic, base=b, ref=int(b), type_ok=ok),
                "Dual_priority",
            )
            assert not ok and not result["passed"]
            out["boolean"].append(
                dict(base=b, ref=int(b), dynamic=dynamic, type_ok=ok, **result)
            )
    refs = {
        "=$B$3+C3": ["S1!B3", "S1!C3"],
        "='Sheet 1'!$A$2+B2": ["Sheet 1!A2", "S1!B2"],
        "=SUM($D$2:$D$5)": [f"S1!D{i}" for i in range(2, 6)],
        "=$B3+B$3+Sheet2!$B$3": ["S1!B3", "Sheet2!B3"],
        "='My Sheet'!$A$1:$A$5": [f"My Sheet!A{i}" for i in range(1, 6)],
        "=SUM(A1:B5)": [f"S1!{c}{i}" for i in range(1, 6) for c in "AB"],
    }
    for f, expected in refs.items():
        assert extract_refs(f, "S1") == expected
    out["refs"] = refs
    assert len(controls) == 8
    for r in controls:
        assert r["Dual_priority"][0]["addr"] not in extract_refs(
            r["reference"], r["sheet"]
        )
        assert all(judge(r, m)["passed"] for m in METHODS)
    out["cancel_extra"] = dict(total=8, false_positive=0)
    out["extra_wrong_ref_first_hit"] = {
        m: [
            next(
                (
                    i
                    for i, p in enumerate(r[m], 1)
                    if abs(p["ref"] - p["candidate"]) > 1e-10
                ),
                None,
            )
            for r in rows
            if r["kind"] == "extra_wrong_ref"
        ]
        for m in METHODS
    }
    out["passed"] = True
    (HERE / "calibration_v31_selftest.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )
    print("PASS", out["extra_wrong_ref_first_hit"])


if __name__ == "__main__":
    main()
