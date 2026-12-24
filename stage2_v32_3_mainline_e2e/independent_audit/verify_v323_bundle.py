"""Offline review. No imports from the archived experiment."""
import csv
import hashlib
import itertools
import json
import py_compile
import re
import tempfile
from decimal import Decimal
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without optimization")
root = Path(__file__).resolve().parents[1]
dev = root / "mainline_p0_1_dev03_e2e"
rights = root / "mainline_p0_2_coldstart_subpool_rights"
appendix = root / "exploratory_appendix_m1_m2_m3"
live = appendix / "m1_difficulty_live_48"
dry = appendix / "m2_generalized_pipeline"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def slots(path):
    return list(map(json.loads, path.read_text(encoding="utf8").splitlines()))


def integrity():
    unsafe = re.compile(
        r"(?i)/(?:home|media|mnt|tmp|root|users|opt|var)/[\w.-]+|[a-z]:[\\/]Users[\\/]"
        r"|gh[pousr]_[\w]{20,}|github_pat_\w{20,}|(?:AKIA|ASIA)[A-Z0-9]{16}"
        r"|sk-[\w-]{16,}|AIza[\w-]{30,}|ya29\.[\w.-]{20,}|Bearer\s+[\w.-]{15,}"
        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[\w-]{10,}"
        r"|(?:api[_-]?key|password|token|secret)['\"]?\s*[:=]\s*['\"]?[\w.-]{14,}"
        r"|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+|https?://[^\s/]+:[^\s/]+@")
    issuers = re.compile(
        r"(?i)de[l]l|micro[s]oft|t[c]s|ama[z]on|ms[f]t|in[f]osys|wi[p]ro|sie[m]ens|hita[c]hi"
        r"|cg[ _]?power|bhar[a]t bijlee|ge ver[n]ova|power[i]ndia|dil[m]ah|din[o][ -]polska|alma[c]enes")
    manifest = root / "SHA256SUMS.txt"
    entries = []
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        for path in sorted(root.rglob("*")):
            assert not path.is_symlink(), path
            if path.is_dir():
                assert path.name not in {"private", "__pycache__", "sessions"}, path
                continue
            assert path.suffix in {".md", ".py", ".csv", ".json", ".jsonl", ".sha256"} or path == manifest, path
            assert path.stat().st_size < 500000, path
            text = path.read_text(encoding="utf8")
            assert not unsafe.search(text) and not issuers.search(text) and "\0" not in text, path
            if path.suffix == ".py":
                py_compile.compile(str(path), str(Path(tmp) / f"{count}.pyc"), doraise=True)
                count += 1
            elif path.suffix == ".json":
                read(path)
            elif path.suffix == ".jsonl":
                slots(path)
            if path != manifest:
                entries.append(f"{sha(path)}  {path.relative_to(root).as_posix()}")
    assert sorted(entries) == sorted(manifest.read_text().splitlines())
    print(f"PASS {len(entries)} hashes + manifest, {count} compiled, text and credential checks")


systems = ("codex", "deepseek", "gemini")
primary = "tol_1e-10_StaticStrict+R_CF"


def scores(data, groups, m1=False):
    index = {}
    for x in data:
        if m1:
            key = x["method"], x["tier"], x["version"], x["arm"]
            assert x["seed"] == 0
            ok = x["delivered"] and x["tol_1e-10_static"] and x["tol_1e-10_R_CF"]
        else:
            key = x["system"], x["family"], x["source"], x["arm"]
            ok = x[primary]
            assert ok is x["K4"] is x["K6"] is (x["primary_status"] == "passed"), key
        assert key not in index and type(ok) is bool, key
        index[key] = ok
    pairs = list(itertools.product(groups, ("B", "Astar")))
    assert set(index) == set(itertools.product(systems, groups, ("B", "Astar"), "CKUH"))
    return [(sum(v for k, v in index.items() if k[0] == s),
             sum(index[s, g, layout, "U"] and index[s, g, layout, "H"] for g, layout in pairs))
            for s in systems]


