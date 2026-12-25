"""Offline review of frozen evidence. Run with Python 3.10+."""

import csv, json, re, sys, hashlib
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Assertions must be enabled")
P = Path(__file__).resolve().parent


def read(name):
    return (P / name).read_text(encoding="utf8")


def data(name):
    return json.loads(read(name))


def rows(name):
    return list(csv.DictReader(read(name).splitlines()))


expected = {
    "T1/funnel.json": "06a3e99adcce5e6e1c870af587dcbc18c46a77bbf17cc52266b3fb9078b7d3b2",
    "T1/grader.json": "ce0b4ad1f620efcd3ac975cdc3a24be406f9471a55b8539df532b59a14d36895",
    "T1/report.md": "20a4d92fc9498d7ce16df0e213f8df0ae262f0a3097c8d9c1084db88ab2b2935",
    "T1/tier2_strict28_b0_b4.csv": "ff2476487d8851edb77ee2bea86fd1255ea79415c7b5a188172a271a8274f960",
    "T2/offline.json": "e6a8b718a0fe5d8d03600390a1118153dbda4f67637a5d1200633b9577b32460",
    "T2/report.md": "ea52a032042c7b59160a05c21531aa4ffb879b9594454a0d0ed174a0e90683d7",
    "T3/complexity_50_summary.json": "9ab242ccceb28046272e48c8095ad71ed72494b88c5ae70c95ffa3b4cc0199d9",
    "T3/complexity_features_50.csv": "28447da5b6712d1dc1127a97df4815fdd5ebc1b3cb0db810bc03b7c150c84da7",
    "T3/human_audit_20_blind_sheet.md": "51be196a623be2ad594b96a774367eb22736ba6e925a677035d8ef6f975941a2",
    "T3/report.md": "3a596451dc6bdc61780e2349bd51388c6d2da40a5484d7d7d1464e3aa86040b3",
    "T3/reviewer_a_blank.csv": "67f1314dde5b40f06a6cd0ca07f0ab6da1639df7a9938f95771115708d33f274",
    "T3/reviewer_b_blank.csv": "67f1314dde5b40f06a6cd0ca07f0ab6da1639df7a9938f95771115708d33f274",
    "T3/sampling.json": "a3872d52aee415594e925c3d15635fa720bcd28f07fc1970e6a20cd4ae09ee83",
    "T4/gemini_64slot_results.csv": "6110a7e0f56d2d783b5746b19407eb40c71c255f20f40b210f9fe611170aa129",
    "T4/gemini_64slot_summary.json": "2908f10db389e8a277ee7ea63552e75b7fe1931584513c1334ffe4c6786048f5",
    "T4/gemini_vs_openai_64slot_comparison.json": "49873ca48b5565b8cde4bfc2e3c74417cf833a1d068b95ca0fcded279946e865",
    "T4/report.md": "b619d3c85492dec303ace6ad78a2a9d017b34791dda5e725c644b7799d5caa39",
    "T5/agnostic_tier2_b0_b5.csv": "7dbd863d8b141ea134def06a82890215e1ca3e711d69f6618bc1608c4c3bb88c",
    "T5/agnostic_tier2_summary.json": "9c8d7274a1c4beb532bcfa180fcc344e03df8ba780af3ff136aa226716610727",
    "T5/isolation.json": "5e4bd3a4dc618735484c6458ad34d58cf35ccb5ea16c1fe9a0f191c3d21ebeff",
    "T5/report.md": "cfff7b91d56f5ca09d6372f1a63d9361e704b933cec8cfb1713c438a11705946",
    "T5/t1_comparison_b0_b5.csv": "4d0a77085fae9e4c861dd045042604cc42dbdfa91a0ff5f47e3e07b2c960ca1c",
    "T6/replay.csv": "d607c5609e623e0eff1a8f3258fd5c26e916411344829ec82c3ec1a14dd52793",
    "T6/report.md": "25b4ba6a7e015f92eae390c30eeb3ee3d92e53726114a568f9ff4962ac93de00",
    "T6/v321_96_replay_summary.json": "fc8ae05c275062d0c9382ceb69c8039cac716c66b88b9f5924cff600f9537281",
    "V3.4_SIX_TRACK_REPORT.md": "b203d38b3449d2babd6fbdf08d6b21746a1a6b3db5e84dbf8e6d72c02a4a8027",
    "paired.csv": "3fe4638e631f4dd71d94df8a32900dc1d37f6fd58c301b4a4bdf7c66e1792773",
    "paired_stats.json": "bb1c6eade6b122fb3c8c970c1bfc4b03c72ee035737dfae7e78d3997b8a0577c",
    "paired_stats.py": "e32bac4e12e872797619851812c29c253bdbd08acf6f485eb534ea41dbe159e3",
    "q24_hash_map.json": "58afeb1f2f9f11f38306046077afb4d9aeffac83b4eeffea7302868f3d4770b9",
    "verify_q24.py": "49ae630c9bd58fa57cf1ed788a33ce59134fb0e4b7df1db98a111193914fb42a",
}
pattern = re.compile(
    r'/(?:home|media|mnt|tmp|Users|root)/|https?[:][/][/]|github[.]com|git[@]|[\w.-]+@[\w.-]+[.]\w+|(?:sk|ghp|gho)[_-][\w-]{12,}|github[_]pat_\w+|AKI[A][A-Z0-9]{16}|BEGIN [A-Z ]*PRIVATE KEY|bearer\s+\S{12,}|(?:api[_-]?key|password|access_token|secret)\s*["\x27]?\s*[:=]\s*["\x27]?\w{6,}',
    re.I,
)
seen = set()
for f in P.rglob("*"):
    assert not f.is_symlink(), f.name
    if f.is_dir():
        assert f.parent == P and re.fullmatch("T[1-6]", f.name)
        continue
    name = f.relative_to(P).as_posix()
    assert (
        f.is_file()
        and f.suffix in (".csv", ".json", ".py", ".md")
        and not f.name.lower().startswith(("out", "private"))
    ), name
    assert not pattern.search(read(name)), name
    if f == Path(__file__).resolve():
        continue
    assert hashlib.sha256(f.read_bytes()).hexdigest() == expected[name], name
    seen.add(name)
