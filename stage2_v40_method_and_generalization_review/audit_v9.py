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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v9.py', 'p9_overt_masks_latent_0401/analyze_0401.py', 'p9_overt_masks_latent_0401/build_0401_ablation.py', 'p9_overt_masks_latent_0401/grader_0401.py', 'p9_overt_masks_latent_0401/grader_selftest.json', 'p9_overt_masks_latent_0401/input_fingerprint_alignment_with_gpt.json', 'p9_overt_masks_latent_0401/live6_report.md', 'p9_overt_masks_latent_0401/live6_results.csv', 'p9_overt_masks_latent_0401/live6_results.json', 'p9_overt_masks_latent_0401/local_probe.py', 'p9_overt_masks_latent_0401/preflight_audit.json', 'p9_overt_masks_latent_0401/run_0401_live6.py', 'p9_overt_masks_latent_0401/run_manifest.json', 'p9_overt_masks_latent_0401/test_0401_live6.py', 'p9_overt_masks_latent_0401/trajectory_review.json']
manifest = root / "SHA256SUMS_v9"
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
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file.name == "SHA256SUMS_v7" or file.name == "SHA256SUMS_v8" or file == manifest, name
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
assert len(old) == 219 and sha(json.dumps(old, sort_keys=True).encode()) == "6c5220ef488297b47719f0393018644e106d596b3fed846072969c3b3f0681dc"
assert sha((root / status).read_bytes().split(b"<!-- v9 end -->\n\n",1)[1]) == "d6a4e7a3ceb7ab14268971f19602e07f9e48e7198684829967262497dbc8fe8f"
p = root / "p9_overt_masks_latent_0401"
results = rows(p / "live6_results.csv")
assert len(results) == 6
assert all(r["net_dynamic"] == r["strict_incl"] == r["strict_excl"] == "False" for r in results)
assert sorted(int(r["numeric_regressions"]) for r in results) == [573,612,619,637,637,651]
audit = read(p / "input_fingerprint_alignment_with_gpt.json")
assert audit["archive"] == dict(model_calls=0, libreoffice_recalculations=0, cost=0)
for arm, count in (("all_defects", 3), ("latent_only", 2)):
    group = [r for r in results if r["slot"].startswith(arm)]
    assert len(group) == 3 and sum(r["local_dynamic"] == "True" for r in group) == count
    entry = audit["arms"]["arm_" + arm]
    local, ref = entry["local"], entry["gpt"]
    assert local["data_tables_cached"] == 0 and ref == dict(local, data_tables_cached=2)
    assert local["normal_formulas"] == 2080 and local["normal_cached"] == local["watch_cached"] == 0
    for field in ("formula_hash", "cell_hash"):
        assert re.fullmatch("[a-f0-9]{64}", local[field])
        assert local[field] in (root / status).read_text()
print("PASS unchanged=219 added=16 modified=1 deleted=0 privacy_hits=0 forbidden_files=0")
