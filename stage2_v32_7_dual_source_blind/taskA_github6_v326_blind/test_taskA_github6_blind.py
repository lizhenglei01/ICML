from summarize import *

sys.path.insert(0, str(F))
import run_m2plus_v326 as f

assert __debug__
a = load("approval_and_mit_notices.json")
assert a["before"] == load(O / "after.json") == frozen()
assert sha(D / a["notice"]) == a["notice_sha256"] and a["model_calls"] == 0
m = load(P / "manifest.json")
assert list(m) == I
for i in I:
    p = orig(i)
    rec = a["records"][i]
    assert (
        sha(p) == sha(P / p.name) == rec["sha256"] == m[i]["raw_sha256"]
        and stat(p) == rec["stat"]
    )
    assert rec["commit"] in (D / a["notice"]).read_text()
rows, funnel = collect()
assert rows == load("github6_blind_summary.json") and funnel == load(
    "github6_funnel.json"
)
assert len(rows) == 12
stats = load("github6_complexity_stats.json")
assert [t["id"] for t in stats] == I
for t in stats:
    i = t["id"]
    assert sha(O / (i + ".xlsx")) == t["canonical_sha256"]
    assert t["baseline_errors"] == len(load(O / (i + "_baseline.json"))["errors"][i])
    if t["source"] == "frozen":
        assert t["canonical_sha256"] == m[i]["canonical_sha256"]
for t in rows:
    i = t["id"]
    step = t["step"]
    root = O / f"step{step}"
    timer = load(root / (i + "_time.json"))
    assert timer["net"] != timer["parent_net"]
    out = root / ("external_" + sha(P / "manifest.json"))
    cfg = out / "_config.json"
    r = load(out / (i + ".json"))
    c = load(cfg)
    assert (
        r["config_sha256"] == sha(cfg)
        and c["model_calls"] == 0
        and c["parameters"] == dict(f.PARAM, step=step)
    )
    assert (
        c["dependencies"]["judge_v326"] == frozen()["judge_v326.py"]
        and c["dependencies"]["run_m2plus_v326.py"] == frozen()["run_m2plus_v326.py"]
    )
    assert "7.3.7.2" in c["versions"]["libreoffice"] and c["manifest_hash"] == sha(
        P / "manifest.json"
    )
    assert (
        t["attempts"] <= 8
        and [v["target"] for v in r.get("attempts", [])]
        == r.get("sequence", [])[: t["attempts"]]
    )
    if t["layer"] == "terminal":
        assert step == 2 and r["strict_count"] == 0
    if r["status"] != "success":
        assert not r["items"] and t["first_rejection"]
        continue
    s = r["score"]
    assert (
        len(r["items"]) == 8
        and s["joint"]
        and s["stable"]
        and s["valid"]
        and s["matched"]
        and s["witness"]
        and s["protected_count"] > 0
    )
    assert not s["errors"] and not s["second_errors"] and not r["H_alarms"]
    assert (s["downstream"] == 0) == r["terminal_fallback"]
    assert {k: len(v) for k, v in s["checks"].items()} == {"H": 5, "U": 5}
    assert all(z[2] == 0 for v in s["checks"].values() for z in v)
    for layout, info in [("B", s), ("Astar", s["astar"])]:
        files = {}
        prompts = {}
        for v in r["items"]:
            if v["layout"] != layout:
                continue
            d = out / "anonymous_inputs" / v["id"]
            state = v["state"]
            assert (
                sha(d / "input.xlsx") == v["input_sha256"]
                and sha(d / "prompt.txt") == v["prompt_sha256"]
            )
            files[state] = (d / "input.xlsx").read_bytes()
            prompts[state] = (d / "prompt.txt").read_text()
        q = f.judge.structural(files, "")
        assert (
            f.judge.clean(q)
            and q["unique"]
            and not q["preexisting"]
            and q["violations"] == [info["target"]]
        )
        assert (
            files["K"] == files["U"]
            and prompts == f.prompts(info["target"])
            and prompts["U"] == prompts["H"]
        )
        assert (
            prompts["K"]
            == prompts["U"] + "\nInspect this location: " + info["target"] + "."
        )
public = [
    p
    for p in D.iterdir()
    if p.suffix in (".csv", ".json", ".md") and not p.name.startswith("private_")
]
bad = [s for x in m.values() for s in x["redactions"]]
bad += re.findall(r"Copyright \(c\) \d+ (.+)", (D / a["notice"]).read_text())
for p in public:
    text = p.read_text()
    assert not re.search(
        r"(?i)/home/|/media/|/tmp/|https?://|github_pat_|ghp_|sk-[a-z0-9]{15}|bearer |[\w.+-]+@[\w.-]+\.",
        text,
    ), p
    assert not any(
        re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", text, re.I) for s in bad
    ), p

import summarize
from unittest.mock import patch


def modified(p):
    obj = load(p)
    if Path(p).name.endswith("_time.json"):
        obj["elapsed_s"] += 1
    return obj


with patch.object(summarize, "load", modified):
    alt, _ = collect()
    assert all(x["elapsed_s"] + 1 == y["elapsed_s"] for x, y in zip(rows, alt))
for i in I:
    pair = [x for x in rows if x["id"] == i]
    if pair[1]["layer"] == "strict_repeat":
        logs = [
            load(next((O / f"step{j}").glob("external_*/" + i + ".json")))
            for j in [1, 2]
        ]
        assert (
            logs[0]["sequence"] == logs[1]["sequence"]
            and logs[0]["selected"] == logs[1]["selected"]
        )
        assert logs[0]["items"] == logs[1]["items"]
    if pair[0]["slots"]:
        score = load(O / "verify" / i / "score.json")
        assert (
            score["joint"]
            and score["checks"]
            == load(next((O / "step1").glob("external_*/" + i + ".json")))["score"][
                "checks"
            ]
        )

for name, items in [
    ("github6_blind_summary", rows),
    ("github6_complexity_stats", stats),
]:
    with open(name + ".csv") as fp:
        assert list(csv.DictReader(fp)) == [
            {
                k: json.dumps(v) if isinstance(v, dict) else "" if v is None else str(v)
                for k, v in t.items()
            }
            for t in items
        ]
assert frozen() == a["before"]
print(
    "PASS",
    len(rows),
    "records",
    sum(x["slots"] for x in rows),
    "verified slots including repeats",
)
