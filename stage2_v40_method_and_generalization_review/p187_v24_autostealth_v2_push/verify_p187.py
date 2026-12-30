import ast, hashlib, json, re
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
root = Path(__file__).resolve().parent
source = root / "p182_autostealth_v2_holdout25"

blocked = re.compile(
    r'/(?:home|media|mnt|tmp|root|Users|Volumes|usr|var|dev|etc|opt|proc)/'
    r'|\b[A-Z]:[\\/]|file[:]//|[\w.+-]+@[\w.-]+\.\w+'
    r'|ctx[_]|orca[_]session[_]id|dispatch[_]id|task_[0-9a-f]{12}'
    r'|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}'
    r'|(?:api[_-]?key|password|secret|access[_-]?token)\s*[:=]|bearer\s+\S+'
    r'|(?:sk-|gh[pousr]_|github_pat_|AKIA)[a-z0-9_-]{12,}|BEGIN [A-Z ]*PRIVATE KEY'
    r"|\bl[z]l\b", re.I)

def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((source / (name + ".json")).read_text())


actual = []
for path in sorted(root.rglob("*")):
    assert not path.is_symlink()
    if path.is_dir():
        assert path == source
        continue
    name = path.relative_to(root).as_posix()
    assert path.suffix in {".md", ".json", ".py", ".txt"}
    data = path.read_bytes()
    text = data.decode()
    assert not blocked.search(name + "\n" + text), name
    if path.suffix == ".py":
        ast.parse(text)
    if name != "SHA256SUMS.txt":
        actual.append(f"{digest(data)}  {name}")
assert len(actual) == 13 and actual == (root / "SHA256SUMS.txt").read_text().splitlines()
lock = read("precommit")
results = read("p182_results")
review = read("qualified_packages")
assert results["precommit"] == lock and results["new_calls"] == review["new_calls"] == 0
engine = "auto_stealth_3l_v2.py"
original = (source / engine).read_text().replace("# REVIEW_PYTHON_ENTRY", "#!" + "/".join(["", "usr", "bin", "env python3"]))
original = original.replace("REVIEW_UNO_PYTHON", "/".join(["", "usr", "bin", "python3"]))
assert digest(original.encode()) == lock[engine] == "6e0f51ce3ecccf8ac7d56f677add319a54d82a10788db09ce2474765f2dfb2ff"
assert digest((source / "run_p182_eval.py").read_bytes()) == lock["run_p182_eval.py"]
seen = set()
for key, manifest, counts, kept, rejected in [
    ("regression_6", "regression_manifest", (6,6,34,6,27,6,23,4,9), 9, {}),
    ("dev_25_recheck", "holdout_25_manifest", (25,17,104,15,69,5,9,3,4), 1, {"B7_016":2,"B4_001":1}),
    ("holdout_25_v2", "holdout_25_v2_manifest", (25,22,425,21,298,9,31,3,6), 2, {"G017":4}),
]:
    result, quality = results[key], review[key]
    rows = result["cases"]
    assert read(manifest) == {"inputs":[{"id":r["id"], "sha256":r["sha256"]} for r in rows]}
    assert Counter(r["status"] for r in rows) == result["by_workbook"]
    assert sum((Counter(r["reasons"]) for r in rows), Counter()) == result["by_block"]
    for r in rows:
        assert re.fullmatch("[0-9a-f]{64}", r["sha256"]) and r["sha256"] not in seen
        seen.add(r["sha256"])
        assert r["id"] not in original
    assert len(rows) == result["workbooks"] == counts[0]
    for i, field in enumerate(("blocks","series","passed","solved")):
        assert sum(r[field] > 0 for r in rows) == result[field+"_workbooks"] == counts[1+2*i]
        assert sum(r[field] for r in rows) == result[field] == counts[2+2*i]
    if key == "holdout_25_v2":
        solving = [r for r in rows if r["passed"] and r["status"] != "privacy_reject"]
        assert len(solving) == 8 and sum(r["passed"] for r in solving) == 25
    good, bad = quality["accepted"], quality["excluded"]
    assert len(good) == quality["accepted_packages"] == kept
    assert Counter(x["id"] for x in bad) == rejected and all(x["evidence"] for x in bad)
    if rejected:
        assert {x["id"] for x in good} == ({"G016","B5_014"} if kept == 2 else {"B9_076"})
    def index(items):
        return {(p["path"],p["id"],tuple(p["target"])) for p in items}
    assert len(index(good+bad)) == len(result["packages"]) == counts[-1]
    assert index(good+bad) == index(result["packages"])
    for package in result["packages"]:
        probes = package["probes"]
        assert set(probes) == {"V0_Hidden","V1_Math","V2_Symptom","V3_Stress"}
        assert all(p["equivalent"] for p in probes.values())
        assert not probes["V3_Stress"]["overfit_matches"]
        assert probes["V0_Hidden"]["grid_F"] == probes["V0_Hidden"]["grid_G"]
assert len(seen) == 56
proc = Path("/") / "proc"
assert (proc / "self" / "cmdline").exists()
for path in proc.glob("[0-9]*/cmdline"):
    try:
        args = path.read_bytes().split(b"\0")
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue
    assert not any(arg.split(b"/")[-1] in (engine.encode(), b"run_p182_eval.py") for arg in args)
    if args[0].split(b"/")[-1] in (b"soffice.bin", b"libreoffice", b"oosplash", b"soffice"):
        if not any(b"stealth-lo-second-" in arg for arg in args):
            continue
        # V3 shares the profile prefix. Ignore only a positively identified live V3 ancestor.
        current = path.parent
        try:
            for _ in range(12):
                parent = (current / "stat").read_text().rsplit(")", 1)[1].split()[1]
                if parent in {"0", "1"}:
                    raise AssertionError("orphan Calc profile")
                current = proc / parent
                argv = (current / "cmdline").read_bytes().split(b"\0")
                if any(a.split(b"/")[-1] == b"auto_stealth_3l_v3.py" for a in argv):
                    break
            else:
                raise AssertionError("unattributed Calc profile")
        except (FileNotFoundError, ProcessLookupError):
            assert not path.exists() or not path.read_bytes()
print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")