assert seen == set(expected)
import verify_q24 as q
import paired_stats as stats

plan = (
    P.parent / "stage2_v33_overnight_4h/q24_v34_harness_hardening/morning_24n_plan.json"
)
doc, h = q.parse(plan)
m = data("q24_hash_map.json")
assert (
    m["public_sha256"] == h == q.PUBLIC
    and m["local_sha256"] == q.REPORTED_PRIVATE
    and m["projection_sha256"] == q.PROJECTION
)
assert (
    m["local_checked"]
    and m["reported_private_sha_matches"]
    and m["only_directory_or_format_diff"]
)
slots = {
    (r["family"], r["source"], r["arm"]): r
    for r in doc["A"]["ordered_slots_per_provider"]
}
assert all(r["directory"] == "REDACTED" for r in slots.values())
a = data("T1/funnel.json")
g = data("T1/grader.json")
assert (
    len(a["families"]) == 28 and len({t["family"] for t in a["tasks"].values()}) == 21
)
assert len(a["tasks"]) == 43 and g["tasks"].keys() == a["tasks"].keys()
assert all(
    t["scenario_errors"] == [0] * 10 and t["max_abs_error"] == 0
    for t in a["tasks"].values()
)
b = data("T5/agnostic_tier2_summary.json")
assert [
    b[k] for k in ("templates", "productive", "tasks", "scenarios", "max_abs_error")
] == [28, 21, 43, 430, 0]
assert not b["T5_posthoc_exclusions"]
iso = data("T5/isolation.json")
assert iso["baseline_calls"] == iso["baseline_imports"] == 0
for i, s in enumerate(["B", "A*"]):
    for metric in ["New_K4", "New_K6", "R_CF", "Dual_CF"]:
        errors = [
            (k, c)
            for k, t in g["tasks"].items()
            for c in g["negative"]
            if t[s][c][metric]
        ]
        assert errors == (
            [] if metric.startswith("New") else [("EN2_019_A", "const_cheat")]
        )
        assert len(g["negative"]) == 4 and len(g["positive"]) == 3
        assert all(t[s][c][metric] for t in g["tasks"].values() for c in g["positive"])
        assert (
            g["summary"][s][metric]["FA"] == len(errors)
            and g["summary"][s][metric]["FR"] == 0
        )
    for file, summary, key in [
        ("T1/tier2_strict28_b0_b4.csv", a["baseline"], "PSR"),
        ("T5/agnostic_tier2_b0_b5.csv", b["T5"], "paired"),
        ("T5/t1_comparison_b0_b5.csv", b["T1"], "paired"),
    ]:
        pairs = defaultdict(dict)
        for r in rows(file):
            if r["layout"] == s:
                pairs[r["solver"], r["task"], r["seed"]][r["arm"]] = (
                    r["passed"] == "True"
                )
        for solver, v in summary[s].items():
            armsets = [x for (model, _, _), x in pairs.items() if model == solver]
            assert len(armsets) == v["n"] and all(set(x) == {"U", "H"} for x in armsets)
            assert sum(all(x.values()) for x in armsets) == v[key], (file, solver)
        assert summary[s]["B4"][key] == 0
    assert (
        b["T5"][s]["B2"]["paired"] == [2, 0][i]
        and b["T5"][s]["B5"]["paired"] == [2, 4][i]
    )
