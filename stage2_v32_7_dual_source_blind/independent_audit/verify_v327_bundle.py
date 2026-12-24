"""Offline audit of the reviewed V3.2.7 text release. No task imports."""
import csv
import hashlib
import json
import py_compile
import re
import tempfile
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without optimization")

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "taskA_github6_v326_blind"
B = ROOT / "taskB_enron_corpus_v326_blind"
PINS = {
    "run_m2plus_v326.py": "91c26ba4448addb1b9ed7cb33b0d0e2bba2b32fc28d19d891265f82b7e5b7842",
    "judge_v326.py": "a1b12e8ea95d6e7769900c3f577ca4168a5ebf3363db5e80f214daf6a5450038",
}
BAD = re.compile(
    r"(?i)/(?:home|media|mnt|Users|tmp)/[\w.-]+|[a-z]:[\\/][\w.-]+[\\/]"
    r"|[\w.+-]+@[\w.-]+\.\w+|\b(?:github_pat_|gh[pousr]_|sk-|AKIA)[\w-]{12,}"
    r"|bearer\s+[\w.-]{8,}|(?:api[_-]?key|password|token|secret)\s*[:=]\s*['\"]?[\w.-]{6,}"
    r"|BEGIN [A-Z ]*PRIVATE KEY|\b\d{3}-\d{2}-\d{4}\b"
)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def inventory():
    lines = []
    reviewed = []
    with tempfile.TemporaryDirectory() as tmp:
        for p in sorted(ROOT.rglob("*")):
            name = p.relative_to(ROOT).as_posix()
            assert not p.is_symlink() and not p.name.lower().startswith("private_"), name
            if p.is_dir():
                assert p in (A, B, ROOT / "independent_audit"), name
                continue
            assert p.is_file() and p.suffix in {".txt", ".py", ".json", ".md", ".csv"}, name
            text = p.read_text(encoding="utf8")
            assert not re.search(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", text), name
            assert not BAD.search(name + "\n" + text), name
            if p.parent == B and p.suffix != ".py":
                assert not re.search(r"(?i)\S+\.xlsx?\b|\b(?:employee_id|email_address|ssn)\b", text)
            if p.suffix == ".py":
                py_compile.compile(str(p), cfile=f"{tmp}/{len(lines)}.pyc", doraise=True)
            if name != "SHA256SUMS.txt":
                line = f"{sha(p)}  {name}\n"
                lines.append(line)
                if p.parent in (A, B):
                    reviewed.append(line)
    assert "".join(lines) == (ROOT / "SHA256SUMS.txt").read_text()
    # Bind all manually screened sources, reports and data, including free text.
    assert hashlib.sha256("".join(reviewed).encode()).hexdigest() == "e68714431e039d16f1d822dc070fe32e489176fd2ade4cb6f0bef792707adefd"
    print(len(lines), "hashes verified, compilation and privacy checks passed")


def compare_csv(path, rows):
    with path.open(newline="", encoding="utf8") as handle:
        expected = [{k: json.dumps(v) if isinstance(v, (dict, list))
                     else "" if v is None else str(v) for k, v in r.items()} for r in rows]
        assert list(csv.DictReader(handle)) == expected, path.name


def github():
    ids = "C059 C033 C018 C061 C030 C040".split()
    approval = read(A / "approval_and_mit_notices.json")
    evidence = read(A / "github6_verification.json")
    assert approval["before"] == evidence["after"] == PINS
    assert approval["model_calls"] == 0
    records = approval["records"]
    assert list(records) == ids and len({r["family"] for r in records.values()}) == 6
    notice = (A / approval["notice"]).read_text()
    assert notice.count("[REDACTED]") == 6
    for i, r in records.items():
        assert r["approved"] and r["license"] == "MIT" and i + " @ " + r["commit"] in notice
    stats = read(A / "github6_complexity_stats.json")
    assert [r["id"] for r in stats] == ids
    compare_csv(A / "github6_complexity_stats.csv", stats)
    rows = read(A / "github6_blind_summary.json")
    compare_csv(A / "github6_blind_summary.csv", rows)
    assert [(r["step"], r["id"]) for r in rows] == [(s, i) for s in (1, 2) for i in ids]
    funnel = read(A / "github6_funnel.json")
    for layer, expected in zip(("strict", "terminal", "strict_repeat", "preselection"), (6, 0, 2, 4)):
        group = [r for r in rows if r["layer"] == layer]
        f = funnel[layer]
        assert len(group) == f["families"] == expected
        assert sum(r["attempts"] for r in group) == f["attempts"]
        assert sum(r["status"] == "success" for r in group) == f["pairs"]
    assert Counter(r["first_rejection"] for r in rows[:6] if r["eligible"] is None) == {
        "external or active content": 3, "AssertionError": 1}
    assert all(r["layer"] == "strict" for r in rows[:6])
    assert [r["id"] for r in rows if r["status"] == "success"] == ["C061"] * 2
    win = rows[3]
    assert win["id"] == evidence["id"] == "C061" and evidence["joint"]
    assert win["slots"] == evidence["slots"] == 8
    assert win["downstream"] == evidence["downstream"] == 3
    assert win["H_alarms"] == win["max_error"] == 0
    assert evidence["errors"] == {k: [0.0] * 5 for k in "HU"}
    assert evidence["layouts"] == {k: dict(unique=True, H_alarms=0, U_hits=1, target_match=True)
                                    for k in ("B", "Astar")}
    print("GitHub strict 1/6 C061, terminal 0/0, preprocessing rejects 3+1")


def enron():
    data = read(B / "enron_blind_summary.json")
    assert data["model_calls"] == 0 and data["freeze"]["before"] == data["after"] == PINS
    for name in ("enron_selection_protocol.json", "enron_provenance_and_rights.json"):
        assert read(B / name)["independent_company_count"] == data["independent_company_count"] == 1
    assert sha(B / "enron_selection_protocol.json") == data["freeze"]["protocol"]
    manifest = B / "enron_frozen_manifest.json"
    assert sha(manifest) == data["freeze"]["manifest"]
    samples = read(manifest)
    assert set(samples) == {f"enron_{i:02}" for i in range(1, 16)}
    for k in ("raw_sha256", "patterns_sha256", "signature"):
        assert len({r[k] for r in samples.values()}) == 15
    funnel = read(B / "enron_filtering_funnel.json")
    assert funnel["frozen"] == 15 and sum(funnel["outcomes"].values()) == funnel["attempted"]
    rows = data["rows"]
    compare_csv(B / "enron_blind_summary.csv", rows)
    assert len(rows) == 30
    for step, count, candidates, attempts in ((1, 15, 93, 22), (2, 15, 103, 30), ("terminal_only", 8, 10, 8)):
        group = [r for r in rows if r["step"] == step] if step != "terminal_only" else [
            r for r in rows if r["fallback"]]
        totals = data["totals"][str(step)]
        assert len(group) == totals["workbooks"] == count
        if count == 15:
            assert {r["id"] for r in group} == set(samples)
        assert all(r["status"] in ("failed", "unsupported") and
                   sum(r["rejects"].values()) == r["attempts"] for r in group)
        for key, expected in dict(eligible=candidates, attempts=attempts, slots=0, inputs=0).items():
            assert sum(r[key] or 0 for r in group) == totals[key] == expected
        print("Enron", step, candidates, "candidates,", attempts, "attempts, 0 successes")


if __name__ == "__main__":
    inventory()
    github()
    enron()
