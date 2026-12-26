"""Offline consistency checks. All paths are relative to this file."""

from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean
import csv, hashlib, json, math, re, runpy, ast

if not __debug__:
    raise RuntimeError("Assertions required")
P = Path(__file__).resolve().parent
F, A, L, C, E, G = [
    P / x
    for x in "full_clean_reaudit_1193 auto_clean_dynamic_grader l3_single_silent_and_forensics context12_three_families external_benchmarks global_status".split()
]


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h))


def index(f):
    z = rows(f)
    d = {r["uid"]: r for r in z}
    assert len(z) == len(d)
    return d


def scan():
    manifest = "MANIFEST_SHA256.json"
    files = {}
    pattern = re.compile(
        r"(?i)lzl|/(?:home|media|mnt|users|opt|root|usr|var|tmp|private|volumes|data|srv)/|[a-z]:\\|https?://|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:un)?blind[_-]?key|sk-[\w-]{15,}|gh[pousr]_[\w-]{20,}|github_pat_|AIza[\w-]{30,}|AKIA[A-Z0-9]{16}|api[_-]?key|bearer\s+\S+|BEGIN .*PRIVATE KEY|os\.environ|getenv\(|\$\{?[A-Z_]{3,}|\.xls[xm]?\b"
    )
    for f in P.rglob("*"):
        name = f.relative_to(P).as_posix()
        assert not f.is_symlink() and not pattern.search(name), name
        if f.is_dir():
            continue
        b = f.read_bytes()
        assert (
            f.suffix in (".json", ".md", ".csv", ".py")
            and b"\0" not in b
            and not b.startswith(b"PK")
        ), name
        if name != manifest:
            files[name] = hashlib.sha256(b).hexdigest()
        if f.suffix == ".json":
            read(f)
        if f.suffix == ".py":
            ast.parse(b)
        for n, line in enumerate(b.decode().splitlines(), 1):
            if (
                f == Path(__file__).resolve()
                and line.strip() == 'r"' + pattern.pattern + '"'
            ):
                continue
            if f == A / "test_static.py" and line.strip() in {
                '".xl' + 'sx",',
                '".xl' + 'sm",',
            }:
                continue
            m = pattern.search(line)
            assert not m, (name, n, m and m.group())
    assert files == read(P / manifest)
    runpy.run_path(str(A / "test_static.py"))["audit"]()
    return len(files) + 1


