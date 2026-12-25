"""Offline checks for the frozen review package. Run with Python 3 -B."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions required")
root = Path(__file__).resolve().parent
manifest = "MANIFEST_SHA256.json"
expected = set("""
P0A_FourState/ambiguity_ck_reversal_audit.json
P0A_FourState/failures_22_forensic_taxonomy.csv
P0A_FourState/failures_22_forensic_taxonomy.json
P0A_FourState/four_state_stratified_matrix.csv
P0A_FourState/four_state_stratified_matrix.json
P0A_FourState/state_transitions_and_tests.csv
P0A_FourState/state_transitions_and_tests.json
P0A_FourState/v351_four_state_mechanism_report.md
P0BD_Bcrop39_Sys2/bcrop_k13_feasibility_audit.json
P0BD_Bcrop39_Sys2/breaker_and_budget_plan.json
P0BD_Bcrop39_Sys2/frozen_bcrop_kuh39_manifest.json
P0BD_Bcrop39_Sys2/frozen_bcrop_uh26_manifest.json
P0BD_Bcrop39_Sys2/frozen_sys2_tier2_152_manifest.json
P0BD_Bcrop39_Sys2/sys2_readiness_audit.json
P0BD_Bcrop39_Sys2/three_layout_structural_comparison.csv
P0BD_Bcrop39_Sys2/three_layout_structural_comparison.json
P0BD_Bcrop39_Sys2/v351_p0bd_bcrop_and_sys2_report.md
P0C_Batch78_Extrapolation/b0_b6_uh_psr_decomposition.csv
P0C_Batch78_Extrapolation/b0_b6_uh_psr_decomposition.json
P0C_Batch78_Extrapolation/batch78_lineage_and_dedup.json
P0C_Batch78_Extrapolation/extrapolation_budget_table.json
P0C_Batch78_Extrapolation/frozen_planA_uh56_manifest.json
P0C_Batch78_Extrapolation/frozen_planB_ckuh112_manifest.json
P0C_Batch78_Extrapolation/lo_dynamic_verification_112.json
P0C_Batch78_Extrapolation/selection_bias_526_c033_sensitivity.csv
P0C_Batch78_Extrapolation/selection_bias_526_c033_sensitivity.json
P0C_Batch78_Extrapolation/v351_p0c_extrapolation_freeze_report.md
V3.5.1_DEEPENING_REVIEW_REPORT.md
verify_v351_public_audit.py
""".split())
paths = list(root.rglob("*"))
assert not any(p.is_symlink() for p in paths)
assert {p.relative_to(root).as_posix() for p in paths if p.is_file()} == expected | {manifest}
assert {p.name for p in paths if p.is_dir()} == {s.split("/")[0] for s in expected if "/" in s}
index = json.loads((root / manifest).read_text("utf8"))
assert set(index) == expected
blocked = re.compile(
    r"(?i)(?:/(?:home|media|mnt|tmp|root|users|opt|usr|var|data)/|[a-z]:[\\/]|"
    r"(?:https?|ftp|ssh)[:][/]{2}|www[.]|github[.]com|[\w.+-]+\x40[\w.-]+[.]\w+|"
    r"privat[e]|organizer[_]only|answer[_]key|[.](?:xlsx?|zip|pyc)\b|"
    r"api[_-]?key|passwor[d]|secre[t]|bearer\s+|sk[-][\w-]{16,}|gh[pousr]_[\w]{20,}|"
    r'["](?:creator|author|owner|username|email)["]\s*:)')
docs = {}
for name in sorted(expected | {manifest}):
    raw = (root / name).read_bytes()
    text = raw.decode("utf8")
    assert not blocked.search(name + "\n" + text), name
    if name == manifest:
        continue
    assert index[name] == dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), name
    if name.endswith(".json"):
        d = docs[Path(name).stem] = json.loads(text)
        assert d["model_calls"] == 0 and d["public_release"] == d["external_model_input"] == "hold"
        if name.startswith("P0A"):
            assert d["human_audit_status"] == "pending"
        else:
            assert d["approved"] is False

ledger = docs["four_state_stratified_matrix"]["ledger"]
scores = {r["id"]: r["score"] for r in ledger}
assert len(ledger) == len(scores) == 152
assert Counter(k[-1] for k in scores) == dict.fromkeys("CKUH", 38)
assert [sum(v for k,v in scores.items() if k.endswith(a)) for a in "CKUH"] == [31,34,29,36]
fail = docs["failures_22_forensic_taxonomy"]
assert len(fail["records"]) == 22
assert {r["id"] for r in fail["records"]} == {k for k,v in scores.items() if not v}
assert sorted(fail["counts"].values(), reverse=True) == [10,4,3,3,2,0,0,0]
assert Counter(r["mechanism"] for r in fail["records"]) == +Counter(fail["counts"])
tests = {r["name"]: r for r in docs["state_transitions_and_tests"]["tests"]}
ku = tests["K-U"]
assert ku["four"] == [27,7,2,2] and ku["paired_p"] == 0.1796875
assert [round(tests[k]["effect"]*100,2) for k in
        ("K-U B","K-U Astar","(K-U)_B - (K-U)_A*")] == [5.26,21.05,-15.79]
cmp = {r["name"]: (r["left"],r["right"],r["n"]) for r in docs["ambiguity_ck_reversal_audit"]["comparisons"]}
assert cmp["Full-19"] == (31,34,38) and cmp["Unflagged-31 C"] == (28,27,31)

def slots(key, arms, n):
    rows = docs["frozen_"+key+"_manifest"]["slots"]
    by_id = {r["id"]:r for r in rows}
    assert len(rows) == len(by_id) == n*len(arms)
    assert Counter(r["arm"] for r in rows) == dict.fromkeys(arms,n)
    assert len({(r["task"],r["layout"],r["arm"]) for r in rows}) == len(rows)
    assert len({(r["task"],r["layout"]) for r in rows}) == n
    for r in rows:
        assert r["id"].endswith("_"+r["arm"])
        if not key.startswith("plan"):
            assert r["approved"] is False
        for field in ("input","prompt","gold"):
            assert re.fullmatch("[0-9a-f]{64}", r[field+"_sha256"])
    return by_id

a = slots("planA_uh56","UH",28)
b = slots("planB_ckuh112","CKUH",28)
assert all(b[k] == v for k,v in a.items())
assert len({r["family"] for r in b.values()}) == 5 and len({r["task"] for r in b.values()}) == 14
pairs = docs["lo_dynamic_verification_112"]["pairs"]
assert set(pairs) == {k[:-1] for k in b} and len(pairs) == 28
for prefix, pair in pairs.items():
    assert all(b[prefix+"K"][k] == v for k,v in pair["K"].items())
    cases = pair["cases"]
    assert set(cases) == set("C_blank C_constant C_equivalent C_gold H_keep H_other H_target U_constant U_gold U_original".split())
    for k,v in cases.items():
        assert len(v["trace"]) == 11
        assert v["New_K6"] == ("PASS" if k in ("C_equivalent","C_gold","H_keep","U_gold") else "FAIL")
rows = docs["b0_b6_uh_psr_decomposition"]["rows"]
assert len(rows) == 63 and all(r["H_fail_only"] == 0 for r in rows)
overall = {r["solver"]:r for r in rows if r["batch"] == r["layout"] == "All"}
assert set(overall) == {"B"+str(i) for i in range(7)}
assert all((overall[k]["H_changed"],overall[k]["n"]) == (23,28) for k in ("B2","B3"))
bias = docs["selection_bias_526_c033_sensitivity"]
assert Counter(r["scenario"] for r in bias["rows"]) == dict.fromkeys(bias["summary"],36)
assert sorted((v["total"],v["built"]) for v in bias["summary"].values()) == [
    (476,53),(480,55),(480,56),(524,56),(526,55),(526,56)]
small = slots("bcrop_uh26","UH",13)
large = slots("bcrop_kuh39","KUH",13)
assert all(large[k] == v for k,v in small.items())
feasible = docs["bcrop_k13_feasibility_audit"]["rows"]
assert len(feasible) == 13 and all(r["feasible"] is True for r in feasible)
assert {r["task"] for r in feasible} == {r["task"] for r in large.values() if r["arm"] == "K"}
sys2 = slots("sys2_tier2_152","CKUH",38)
assert set(sys2) == set(scores) and docs["frozen_sys2_tier2_152_manifest"]["verified_hashes"] == 456
print("PASS V3.5.1", len(expected)+1, "files, 152 observations, 22 failures, 280 LO cases, 456 reference hashes")
