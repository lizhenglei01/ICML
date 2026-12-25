"""Offline verification. Run with Python 3.9+ from any working directory."""

import csv, hashlib, json, math, re
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median, mean
from itertools import combinations, product

if not __debug__:
    raise RuntimeError("Enable assertions")
root = Path(__file__).resolve().parent
signature = "794b0883bd751ec1a5e06dfa426cc4e7e047441a549293880a2a1793aeb6708f"
assert (
    hashlib.sha256(
        Path(__file__).read_bytes().replace(signature.encode(), b"0" * 64, 1)
    ).hexdigest()
    == signature
)
expected = {
    "LineA/alignment_sanitized.json": "ae702956f51e4cf46f2c2026b620f8688e3a69a5922d6f6950fea4eeaaa7b611",
    "LineA/c_interpretability_and_equiv_audit_sanitized.json": "08346ae6c4bd96d671dc549c4622767e99d227da3eab179422d6e47ed23d3658",
    "LineA/frozen_lineA_openai_ck76_manifest_sanitized.json": "d1d2e043301a1d98563ec8ea8f67c33909821a2ade3dfd1c72d2bc126466b71c",
    "LineA/report.md": "348214f366bbe60969c1099910680874ccabf5c74ef9310ba5801d6b7f544e1f",
    "LineB/cross_system_status_ledger_sanitized.json": "59c22976ffd36067768aac1ecec91d57deff220e59a5befb95b5b5153f6a6ecf",
    "LineB/frozen_lineB_deepseek_tier2_76slot_manifest_sanitized.json": "86bb4ab58c1928dd16838773a25f13199e29e7288b69358409e190febdbeb7c6",
    "LineB/report.md": "5693151101d63f58288d1d7f991578952fa3aa46f6e7cc94e8a617a30cc303aa",
    "LineB/t7a_timeline_sanitized.json": "68dd887db03c63319c5b3e4d843c039cffe575c997ea6a644bcf39fb9c8d2a18",
    "LineB/telemetry_schema_v35.json": "e49b3a4605cd253c6d273404d90957599052f16568462612d8767eda87817929",
    "LineD/excluded.csv": "477c587c7817ed52cea7661d6066efab44107c67995f8c46fb169b37b2fb5d76",
    "LineD/frozen_lineD_openai_bcrop26_manifest_sanitized.json": "7b1b22e62c3da560c87ee772c1d26b116106533d1a10095608cd00747304dcd1",
    "LineD/report.md": "7a0e850dd116e2175ac5a7a193b23b39cea8528937de1d82637080ca6f007b7e",
    "LineD/v35_unified_stats_ledger_sanitized.json": "41f42666e7e567994e8e82d6fbebd3d502cad2c699589d0a6df145b1e1083daf",
    "LineD/v35_unified_tables.csv": "f1f2755d2a64b7dd970e94d494458ef0ac047c3bcf54094d48b6e1b706a379e2",
    "P02/batch7_funnel_sanitized.json": "63436d9a25f84a55fc134266e7a64c20703c840bc624073a39ec62bff7bbe98c",
    "P02/existing_asset_inventory_sanitized.json": "711c7be56c79bbaecbb0f8cd36b6baacf06ec71a3ba654b808fac933328c6a60",
    "P02/report.md": "a13a6b9a3af8c781b67db8ad31495a46810e641b5d92f28235f31fba04204fe1",
    "P02/selection_bias_analysis_sanitized.json": "a5ac3c180447cb65e26771c9415a5422823a6fc200ff078bb858162ccd44d971",
    "P02/selection_bias_features_sanitized.csv": "d42d05f6e500059a8579c614c80fa0010ba754366b6d18e93720ad647e339731",
    "P04/psr_metrics_all_systems.csv": "d132ccdbb3503bdedadbb1db869ceaf63b6abdb254089c1e38c13986eaca4767",
    "P04/psr_validation_summary_sanitized.json": "e47d0e891049b1a744174530c8e671c9fa51082e06b56d7df28515655c93acba",
    "P04/rank_reversals_and_cases_sanitized.json": "50d79b93461d13c1234493af1498a24a88efb36ff7b6d38b83763e03998a9bc8",
    "P04/report.md": "8adbca92844097c3012883737b85b9408466e3a1c8319f5a670f71d53dd61ac7",
    "P12/report.md": "69a0711b86bbde470d55d4f074cc9839e059653dd96a1e07020b8bb015d11698",
    "P12/reviewer_a_blank.csv": "a0fda8691139fb60281572fe952f62ac2edd37c6f4d9dce208a8f0bbbceb8d07",
    "P12/reviewer_b_blank.csv": "fcb7f3a2d0d600966664e0fe2a62181c4824f0c1ef3cdc2793bc7be1d8f21c6f",
    "P12/v34_to_v35_audit_coverage_map_sanitized.json": "1543900977a0f218080937512c9f9242b3796956bc785fdd501d569d366d01ee",
    "P13_P03/frozen_p03_keep_64slot_manifest_sanitized.json": "93159ef908568dc26805ca1c35fd2a853527ba7ec9fc80aa19ec2e7f6acddc7f",
    "P13_P03/grader_final_closeout_sanitized.json": "12a21b814df721bce572c7b0e8b54fc987f3dd3b2ed482d9d3c4b0a5d28e65a9",
    "P13_P03/grader_final_summary.csv": "dedec03426d5edeca4830e1ff4f2659d0f39d030d49d2c7e3df28dd57c74d664",
    "P13_P03/history_summary.csv": "699410512a9d09ff321dfb100da9c09542271322589c4441ec6a74989678eb8d",
    "P13_P03/report.md": "fd853a6ac55c95293dbb845b432d47163d985ccdad36fac5f24e0351b10ef3bd",
    "V3.5_OFFLINE_REVIEW_REPORT.md": "86cfa50351de21aa2fc34bfe0769ae7c53a93116aa72f86dd191e9f37d127b73",
}
policy = dict(
    approved=False,
    model_calls=0,
    public_release="hold",
    external_model_input="hold",
    human_audit_status="pending",
)