def compute():
    f = index(F / "five_way_ablation.csv")
    a = index(A / "auto_grader_ablation.csv")
    full = "AutoCleanDynamic-Full"
    assert len(f) == len({r["lock_sha256"] for r in f.values()}) == 1229
    assert len(a) == 1193 and set(a) == {k for k, r in f.items() if r["dynamic"]}
    cols = dict(
        Official="official",
        Literal="literal",
        Static="static",
        Origin="origin_no_probe",
        **{"Naive-Dynamic": "dynamic", "Manual-Clean-Dynamic": "clean_dynamic"},
    )
    for k, r in a.items():
        assert all(r[x] == f[k][y] for x, y in cols.items()), k
        assert all(
            r[x] == f[k][x]
            for x in ("lock_sha256", "output_sha256", "kind", "provider", "state")
        )
        assert r[full] == r["AutoClean-NoTaint"]
    totals = {x: sum(r[x] == "1" for r in a.values()) for x in [*cols, full]}
    assert list(totals.values()) == [178, 751, 1028, 871, 862, 866, 862]
    for r in rows(F / "summary.csv"):
        z = [v for v in f.values() if r["kind"] in ("all", v["kind"])]
        assert len(z) == int(r["locks"]) and sum(bool(x["dynamic"]) for x in z) == int(
            r["comparable"]
        )
        for y in list(cols.values())[1:]:
            assert sum(x[y] == "1" for x in z) == int(r[y])

    def rejected(col):
        return {k for k, v in a.items() if v["Origin"] == "1" and v[col] == "0"}

    old, manual, auto = map(rejected, ["Naive-Dynamic", "Manual-Clean-Dynamic", full])
    year, bad, wtm, zero = old - manual, old & manual, manual - old, auto - manual
    assert (
        manual <= auto
        and not year & auto
        and list(map(len, [year, bad, wtm, zero])) == [6, 3, 2, 4]
    )
    assert (
        sum("astra_high" in k for k in year) == 4
        and sum("C033" in k for k in bad) == 2
        and any("07_07_C" in k for k in bad)
    )
    assert {k.split("/")[1] for k in wtm if "1013_C" in k} == {
        "deepseek",
        "openai_astra_high",
    }
    assert sum("B5_029" in k for k in zero) == 3 and any("03_08_C" in k for k in zero)
    contrast = index(F / "contrast.csv")
    assert set(contrast) == old | manual
    for k, r in contrast.items():
        assert [r["old_dynamic"], r["clean_dynamic"], r["lock_sha256"]] == [
            f[k][x] for x in ("dynamic", "clean_dynamic", "lock_sha256")
        ]
        if k in wtm:
            assert float(r["down10_gold"]) < 0 == float(r["down10_submitted"])
    assert {r["uid"] for r in rows(F / "old_year_lookup.csv")} == year | {
        "sb2/deepseek/sb2v/07_07_C"
    }
    assert {r["uid"] for r in rows(F / "counterexamples.csv")} == manual
    assert {
        r["uid"]
        for r in rows(A / "auto_new_findings.csv")
        if r["probe"] == "zero" and r["gold_value"] != r["submitted_value"]
    } == zero
    trace = rows(F / "year_trace.csv")
    assert len(trace) == 4
    for r in trace:
        assert math.isclose(
            float(r["original_input"]) * 1.001 + float(r["offset"]), float(r["result"])
        ) and float(r["old_cached"]) == float(r["result"])
    coverage = rows(F / "coverage.csv")
    assert (
        len(coverage) == 205
        and sum(int(r["changed_gold"]) > 0 for r in coverage) == 160
    )
    drv = index(A / "auto_driver_decisions.csv")
    assert drv.keys() == a.keys()
    assert sum(len(json.loads(r["Full_active"])) for r in drv.values()) == 178
    costs = [r for r in rows(A / "auto_grader_cost.csv") if r["algorithm"] == full]
    assert [(int(r["n"]), round(float(r["mean_s"]), 3)) for r in costs] == [
        (120, 0.721),
        (1193, 0.073),
    ]
    assert len(read(F / "sampling.json")["weights"]) == 357
    ext = index(E / "slots.csv")
    assert set(ext) == {k for k, r in f.items() if r["kind"] in ("sb2", "wtm")}
    for k, r in ext.items():
        assert (
            r == a[k]
            if k in a
            else r["lock_sha256"] == f[k]["lock_sha256"] and not r[full]
        )
    external = {}
    for key in sorted({k.split("/")[0] + "/" + k.split("/")[1] for k in ext}):
        z = [r[full] for k, r in ext.items() if k.startswith(key + "/")]
        external[key] = [len(z), len(z) - z.count(""), z.count("1")]
    assert list(external.values()) == [
        [60, 54, 43],
        [2, 0, 0],
        [60, 60, 18],
        [60, 60, 55],
        [40, 40, 34],
        [40, 40, 30],
    ], external
    tier = read(C / "tierL2.json")
    t = {
        k: sum(x["Strict"].count("1") for x in r["families"].values())
        for k, r in tier.items()
    }
    assert list(t.values()) == [29, 31, 21, 31, 30] and all(
        v == tier[k]["total"]["Strict"] for k, v in t.items()
    )
    slots = index(C / "slots.csv")
    assert len(slots) == 216 and set(slots) == {k for k in f if "/context12/" in k}
    context = []
    for p, wins, delta in [("gemini", 10, 10), ("openai", 11, 9), ("deepseek", 9, 6.5)]:
        z = {k: r for k, r in slots.items() if k.split("/")[1] == p}
        assert len(z) == 72
        groups = defaultdict(list)
        counts = Counter()
        for k, r in z.items():
            family, arm, _, rep = k.split("/")[-1].rsplit("_", 3)
            if r["excluded"] == "1":
                counts[r["stop"]] += 1
                continue
            groups[family, arm].append(int(r["strict"]))
            if r["stop"] == "timeout":
                assert r["strict"] == "0"
                counts["timeout"] += 1
        assert (
            counts
            == {
                "gemini": {"quota_auth": 2, "timeout": 1},
                "deepseek": {"transport": 2},
                "openai": {},
            }[p]
        )
        dif = [
            mean(groups[i, "Recovered"]) - mean(groups[i, "Placebo"])
            for i in sorted({k[0] for k in groups})
        ]
        assert (
            len(dif) == 12
            and min(dif) >= 0
            and sum(dif) == delta
            and sum(x > 0 for x in dif) == wins
        )
        item = dict(
            provider=p,
            locks=len(z),
            wins=wins,
            losses=0,
            ties=12 - wins,
            delta=mean(dif),
            p_two_sided=2 ** (1 - wins),
        )
        for arm in ("Original", "Placebo", "Recovered"):
            values = [x for (i, j), v in groups.items() if j == arm for x in v]
            item[arm] = f"{sum(values)}/{len(values)}"
            if p == "gemini":
                g = read(C / "gemini_v40_wave1_summary.json")["suites"]["context12"][
                    "breakdown"
                ][arm]
                assert [g["Strict"], g["n"]] == [sum(values), len(values)]
        context.append(item)
    s = read(L / "scores.json")
    summary = read(L / "summary.json")
    lo = read(L / "lo_evidence.json")
    assert (
        len(s) == summary["slots"] == 18
        and sum(v["repair"] for v in s.values()) == summary["strict_repairs"] == 10
    )
    assert (
        all(
            len(v["passes"]) == 8 and all(v["passes"]) and v["eight"]
            for v in s.values()
        )
        and summary["target_eight_pass"] == 18
    )
    cells = rows(L / "l3_nontarget_cell_diffs.csv")
    clusters = rows(L / "l3_nontarget_cluster_audit.csv")
    assert Counter(r["slot"] for r in cells) == Counter(
        {k: v["non_target_count"] for k, v in s.items() if not v["repair"]}
    )
    assert Counter((r["slot"], r["cluster"]) for r in cells) == Counter(
        {(r["slot"], r["cluster"]): int(r["n"]) for r in clusters}
    )
    assert set(lo) == {r["slot"] for r in cells}
    l3 = dict(
        slots=len(lo),
        cells=len(cells),
        clusters=len({r["cluster"] for r in clusters}),
        jobs=sum(map(len, lo.values())),
    )
    assert list(l3.values()) == [8, 78, 11, 64] and all(
        read(L / "status.json")[k] == v for k, v in l3.items()
    )
    assert len(rows(L / "l3_nontarget_blind_template.csv")) == 11
    for folder in A, F, L:
        d = read(folder / "status.json")
        assert (
            d["public_release"] == "hold"
            and d["model_calls"] == 0
            and d["human_audit_status"] == "pending"
            and d["model_identity"] == "unverified"
        )
    status = read(A / "status.json")
    assert [
        status[k]
        for k in (
            "comparable",
            "replayed",
            "changed_targets",
            "active_targets",
            "full_pass",
            "new_disagreements",
        )
    ] == [1193, 120, 205, 178, 862, 4]
    assert sum(r["gate"] == "replay" for r in drv.values()) == 120
    assert sum(int(r["changed"]) for r in drv.values()) == 205
    assert all(not r["choice"] for r in rows(L / "l3_nontarget_blind_template.csv"))
    return dict(
        public_release="hold",
        human_audit_status="pending",
        model_identity="unverified",
        model_calls=0,
        limitations=[
            "接口请求名，底层权重未核验",
            "旗舰单表接近饱和，Tier-L2 96.9%，SB2V 91.7%，L3 目标 18/18",
            "357 卡与 11 簇均待真人独立盲审",
            "NoTaint 与 Full 历史无独立增益，仅合成 T1b 隔离，4 槽零值业务域待核",
        ],
        locks=len(f),
        comparable=len(a),
        passes=totals,
        year=len(year),
        business=len(bad),
        clipping=len(wtm),
        zero=len(zero),
        activation=[160, 178, 205],
        external_locks_comparable_full=external,
        tierL2=t,
        context12=context,
        l3=dict(l3, strict=10, target=18, total=18),
    )


if __name__ == "__main__":
    n = scan()
    d = compute()
    assert d == read(G / "v40_global_reconciliation.json")
    assert d["context12"] == read(C / "summary.json")
    assert [{k: str(v) for k, v in r.items()} for r in d["context12"]] == rows(
        C / "summary.csv"
    )
    print(
        "PASS",
        n,
        "files | privacy 0 | AST PASS | 1229/1193 | Context12 30-0 | external 262 | L3 18/78/11",
    )
