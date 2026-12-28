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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v8.py', 'p8_latent_exposure_dial/audit.py', 'p8_latent_exposure_dial/blind_prompt.txt', 'p8_latent_exposure_dial/defs.py', 'p8_latent_exposure_dial/engine.py', 'p8_latent_exposure_dial/freeze.py', 'p8_latent_exposure_dial/latent_dial_fairness_audit.md', 'p8_latent_exposure_dial/latent_dial_generator.py', 'p8_latent_exposure_dial/latent_dial_grader.py', 'p8_latent_exposure_dial/latent_dial_report.md', 'p8_latent_exposure_dial/latent_dial_selftest.json', 'p8_latent_exposure_dial/live_astra24/live24_report.md', 'p8_latent_exposure_dial/live_astra24/live24_results.csv', 'p8_latent_exposure_dial/live_astra24/live24_results.json', 'p8_latent_exposure_dial/live_astra24/review.json', 'p8_latent_exposure_dial/live_astra24/run_manifest.json', 'p8_latent_exposure_dial/live_astra24/run_p8_live24.py', 'p8_latent_exposure_dial/live_astra24/summarize.py', 'p8_latent_exposure_dial/live_astra24/test_live24.py', 'p8_latent_exposure_dial/manifest.json', 'p8_latent_exposure_dial/screen_p8_assets.py', 'p8_latent_exposure_dial/screening_ledger.csv', 'p8_latent_exposure_dial/test_p8_latent_dial.py']
manifest = root / "SHA256SUMS_v8"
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
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file.name == "SHA256SUMS_v7" or file == manifest, name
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
assert len(old) == 195 and sha(json.dumps(old, sort_keys=True).encode()) == "581ece2decbd4c1199de876683edb4d3c0c10dfc95c5b305e0c14c3fc0e918cc"
assert sha((root / status).read_bytes().split(b"<!-- v8 end -->\n\n",1)[1]) == "6228b1935ba97a14537d974b6dd50ddb4e6ab167ff2cf86ed407f100bd7393e6"
results = rows(root / "p8_latent_exposure_dial/live_astra24/live24_results.csv")
assert len(results) == len({r["task_id"] for r in results}) == 24
assert all(r["target_dynamic_pass"] == r["text_and_inputs_preserved"] == r["first_submission_locked"] == "True" for r in results)
assert all(r["timeout_seconds"] == "900" and r["timeout"] == "False" and r["retries"] == r["gemini_calls"] == "0" for r in results)
failed = [r for r in results if r["strict_workbook_pass"] == "False"]
assert len(failed) == 4 and all(r["source"] == "SB01" for r in failed)
from collections import Counter
assert Counter(r["group"] for r in results) == {"overt": 6, "latent": 8, "healthy": 10}
assert sum(r["byte_unchanged"] == "True" for r in results if r["group"] == "healthy") == 8
print("PASS unchanged=195 added=24 modified=1 deleted=0 privacy_hits=0 forbidden_files=0")