def gates(obj):
    if isinstance(obj, list):
        for v in obj:
            gates(v)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in policy:
                assert type(v) == type(policy[k]) and v == policy[k]
            gates(v)


files = {}
for p in root.rglob("*"):
    assert not p.is_symlink()
    if p.is_dir():
        continue
    path = p.relative_to(root).as_posix()
    data = p.read_text(encoding="utf-8-sig")
    assert not re.search(
        r'(?i)https?://|github\.com|/(home|media|mnt|tmp|Users)/|\.(xls[xmb]?|zip|pyc)\b|(?:ghp_|sk-|AKIA)[\w-]{16,}|bearer\s+\S+|[\w.-]+@[\w.-]+\.\w+|"(repo|owner|author|creator|password|api_key)"\s*:',
        data,
    ), path
    if p == Path(__file__).resolve():
        continue
    # Positive allowlist pins every reviewed byte including anonymized IDs and headers.
    assert hashlib.sha256(p.read_bytes()).hexdigest() == expected[path], path
    if p.suffix == ".json":
        files[path] = obj = json.loads(data)
        gates(obj)
        if "schema" not in path:
            assert policy.items() <= obj.items()
    if p.suffix == ".csv":
        files[path] = list(csv.DictReader(data.splitlines()))
assert set(expected) == {
    p.relative_to(root).as_posix()
    for p in root.rglob("*")
    if p.is_file() and p != Path(__file__).resolve()
}


def load(prefix):
    (v,) = [v for k, v in files.items() if k.startswith(prefix)]
    return v


def near(a, b):
    assert math.isclose(float(a), b, abs_tol=1e-10), (a, b)


