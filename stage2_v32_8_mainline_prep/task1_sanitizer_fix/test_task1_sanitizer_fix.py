from comparison import *
from controls import controls, reject

if __name__ == "__main__":
    if not os.getenv("V326_OFFLINE"):
        os.execvp("bash", ["bash", str(ROOT / "offline.sh"), Path(__file__).name])
    assert __debug__ and "7.3.7.2" in f.judge.version()
    assert {k: f.sha(F / k) for k in ("run_m2plus_v326.py", "judge_v326.py")} == f.load(
        G / "approval_and_mit_notices.json"
    )["before"]
    controls()
    for i in DEV:
        r = get(i, 2)
        ref = old(i, 2)
        assert all(
            r[k] == ref[k]
            for k in [
                "selected",
                "B_U",
                "items",
                "canonical_sha256",
                "baseline_error_cells",
            ]
        )
        assert f.sc.digest(normalize(i, {})) == r["canonical_sha256"]
        gates(i, 2)
    print("PASS dev 4/4")
    result, table = collect()
    assert (
        f.load(STEM.with_suffix(".json")) == result
        and STEM.with_suffix(".csv").read_text() == table
    )
    summary = result["summary"]
    assert (
        summary["v326_entered"],
        summary["v328_entered"],
        summary["v326_strict"],
        summary["v328_strict"],
    ) == (2, 3, 1, 2)
    assert (
        summary["terminal_added"]
        == summary["new_openings"]
        == summary["model_calls"]
        == 0
    )
    audit = f.load(BASE / "formula_audit.json")
    assert audit["formulas"] == 1395 and audit["blank_diff"] == 0
    assert (
        audit["before"] == GH["C033"]["raw_sha256"]
        and audit["after"] == get("C033", 1)["canonical_sha256"]
    )
    assert (
        len(audit["full_roundtrip_diff"]) == 1
        and max(audit["full_roundtrip_diff"].values()) < 1.1e-8
    )
    for i in GH:
        a, b = get(i, 1), get(i, 2)
        assert all(
            a.get(k) == b.get(k)
            for k in [
                "status",
                "selected",
                "sequence",
                "items",
                "canonical_sha256",
                "baseline_error_cells",
                "stripped",
                "removed_nodes",
            ]
        )
        assert a["stripped"] == a["removed_nodes"] == {"C030": 11, "C040": 1}.get(i, 0)
        if i in ("C059", "C030", "C040"):
            r = {}
            reject(normalize, i, r)
            assert (
                r["stripped"] == a["stripped"]
                and a["status"] == "failed"
                and a["failure"] == "ValueError"
                and not a["items"]
                and "canonical_sha256" not in a
            )
            if i == "C059":
                assert r["blocked"] == "external_target_outside_allowlist"
        else:
            assert f.sc.digest(normalize(i, {})) == a["canonical_sha256"]
            assert not a["terminal_fallback"] and not b["terminal_fallback"]
            if i == "C018":
                assert (
                    a["status"] == "unsupported"
                    and not a["items"]
                    and len(a["attempts"]) == 8
                    and a["baseline_error_cells"] == old(i, 1)["baseline_error_cells"]
                )
                continue
            for step in [1, 2]:
                gates(i, step)
            assert a["score"]["downstream"] == (3 if i == "C061" else 2)
            if i == "C061":
                assert a["items"] == old(i, 1)["items"]
            else:
                assert a["empty_strings"] == 448 and a["baseline_error_cells"] == {}
                rescore = f.load(BASE / (i + "_rescore.json"))
                assert (
                    rescore["joint"]
                    and rescore["checks"] == a["score"]["checks"]
                    and rescore["U"] == a["B_U"]
                )
    assert {p.stem for p in (BASE / "step1").glob("*.json")} == set(GH)
    assert {p.stem for p in (BASE / "step2").glob("*.json")} == set(GH) | set(DEV)
    for p in BASE.glob("step*/*.json"):
        r = f.load(p)
        assert (
            r["mode"] == "preprocessing_fix_dev_replay"
            and r["seed"] == 731
            and r["budget"] == 8
            and r["new_openings"] == r["model_calls"] == 0
        )
    for p in [*ROOT.glob("*.csv"), *ROOT.glob("*.json"), *ROOT.glob("*.md")]:
        privacy(
            p.read_text(),
            f.san.names + [w for x in GH.values() for w in x["redactions"]],
        )
    print(
        "PASS 12 replay records, no new openings or model calls, privacy and gates verified"
    )
