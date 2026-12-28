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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v12.py', 'p12_mit8_3arm_live24/G017_exclusion_summary.json', 'p12_mit8_3arm_live24/candidate_audit_cards_v2.md', 'p12_mit8_3arm_live24/command_timeline.csv', 'p12_mit8_3arm_live24/grader_p12.py', 'p12_mit8_3arm_live24/grader_selftest.json', 'p12_mit8_3arm_live24/live24_report.md', 'p12_mit8_3arm_live24/live24_results.csv', 'p12_mit8_3arm_live24/live24_results.json', 'p12_mit8_3arm_live24/run_manifest.json', 'p12_mit8_3arm_live24/sandbox_probe_summary.json', 'p12_mit8_3arm_live24/source_audit.json', 'p12_mit8_3arm_live24/test_p12_live24.py']
manifest = root / "SHA256SUMS_v12"
lines = manifest.read_text().splitlines()
assert lines == [sha((root / n).read_bytes()) + "  " + n for n in expected]
new = {root / n for n in expected} | {manifest}
deny_secret = re.compile(r"(?i)(?:token|password|secret)[\x22' ]*[:=]\s*[\x22']?[a-z0-9_+./-]{12,}|msg_[0-9a-f]{10,}|/sna[p]/|/ru[n]/|/et[c]/")
extra = re.compile(r"(?i)\.(?:ra[w]|partia[l]|ppt[x])\b|\b[a-z]:/(?!/)|[\w.+-]+@[\w.-]+\.[a-z]{2,}")
old = {}
for file in sorted(root.rglob("*")):
    assert not file.is_symlink()
    if file.is_dir():
        continue
    name = file.relative_to(root).as_posix()
    data = file.read_bytes()
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file.name == "SHA256SUMS_v7" or file.name == "SHA256SUMS_v8" or file.name == "SHA256SUMS_v9" or file.name == "SHA256SUMS_v10" or file.name == "SHA256SUMS_v11" or file == manifest, name
    assert not data.startswith(b"PK") and b"\0" not in data
    content = data.decode()
    if file not in new and name != status:
        old[name] = sha(data)
    if name == "audit_stage2_v40_review.py":
        content = content.replace(pattern, "", 1)
    if name == "auto_clean_dynamic_grader/test_static.py":
        content = re.sub(r'(?m)^ *"\.[x]ls[xm]",$', "", content)
    if file in new:
        assert not re.search(r"(?i)privat[e]/|/pro[c]\b", content)
    for scanner in (deny, extra, deny_secret):
        hit = scanner.search(name + "\n" + content)
        assert not hit, (name, hit)
    if file.suffix == ".py":
        ast.parse(data)
    elif file.suffix == ".json":
        read(file)
    elif file.suffix == ".jsonl":
        for line in content.splitlines():
            json.loads(line)
assert len(old) == 272 and sha(json.dumps(old, sort_keys=True).encode()) == "af3ebf91dada768e03371c67e3d5c19f626713dcd72122d9ed2323731fb6e0c6"
assert sha((root / status).read_bytes().split(b"<!-- v12 end -->\n\n",1)[1]) == "ae3e57dcb2c3a1402788f95b036fafcff2dbcbbc0dc210f108f38b85f789286d"
from statistics import median
p = root / "p12_mit8_3arm_live24"
pool = rows(root / "p11_mit_delayed_omission_scan/scan_comparison.csv")
assert len(pool) == 208
assert [sum(int(x[k]) > 0 for x in pool) for k in
        "A_candidates B_structural A_preferred T_pass_with_checks pair_pass".split()] == [26,45,2,14,8]
families = set("B10_005 B4_028 E08 E09 G010 G020 B7_016 B9_024".split())
arms = ["L1_T_enabled","L2_TAB_disabled","L3_TAB_enabled"]
results = read(p / "live24_results.json")
assert len(results) == 24
assert rows(p / "live24_results.csv") == [
    {k: "" if v is None else str(v) for k,v in r.items()} for r in results]
m = read(p / "run_manifest.json")
assert m["max_workers"] == 9 and m["retries"] == m["gemini_calls"] == m["deepseek_calls"] == 0
assert sorted(m["order"]) == sorted([r["family"],r["arm"]] for r in results)
for file in ("sandbox_probe_summary.json","grader_selftest.json"):
    assert sha((p / file).read_bytes()) == m["frozen"][file]
probe = read(p / "sandbox_probe_summary.json")
assert probe["passed"] == len(probe["rows"]) == 24
def inputs(group):
    return {(r["family"],r["arm"],r["input_sha256"]) for r in group}
assert inputs(probe["rows"]) == inputs(results)
tests = read(p / "grader_selftest.json")
assert set(tests) == families
for cases in tests.values():
    assert {k:v["state"] for k,v in cases.items()} == dict(gold="repaired",T="unchanged",TAB="unchanged",hardcode="hardcoded_or_value",partial_miss_last="failed_edited",equiv="repaired",label_only_edit="unchanged")
    assert all(v["repaired"] == (k in ["gold","equiv"]) == all(v["scenarios"]) for k,v in cases.items())
for arm,calls,edits in zip(arms,[70,0,51],[517.5,640.5,620.5]):
    group = [r for r in results if r["arm"] == arm]
    assert {r["family"] for r in group} == families
    assert [r["family"] for r in group if not r["repaired"]] == ["B7_016"]
    assert sum(r["recalc_calls_ok"] for r in group) == calls
    assert median(r["outside_edits_total"] for r in group) == edits
assert not any(r["timeout"] or r["exit_code"] or r["strict_full_workbook"] or r["unauthorized_lo_attempts"] for r in results)
assert sum(not r["checks_restored"] for r in results) == 9
double = [r for r in results if r["arm"] != arms[0]]
assert len(double) == 16 and all(r["overt_dynamic"] for r in double)
assert sum(r["checks_restored"] for r in double) == 9
assert len(rows(p / "command_timeline.csv")) == sum(r["command_steps"] for r in results)
print("PASS unchanged=272 added=14 modified=1 deleted=0 privacy_hits=0 forbidden_files=0 probes=24 selftests=56 repaired=7/8,7/8,7/8 strict=0/24")
