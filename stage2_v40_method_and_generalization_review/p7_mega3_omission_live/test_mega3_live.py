# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
"""Offline checks. No process launches or writes."""

import sys

sys.dont_write_bytecode = True
from mega3_preflight import *
import csv

for line in (D / "SHA256SUMS").read_text().splitlines():
    h, path = line.split("  ", 1)
    assert (D / path).resolve().is_relative_to(D) and sha(
        (D / path).read_bytes()
    ) == h, path
a = read(D / "preflight_audit.json")
assert "7.3.7.2" in a["engine"] and a["OOXMLRecalcMode"] == 0
assert len(a["history"]["ledgers"]) >= 15 and len(a["history"]["debug"]) == 10
assert a["checker"].count("workbook errors 0 key output mismatches []") == 6
st = read(D / "grader_selftest.json")
assert st["passed"]
for n, x in st["results"].items():
    assert (
        x["control"]["strict"]
        and not x["omitted"]["target_pass"]
        and x["equiv"]["strict"]
    )
    assert x["hardcode"]["static"] and not x["hardcode"]["dynamic"]
    assert x["blank"]["target_pass"] and not x["blank"]["strict"]
    assert not x["text"]["text_preserved"] and not x["text"]["strict"]
    v = a["pairs"][n]
    assert v["dedup"] and v["eligible"] and v["deterministic"]
    assert len(v["drift"]) == (0 if n == "05" else 25)
    assert all(
        d["downstream"] and not d["target"] and not d["upstream"]
        for d in v["drift"].values()
    )
plan = read(D / "run_manifest.json")
results = read(D / "mega3_results.json")
assert plan["gate_sha256"] == [
    sha((D / f).read_bytes()) for f in ["preflight_audit.json", "grader_selftest.json"]
]
assert (
    plan["model"] == "gpt-6.3-astra"
    and plan["reasoning_effort"] == "high"
    and plan["max_workers"] == 6
    and plan["timeout_seconds"] == 900
)
assert plan["first_submission_locked"] and results["model_calls"] == 6
for d in [plan, results]:
    assert (
        d["Gemini"] == d["retries"] == 0
        and d["model_identity"] == "unverified"
        and d["public_release"] == "hold"
    )
assert (
    len(list(csv.DictReader((D / "mega3_results.csv").open(encoding="utf-8-sig")))) == 6
)
assert (
    len(list((D / "submissions").glob("*"))) == len(list(P.glob("*.receipt.json"))) == 6
)
bad = [
    "<MOUNT>",
    "<USER_HOME>",
    "recipes.json",
    "verified_pairs.json",
    "private_manifest.json",
    "p7_mega3",
    "_control.workbook",
    "_omitted.workbook",
]
assert not any(
    x in plan["prompt"]
    for x in bad + ["control", "omitted", "DCF", "IRR", "C20", "H22", "E10"]
)
start = []
end = []
for s, g in zip(plan["slots"], results["results"], strict=True):
    name = s["slot"]
    p = D / "submissions" / (name + ".workbook")
    r = read(P / (name + ".receipt.json"))
    assert g["slot"] == name and s["input_sha256"] == sha((L / p.name).read_bytes())
    assert (
        not p.stat().st_mode & 0o222
        and r["first_sha256"] == sha(p.read_bytes()) == g["first_sha256"]
    )
    assert not any(x in (P / (name + ".trace.json")).read_text() for x in bad)
    assert not Path("PROC_ROOT", str(r["pgid"])).exists()
    assert r["start"] < r["end"] <= r["locked_at"]
    start.append(r["start"])
    end.append(r["end"])
    assert not g["strict"] or g["strict_without_table"]
    assert g["target_pass"] == read(P / (name + ".isolated.json"))["target_pass"]
    assert r["exit_code"] == 0 and not r["timeout"]
    assert g["numeric_without_table"] == len(set(g["numeric_cells"]) - set(a["pairs"][name[:2]]["drift"]))
    assert g["strict"] == (g["target_pass"] and g["key"] and not g["errors"] and not g["constant_changes"] and not g["text_changes"] and not g["non_target_numeric"])
assert len(start) == 6 and max(start) < min(end)
assert not list(P.glob("tmp*"))
for f in Path("PROC_ROOT").glob("[0-9]*/cmdline"):
    try:
        cmd = f.read_bytes()
    except OSError:
        continue
    if cmd.split(b"\0")[0].endswith((b"soffice.bin", b"codex", b"bwrap")):
        assert str(P).encode() not in cmd
print("ALL PASS")
