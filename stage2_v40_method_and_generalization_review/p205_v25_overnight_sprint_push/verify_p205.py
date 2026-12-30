import ast
import csv
import hashlib
import json
import re
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")

ROOT = Path(__file__).resolve().parent

ALLOWED_SUFFIXES = {".md", ".json", ".csv", ".py", ".txt"}

BLOCKED = re.compile(
    r'/(?:home|media|mnt|tmp|root|Users|Volumes|usr|var|dev|etc|opt|proc)/'
    r'|\b[A-Z]:[\\/]|file[:]//|[\w.+-]+@[\w.-]+\.\w+'
    r'|ctx[_]|orca[_]session[_]id|dispatch[_]id|\btask[_]'
    r'|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
    r'|(?:api[_-]?key|password|secret|access[_-]?token)\s*[:=]|bearer\s+\S+'
    r'|(?:sk-|gh[pousr]_|github_pat_|AKIA)[a-z0-9_-]{12,}|BEGIN [A-Z ]*PRIVATE KEY'
    r"|\bl[z]l\b",
    re.I,
)

FORBIDDEN_LLM_IMPORTS = {
    "openai",
    "anthropic",
    "httpx",
    "requests",
    "google.genai",
    "google.generativeai",
    "urllib.request",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_truthy(val: str) -> bool:
    return str(val).strip().lower() in {"1", "true"}


def read_csv(rel: str) -> list[dict[str, str]]:
    with (ROOT / rel).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def check_no_llm_imports(tree: ast.AST, rel: str) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name
                assert mod not in FORBIDDEN_LLM_IMPORTS, f"Forbidden import {mod} in {rel}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module
            assert mod not in FORBIDDEN_LLM_IMPORTS and mod.split(".")[0] not in {
                "openai",
                "anthropic",
                "httpx",
                "requests",
            }, f"Forbidden from-import {mod} in {rel}"


# 1. File tree, symlink, suffix, privacy, AST, and SHA256SUMS verification
actual_sums: list[str] = []
all_files: set[str] = set()
for path in sorted(ROOT.rglob("*")):
    assert not path.is_symlink(), f"Symlink not allowed: {path}"
    if path.is_dir():
        continue
    rel = path.relative_to(ROOT).as_posix()
    all_files.add(rel)
    assert path.suffix in ALLOWED_SUFFIXES, f"Disallowed suffix: {rel}"
    data = path.read_bytes()
    text = data.decode("utf-8")
    hit = BLOCKED.search(rel + "\n" + text)
    assert not hit, f"Privacy hit in {rel}: {hit.group(0)!r}"
    if path.suffix == ".py":
        tree = ast.parse(text, filename=rel)
        if rel.startswith(("engines/", "csg_audit/")):
            check_no_llm_imports(tree, rel)
    if rel != "SHA256SUMS.txt":
        actual_sums.append(f"{digest(data)}  {rel}")

expected_sums = (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
assert len(actual_sums) == len(expected_sums) and actual_sums == expected_sums, "SHA256SUMS mismatch"

# 2. Required layout and P187 exclusion
expected_runs = {f"p{i}" for i in range(184, 205) if i != 187}
actual_runs = {p.name for p in (ROOT / "runs").iterdir() if p.is_dir()}
assert actual_runs == expected_runs, f"Run dirs mismatch: {actual_runs ^ expected_runs}"
assert not (ROOT / "runs" / "p187").exists()

required_core = [
    "README_v25.md",
    "overnight_master_summary_v25.md",
    "overnight_master_tables_v25.csv",
    "wild_bug_forensics.json",
    "SOURCE_HASHES.json",
    "SHA256SUMS.txt",
    "verify_p205.py",
    "engines/auto_stealth_3l_v3_1.py",
    "engines/auto_stealth_3l_v4.py",
    "engines/auto_stealth_3l_v4_1.py",
    "engines/auto_stealth_3l_v5_1.py",
    "csg_audit/minimal_diff_gate_v2.py",
    "csg_audit/minimal_diff_gate_v3.py",
    "csg_audit/CSG_AUDIT_V3_TASK.md",
]
for rel in required_core:
    assert rel in all_files, f"Missing required file: {rel}"

# 3. SOURCE_HASHES reversible hash verification
source_hashes = read_json("SOURCE_HASHES.json")
assert source_hashes["new_calls"] == 0
shebang_orig = "#!" + "/".join(["", "usr", "bin", "env python3"])
uno_orig = "/".join(["", "usr", "bin", "python3"])

expected_frozen_shas = {
    "engines/auto_stealth_3l_v4.py": "65862854a16040e75cdd39775ea0421589da2631a50b1ba5d60b73b836527fe1",
    "engines/auto_stealth_3l_v4_1.py": "83a1a7bd3d01305a8257ad7d36c572bb306637d775f69e1c0e511b273d1ddf8c",
    "engines/auto_stealth_3l_v5_1.py": "4adb824074c8047056628166f92f22696cf02ea153fb041e46b1cfa5927a6e45",
}

for rel, meta in source_hashes["files"].items():
    raw = (ROOT / rel).read_bytes()
    assert digest(raw) == meta["archive_sha256"], f"Archive hash mismatch for {rel}"
    if meta["replacements"]:
        reconstructed = raw.decode("utf-8")
        reconstructed = reconstructed.replace("# REVIEW_PYTHON_ENTRY", shebang_orig)
        reconstructed = reconstructed.replace("REVIEW_UNO_PYTHON", uno_orig)
        orig_sha = digest(reconstructed.encode("utf-8"))
        assert orig_sha == meta["original_sha256"], f"Reconstructed hash mismatch for {rel}"
    else:
        assert meta["archive_sha256"] == meta["original_sha256"], f"Unmodified hash mismatch for {rel}"
    if rel in expected_frozen_shas:
        assert meta["original_sha256"] == expected_frozen_shas[rel], f"Frozen hash mismatch for {rel}"

for rel, meta in source_hashes["sanitized_reports"].items():
    assert digest((ROOT / rel).read_bytes()) == meta["archive_sha256"], f"Report hash mismatch for {rel}"

# 4. Cross-table and cross-file numerical self-consistency checks
master_rows = read_csv("overnight_master_tables_v25.csv")
master_md = (ROOT / "overnight_master_summary_v25.md").read_text(encoding="utf-8")
readme_md = (ROOT / "README_v25.md").read_text(encoding="utf-8")

# 4a. P204 (11/11 submitted: Part A 6/6, Part B 5/5)
p204_slots = read_csv("runs/p204/p204_slots.csv")
p204_scores = read_json("runs/p204/scores.json")
assert len(p204_slots) == 11 and len(p204_scores) == 11
assert all(r["status"] == "submitted" for r in p204_slots)
p204_a = [r for r in p204_slots if r["part"] == "A"]
p204_b = [r for r in p204_slots if r["part"] == "B"]
assert len(p204_a) == 6 and len(p204_b) == 5
assert sum(int(r["target_4env_pass"]) for r in p204_a) == 2
assert sum(int(r["whole_book_ok"]) for r in p204_a) == 0
assert sum(int(r["outside_edit_cells"]) for r in p204_a) == 118
assert sum(int(r["inputs_clean"]) for r in p204_a) == 3
assert sum(int(r["target_edited_count"]) for r in p204_a) == 10
assert sum(int(r["h0_zero_edit_pass"]) for r in p204_b) == 2
assert sum(int(r["h0_functional_pass"]) for r in p204_b) == 4
assert sum(int(r["false_edit_cells"]) for r in p204_b) == 96
assert sum(1 for r in p204_b if is_truthy(r["target_touched"])) == 0

# 4b. P201 (9/9 submitted: V0 1/3, V1 3/3, V2 3/3)
p201_slots = read_csv("runs/p201/p201_slots.csv")
assert len(p201_slots) == 9 and all(r["status"] == "submitted" for r in p201_slots)
assert sum(int(r["target_4env_pass"]) for r in p201_slots) == 7
assert sum(int(r["whole_book_ok"]) for r in p201_slots) == 7
assert sum(int(r["outside_edit_cells"]) for r in p201_slots) == 0

# 4c. P195 (12/15 submitted; external 3 tasks 8/9)
p195_slots = read_csv("runs/p195/p195_slots.csv")
assert len(p195_slots) == 15
p195_sub = [r for r in p195_slots if r["status"] == "submitted"]
assert len(p195_sub) == 12
assert sum(int(r["target_4env_pass"]) for r in p195_sub) == 8
assert sum(int(r["whole_book_ok"]) for r in p195_sub) == 7
p195_ext_sub = [r for r in p195_sub if r["task"] in {"X003", "X006", "X046"}]
assert len(p195_ext_sub) == 8
assert sum(int(r["target_4env_pass"]) for r in p195_ext_sub) == 6
assert sum(int(r["whole_book_ok"]) for r in p195_ext_sub) == 5
assert sum(int(r["outside_edit_cells"]) for r in p195_ext_sub) == 6

# Verify combined External-80 5/5 row in master CSV matches P195 ext + P204 Part A
ext5_rows = [r for r in master_rows if r["table"] == "2c · External-80 合并汇总" and r["题池"] == "External-80 全部 5 题合并"]
assert len(ext5_rows) == 1
ext5 = ext5_rows[0]
assert ext5["交件 / 冻结"] == f"{len(p195_ext_sub) + len(p204_a)}/15" == "14/15"
assert ext5["目标通过"] == str(6 + 2) == "8"
assert ext5["整本通过"] == str(5 + 0) == "5"
assert ext5["组外编辑格"] == str(6 + 118) == "124"
assert ext5["V0"] == "1/1/5" and ext5["V1"] == "4/3/5" and ext5["V2"] == "3/1/4"

# 4d. P196 (10/10 submitted: V0 3/5 target, 1/5 whole, 70 outside; H0 2/5 zero, 4/5 func, 110 false_edit)
p196_slots = read_csv("runs/p196/p196_slots.csv")
assert len(p196_slots) == 10 and all(r["status"] == "submitted" for r in p196_slots)
p196_v0 = [r for r in p196_slots if r["slot"].endswith("_V0_Hidden")]
p196_h0 = [r for r in p196_slots if r["slot"].endswith("_H0_Healthy")]
assert len(p196_v0) == 5 and len(p196_h0) == 5
assert sum(int(r["target_4env_pass"]) for r in p196_v0) == 3
assert sum(int(r["whole_book_ok"]) for r in p196_v0) == 1
assert sum(int(r["outside_edit_cells"]) for r in p196_v0) == 70
assert sum(int(r["h0_zero_edit_pass"]) for r in p196_h0) == 2
assert sum(int(r["h0_functional_pass"]) for r in p196_h0) == 4
assert sum(int(r["false_edit_cells"]) for r in p196_h0) == 110
assert sum(1 for r in p196_h0 if is_truthy(r["target_touched"])) == 1

# Verify Table 4d totals match P204 Part B vs P196 H0
h0_cmp_rows = [r for r in master_rows if r["table"] == "4d · 100% 同模型 H0 并列对照" and r["家族"] == "合计"]
assert len(h0_cmp_rows) == 1
h0_cmp = h0_cmp_rows[0]
assert h0_cmp["Blind 零改"] == "2/5" and h0_cmp["v3 零改"] == "2/5"
assert h0_cmp["Blind 功能"] == "4/5" and h0_cmp["v3 功能"] == "4/5"
assert h0_cmp["Blind 误改格"] == "96" and h0_cmp["v3 误改格"] == "110"
assert h0_cmp["Blind 触碰目标"] == "0/5" and h0_cmp["v3 触碰目标"] == "1/5"
assert h0_cmp["坐标重合数"] == "6"

# 4e. P200 (External 5/43 & SB2V 0/18) and P198
p200_cmp = read_json("runs/p200/comparison.json")
p200_qp = read_json("runs/p200/qualified_packages.json")
v51_ext = [x for x in p200_cmp if x["pool"] == "external" and x["version"] == "v51"][0]
v51_sb2v = [x for x in p200_cmp if x["pool"] == "sb2v" and x["version"] == "v51"][0]
assert (v51_ext["eligible"], v51_ext["auto_books"], v51_ext["kept_books"], v51_ext["single"], v51_ext["joint"], v51_ext["accepted"]) == (43, 5, 5, 6, 0, 5)
assert (v51_sb2v["eligible"], v51_sb2v["auto_books"], v51_sb2v["kept_books"], v51_sb2v["single"], v51_sb2v["joint"], v51_sb2v["accepted"]) == (18, 0, 0, 0, 0, 0)
assert len(p200_qp["accepted"]) == 5 and len(p200_qp["excluded"]) == 1

t1_p200_ext = [r for r in master_rows if r["table"] == "1 · 自动出题" and r["来源"] == "P200" and r["池"] == "External-80"][0]
t1_p200_sb2v = [r for r in master_rows if r["table"] == "1 · 自动出题" and r["来源"] == "P200" and r["池"] == "SB2V-111"][0]
assert t1_p200_ext["适用保留簿"] == "5/43" and t1_p200_ext["包精度"] == "5/6"
assert t1_p200_sb2v["适用保留簿"] == "0/18" and t1_p200_sb2v["全池保留簿"] == "0/111"

# 4f. Other live runs exact slot/submitted counts
for rel, total, sub in [
    ("runs/p185/p185_slots.csv", 9, 9),
    ("runs/p188/p188_slots.csv", 10, 10),
    ("runs/p189/p189_slots.csv", 12, 12),
    ("runs/p190/p190_slots.csv", 6, 6),
    ("runs/p192/p192_slots.csv", 11, 4),
    ("runs/p194/p194_slots.csv", 15, 0),
    ("runs/p197/p197_slots.csv", 15, 4),
    ("runs/p202/p202_slots.csv", 9, 0),
]:
    rows = read_csv(rel)
    assert len(rows) == total, f"Row count mismatch in {rel}"
    assert sum(1 for r in rows if r["status"] == "submitted") == sub, f"Submitted mismatch in {rel}"

# 4g. Wild bug forensics & summary cross-check
wbf = read_json("wild_bug_forensics.json")
assert wbf["new_calls"] == 0 and set(wbf["books"]) == {"V01", "B5_027", "E17"}
assert "External-80 全部 5 题合并|1/1/5|4/3/5|3/1/4|14/15|8|5|124|11|46|" in master_md
assert "|合计|2/5|2/5|4/5|4/5|96|110|0/5|1/5|0|0|2/5|2/5|6|" in master_md
assert "5/43" in readme_md and "0/18" in readme_md and "14/15" in readme_md and "2/5" in readme_md

# 5. Residual process check (read-only proc scan)
proc = Path("/") / "proc"
assert (proc / "self" / "cmdline").exists()
watched_scripts = {
    b"auto_stealth_3l_v3_1.py",
    b"auto_stealth_3l_v4.py",
    b"auto_stealth_3l_v4_1.py",
    b"auto_stealth_3l_v5_1.py",
    b"minimal_diff_gate.py",
    b"minimal_diff_gate_v2.py",
    b"minimal_diff_gate_v3.py",
}
for cmd_path in proc.glob("[0-9]*/cmdline"):
    try:
        args = cmd_path.read_bytes().split(b"\0")
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
    assert not any(arg.split(b"/")[-1] in watched_scripts for arg in args), f"Residual script process: {cmd_path}"
    if args and args[0].split(b"/")[-1] in (b"soffice.bin", b"libreoffice", b"oosplash", b"soffice"):
        assert not any(
            token in arg
            for arg in args
            for token in (b"stealth-lo-", b"p204-", b"p205-")
        ), f"Residual Calc profile: {cmd_path}"

print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")