inv = load("P02/existing")["GitHub"]
f = load("P02/batch")
rows = f["rows"]
assert len(rows) == 40 and Counter(r["status"] for r in rows.values()) == f[
    "counts"
] == dict(success=4, failed=14, unsupported=22)
assert Counter(r["stage"] for r in rows.values()) == f["stages"]
assert (
    sorted(k for k, v in rows.items() if v.get("strict"))
    == sorted(f["strict"])
    == ["B7_016", "B7_026", "B7_038"]
)
assert (
    sum(v["status"] == "strict" for v in inv["rows"].values()) + len(f["strict"]) == 11
)
for key, n in f["totals"].items():
    assert sum(r.get(key, 0) for r in rows.values()) == n
pairs = defaultdict(dict)
for r in f["baseline"]:
    pairs[r["solver"], r["seed"], r["task"], r["layout"]][r["arm"]] = r["passed"]
assert len(pairs) == 198 and all(set(v) == {"U", "H"} for v in pairs.values())
assert Counter(k[0] for k, v in pairs.items() if all(v.values())) == {"B5": 2, "B6": 1}
features = load("P02/selection_bias_f")
bias = load("P02/selection_bias_a")
assert (
    len(features) == len({r["family"] for r in features}) == 466
    and sum(int(r["built"]) for r in features) == 53
)


def verify_tests(pool, tests):
    assert len(tests) == 36
    for t in tests:
        a, b = (
            [
                float(r[t["feature"]])
                for r in pool
                if r["built"] == g and t["source"] in ("All", r["source"])
            ]
            for g in "10"
        )
        m, n = len(a), len(b)
        assert t["n"] == [m, n]
        for group, q in zip([a, b], t["quartiles"]):
            near(q[1], median(group))
        u = sum((i > j) + 0.5 * (i == j) for i in a for j in b)
        near(t["U"], u)
        near(t["delta"], 2 * u / (m * n) - 1)
        N = m + n
        var = (
            m
            * n
            / 12
            * (N + 1 - sum(c**3 - c for c in Counter(a + b).values()) / (N * (N - 1)))
        )
        near(
            t["p"],
            (
                min(1, math.erfc((abs(u - m * n / 2) - 0.5) / math.sqrt(2 * var)))
                if var
                else 1
            ),
        )
    adjusted = 0
    for i, t in enumerate(sorted(tests, key=lambda t: t["p"])):
        adjusted = min(1, max(adjusted, t["p"] * (36 - i)))
        near(t["holm"], adjusted)


verify_tests(features, bias["tests"])
for key, test in bias["sensitivity"].items():
    verify_tests(
        [
            r
            for r in features
            if (
                int(r["formulas"]) > 0
                if key == "positive_formulas"
                else r["family"]
                not in (bias["template_matches"] if "template" in key else ["C033"])
            )
        ],
        test,
    )
print("P02 40 / 466 / 144 tests")
coverage = load("P12/v34")["new"]
assert Counter(v["source"] for v in coverage.values()) == dict(
    GitHub=19, EUSES=11, Enron=13
)
for side in "ab":
    blank = load("P12/reviewer_" + side)
    assert len(blank) == len({r["unit_id"] for r in blank}) == 86 and all(
        not v for r in blank for k, v in r.items() if k != "unit_id"
    )
print("P12 0/86 pending")
psr = load("P04/psr_v")
slots = {tuple(r[:-1]): r[-1] for r in psr["slots"]}
assert len(slots) == 2806
groups = defaultdict(list)
for (c, s, l, t, i, a), u in slots.items():
    if a == "H":
        continue
    h = slots[c, s, l, t, i, "H"]
    src = (
        coverage[t]["source"]
        if c == "T2"
        else "GitHub" if c in ("strict", "delivered") else "dev"
    )
    for source in [src] + (["All"] if c == "T2" and s.startswith("B") else []):
        for layout in [l, "combined"]:
            groups["/".join([c, source, layout, s])].append((u, h, u * h))
metrics = load("P04/psr_m")
strata = defaultdict(list)
for (c, s, l, t, i, a), u in slots.items():
    if (c, s, a) == ("T2", "OpenAI", "U"):
        strata[t.rsplit("_", 1)[0], l].append((u, slots[c, s, l, t, i, "H"]))
