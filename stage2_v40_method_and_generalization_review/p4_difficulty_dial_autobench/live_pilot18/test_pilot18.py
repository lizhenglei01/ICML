import sys

sys.dont_write_bytecode = True
from grade_pilot18 import *


def verify():
    plan = read(freeze)
    assert all(plan[k] == v for k, v in design().items())
    assert len(plan["preflight"]) == 9
    assert {(a["family"], a["dial_level"]) for a in plan["preflight"]} == {
        (f, l) for f in families for l in levels
    }
    for a in plan["preflight"]:
        assert a["gold"]["passed"] and all(
            not any(s.values()) for s in a["gold"]["scenarios"]
        )
        assert a["input"]["passed"] == (a["dial_level"] == levels[0])
    print("PASS freeze, prompt, guard, preflight")
    ms = records()
    results = read(D / "pilot18_results.json")
    assert len(ms) == sum(m["model_calls"] for m in ms) == results["model_calls"] == 18
    assert results["peak_concurrency"] == peak(ms) == 6
    slots = {s["slot_id"]: s for s in plan["slots"]}
    assert set(slots) == {m["slot_id"] for m in ms}
    for m in ms + [results]:
        assert (
            m["Gemini"] == m["retries"] == 0
            and m["model_identity"] == "unverified"
            and m["public_release"] == "hold"
        )
        assert m["model"] == "gpt-6.3-astra" and m["reasoning_effort"] == "high"
    assert results["OOXMLRecalcMode"] == 0 and "7.3.7.2" in results["libreoffice"]
    assert {p.stem for p in (D / "submissions").glob("*_asset")} == {
        m["slot_id"] for m in ms if m["first_sha256"]
    }
    assert {p.stem for p in score_dir.glob("*.json")} == set(slots)
    scores = []
    for m in ms:
        key = m["slot_id"]
        assert all(m[k] == v for k, v in slots[key].items())
        assert m["model_calls"] == 1 and m["end"] > m["start"]
        s = read(score_dir / (key + ".json"))
        scores.append(s)
        assert all(
            s[k] == m[k]
            for k in ["slot_id", "family", "dial_level", "prompt_arm", "first_sha256"]
        )
        t, _, _ = targets(m["family"], m["dial_level"])
        bugs = sorted(s["repaired"] + s["missed"], key=lambda d: d["index"])
        assert [(d["sheet"], d["cell"], d["operator"]) for d in bugs] == [
            (c[0], c[1], op) for c, op in t.items()
        ]
        assert len(s["repaired"]) == s["repaired_targets"] and len(t) == s["k"]
        if not m["first_sha256"]:
            assert s["failure"] == "no_submission" and not s["full_pass"]
            continue
        assert m["start"] <= m["locked_at"] <= m["end"]
        b = (D / "submissions" / (key + "_asset")).read_bytes()
        assert sha(b) == m["first_sha256"]
        assert s["byte_identical_to_input"] == (sha(b) == m["input_sha256"])
        clean, pert = s["scenarios"]
        assert s["static_pass"] == (clean["targets"] == 0)
        assert (
            s["full_pass"]
            == (not any(clean.values()) and not any(pert.values()))
            == (s["failure"] is None)
        )
        assert s["blind_spot"] == (s["static_pass"] and not s["full_pass"])
        assert [clean["collateral"], pert["collateral"]] == [
            s["nontarget_value_diffs_clean"],
            s["nontarget_value_diffs_perturbed"],
        ]
        assert s["excel_errors"] == clean["errors"] + pert["errors"]
        assert s["edited_formula_cells"] + s["edited_constant_cells"] == len(
            s["edited_cells"]
        )
        assert s["non_target_edited_cells"] == len(
            set(map(tuple, s["edited_cells"])) - t.keys()
        )
    print("PASS ledger, budget, peak, locks and targets")
    assert results["scores"] == scores and results["summary"] == aggregate(scores)
    with (D / "pilot18_summary.csv").open() as f:
        assert list(csv.DictReader(f)) == list(map(flat, scores))
    print("PASS CSV and JSON reconciliation")
    for pg in results["grading_pgids"] + [m["pgid"] for m in ms]:
        try:
            os.killpg(pg, 0)
        except ProcessLookupError:
            continue
        raise AssertionError(pg)
    for proc in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            cmd = proc.read_bytes()
            assert not (
                cmd.split(bytes(1))[0].endswith(b"/codex")
                and b"Read TASK.md and complete the task on input_asset." in cmd
                and b"gpt-6.3-astra" in cmd
            )
        except OSError:
            continue
        assert not (
            b"dial-lo-" in cmd
            and b"UserInstallation=" in cmd
            and b"soffice" in cmd.split(bytes(1))[0]
        )
    print("PASS process cleanup")
    files = {
        str(p.relative_to(D)): p
        for p in D.rglob("*")
        if p.is_file() and p.name != "SHA256SUMS"
    }
    hashes = {
        line[66:]: line[:64] for line in (D / "SHA256SUMS").read_text().splitlines()
    }
    assert hashes == {n: sha(p.read_bytes()) for n, p in files.items()}
    pattern = re.compile(
        r"/(?:home|media|mnt|tmp)/|file:/{2}|[a-z]:\\|[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I
    )
    for p in files.values():
        if p.suffix in [".md", ".csv", ".json", ".jsonl", ".py"]:
            assert not pattern.search(p.read_text()), p.name
    print("PASS integrity and privacy")
    print("ALL PASS")


if __name__ == "__main__":
    verify()
