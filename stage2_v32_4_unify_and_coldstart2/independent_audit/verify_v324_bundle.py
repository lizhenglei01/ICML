"""Offline evidence audit. No experiment modules are imported."""

import csv, hashlib, json, py_compile, re, tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without optimization")

root = Path(__file__).resolve().parents[1]
a = root / "trackA_unified_m2plus"
b = root / "trackB_coldstart2_offline"
c = root / "trackC_h_roundtrip_and_c059"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def compare(p, rows):
    with p.open(encoding="utf8", newline="") as f:
        assert list(csv.DictReader(f)) == [
            {k: "" if v is None else str(v) for k, v in row.items()} for row in rows
        ], p


bad = re.compile(
    r"(?i)/(?:home|media|mnt|Users|root|Volumes)/|[A-Z]:[\\/]Users|file:[/][/][a-z0-9_/]"
    r"|(?:sk-|gh[pousr]_|github_pat_|Bearer +|AIza)[a-z0-9_-]{16,}|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s]+@"
    r"""|(?:api[_-]?key|access[_-]?token|password|secret|token)["']?\s*[:=]\s*["']?[\w.-]{8,}"""
)
files = {}
compiled = 0
with tempfile.TemporaryDirectory() as tmp:
    for p in sorted(root.rglob("*")):
        name = p.relative_to(root).as_posix()
        assert (
            not p.is_symlink()
            and not p.name.lower().startswith("private_")
            and p.name != "__pycache__"
        ), name
        if p.is_dir():
            continue
        assert p.is_file() and p.suffix in {".csv", ".py", ".txt", ".md", ".json"}, name
        body = p.read_text(encoding="utf8")
        assert "\0" not in body and not bad.search(name + "\n" + body), name
        if p.suffix == ".py":
            py_compile.compile(
                str(p), cfile=str(Path(tmp) / f"{compiled}.pyc"), doraise=True
            )
            compiled += 1
        if name != "SHA256SUMS.txt":
            files[name] = sha(p)
assert len(files) == 25 and compiled == 7
assert (root / "SHA256SUMS.txt").read_text().splitlines() == [
    f"{files[n]}  {n}" for n in sorted(files)
]
print("25/25 hashes, 7 Python files compiled, no forbidden files or leak patterns")

entry = sha(a / "run_m2plus_frozen.py")
assert (
    entry
    == read(a / "frozen_m2plus_release.json")["code_sha256"]
    == "8bc6c11900f72bdbc255885822f1fd9be88a459133eecab8344ad38ebfc78421"
)
route = read(a / "route.json")
assert route["output_parity"] is True and set(route["families"]) == {
    f"dev_0{i}" for i in range(1, 5)
}
for v in route["families"].values():
    assert v["canonical_match"] and v["B_U_731_match"] and 731 in v["matched_seeds"]
print("A: 4/4 parity and frozen entry verified")

approval = read(b / "approval_and_notice.json")
assert (
    approval["entry_before"] == entry
    and sha(b / "NOTICE_MIT_COLDSTART2.txt") == approval["notice_sha256"]
)
e = read(b / "coldstart2_funnel_and_evidence.json")
test = read(b / "selftest.json")
assert (
    e["slots"]
    == test["slots"]
    == e["model_calls"]
    == test["model_calls"]
    == approval["model_calls"]
    == 0
)
rows = read(b / "coldstart2_family_summary.json")
compare(b / "coldstart2_family_summary.csv", rows)
assert len(rows) == len(e["families"]) == 2
for row, (fam, cid, stage, seconds) in zip(
    rows,
    [
        ("F085", "C058", "baseline_recalculation", 4.878),
        ("F088", "C063", "static_selection", 7.931),
    ],
):
    v = e["families"][cid]
    assert (row["family_id"], row["candidate_id"], row["first_failure_stage"]) == (
        fam,
        cid,
        stage,
    )
    assert round(row["elapsed_seconds"], 3) == round(v["run"]["wall"], 3) == seconds
    assert (
        v["run"]["entry_after"] == entry
        and v["slots"] == 0
        and not row["selected"]
        and not row["B_success"]
    )
    assert row["candidate_count"] == v["eligible"]
