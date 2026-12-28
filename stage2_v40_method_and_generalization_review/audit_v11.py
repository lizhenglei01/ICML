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
expected = ['V40_LATEST_STATUS_FOR_GPT.md', 'audit_v11.py', 'p11_gpt12_align_replay/align_replay_report.md', 'p11_gpt12_align_replay/align_replay_summary.json', 'p11_gpt12_align_replay/host.json', 'p11_gpt12_align_replay/probe.json', 'p11_gpt12_align_replay/replay_scores.csv', 'p11_gpt12_align_replay/replay_summary.json', 'p11_gpt12_align_replay/test_p11_align_replay.py', 'p11_mit_delayed_omission_scan/candidate_audit_cards.md', 'p11_mit_delayed_omission_scan/generalization_scan_report.md', 'p11_mit_delayed_omission_scan/residual_blocks_generalized.py', 'p11_mit_delayed_omission_scan/scan_comparison.csv', 'p11_mit_delayed_omission_scan/test_p11_scan.py', 'p11_mit_delayed_omission_scan/top_candidates.json']
manifest = root / "SHA256SUMS_v11"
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
    assert file.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".html", ".txt"} or file.name == "SHA256SUMS" or file.name == "SHA256SUMS_v7" or file.name == "SHA256SUMS_v8" or file.name == "SHA256SUMS_v9" or file.name == "SHA256SUMS_v10" or file == manifest, name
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
assert len(old) == 257 and sha(json.dumps(old, sort_keys=True).encode()) == "afe8c4fe12346b4960c1cb3287ae2d238c2b57ef378884a3df9c2ea9a9a93b58"
assert sha((root / status).read_bytes().split(b"<!-- v11 end -->\n\n",1)[1]) == "2dde322155c02461e307339c1467785ddaacd8a781e10c0c544bd028cbae4d89"
a = root / "p11_gpt12_align_replay"
b = root / "p11_mit_delayed_omission_scan"
s = read(a / "align_replay_summary.json")
assert s["all_equal"] and s["comparisons"] == 300 and s["submissions"] == 12
assert s["nonzero_deltas"] == s["max_abs_delta"] == s["model_calls"] == 0
assert s["host"] == read(a / "host.json")
assert read(a / "replay_summary.json")["all_equal"]
scores = rows(a / "replay_scores.csv")
assert len(scores) == 12 and sum(int(x["whole"]) for x in scores) == 2
assert all(x["matches_old_scores"] == x["matches_old_numbers"] == "1" for x in scores)
off, t, tab = read(a / "probe.json")
assert off["events"] == ["denied"] and off["exit_code"] == 1
assert [x["arm"] for x in (t,tab)] == ["T","TAB"]
assert all(x["agreement_out_of_20"] == 20 and x["exit_code"] == 0 for x in (t, tab))
pool = rows(b / "scan_comparison.csv")
assert len(pool) == len({r["family"] for r in pool}) == 208
keys = "A_candidates A_preferred B_structural T_pass T_pass_with_checks pair_pass".split()
assert [sum(int(r[k]) > 0 for r in pool) for k in keys] == [26,2,45,28,14,8]
top = read(b / "top_candidates.json")
assert len(top) == 8 and sum(r["formulas"] >= 2000 for r in top) == 5
assert {r["family"] for r in top} == {r["family"] for r in pool if int(r["pair_pass"])}
for r in top:
    h = r["heuristics"]
    assert r["drift"] == h["H1_hits"] == h["H2_hits"] == h["H3_tp"] == 0
print("PASS comparisons=300 pool=208 selected=8 unchanged=257 added=15 modified=1 deleted=0 privacy_hits=0 forbidden_files=0")
