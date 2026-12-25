"""Offline V3.7 evidence checks. Run with Python 3 and bytecode disabled."""
import csv
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

if not __debug__:
    sys.exit("Run without optimization")
ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "MANIFEST_SHA256.json"
files = {}
privacy = re.compile(
    r"(?i)/(?:home|media|mnt|tmp|users|root|var|opt|usr|volumes|private)/|(?<![a-z])[a-z]:[\\/]"
    r"|(?:organizer|private|raw)_(?:sealed|raw|isolated_inputs|downloads)|\bl[z]l\b"
    r"|(?:sk-|gh[pousr]_|github_pat_|AIza|AKIA)[\w-]{12,}|Bearer\s+[\w.-]{8,}"
    r"|(?:api[_-]?key|access[_-]?token|password|secret|token)[\"']?\s*[:=]\s*[\"']?[\w.-]{6,}"
    r"|BEGIN [A-Z ]*PRIVATE KEY|[\w.+-]+@[\w.-]+\.[a-z]{2,}"
)
for p in ROOT.rglob("*"):
    assert not p.is_symlink() and p.name != "__pycache__", p
    if p.is_dir():
        continue
    name = p.relative_to(ROOT).as_posix()
    assert p.suffix.lower() in {".md", ".csv", ".json", ".py", ".tex", ".svg"}, name
    data = p.read_bytes()
    hit = privacy.search(name + "\n" + data.decode())
    assert not hit, (name, hit.group())
    if p != MANIFEST:
        files[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
assert json.loads(MANIFEST.read_text()) == files


def path(pattern):
    item, = ROOT.glob(pattern)
    return item


def rows(pattern):
    with path(pattern).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def load(pattern):
    return json.loads(path(pattern).read_text(encoding="utf8"))


def averages(values):
    by_family = defaultdict(list)
    for family, value in values:
        by_family[family].append(value)
    return (mean(x for group in by_family.values() for x in group),
            mean(mean(group) for group in by_family.values()))


def pp(values):
    return [round(100*x, 2) for x in averages(values)]


policy = dict(model_calls=0, approved=False, external_model_input="hold",
              public_release="hold", human_audit_status="pending 0/104")
identity = dict(OpenAI="unverified", Gemini="verified")
summary = load("00*/*json")
j = load("07*/*json")
paper = load("11*/manifest*")
for obj in (summary, j, paper):
    assert policy.items() <= obj.items()
assert summary["model_identity"] == paper["model_identity"] == identity
assert identity.items() <= j.items()
for p in ROOT.rglob("*.json"):
    obj = json.loads(p.read_text())
    if isinstance(obj, dict):
        for key, value in policy.items():
            assert obj.get(key, value) == value, (p.name, key)
assert summary["check_count"] == len(summary["checks"]) == 2534
assert set(summary["checks"].values()) == {"PASS"}
assert summary["deviations"] == 0 and not summary["failures"] and not summary["privacy_hits"]

pairs = rows("07*/*csv")
assert len(pairs) == len({x["id"] for x in pairs}) == 264
assert all(x["O_status"] == "evaluable" for x in pairs)
assert Counter(x["G_status"] for x in pairs) == dict(evaluable=240, quota=23, pending=1)
records = load("01*/laneA*json")["main"]["records"]
assert len(records) == 528 and sum(bool(x["lock_sha256"]) for x in records) == 527
index = {(x["system"][0], x["id"]): x for x in records}
for x in pairs:
    for system in "OG":
        record = index[system, x["id"]]
        assert record["status"] == x[system+"_status"]
        if record["status"] == "evaluable":
            for metric in ("Strict", "FloatTol"):
                assert record[metric] == int(x[system+"_"+metric])
groups = defaultdict(dict)
for x in pairs:
    groups[x["id"].rsplit("_", 1)[0]][x["arm"]] = x
assert len(groups) == 66 and len({x["family"] for x in pairs}) == 13


def bounds(metric, target):
    result = []
    for high in (0, 1):
        def score(group, system):
            def value(arm):
                fill = 1-high if target == "K-U" and arm == "U" else high
                return int(group[arm][system+"_"+metric] or fill)
            if target == "PSR":
                return value("U") * value("H")
            return value("K") - value("U")
        if target == "overall":
            result.append(pp((x["family"], int(x["G_"+metric] or high) - int(x["O_"+metric])) for x in pairs))
        else:
            result.append(pp((g["C"]["family"], score(g,"G")-score(g,"O")) for g in groups.values()))
    return result


repeat = rows("02*/working*")
crec = rows("02*/*pairs*")
slots = rows("01*/*slots*")
assert len(slots) == 111 and all(x["actual_model_status"] == "verified" for x in slots)
assert len(repeat) == 264 and len(crec) == 8
assert len({x["lock_sha256"] for x in repeat+crec+slots}) == 383
ledger = summary["ledger"]
assert ledger["historical_T9F_excluded"] == 54
assert len(repeat)+len(crec)+len(slots)-54 == ledger["used"] == 329
assert ledger["used"]+ledger["unused"] == ledger["budget"] == 602
items = {x["id"]:x for x in rows("05*/taskE*csv")}
pred = rows("05*/taskF*csv")
assert len(items) == 132 and len(pred) == 6408
for metric, strict in (("Strict", True), ("FloatTol", False)):
    common = [x for x in pairs if x["G_status"] == "evaluable"]
    assert pp((x["family"], int(x["G_"+metric])-int(x["O_"+metric])) for x in common) == (
        [14.58,14.93] if strict else [11.25,11.51])
    assert bounds(metric,"overall") == ([[6.06,5.77],[15.15,14.42]] if strict else [[2.65,2.88],[11.74,11.54]])
    assert bounds(metric,"PSR") == ([[22.73,21.79],[34.85,33.33]] if strict else [[18.18,17.95],[30.30,29.49]])
    assert bounds(metric,"K-U") == [[-24.24,-22.44],[-6.06,-5.13]]
    for x in repeat:
        assert x[metric] == items[x["base_id"]][metric+"_R"+x["rep"]]
    for exclude in (False, True):
        # Average layouts within each task before averaging tasks within each family.
        net = defaultdict(list)
        for key in groups:
            c, u = items[key+"_C"], items[key+"_U"]
            if exclude and groups[key]["C"]["flag"] == "1":
                continue
            a, b = (int(c[k])-int(u[k]) for k in (metric+"_R2",metric+"_R3"))
            net[c["family"],c["task"]].append(a*b)
        assert (sum(map(len,net.values())), pp((f,mean(v)) for (f,_),v in net.items())[1]) == ((58,-1.28) if exclude else (66,7.05))
    failed = [x for x in crec if x["group"] == "both_failed"]
    assert len(failed) == sum(int(x[metric]) for x in failed) == 5
    assert sum(int(items[x["run_slot_id"].split("__")[1]][metric+"_R"+r]) for x in failed for r in "123") == 0
    scores = load("05*/taskF*json")["metrics"][metric]
    assert set(scores) == {"full","exclude_preflags","author11"}
    expected = [0.188352,0.193215,0.158351,0.156919] if strict else [0.166986,0.171554,0.152963,0.159006]
    assert [round(scores["full"]["U"]["single"]["equal_family"]["M"+i]["Brier"]["value"],6) for i in "0123"] == expected
    for sl in scores:
        for target in scores[sl]:
            for variant, stats in scores[sl][target].items():
                subset = [x for x in pred if (x["metric"],x["slice"],x["target"],x["variant"]) == (metric,sl,target,variant)]
                for model in ("M0","M1","M2","M3"):
                    errors = averages((x["family"],(float(x[model])-int(x["y"]))**2) for x in subset)
                    for weight, val in zip(("pooled","equal_family"),errors):
                        assert abs(val-stats[weight][model]["Brier"]["value"]) < 1e-12
    row, = [x for x in rows("09*/*pairwise*") if x["pool"]=="merged13_"+metric and x["m1"]=="C" and x["m2"]=="All4_Joint"]
    def gap(i):
        o,g = json.loads(row["k"+i])
        return (g-o)/int(row["n"+i])
    assert round(gap("2")/gap("1"),2) == (3.67 if strict else 5.88)

ablation = rows("03*/*csv")
assert len(ablation) == 19390
for budget in ("lo","attempts"):
    full = [x for x in ablation if x["source"]!="Development" and x["budget"]==budget and x["arm"]=="Full"]
    assert len(full) == len({x["template"] for x in full}) == 1379
    assert sum(int(x["shortcut_n"]) for x in full)>0 and all(int(x["shortcut"])==0 for x in full)
replay = rows("06*/*csv")
counts = load("06*/*json")["groups"]
assert len(replay) == len({x["lock"] for x in replay}) == counts["V3.7_All_New"]["locks"] == 359
assert counts["V3.6_469"]["locks"] + len(replay) == counts["V3.6_469 + V3.7_New"]["locks"] == 828
assets = load("10*/taskO*json")
screen = rows("10*/*csv")
assert len(screen) == 373 and assets["ledger_sha256"] == hashlib.sha256(path("10*/*csv").read_bytes()).hexdigest()
new = [x for x in screen if x["status"]=="existing_pool_rescued"]
assert {x["file_sha256"] for x in new} == {x["file_sha256"] for x in assets["frozen_candidates"]}
assert len(new) == 61 and len(new)+sum(x["status"]=="baseline" for x in screen) == assets["merged_strict_total"] == 76
assert sum(x["author_conservative_class"]=="business" for x in new)+assets["historical_author_conservative_families"] == assets["merged_author_conservative_total"] == 25

base = path("11*")
art = paper["artifacts"]
assert set(art) - {"paper_tables_figs_report.md"} == {str(p.relative_to(base)) for folder in ("tables","figures") for p in (base/folder).iterdir()}
assert Counter(Path(k).suffix for k in art) == {".csv":8,".tex":8,".svg":6,".md":1}
for key, meta in art.items():
    p = base/key
    assert hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"], key
    if p.suffix == ".svg":
        svg = ET.parse(p).getroot()
        assert svg.tag.endswith("}svg") and len(svg) and not any(e.tag.endswith("script") for e in svg.iter())
    elif p.suffix == ".csv":
        table = rows("11*/"+key)
        assert table and all(None not in row and None not in row.values() for row in table)
    elif p.suffix == ".tex":
        src = p.read_text()
        assert p.with_suffix(".csv").exists() and r"\begin{tabular}" in src and r"\end{tabular}" in src
        assert src.count("{")==src.count("}")
print("V3.7 PASS",len(files),"hashed files, 0 privacy hits, 2534 checks, 527/528 locks, 329/602 used",policy)
