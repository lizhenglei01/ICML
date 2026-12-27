"""Audit the original snapshot separately, then validate all added files."""

import ast, hashlib, json, re, runpy, shutil, tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
P = Path(__file__).resolve().parent
manifest = "MANIFEST_SHA256.json"
base = set(json.loads((P / manifest).read_bytes())) | {manifest}
assert len(base) == 45
audit = "audit_stage2_v40_review.py"
with tempfile.TemporaryDirectory() as t:
    for name in base:
        dst = Path(t) / name
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(P / name, dst)
    runpy.run_path(str(Path(t) / audit), run_name="__main__")
pattern = next(
    n.value
    for n in ast.walk(ast.parse((P / audit).read_bytes()))
    if isinstance(n, ast.Constant)
    and isinstance(n.value, str)
    and n.value.startswith("(?i)")
)
deny = re.compile(pattern + r"|\.doc[x]\b|\.zi[p]\b|(?:^|/)private/|/wor[k]/|eyJ[\w-]{24,}\.")
files = {}
for f in P.rglob("*"):
    name = f.relative_to(P).as_posix()
    assert not f.is_symlink()
    if f.is_dir() or name in base:
        continue
    data = f.read_bytes()
    assert (
        (
            f.suffix in {".json", ".jsonl", ".csv", ".md", ".py"}
            or f.name == "SHA256SUMS"
        )
        and not data.startswith(b"PK")
        and b"\0" not in data
    )
    for i, line in enumerate([name] + data.decode().splitlines()):
        assert not deny.search(line), (name, i, deny.search(line))
    if f.suffix == ".py":
        ast.parse(data)
    if f.suffix == ".json":
        json.loads(data)
    if f.suffix == ".jsonl":
        list(map(json.loads, data.splitlines()))
    if name != "LATEST_SHA256.json":
        files[name] = hashlib.sha256(data).hexdigest()
assert files == json.loads((P / "LATEST_SHA256.json").read_bytes())
tests = [n for n in files if Path(n).match("test_*.py")]
assert len(tests) == 4
for n in sorted(tests):
    runpy.run_path(str(P / n), run_name="__main__")
print("PASS additions", len(files) + 1, "privacy 0 hits, integrity PASS")