def mainline():
    names = ["deidentified_dev03_24_slots", "legacy72", "combined96"]
    fresh, old, full = [slots(dev / (n + ".jsonl")) for n in names]
    def indexed(data):
        result = {(x["system"], x["slot"]): x for x in data}
        assert len(result) == len(data)
        return result
    assert indexed(old + fresh) == indexed(full)
    assert sha(dev / "roster.json") == read(dev / "dev03_frozen_roster.json")["roster_sha256"]
    for data, name in zip([fresh, old, full], ["roster", "legacy72_manifest", "combined96_manifest"]):
        records = indexed(data)
        frozen = indexed(read(dev / (name + ".json")))
        assert records.keys() == frozen.keys()
        for key, row in frozen.items():
            assert all(records[key][k] == v for k, v in row.items()), key
    for name, digest in read(dev / "acceptance.json")["hashes"].items():
        if name not in {"pipeline.py", "deepseek8.jsonl", "partial_dev03_stats.json"}:
            assert Path(name).name == name and sha(dev / name) == digest, name
    summary = rows(dev / "main24n_summary.csv")
    assert len(summary) == 27
    groups = ["dev_01", "dev_02", "dev_04"]
    for name, data, families, expected in zip(names, [fresh, old, full],
            [["dev_03"], groups, groups + ["dev_03"]],
            [[(7, 1), (7, 1), (8, 2)], [(19, 2), (19, 1), (24, 6)], [(26, 3), (26, 2), (32, 8)]]):
        actual = scores(data, families)
        assert actual == expected, actual
        for system, (passed, psr) in zip(systems, actual):
            matches = [x for x in summary if x["system"] == system and x["view"] == name]
            assert {x["score"] for x in matches} == {primary, "K4", "K6"}
            for x in matches:
                assert [int(x[k]) for k in ("passed_sum", "passed_total", "PSR_sum", "PSR_total")] == [
                    passed, len(data)//3, psr, len(data)//12]
        print(name, sum(p for p, _ in actual), "/", len(data), actual)


def permissions():
    data = rows(rights / "subpool_rights_22_detailed.csv")
    app = read(rights / "recommended_subpool_application.json")
    evidence = read(rights / "audit_evidence_summary.json")
    priority = read(rights / "priority4_deep_audit.json")
    assert len(data) == len(evidence) == len(set(app["families"].values())) == 22
    assert app["actual_unsealing_count"] == 0 and not app["external_three_model_input_approval_queue"]
    lookup = {r["candidate_id"]: r for r in data}
    assert len(lookup) == 22 and {k:r["merged_family_id"] for k,r in lookup.items()} == app["families"]
    assert {x["candidate_id"] for x in evidence} == lookup.keys()
    for x in evidence:
        k = x["candidate_id"]
        r = lookup[k]
        assert len(r) == 15 and all(r.values()) and r["repo"] == "repo_" + k
        assert x["has_license"] and x["has_readme"]
        assert (x["commit"], x["family"], x["sha256"]) == (r["pinned_commit"], r["merged_family_id"], r["sealed_sha256"])
        assert all(r[field].startswith("hold") for field in ("external_model_input_basis", "public_release_basis"))
    assert len(priority) == 4 and {x["candidate_id"] for x in priority} == {"C058", "C059", "C063", "C068"}
    assert "tree pending" in lookup["C059"]["source_evidence_status"]
    for x in priority:
        r = lookup[x["candidate_id"]]
        assert x["repository"] == r["repo"] and all(x[k] == r[k] for k in ("pinned_commit", "merged_family_id", "sealed_sha256"))
        assert bool(x["workbook_paths"]) == (x["candidate_id"] != "C059")
    tiers = [sorted(k for k,r in lookup.items() if r["tier"] == f"Tier {i}") for i in (1, 2, 3)]
    assert tiers == [sorted(app[k]) for k in sorted(app) if k.startswith("tier_")]
    assert tiers[0] == ["C058", "C063"] and tiers[2] == ["C042", "C053", "C068"] and len(tiers[1]) == 17
    print("P0-2 22 records, reported unsealings 0, tiers", list(map(len, tiers)))


def exploratory():
    data = slots(live / "deidentified_m1_48_slots.jsonl")
    actual = scores(data, ["H_exception", "standard_tier"], True)
    assert actual == [(13, 2), (11, 2), (16, 4)], actual
    missing = [x for x in data if not x["delivered"]]
    assert len(missing) == 5 and all(x["method"] == "deepseek" and x["adapter_error"] == "URLError" for x in missing)
    print("M1 48 slots", actual, "5 URLError")
    assert (dry / "roster.sha256").read_text().split() == [sha(dry / "frozen_manifest.json"), "frozen_manifest.json"]
    canonical = read(dev / "canonical.json")
    source = read(dry / "frozen_manifest.json")["inputs"]["dev_03"]
    assert source["canonical_sha256"] == canonical["canonical_sanitized_sha256"] and source["raw_sha256"] == canonical["raw_sha256"]
    funnel = rows(dry / "funnel.csv")
    tiers = ("easy_tier", "standard_tier", "H_exception")
    assert len(funnel) == 12 and {(x["family"], x["tier"]) for x in funnel} == set(
        itertools.product(["dev_01", "dev_02", "dev_03", "dev_04"], tiers))
    assert all(x["accepted"] in {"0", "1"} for x in funnel)
    accepted = {(x["family"], x["tier"]) for x in funnel if x["accepted"] == "1"}
    assert [sum(t == tier for _,t in accepted) for tier in tiers] == [4, 3, 4]
    scenarios = rows(dry / "scenarios.csv")
    assert len(scenarios) == 110 and {(x["family"], x["tier"], x["state"], x["scenario"]) for x in scenarios} == {
        (*pair, state, i) for pair in accepted for state in "HU" for i in "01234"}
    for x in scenarios:
        assert Decimal(x["B"]) == Decimal(x["Astar"]) and Decimal(x["max_abs_error"]) == 0
    print("M2 4/4 3/4 4/4, 110 scenarios, max error 0")


if __name__ == "__main__":
    integrity()
    mainline()
    permissions()
    exploratory()
