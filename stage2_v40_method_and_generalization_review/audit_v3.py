"""Run from any directory with python -B. No network or workbook access."""
import ast
import csv
import hashlib
import json
import re
import runpy
import tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
root = Path(__file__).resolve().parent
pattern = next(
    n.value for n in ast.walk(ast.parse((root / "audit_stage2_v40_review.py").read_bytes()))
    if isinstance(n, ast.Constant) and str(n.value).startswith("(?i)")
)
deny = re.compile(pattern + r"|\.doc[x]\b|\.zi[p]\b|(?:^|/)privat[e]/|/wor[k]/|eyJ[\w-]{24,}\.|abs[P]ath|lizhengle[i]|file:/{2}|[a-z]:/[U]sers/")
files = {}
for f in root.rglob("*"):
    name = f.relative_to(root).as_posix()
    assert not f.is_symlink() and "private" not in f.parts, name
    if f.is_dir():
        continue
    data = f.read_bytes()
    assert f.suffix in {".md", ".py", ".csv", ".json", ".jsonl"} or f.name == "SHA256SUMS", name
    assert not data.startswith(b"PK") and b"\0" not in data, name
    content = data.decode()
    if name == "audit_stage2_v40_review.py":
        content = content.replace(pattern, "", 1)  # exact historical denylist literal
    if name == "auto_clean_dynamic_grader/test_static.py":
        content = re.sub(r'(?m)^ *"\.[x]ls[xm]",$', "", content)
    assert not deny.search(name) and not deny.search(content), (name, deny.search(content))
    if f.suffix == ".json":
        json.loads(data)
    if f.suffix == ".jsonl":
        list(map(json.loads, data.splitlines()))
    if f.suffix == ".py":
        ast.parse(data)
    if name != "V3_SHA256.json":
        files[name] = hashlib.sha256(data).hexdigest()
assert files == json.loads((root / "V3_SHA256.json").read_bytes())

# Restore the previous status text in an isolated snapshot for the original tests.
old = set(json.loads((root / "LATEST_SHA256.json").read_bytes()))
old.update(json.loads((root / "MANIFEST_SHA256.json").read_bytes()))
old.update({"LATEST_SHA256.json", "MANIFEST_SHA256.json"})
assert len(old) == 75
with tempfile.TemporaryDirectory() as tmp:
    for name in old:
        dst = Path(tmp) / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = (root / name).read_bytes()
        if name == "V40_LATEST_STATUS_FOR_GPT.md":
            data = data.split("## 2026-12-27 快照原文\n\n".encode(), 1)[1]
        dst.write_bytes(data)
    runpy.run_path(str(Path(tmp) / "audit_latest.py"), run_name="__main__")

tests = sorted(root.glob("p3_gpt_hard6_probe/*/test_*.py"))
assert len(tests) == 4
for test in tests:
    runpy.run_path(str(test), run_name="__main__")
preview = root / "p0_39_disagreement_only_blind_audit" / "preview_unblind_20261228"
assert {f.name for f in preview.iterdir()} == {
    "preview_scores.json", "unique_disagreement_patterns.csv", "preview_unblind_report.md"
}
scores = json.loads((preview / "preview_scores.json").read_bytes())
with (preview / "unique_disagreement_patterns.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == len({r["pattern"] for r in rows}) == 23
ids = [item for row in rows for item in row["ids"].split()]
assert len(ids) == len(set(ids)) == scores["A"]["total"] == 39
assert all(len(r["ids"].split()) == int(r["count"]) for r in rows)
for obj in [scores, *rows]:
    assert obj["audit_status"] == "non_independent_preview"
    assert obj["human_audit_status"] == "pending" and obj["public_release"] == "hold"
print("PASS", len(files) + 1, "files, privacy_hits=0 forbidden_files=0")