assert "#DIV/0!" in rows[0]["failure_reason"] and e["families"]["C058"][
    "baseline_error_codes"
] == ["#DIV/0!"]
assert (
    v["eligible"] == 0
    and v["static_nodes"] == sum(v["static_rejections"].values()) == 204
)
print("B: 0/2, #DIV/0! 4.878s, static 0/204 7.931s, zero slots and calls")

base = (
    root.parent / "stage2_v32_3_mainline_e2e/mainline_p0_1_dev03_e2e/combined96.jsonl"
)
assert sha(base) == "62d673842356b99913134e5d0088f0c14765ae32b2c3b37ec6123846671ede46"


def key(r):
    return r["system"], r["family"], r["source"]


index = {(key(r), r["arm"]): r for r in map(json.loads, base.read_text().splitlines())}
data = read(c / "h24_roundtrip_sensitivity.json")
h = data["rows"]
compare(c / "h24_roundtrip_sensitivity.csv", h)
assert (
    len(index) == 96
    and len(h) == len({key(r) for r in h}) == 24
    and data["model_calls"] == 0
)
flips = []
for r in h:
    original = index[key(r), "H"]
    assert r["slot"] == original["slot"] and r["strict_primary_pass"] == original["K4"]
    assert r["U_pass"] == index[key(r), "U"]["K4"]
    for mode, col in [
        ("strict", "strict_primary_pass"),
        ("sensitivity", "sensitivity_pass"),
    ]:
        assert r[mode + "_PSR"] == (r[col] and r["U_pass"])
    if r["strict_primary_pass"] != r["sensitivity_pass"]:
        assert (
            key(r) == ("codex", "dev_03", "B")
            and r["sensitivity_pass"]
            and r["noop_equal"]
        )
        assert (
            r["changed"] == r["small_numeric"] == r["noop_changed"] == 3
            and r["formulas_changed"] == 0
        )
        flips.append(r["slot"])
assert flips == data["changed_slots"] == ["d51cecd789f92efb6dd7"]
for system in ("codex", "deepseek", "gemini", "all"):
    subset = [r for r in h if system in ("all", r["system"])]
    fixed = [
        r for (k, arm), r in index.items() if arm != "H" and system in ("all", k[0])
    ]
    counts = [
        sum(r[col] for r in subset)
        for col in ("strict_primary_pass", "sensitivity_pass")
    ]
    psr = [sum(r[col] for r in subset) for col in ("strict_PSR", "sensitivity_PSR")]
    totals = [sum(r["K4"] for r in fixed) + n for n in counts]
    assert data["stats"][system] == dict(
        H=counts,
        PSR=psr,
        total=totals,
        pairs=len(subset),
        slots=len(fixed) + len(subset),
    )
    if system == "codex":
        assert counts == [4, 5] and psr == [3, 4]
assert totals == [84, 85]
tree = read(c / "c059_tree_status_update.json")
assert (
    read(c / "vendor_gpt_v323/rights_metadata.json")["items"]["C059"].items()
    <= tree.items()
)
assert (
    tree["candidate_id"] == "C059"
    and tree["entry_count"] == 21
    and not tree["truncated"]
)
assert (
    tree["tier"] == "Tier 2"
    and tree["manual_source_review"] == "pending"
    and tree["unsealed"] == 0
)
assert (
    not tree["permission_upgrade"]
    and tree["external_model_input"] == tree["public_release"] == "hold"
)
print(
    "C: H24 one flip, 84/96 -> 85/96, OpenAI H 4 -> 5, PSR 3 -> 4, C059 21 Tier 2 pending, zero unsealed"
)
