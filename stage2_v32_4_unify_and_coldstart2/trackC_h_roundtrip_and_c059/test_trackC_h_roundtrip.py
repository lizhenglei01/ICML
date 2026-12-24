from audit import B, D, N, R, ID, compute, rights
import itertools, json, csv, hashlib, re
from pathlib import Path

assert __debug__
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(D / "vendor_gpt_v323/check_roundtrip.py") == "1822420a9bf775b5bd931f609b91b15182526cd56cc42de9dd83ff6349717451"
assert sha(D / "vendor_gpt_v323/rights_metadata.json") == "e14be1b5ac31c09e4c2bd2f95543eb5e15620169354b1c3afc55dcda8e818ab4"
assert (
    sha(N / "combined96.jsonl")
    == "62d673842356b99913134e5d0088f0c14765ae32b2c3b37ec6123846671ede46"
)
key = lambda r: tuple(r[k] for k in ("system", "family", "source", "arm"))
grid = set(
    itertools.product(
        ["codex", "deepseek", "gemini"],
        ["dev_01", "dev_02", "dev_03", "dev_04"],
        ["Astar", "B"],
        "CKUH",
    )
)
assert len(R) == 96 and {key(r) for r in R} == grid
assert all(
    r["K4"]
    == r["K6"]
    == r["tol_1e-10_StaticStrict+R_CF"]
    == (r["primary_status"] == "passed")
    for r in R
)
assert sum(r["K4"] for r in R) == 84
x = json.loads((D / "h24_roundtrip_sensitivity.json").read_text())
assert x == compute()
assert x["openpyxl"] == "3.1.5"
assert [a["primary_pass"] for a in x["synthetic_only"]] == [
    True,
    True,
    True,
    False,
    True,
    False,
]
t = x["original_slot"]
assert t["verified_hashes"] == 4 and t["decision_preserve"] and t["slot"] == ID
assert (
    t["diagnostics"]["same_as_noop_under_project_comparator"]
    and t["diagnostics"]["small_numeric"] == 3
)
assert len(x["rows"]) == 24 and x["changed_slots"] == [ID]
idx = {key(r): r for r in R}
assert {key(dict(h, arm="H")) for h in x["rows"]} == {k for k in grid if k[-1] == "H"}
for h in x["rows"]:
    assert h["strict_primary_pass"] == idx[key(dict(h, arm="H"))]["K4"]
    assert h["U_pass"] == idx[key(dict(h, arm="U"))]["K4"]
    assert h["sensitivity_pass"] == (h["strict_primary_pass"] or h["slot"] == ID)
assert x["stats"]["all"] == dict(
    H=[14, 15], PSR=[13, 14], total=[84, 85], pairs=24, slots=96
)
with (D / "h24_roundtrip_sensitivity.csv").open() as f:
    assert list(csv.DictReader(f)) == [
        {k: "" if v is None else str(v) for k, v in h.items()} for h in x["rows"]
    ]
assert rights() == json.loads((D / "c059_tree_status_update.json").read_text())
base = json.loads(
    (
        B / "v32_wave1/taskD_statistics_and_registry/sealed_hashes_before.json"
    ).read_text()
)
assert len(base) == 222 and all(sha(Path(p)) == v for p, v in base.items())
assert (D / "trackC_h_roundtrip_and_c059_report.md").is_file()
for p in D.rglob("*"):
    if p.is_file():
        assert not re.search(
            r"(?i)/(?:home|media|tmp|mnt|Users|root)/|(?:sk-|gh[pousr]_|github_pat_|Bearer )[a-z0-9_-]{18,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
            p.read_text(),
        ), p.name
print(
    "PASS: four hashes, synthetic and real cases, LO, H24, frozen 96, C059, 222 sealed digests, no detected leaks"
)
