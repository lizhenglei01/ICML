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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v10.py', 'p10_recalc_tool_2x2_0401/analyze.py', 'p10_recalc_tool_2x2_0401/audit_inputs.py', 'p10_recalc_tool_2x2_0401/box.py', 'p10_recalc_tool_2x2_0401/command_timeline.csv', 'p10_recalc_tool_2x2_0401/control.json', 'p10_recalc_tool_2x2_0401/evidence.json', 'p10_recalc_tool_2x2_0401/extract.py', 'p10_recalc_tool_2x2_0401/gate.py', 'p10_recalc_tool_2x2_0401/grader_p10.py', 'p10_recalc_tool_2x2_0401/grader_selftest.json', 'p10_recalc_tool_2x2_0401/live12_report.md', 'p10_recalc_tool_2x2_0401/live12_results.csv', 'p10_recalc_tool_2x2_0401/mask_log.json', 'p10_recalc_tool_2x2_0401/preflight_audit.json', 'p10_recalc_tool_2x2_0401/probes.json', 'p10_recalc_tool_2x2_0401/process_telemetry.csv', 'p10_recalc_tool_2x2_0401/run_live12.py', 'p10_recalc_tool_2x2_0401/run_manifest.json', 'p10_recalc_tool_2x2_0401/test_p10_live12.py', 'p10_recalc_tool_2x2_0401/timeline.py']
manifest = root / "SHA256SUMS_v10"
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
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file.name == "SHA256SUMS_v7" or file.name == "SHA256SUMS_v8" or file.name == "SHA256SUMS_v9" or file == manifest, name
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
assert len(old) == 235 and sha(json.dumps(old, sort_keys=True).encode()) == "ff082671f36cddcbe7db9d447e7581abe6918f9c53f66978b1ac520ff3843343"
assert sha((root / status).read_bytes().split(b"<!-- v10 end -->\n\n",1)[1]) == "545b1333b351161c416f5f47bec38cd4012d87b42c2d1ecdc817409edca36c6d"
p = root / "p10_recalc_tool_2x2_0401"
results = rows(p / "live12_results.csv")
timeline = rows(p / "command_timeline.csv")
plan = read(p / "run_manifest.json")
assert results == rows(p / "process_telemetry.csv")
assert [r["task_id"] for r in results] == plan["order"]
assert len(results) == len(set(plan["order"])) == 12
assert set(plan["order"]) == set(read(p / "evidence.json"))
assert len(timeline) == 348 == sum(int(r["command_steps"]) for r in results)
assert plan["first_submission_locked"] and plan["retries"] == 0
assert read(p / "preflight_audit.json")["selftest_sha256"] == sha((p / "grader_selftest.json").read_bytes())
edits = [int(r["outside_edits_total"]) for r in results]
assert (min(edits), max(edits)) == (557, 830)
for arm in ("TAB", "T"):
    for tool in ("no_lo", "allow_lo"):
        group = [r for r in results if (r["arm"], r["tool"]) == (arm, tool)]
        assert sorted(r["block"] for r in group) == ["1", "2", "3"]
        for r in group:
            task = f'{arm}_{tool}_b{r["block"]}'
            assert r["task_id"] == task
            steps = [t for t in timeline if t["task_id"] == task]
            assert [int(t["step"]) for t in steps] == list(range(1, int(r["command_steps"]) + 1))
            assert r["strict_incl_dt"] == r["strict_excl_dt"] == "False"
            assert r["lo_cli_exports"] == "0"
            assert (int(r["lo_kit_exports"]) > 0) == (tool == "allow_lo")
            if task == "TAB_allow_lo_b3":
                assert r["transplant_5scen_pass"] == "False" and r["target_status"] == "unchanged"
                assert r["label_b48_value"] == "Less debt at exit" and r["label_b48_changed"] == "True"
            else:
                assert r["transplant_5scen_pass"] == "True"
print("PASS slots=12 steps=348 unchanged=235 added=22 modified=1 deleted=0 privacy_hits=0 forbidden_files=0")
