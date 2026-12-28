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
from collections import Counter

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

manifest = "V3_SHA256.json"
status = "V40_LATEST_STATUS_FOR_GPT.md"
base = read(root / manifest)
base[manifest] = "5cb8f5fc8044d68450bdb5f47581bc89846f64268d73a121b5e09bb2e745f3fb"
assert len(base) == 99
probe = root / "p3_gpt_hard6_probe"
f, h, g = (probe / n for n in (
    "hard2_healthy_forensics", "hard10_healthy_control", "hard10_conservative_guard"))
expected = set(base) | {"audit_v4.py"}
for folder in (f, h, g):
    sums = folder / "SHA256SUMS"
    expected.add(str(sums.relative_to(root)))
    for line in sums.read_text().splitlines():
        digest, name = line.split("  ")
        assert Path(name).name == name and name not in (".", "..")
        file = folder / name
        assert sha(file.read_bytes()) == digest, name
        expected.add(str(file.relative_to(root)))

extra = re.compile(r"(?i)\.(?:ra[w]|partia[l])\b|\b[a-z]:/(?!/)|[\w.+-]+@[\w.-]+\.[a-z]{2,}")
seen = set()
for file in root.rglob("*"):
    assert not file.is_symlink()
    if file.is_dir():
        continue
    name = file.relative_to(root).as_posix()
    seen.add(name)
    data = file.read_bytes()
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl"} or file.name in {
        "SHA256SUMS", "conservative_guard_prompt.txt"}, name
    assert not data.startswith(b"PK") and b"\0" not in data
    content = data.decode()
    if name in base and name != status:
        assert sha(data) == base[name], name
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
        list(map(json.loads, data.splitlines()))
assert seen == expected, seen ^ expected

# Pin the exact reviewed prose, including all numeric claims checked below.
update, old = (root / status).read_bytes().split("## v3 历史快照（以下为当时状态）\n\n".encode(), 1)
assert sha(old) == base[status]
assert sha(update) == "2e51c3864e65c4a86d44bfbde6fc1ce84414499163d507e17e3dedda0ba66cd2"
summary = read(f / "isolated_recalc_summary.json")
assert summary["model_calls"] == summary["network_calls"] == 0
assert summary["human_audit_status"] == "pending" and summary["public_release"] == "hold"
books = summary["books"]
clusters = rows(f / "healthy2_clusters.csv")
by_id = {c["id"]: c for c in clusters}
assert len(clusters) == len(by_id) == 146
assert sum(int(c["size"]) for c in clusters) == 1377
assert Counter(c["category"] for c in clusters) == dict(A=1, B=54, C=59, E=32)
assert by_id["04-59"]["category"] == "A"
for key, size in (("04_01", 80), ("01_01", 66)):
    items = books[key]["clusters"]
    assert len(items) == size
    assert {c["id"] for c in items} == {i for i in by_id if i.startswith(key[:2]+"-")}
    for item in items:
        assert all(str(v) == by_id[item["id"]][k] for k,v in item.items())
c = by_id["01-52"]
assert c["size"] == "1" and "4533" in c["gold"] and "4532.913" in c["support"]
assert int(c["count"]) == 776 and books["01_01"]["full"]["count"] == 1030
assert round(100*776/1030, 1) == 75.3

healthy = read(h / "healthy10_results.json")
guard = read(g / "guard10_results.json")
pre = read(h / "healthy10_preflight.json")
freeze = read(g / "freeze.json")
assert all(x["lo"].startswith("LibreOffice 7.3.7.2") for x in (pre, freeze))
ids = set(pre["slots"])
assert len(ids) == 10 and ids == set(freeze["slots"])
for folder, result, peak in ((h, healthy, "peak"), (g, guard, "concurrency")):
    ledger = list(map(json.loads, (folder / "ledger.jsonl").read_bytes().splitlines()))
    assert len(ledger) == result["model_calls"] == 10 and result[peak] == 5
    assert {r["task"] for r in ledger} == ids == set(result["tasks"])
    for r in ledger:
        assert r["model_calls"] == 1 and r["model"].endswith("astra") and r["reasoning_effort"] == "high"
        assert r["Gemini"] == r["retries"] == result["Gemini"] == result["retries"] == 0
        assert result["public_release"] == "hold"
        assert r["model_identity"] == result["model_identity"] == "unverified"
        if folder == g:
            assert r["guard_sha256"] == freeze["slots"][r["task"]]["guard_sha256"]
            prompt = (g / "conservative_guard_prompt.txt").read_bytes()
            assert sha(prompt.replace(b"<WORKBOOK>", b"." + b"xlsx")) == r["guard_sha256"]
hr = rows(h / "healthy10_summary.csv")
gr = rows(g / "guard10_summary.csv")
assert len(hr) == len(gr) == 10 and {r["id"] for r in hr} == ids == {r["id"] for r in gr}
def totals(records, keys):
    return [sum(int(r[k]) for r in records) for k in keys.split()]

assert totals(hr, "formula constant clusters numeric") == [9171, 1357, 3571, 6846]
for r in hr:
    t = healthy["tasks"][r["id"]]
    assert not t["byte_identical"] and t["edited"] > 0 and r["byte_identical"] == "False"
    assert not t["raw"]["official_pass"] and not t["symmetric"]["official_pass"]
    assert r["official_official_pass"] == r["symmetric_official_pass"] == "False"
    assert all(int(r[k]) == t[k] for k in ("formula", "constant", "numeric"))
    assert int(r["clusters"]) == len(t["groups"])
assert "13 格" in healthy["tasks"]["05_01"]["summary"]
failed = {i for i,t in pre["slots"].items() if not t["raw_gold_baseline"]["official_pass"]}
assert failed == {"05_01","09_01","07_02","10_01"} and len(ids-failed) == 6
assert all(t["baseline"]["official_pass"] and t["baseline"]["regression"] == 0 for t in pre["slots"].values())
for r in gr:
    assert all(str(guard["tasks"][r["id"]]["summary"][k]) == v for k,v in r.items())
assert sum(r["baseline_pass"] == "True" for r in gr) == 1
assert sum(r["official_pass"] == "True" for r in gr) == guard["passes"] == 6
assert set(guard["forced_recalculation"]) == ids
assert sum(t["official_pass"] for t in guard["forced_recalculation"].values()) == guard["forced_passes"] == 5
a,b,c,d = totals(gr, "baseline_regression regression baseline_other_formula_edits other_formula_edits")
assert [a,b,c,d] == [814,228,1290,131]
assert [round(100*(1-y/x),1) for x,y in ((a,b),(c,d))] == [72.0,89.8]
special = guard["tasks"]["06_01"]["special"]
for col in "KLMNOPQRS":
    item = special["Supporting Schedules!" + col + "44"]
    gold, _, output = item["values"]
    assert item["unchanged"] and output and round(output-gold,2) == 706.40
print("PASS", len(seen), "files, 98 unchanged, privacy_hits=0 forbidden_files=0")
