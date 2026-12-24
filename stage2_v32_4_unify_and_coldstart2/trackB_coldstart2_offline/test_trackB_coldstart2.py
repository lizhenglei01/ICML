"""Offline checks for this fixed, zero-slot trial. Never open unapproved workbooks."""

import sys, csv, json, hashlib, re
from pathlib import Path

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Assertions required")
B = Path(__file__).resolve().parent
A = B.parent / "trackA_unified_m2plus"
D = B.parents[1]
S = D / "v32_wave1/taskD_statistics_and_registry"
M = B / "private_isolated_inputs"
R = B / "private_runtime"
O = B / "private_pool"


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


pin = "8bc6c11900f72bdbc255885822f1fd9be88a459133eecab8344ad38ebfc78421"
assert sha(A / "run_m2plus_frozen.py") == pin
ref = load(S / "sealed_hashes_before.json")
assert len(ref) == 222 and ref == load(S / "sealed_hashes_after.json")
prev = load(A / "selftest.json")
assert prev["sealed_hash_only"] == 222 and prev["sealed_changed"] == 0
stats = {
    h: [s.st_size, s.st_mtime_ns, s.st_ctime_ns]
    for p, h in ref.items()
    for s in [Path(p).stat()]
}
assert stats == load(B / "private_stat.json") and len(stats) == 222
assert (
    max(max(v[1:]) for v in stats.values()) <= (A / "selftest.json").stat().st_mtime_ns
)
a = load(B / "approval_and_notice.json")
assert (
    a["entry_before"] == pin
    and a["owner_approved_at"] == "2026-12-24T14:33:04+08:00"
    and a["scope"]
    and a["boundary"]
)
n = B / "NOTICE_MIT_COLDSTART2.txt"
assert sha(n) == a["notice_sha256"] and a["notice"] == n.name
m = load(M / "coldstart2_manifest.json")
assert list(m) == list(a["records"]) == ["C058", "C063"] and load(M / "C063.json") == {
    "C063": m["C063"]
}
p0 = load(
    D / "v32_3_mainline_e2e/p0_2_coldstart_subpool_rights/raw_audit_evidence.json"
)
e = load(B / "coldstart2_funnel_and_evidence.json")
assert (
    e["model_calls"]
    == a["model_calls"]
    == a["external_uploads"]
    == a["public_originals"]
    == 0
)
assert (e["seed"], e["quota"], e["budget"]) == (731, 1, 8)
assert "--unshare-net" in (B / "private_box.sh").read_text()
rows = load(B / "coldstart2_family_summary.json")
assert list(csv.DictReader(open(B / "coldstart2_family_summary.csv"))) == [
    {k: "" if v is None else str(v) for k, v in row.items()} for row in rows
]
assert len(rows) == 2
sys.path.insert(0, str(A))
import run_m2plus_frozen as f
import tempfile
tempfile.tempdir = str(R)

names = set()
for i, row in zip(m, rows):
    x = m[i]
    y = next(y for y in p0 if y["candidate_id"] == i)
    assert (
        y["license"] in n.read_text()
        and y["commit"] == a["records"][i]["commit"]
        and y["commit"] in n.read_text()
    )
    src = D / "v31_merged_coldstart_registry/sealed_gpt_22groups" / (i + ".xlsx")
    assert (
        x["path"] == "private_isolated_inputs/" + src.name
        and x["approved"]
        and x["redactions"]
    )
    assert (
        sha(src)
        == ref[str(src)]
        == sha(M / src.name)
        == x["raw_sha256"]
        == y["sha256"]
        == a["records"][i]["raw_sha256"]
    )
    local = dict(x, path=str(M / src.name))
    normalized = f.normalize(i, local, False)
    if i == "C063":
        graph = f.sc.Graph(f.sc.read(normalized))
        assert len(graph.bad) == 231 and len(graph.nodes) == 204
    names.update(x["redactions"])
    j = e["families"][i]
    first = i == "C058"
    assert j["run"] == load(R / ("combined.json" if first else "C063.json"))
    assert j["run"]["entry_after"] == pin and j["run"]["exit"] == int(first)
    assert j["run"]["manifest_sha256"] == sha(
        M / ("coldstart2_manifest.json" if first else "C063.json")
    )
    assert (
        j["canonical_sha256"] == x["canonical_sha256"]
        and j["raw_sha256"] == x["raw_sha256"]
    )
    assert (
        row["candidate_id"] == i
        and row["family_id"] == y["family"]
        and row["elapsed_seconds"] == round(j["run"]["wall"], 6)
    )
    assert row["candidate_count"] == j["eligible"] == (None if first else 0)
    assert (
        row["first_failure_stage"]
        == ("baseline_recalculation" if first else "static_selection")
        and row["failure_reason"]
    )
    assert all(row[k] for k in ["applied", "approved", "unsealed"])
    assert not any(
        row[k] for k in ["selected", "B_success", "Astar_paired", "dual_state_verified"]
    )
    assert (
        j["slots"] == 0
        and j["gate_status"] == "not_reached"
        and not any(j[k] for k in ["attempts", "sequence", "probe_domains", "selected"])
    )
    diag = load(R / (i + "_diag.json"))
    assert diag["exit"] == 0 and diag["files"] == 1
    if first:
        assert (
            [v.split()[-1] for v in diag["errors"][i]]
            == j["baseline_error_codes"]
            == ["#DIV/0!"]
        )
        assert "ValueError: recalculation failed" in (R / "combined.log").read_text()
    else:
        assert not diag["errors"]
        trace = load(O / "selection_trace.json")
        assert trace["parameters"] == f.PARAM
        r = trace["families"][i]
        assert (
            r["eligible"] == 0
            and not r["attempts"]
            and not r["drift"]
            and r["selected"] is None
        )
        assert (
            r["static_rejections"] == j["static_rejections"]
            and sum(r["static_rejections"].values()) == j["static_nodes"] == 204
        )
        assert r["canonical_sha256"] == x["canonical_sha256"]
assert (
    len(load(O / "frozen_manifest.json")["items"])
    == e["slots"]
    == len(list(O.rglob("input.xlsx")))
    == 0
    <= 16
)
result = dict(
    prior_hash_check=222,
    metadata_unchanged=222,
    current_original_hashes_verified=2,
    current_unverified=220,
    slots=0,
    model_calls=0,
    public_leaks=0,
    positive_gates="not_reached",
)
bad = r"(?i)(?:/(?:home|media|mnt|Users|root|Volumes)/|[A-Z]:[\\/]Users|file:[/][/]|sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{20,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|authorization|access_token)\s*[:=]\s*[^\s]{8,})"
for p in B.iterdir():
    if p.name.startswith("private_"):
        continue
    assert p.is_file() and p.suffix in {".json", ".csv", ".py", ".md", ".txt"}
    s = p.read_text()
    assert not re.search(bad, s) and not any(
        name.casefold() in s.casefold() for name in names
    ), p.name
(B / "selftest.json").write_text(json.dumps(result, indent=2))
print(result)
