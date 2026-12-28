# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from pathlib import Path
import sys, hashlib, csv, json, re, math

sys.dont_write_bytecode = True
R = Path(__file__).resolve().parent
sys.path.insert(0, str(R))
if not __debug__:
    raise RuntimeError("Run without -O")
expected = set(
    "anatomy_analyzer.py screen_mega_mit.py blocks.py history.py test_p7_anatomy.py anatomy_report.md mechanism_dial_blueprint.md real_failure_anatomy.csv real_failure_anatomy.json mega_mit_candidates.csv mega_mit_screening.json".split()
)
assert {p.name for p in R.iterdir() if p.name != "__pycache__"} == expected | {
    "SHA256SUMS"
}
manifest = {
    s.split()[1]: s.split()[0] for s in (R / "SHA256SUMS").read_text().splitlines()
}
assert set(manifest) == expected
for n, h in manifest.items():
    p = R / n
    assert not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest() == h, n
    s = p.read_text()
    if n.endswith(".py"):
        compile(s, n, "exec")
    else:
        assert not re.search(
            r"/(?:media|home|mnt)/|[\w.+-]+@[\w.-]+\.\w+|sk-[A-Za-z0-9]{20,}|BEGI[N] PRIVATE KEY|https?://",
            s,
        ), n
from anatomy_analyzer import sources, cases

a, b = [
    json.loads((R / (n + ".json")).read_text())
    for n in ["real_failure_anatomy", "mega_mit_screening"]
]
for data, file in [(a, "real_failure_anatomy"), (b, "mega_mit_candidates")]:
    assert all(data[k + "_calls"] == 0 for k in ["model", "gemini", "network"])
    with (R / (file + ".csv")).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for row, d in zip(rows, data["rows"], strict=True):
        for k, v in row.items():
            value = d.get(k)
            assert (
                json.loads(v) == value
                if isinstance(value, list)
                else v == ("" if value is None else str(value))
            ), k
c = a["census"]
assert len(c) == 16 and len({z["id"] for z in c}) == 12
for z, (t, assessment, e) in zip(c, cases(), strict=True):
    assert z["case"] == t and z["output"] == assessment["output_sha256"] == e["output"]
    assert len(z["extra"]) == z["official_extra"] == e["also_changed_beyond_reference"]
    assert set(z["missed"]) == set(z["roots"]) - set(e["actions"])
assert [x["case"] for x in c if x["missed"]] == ["d", "x02", "x04", "x11"]
r = a["rows"]


def target(k):
    return next(x for x in r if x["addresses"][0] == k)


assert (
    target("E48")["leading_zero_mask_periods"] == 2
    and target("J46")["leading_zero_mask_periods"] == 5
)
assert all(
    math.isclose(i, j, abs_tol=1e-8)
    for i, j in zip(a["checks"]["cash"], target("E48")["abs_diff"])
)
assert (
    a["horizon"]["source"] == target("F44")["broken"][:5] + [None] * 9
    and target("F44")["broken"][5:] == [0] * 9
)
for k in ["G38", "H38"]:
    assert math.isclose(target(k)["abs_diff"][0], 0.024704127767, abs_tol=1e-9)
assert a["scores"]["04_01_C"]["official_pass"]
assert a["scores"]["p4"] == dict(repaired_targets=28, k=30, full_pass=6)
assert a["scores"]["p5"] == dict(
    blocks_repaired_count=24,
    total_blocks=24,
    cells_repaired_count=132,
    k=132,
    strict_full_pass=15,
)
assert sum(x["group"] == 5 for x in r) == 38
assert b["version"].startswith("LibreOffice 7.3.7.2") and b["summary"] == {
    "stable": 7,
    "reject": 13,
}
assert len(b["rows"]) == len(set(x["sha256"] for x in b["rows"])) == 20
for x, (src, p) in zip(b["rows"], sources(), strict=True):
    assert (
        all(x[k] == v for k, v in src.items())
        and x["license"] == "MIT"
        and x["history_files"]
    )
    if x["status"] == "stable":
        assert not any(
            x[k]
            for k in [
                "links",
                "force1_errors",
                "force2_errors",
                "force2_diff",
                "cached_errors",
            ]
        )
    if x["rank"] and x["rank"] <= 3:
        w = x["blocks"][0]["witness"]
        assert (
            not w["errors"] and not w["changed_checks"] and w["downstream_changed"] > 0
        )
for p in Path("PROC_ROOT").glob("[0-9]*/comm"):
    try:
        if p.read_text().strip() in ["soffice.bin", "oosplash", "soffice"]:
            assert (str(R) + "/p7-lo-").encode() not in (
                p.parent / "cmdline"
            ).read_bytes()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        pass
print("ALL PASS")
