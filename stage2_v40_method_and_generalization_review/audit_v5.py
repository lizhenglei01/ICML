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


from itertools import product
import runpy

status = "V40_LATEST_STATUS_FOR_GPT.md"
dial = root / "p4_difficulty_dial_autobench"
live = dial / "live_pilot18"
page = root / "p3_gpt_hard6_probe/plain_8card_blind_audit"
new = {Path(__file__).resolve(), page / "大表独立判断_大白话版.html", page / "test_plain_8card_html.py"}
for folder, count in [(dial, 11), (live, 8)]:
    sums = folder / "SHA256SUMS"
    new.add(sums)
    lines = sums.read_text().splitlines()
    assert len(lines) == count
    for line in lines:
        digest, name = line.split("  ")
        path = folder / name
        assert path.parent == folder and sha(path.read_bytes()) == digest
        new.add(path)
assert len(new) == 24
extra = re.compile(r"(?i)\.(?:ra[w]|partia[l])\b|\b[a-z]:/(?!/)|[\w.+-]+@[\w.-]+\.[a-z]{2,}")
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
assert len(old) == 125 and sha(json.dumps(old, sort_keys=True).encode()) == "e8f46d5de821c635f868ef49c6cb083fdd998b347beb60e4fc908ef81ba554f4"
assert (root / status).read_text().startswith("## 2026-12-28 参数化 48 题")
runpy.run_path(str(page / "test_plain_8card_html.py"))["test_page"]()

selected = read(dial / "dial_source_funnel.json")["selected"]
counts = {r["family"]: r["formulas"] for r in selected}
assert len(selected) == len(counts) == 8
for r in selected:
    assert r["source"] == "MIT" and not r["prior_matches"]
    assert not any(r[k] for k in ("common_drift", "raw_vs_default_diffs", "raw_vs_forced_diffs", "symmetric_recalc_diffs"))
levels = "D0_healthy D1_single M_samesheet_indep X_crosssheet_indep D2_multisheet D3_cascade_multi".split()
tasks = rows(dial / "dial_manifest.csv")
inputs = {(r["family"], r["dial_level"]): r["input_sha256"] for r in tasks}
assert len(tasks) == 48 and set(inputs) == set(product(counts, levels))
pairs = rows(dial / "pq_matching.csv")
assert len(pairs) == 8 and {r["family"] for r in pairs} == set(counts)
assert all(r["P_"+k] == r["Q_"+k] for r in pairs for k in ("operator", "length", "fanout"))
tests = read(dial / "dial_selftest_summary.json")
assert tests["model_calls"] == tests["cost"] == tests["network_calls"] == 0
assert len(tests["evidence"]) == 48 and tests["parameterized"]["cases"]
for k,v in dict(gold_both_modes=48, healthy_pass=8, broken_fail=40, partial_fail=72,
                constant_fail=40, damage_fail=40, equiv_pass=40).items():
    assert tests["tests"][k] == v

freeze = read(live / "freeze18.json")
results = read(live / "pilot18_results.json")
assert freeze["formula_counts"] == counts
top = sorted(counts, key=counts.get, reverse=True)[:3]
assert top == ["B4_004", "B5_006", "B5_008"]
assert results["model_calls"] == 18 and results["peak_concurrency"] == 6
assert results["Gemini"] == results["retries"] == 0
def index(records):
    indexed = {r["slot_id"]: r for r in records}
    assert len(records) == len(indexed) == 18
    return indexed

slots = index(freeze["slots"])
scores = index(results["scores"])
ledger = index([json.loads(line) for line in (live / "ledger.jsonl").read_text().splitlines()])
table = index(rows(live / "pilot18_summary.csv"))
arms = ["default", "pure_guard"]
for f, level, arm in product(top, [levels[i] for i in (0,3,5)], arms):
    key = "_".join((f, level, arm))
    s, log, row, slot = scores[key], ledger[key], table[key], slots[key]
    assert log["input_sha256"] == slot["input_sha256"] == inputs[f, level]
    assert log["prompt_sha256"] == slot["prompt_sha256"]
    assert log["model_calls"] == 1 and log["retries"] == log["Gemini"] == log["exit_code"] == 0
    assert log["first_sha256"] == row["first_sha256"] == s["first_sha256"]
    assert s["full_pass"] == (f == "B5_006") == (row["full_pass"] == "True")
    assert int(row["repaired_targets"]) == s["repaired_targets"] == s["k"] - int(f == "B4_004" and level == levels[3])
    assert s["k"] == {levels[0]:0, levels[3]:2, levels[5]:3}[level]
print("PASS unchanged=125 privacy_hits=0 forbidden_files=0 tasks=48 pairs=8 slots=18 repaired=28/30 strict=3/9+3/9 S8K2")