d = data("T2/offline.json")
assert (
    len(set(d["tests"])) == d["passed"] == 34
    and d["rg_optional"]
    and "34/34" in read("T2/report.md")
)
assert d["providers"] == ["openai", "gemini", "deepseek"] and d["tiers"] == [1, 2]
d = data("T3/complexity_50_summary.json")
assert d["n"] == 50 and d["human_audit_status"] == "pending"
assert (
    Counter(r["tier"] for r in rows("T3/complexity_features_50.csv"))
    == d["tiers"]
    == {"Compact": 21, "Standard": 18, "Large-Complex": 11}
)
assert [
    x["cohort"] for x in d["spearman"] if x["p_holm"] is not None and x["p_holm"] < 0.05
] == ["B3_B_minus_Astar"] * 4
assert {k: sum(v) for k, v in data("T3/sampling.json").items()} == dict(
    GitHub=8, Enron=6, EUSES=6
)
ids = re.findall(r"^## (R\d+) ", read("T3/human_audit_20_blind_sheet.md"), re.M)
assert len(set(ids)) == 20
for user in "ab":
    sheet = rows(f"T3/reviewer_{user}_blank.csv")
    assert [x["unit_id"] for x in sheet] == ids and all(
        sum(map(bool, x.values())) == 1 for x in sheet
    )
d = data("T4/gemini_vs_openai_64slot_comparison.json")
summ = data("T4/gemini_64slot_summary.json")
assert summ["identity"] == {"verified": 64} and summ["calls"] == dict(
    gemini=64, openai=0, deepseek=0, enron=0, euses=0
)
score = d["scores"]["R_CF"]
assert score["gemini"] == summ["scores"]["R_CF"]
results = stats.calc(plan, P / "paired.csv")
assert results == data("paired_stats.json")
out = {(r["system"], r["slot_id"]): r["outcome"] == "pass" for r in rows("paired.csv")}
assert len(out) == 128 and len(d["pairs"]) == 64
raw = {r["slot"]: r for r in rows("T4/gemini_64slot_results.csv")}
assert len(raw) == 64
for pair in d["pairs"]:
    for system, r in pair.items():
        x = slots[r["family"], r["source"], r["arm"]]
        assert (
            x["input_sha256"] == r["input_sha"]
            and x["prompt_sha256"] == r["prompt_sha"]
        )
        assert out.pop((system, x["id"])) == r["R_CF"]
        if system == "gemini":
            z = raw.pop(r["slot"])
            assert (
                z["R_CF"] == "True"
                and z["actual_model"] == r["actual_model"] == "gemini-4-neon-medium"
                and z["actual_model_status"] == r["actual_model_status"] == "verified"
            )
assert not out and not raw
for r, total, psr, p, interaction in zip(
    results, [64, 55], [[8, 8], [3, 5]], [1, 0.625], [0, 12.5]
):
    c = score[r["system"]]
    assert r["all_slots"]["passed"] == c["total"]["passed"] == total
    assert (
        [r[s]["PSR"]["passed"] for s in ["B", "Astar"]]
        == psr
        == [c[s]["PSR"]["passed"] for s in ["B", "Astar"]]
    )
    assert (
        r["PSR_B_minus_Astar"]["exact_p_unadjusted"] == p
        and r["KU_layout_interaction"]["difference_pp"] == interaction
    )
assert score["mcnemar"] == dict(
    n=64, both=55, neither=0, gemini_only=9, openai_only=0, p_exact=stats.mcnemar(9, 0)
)
assert [stats.mcnemar(n, 0) for n in [5, 3]] == [0.0625, 0.25]
d = data("T6/v321_96_replay_summary.json")
rr = rows("T6/replay.csv")
assert len({r["id"] for r in rr}) == len(rr) == d["verified_originals"] == 96
assert Counter(r["label"] for r in rr) == dict(PASS=48, FAIL=48)
for k, n in zip(
    ["New_K4", "New_K6", "New_K8_General", "New_K24_General"], [28, 16, 9, 0]
):
    fa = Counter(r["family"] for r in rr if r["label"] == "FAIL" and r[k] == "PASS")
    assert sum(fa.values()) == d["holdout"][k]["FA"] == n
    assert all(fa[x] == v[k] for x, v in d["by_family"].items())
    if k == "New_K6":
        assert fa == dict(refund_sign=6, rebate_window=6, pack_residue=4)
    assert d["holdout"][k]["FR"] == 0 and all(
        r[k] == "PASS" for r in rr if r["label"] == "PASS"
    )
    if k != "New_K4":
        for pool, num in [("Q11", 160), ("Q17", 21)]:
            assert d[pool][k]["positive"] == num and d[pool][k]["FR"] == 0
print("V3.4 T1-T6 OK", len(seen) + 1, "files")