assert len(strata) == 16
bounds = [
    (max(0, sum(map(sum, z)) - len(z)), min(map(sum, zip(*z)))) for z in strata.values()
]
assert list(map(sum, zip(*bounds))) == [27, 27]
for row in metrics:
    if row["cohort"] in ("strict", "T2") and row["system"] == "OpenAI":
        assert float(row["p_ge"]) >= 0.05
assert len(metrics) == len(groups) == 165
rates = {}
for r in metrics:
    key = r["id"]
    z = groups[key]
    n = len(z)
    u, h, k = map(sum, zip(*z))
    assert [n, u, h, k] == [int(r[j]) for j in "nuhk"]
    rates[key] = (k / n, u * h / n**2)
    for col, v in zip(
        ["PSR", "E_rate", "U", "H", "delta"],
        [*rates[key], u / n, h / n, k / n - u * h / n**2],
    ):
        near(r[col], v)
    near(
        r["p_ge"],
        sum(math.comb(u, j) * math.comb(n - u, h - j) for j in range(k, min(u, h) + 1))
        / math.comb(n, h),
    )
ledger = load("LineD/v35_unified_s")
rev = {
    frozenset((a, b))
    for a, b in combinations(rates, 2)
    if a.rsplit("/", 1)[0] == b.rsplit("/", 1)[0]
    and (rates[a][0] - rates[b][0]) * (rates[a][1] - rates[b][1]) < 0
}
assert len(rev) == 2 and rev == {
    frozenset(r["group"] + "/" + s for s in r["systems"])
    for r in ledger["P04"]["reversals"]
}
for src, counts in [("GitHub", [8, 19]), ("All", [21, 43])]:
    assert [
        len(
            {
                v[l]
                for t, v in psr["healthy_hashes"].items()
                if src in ("All", coverage[t]["source"])
            }
        )
        for l in ["B", "Astar"]
    ] == counts
print("P04 2806 slots / 165 rows / 2 reversals")
grader = load("P13_P03/grader_final_s")
assert len(grader) == 24
(row,) = [r for r in grader if r["strategy"] == "S5_DomainSafe" and r["K"] == "24"]
assert float(row["FAR"]) == 3 / 96 and float(row["FRR"]) == 0
hist = load("P13_P03/grader_final_c")["history"]
for key, n in dict(slots=144, old_stop24=60, scanned=3520, skipped=64).items():
    assert (
        sum(hist[b][key] for b in ("Q08A", "Q08B", "Q08C", "T4", "Q15C"))
        == hist["all"][key]
        == n
    )
assert (
    hist["all"]["K24"]["stopped"]
    == hist["all"]["K24"]["changed_vs_historical_main"]
    == 0
)
history = load("P13_P03/history")
assert sum(int(r["n"]) for r in history) == 296
for r in history:
    assert len(r) == 9 and sum(map(int, list(r.values())[2:])) == int(r["n"])
assert (
    sum(
        int(r["no_valid_decision_or_unlogged_missing"])
        for r in history
        if r["batch"].startswith("Q08")
    )
    == 5
)
assert Counter(r["protocol"] for r in load("P13_P03/frozen")["slots"]) == {
    "Strict": 32,
    "Auto-KEEP": 32,
}
print("P13/P03 24 rows / 60 to 0 / 296 slots / 64 frozen")
alignment = load("LineA/alignment")
ck = load("LineA/frozen")["slots"]
assert len(ck) == len(alignment["checks"]) == 76 and Counter(
    r["batch"] for r in ck
) == {"primary_32": 32, "extension_44": 44}
diff = []
for r in ck:
    for k, v in alignment["checks"][r["slot_id"]].items():
        assert r[k + "_sha256"] == v["selected"]
        if v["selected"] != v["p01"]:
            assert k == "prompt" and r["state"] == "K"
            diff.append(r["slot_id"])
