"""Run from any directory with python -B. No network or workbook access."""
import ast
import csv
import hashlib
import json
import re
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
root = Path(__file__).resolve().parent
pattern = next(
    n.value for n in ast.walk(ast.parse((root / "audit_stage2_v40_review.py").read_bytes()))
    if isinstance(n, ast.Constant) and str(n.value).startswith("(?i)")
)
deny = re.compile(pattern + r"|\.doc[x]\b|\.zi[p]\b|(?:^|/)privat[e]/|/wor[k]/|eyJ[\w-]{24,}\.|abs[P]ath|lizhengle[i]|file:/{2}|[a-z]:/[U]sers/")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


status = "V40_LATEST_STATUS_FOR_GPT.md"
panel = root / "p5_block_consistent_autobench"
live = panel / "live_block18"
new = {Path(__file__).resolve()}
for folder, count in [(panel, 9), (live, 9)]:
    sums = folder / "SHA256SUMS"
    new.add(sums)
    lines = sums.read_text().splitlines()
    assert len(lines) == count
    for line in lines:
        digest, name = line.split("  ")
        path = folder / name
        assert path.parent == folder and sha(path.read_bytes()) == digest
        new.add(path)
assert len(new) == 21
extra = re.compile(r"(?i)\.(?:ra[w]|partia[l]|ppt[x])\b|\b[a-z]:/(?!/)|[\w.+-]+@[\w.-]+\.[a-z]{2,}")
old = {}
for file in sorted(root.rglob("*")):
    assert not file.is_symlink()
    if file.is_dir():
        continue
    name = file.relative_to(root).as_posix()
    data = file.read_bytes()
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS", name
    assert not data.startswith(b"PK") and b"\0" not in data
    content = data.decode()
    if file not in new and name != status:
        old[name] = sha(data)
    if name == "audit_stage2_v40_review.py":
        content = content.replace(pattern, "", 1)
    if name == "auto_clean_dynamic_grader/test_static.py":
        content = re.sub(r'(?m)^ *"\.[x]ls[xm]",$', "", content)
    for scanner in (deny, extra):
        hit = scanner.search(name + "\n" + content)
        assert not hit, (name, hit)
    if file.suffix == ".py":
        ast.parse(data)
    elif file.suffix == ".json":
        read(file)
    elif file.suffix == ".jsonl":
        for line in content.splitlines():
            json.loads(line)
assert len(old) == 149 and sha(json.dumps(old, sort_keys=True).encode()) == "33a2a5f194d3b84b2a58d9764f8b18e69f802413a31728e574d706894548e169"
note = (root / status).read_bytes()
assert note.startswith("## 2026-12-28 整行".encode())
assert sha(note[note.index("## 2026-12-28 参数化 48 题".encode()):]) == "ee53ed604406e28af69450172aa7557a4e640f166d03fd0fa14ee9d7f0a2c06f"
test = read(panel / "block_selftest_summary.json")
families = set(test["families"])
assert test["status"] == "PASS" and len(families) == 6
assert not families.intersection({"B5_008", "B4_004"})
manifest = rows(panel / "block_manifest.csv")
assert len(manifest) == 24
results = read(live / "block18_results.json")
assert [results[k] for k in ("model_calls", "peak_concurrency", "Gemini", "retries")] == [18, 6, 0, 0]
scores = results["scores"]
ledger = [json.loads(line) for line in (live / "ledger.jsonl").read_text().splitlines()]
summary = rows(live / "block18_summary.csv")
slots = read(live / "freeze18.json")["slots"]
diffs = read(live / "nontarget_diffs.json")
for group in (slots, ledger, scores, summary):
    assert len(group) == len(diffs) == 18 and {s["slot_id"] for s in group} == set(diffs)
for s in scores:
    key = s["slot_id"]
    assert key == s["family"] + "_" + s["arm"]
    frozen, log, row = [next(x for x in g if x["slot_id"] == key) for g in (slots, ledger, summary)]
    assert frozen.items() <= log.items() and log["first_sha256"] == s["first_sha256"]
    assert all(str(s[k]) == v for k, v in row.items() if v)
    assert len(diffs[key]) == s["non_target_edited_cells"]
    assert s["all_blocks_repaired"] and s["strict_full_pass"] == (s["family"] != "B7_023")
for arm, hits, cells, blocks in [("A",6,6,6), ("B",0,42,6), ("C",0,84,12), ("H",0,0,0)]:
    tasks = [r for r in manifest if r["arm"].startswith(arm)]
    assert len(tasks) == 6 and {r["family"] for r in tasks} == families
    assert sum(int(r["H3_hits"]) for r in tasks) == hits
    assert sum(int(r["k"]) for r in tasks) == cells
    for r in tasks:
        checks = test["families"][r["family"]][r["arm"]]
        assert checks["untouched"]["passed"] == (arm == "H")
        if arm != "H":
            assert checks["eq"]["passed"] and not checks["hard"]["passed"] and not checks["collateral"]["passed"]
        if arm in "BC":
            assert not checks["partial"]["passed"]
    if arm != "H":
        group = [s for s in scores if s["arm"].startswith(arm)]
        assert len(group) == 6 and {s["family"] for s in group} == families
        assert sum(s["blocks_repaired_count"] for s in group) == blocks
        assert sum(s["cells_repaired_count"] for s in group) == cells
print("PASS files=171 unchanged=149 privacy_hits=0 forbidden_files=0 tasks=24 slots=18 blocks=24 cells=132 strict=15/18")
