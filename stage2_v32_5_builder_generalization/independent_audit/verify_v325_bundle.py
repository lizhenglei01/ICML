"""Offline checks on published evidence only."""

import csv, hashlib, json, py_compile, re, tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
root = Path(__file__).resolve().parents[1]
a = root / "task1_m2plus_v325"
b = root / "task2_tier2_rights_audit"


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


bad = re.compile(
    r"(?i)/(?:home|media|mnt|Users|root|Volumes)/|[A-Z]:[\\/]Users|file:[/][/][a-z0-9_/]"
    r"|(?:sk-|gh[pousr]_|github_pat_|Bearer +|AIza)[a-z0-9_-]{16,}|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s]+@"
    r"""|(?:api[_-]?key|access[_-]?token|password|secret|token)["']?\s*[:=]\s*["']?[\w.-]{8,}"""
)
manifest = "SHA256SUMS.txt"
hashes = []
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
        assert p.is_file() and p.suffix in {
            ".py",
            ".md",
            ".json",
            ".csv",
            ".sh",
            ".txt",
        }, name
        raw = p.read_bytes()
        assert b"\0" not in raw and not bad.search(
            name + "\n" + raw.decode("utf-8")
        ), name
        if p.suffix == ".py":
            py_compile.compile(
                str(p), cfile=str(Path(tmp) / f"{compiled}.pyc"), doraise=True
            )
            compiled += 1
        if name != manifest:
            hashes.append(hashlib.sha256(raw).hexdigest() + "  " + name)
assert sorted(hashes) == sorted((root / manifest).read_text().splitlines())
print(
    len(hashes),
    "hashes matched,",
    compiled,
    "compiled, no forbidden files or leak matches",
)
dev = load(a / "dev6.json")
test = load(a / "selftest.json")
ids = ["dev_01", "dev_02", "dev_03", "dev_04", "C058", "C063"]
assert set(dev["raw_sha256"]) == set(ids) and dev["exclude_from_holdout"] is True
assert (
    dev["model_calls"]
    == test["model_calls"]
    == test["current_sealed_originals_accessed"]
    == 0
)
assert test["dev4_regression"] == test["max_error"] == 0 and test["successes"] == dict(
    step1=4, step2=4
)
data = rows(a / "comparison.csv")
index = {(r["族"], r["版本"]): r for r in data}
assert len(index) == len(data) == 18
for version in ["frozen", "step1", "step2"]:
    for i, coord in zip(ids[:4], ["K66", "F93", "C43", "R53"]):
        r = index[i, version]
        assert r["候选"] == index[i, "frozen"]["候选"] and r["目标坐标"] == coord
        assert r["槽数"] == "8" and r["A*"] == "是" and float(r["最大误差"]) == 0
    x, y = index["C058", version], index["C063", version]
    assert x["槽数"] == y["槽数"] == "0" and x["A*"] == y["A*"] == "否"
    assert y["候选"] == ("43" if version == "step2" else "0")
    if version != "frozen":
        assert x["候选"] == "9" and x["失败原因"] == "闭包或重建拒绝，H 有 10 处报警"
s = load(a / "C063_summary.json")
t = s["terminal"]
assert sum(t.values()) == s["nodes"]["terminal"] == 74
assert (
    t["interior"] == s["interior_scanned"] == s["vertical_mixed_labels"] == 32
    and s["unique"] == 0
)
assert t["endpoint"] + t["interior"] == 43
print(
    "dev4 4/4 unchanged, C058 9 candidates H=10, C063 0 -> 43 unique=0/32, both zero slots"
)
records = load(b / "tier2_17_deep_audit.json")
checks = load(b / "checks.json")
q = load(b / "next_batch_application_queue.json")
assert rows(b / "tier2_17_deep_audit.csv") == [
    {k: str(v) for k, v in r.items()} for r in records
]
byid = {r["candidate_id"]: r for r in records}
assert len(records) == len(byid) == 17 and set(byid) == set(checks)
for k in ["repo", "merged_family_id"]:
    assert len({r[k] for r in records}) == 17
registry = (
    root.parent
    / "stage2_v32_3_mainline_e2e/mainline_p0_2_coldstart_subpool_rights/subpool_rights_22_detailed.csv"
)
if registry.exists():
    prior = {r["candidate_id"]: r for r in rows(registry) if r["tier"] == "Tier 2"}
    assert prior.keys() == byid.keys()
    for i, r in byid.items():
        assert all(
            r[k] == prior[i][k]
            for k in [
                "merged_family_id",
                "sealed_sha256",
                "pinned_commit",
                "repo_license_spdx",
            ]
        )
    print("17 matched prior Tier-2 registry")
for i, r in byid.items():
    c = checks[i]
    assert c["tree"][-1] == 200 and c["tree_sha"] == r["pinned_commit"]
    assert (
        c["license_match"]
        and c["readme_match"]
        and r["internal_processing"] == "pending_approval"
    )
    assert (
        len(c["workbooks"]) == r["tree_xlsx_count"]
        and [r["size_matched_path"], r["xlsx_size_bytes"]] in c["workbooks"]
    )
for r in records + [q]:
    assert r["external_model_input"] == r["public_release"] == "hold"
assert (
    q["actual_unsealing_count"] == q["model_calls"] == 0
    and q["scope"] == "application_only"
)
order = sorted(
    (r for r in records if r["application_order"]), key=lambda r: r["application_order"]
)
assert q["queue"] == order and [r["application_order"] for r in order] == list(
    range(1, 11)
)


def group(rank):
    return {i for i, r in byid.items() if r["recommended_next_batch_rank"] == rank}


assert [r["candidate_id"] for r in order[:2]] == ["C059", "C033"] and group(
    "Batch-2A"
) == {"C059", "C033"}
assert q["reserve"] == ["C054"] and len(group("Batch-2B")) == 9
assert group("Batch-2B") == {r["candidate_id"] for r in order[2:]} | set(q["reserve"])
assert len(q["hold"]) == len(group("Hold")) == 6 and set(q["hold"]) == group("Hold")
print(
    "17/17, Batch-2A C059 C033, Batch-2B 9, Hold 6, input/release hold, zero calls and openings reported"
)