assert len(diff) == 16 and sorted(diff) == sorted(
    alignment["primary_extra_final_period"]
)
audit = load("LineA/c_")
assert set(audit["slots"]) == {v["slot_id"] for v in ck if v["state"] == "C"}
for r in audit["slots"].values():
    assert r["results"] == dict(
        blank="FAIL", constant="FAIL", gold="PASS", equivalent="PASS"
    )
risk = [r for r in audit["slots"].values() if r["ambiguous_or_underdetermined"]]
assert (
    Counter(r["layout"] for r in risk) == {"A*": 6, "B": 1}
    and len({r["task"] for r in risk}) == 6
)
assert (
    alignment["dry_run"]["processed"] == 76 and not alignment["dry_run"]["infra_errors"]
)
print("Line A 32+44 / 38 four-state checks / 7 risks")
timeline = load("LineB/t7a")
seq = sorted(timeline["slots"], key=lambda r: r["start"])
assert [r["status"] for r in seq] == ["completed_delivered"] * 23 + [
    "infra_error_delivered"
] * 3 + ["infra_error_empty"] * 50
for a, b, v in [(0, 23, 123.058), (23, 26, 118.396), (26, 76, 7.1405)]:
    near(median(r["wall_time_sec"] for r in seq[a:b]), v)
streak = 0
for r in sorted(seq, key=lambda r: r["locked_at"]):
    streak = streak + 1 if r["exit_code"] else 0
    if streak == 3:
        break
assert sum(v["start"] > r["locked_at"] for v in seq) == 48
refs = load("LineB/cross")
ds = load("LineB/frozen")["slots"]
assert (
    len(ds) == 76
    and {
        v["slot"]: [v[k + "_sha256"] for k in ("input", "prompt", "contract")]
        for v in ds
    }
    == refs["T7A"]
    == refs["T7B"]
)
print("Line B 23+3+50 / 48 stopped in replay / 228 matches")
rec = ledger["reconciliation"]
verified = rec["verified_slots"]
crop = load("LineD/frozen")["slots"]
assert len(verified) == 52 and len({r["family"] for r in verified}) == 5
assert len(crop) == 26 and Counter(r["reason"] for r in load("LineD/excluded")) == {
    "size": 4,
    "reprojected": 2,
}
tasks = {r["task"] for r in crop}
assert len(tasks) == 13 and {
    (r["task"], r["layout"], r["arm"]) for r in verified
} == set(product(tasks, ["A*", "B"], "UH"))
for r in verified:
    assert (
        r["verified"]
        and [r[k + "_sha256"] for k in ("input", "prompt", "instruction")]
        == refs["T7B"][r["t7b_id"]]
    )
for r in crop:
    assert (
        r["layout"] == "B_crop"
        and [r["prompt_sha256"], r["instruction_sha256"]]
        == refs["T7B"][r["task"] + "_B_" + r["arm"]][1:]
    )
scores = defaultdict(lambda: defaultdict(list))
for (c, s, l, t, i, a), u in slots.items():
    if (c, s, a) == ("T2", "OpenAI", "U"):
        scores[t.rsplit("_", 1)[0]][l].append(u * slots[c, s, l, t, i, "H"])
diffs = [mean(v["B"]) - mean(v["A*"]) for v in scores.values()]
assert len(diffs) == 8
near(mean(diffs), 0.0625)
near(
    mean(
        abs(sum(a * b for a, b in zip(sign, diffs))) >= abs(sum(diffs)) - 1e-10
        for sign in product((-1, 1), repeat=8)
    ),
    0.75,
)
near(mean(mean(v["B"] + v["A*"]) for v in scores.values()), 0.71875)
near(rates["T2/GitHub/combined/OpenAI"][0], 27 / 38)
assert len(load("LineD/v35_unified_t")) == 165
print("Line D 52/52 / 26 pending / T7B 27/38 / family 71.875% / p=.75")
print("PASS privacy allowlist, policy gates, model_calls=0")
