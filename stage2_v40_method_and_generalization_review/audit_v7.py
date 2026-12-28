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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v7.py', 'p6_policy_2x2_status/policy_2x2_report.md', 'p6_policy_2x2_status/policy_2x2_selftest_summary.json', 'p7_mega3_omission_live/grader_selftest.json', 'p7_mega3_omission_live/mega3_grader.py', 'p7_mega3_omission_live/mega3_live_report.md', 'p7_mega3_omission_live/mega3_preflight.py', 'p7_mega3_omission_live/mega3_results.csv', 'p7_mega3_omission_live/mega3_results.json', 'p7_mega3_omission_live/preflight_audit.json', 'p7_mega3_omission_live/run_manifest.json', 'p7_mega3_omission_live/run_mega3_live.py', 'p7_mega3_omission_live/test_mega3_live.py', 'p7_real_failure_anatomy/anatomy_analyzer.py', 'p7_real_failure_anatomy/anatomy_report.md', 'p7_real_failure_anatomy/blocks.py', 'p7_real_failure_anatomy/history.py', 'p7_real_failure_anatomy/mechanism_dial_blueprint.md', 'p7_real_failure_anatomy/mega_mit_candidates.csv', 'p7_real_failure_anatomy/mega_mit_screening.json', 'p7_real_failure_anatomy/real_failure_anatomy.csv', 'p7_real_failure_anatomy/real_failure_anatomy.json', 'p7_real_failure_anatomy/screen_mega_mit.py', 'p7_real_failure_anatomy/test_p7_anatomy.py']
manifest = root / "SHA256SUMS_v7"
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
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file == manifest, name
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
assert len(old) == 170 and sha(json.dumps(old, sort_keys=True).encode()) == "3e58e17b15090a079807a15ac43d73e9bb258dc96a5d26ee5c65011406b5f80b"
assert sha((root / status).read_bytes().split(b"<!-- v7 end -->\n\n",1)[1]) == "ff59034fb1c120686bb0b0188d3ec3e9f88e11740c50a471f0a90b7c47b59eae"
print("PASS unchanged=170 added=25 modified=1 deleted=0 privacy_hits=0 forbidden_files=0")
