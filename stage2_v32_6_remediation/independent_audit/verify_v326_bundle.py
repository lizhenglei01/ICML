"""Offline, standard-library review. No workbook access."""

import ast, csv, hashlib, json, py_compile, re, runpy, tempfile
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
root = Path(__file__).resolve().parents[1]
A, B, C = [next(root.glob("track" + t + "_*")) for t in "ABC"]


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def table(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def integrity(tmp):
    bad = re.compile(
        r"""(?i)/(?:home|media|mnt|Users|root|Volumes|tmp|opt|workspace)/|file://[a-z/]|sk-[\w-]{16,}|gh[pousr]_[\w]{20,}|github_pat_\w{20,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|authorization|access[_-]?token|secret|token)["']?\s*[:=]\s*["']?[\w-]{8,}|bearer\s+[\w.-]{16,}"""
    )
    manifest = root / "SHA256SUMS.txt"
    lines = []
    for i, p in enumerate(sorted(root.rglob("*"))):
        assert (
            not p.is_symlink()
            and not p.name.lower().startswith("private_")
            and p.name != "__pycache__"
        ), p
        if p.is_dir():
            continue
        assert p.suffix in {".py", ".md", ".json", ".csv"} or p == manifest, p
        s = p.read_text(encoding="utf8")
        assert "\0" not in s and not bad.search(s), p
        if p.suffix == ".py":
            py_compile.compile(str(p), cfile=str(tmp / f"{i}.pyc"), doraise=True)
        if p != manifest:
            lines.append(f"{sha(p)}  {p.relative_to(root)}")
    assert sorted(lines) == sorted(manifest.read_text().splitlines())
    print(len(lines), "hashes OK, clean text and compilation")


def track_a():
    # Execute the two production checks without importing workbook dependencies.
    tree = ast.parse((A / "judge_v326.py").read_text())
    tree.body = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name in ("check_errors", "check_batch")
    ]
    env = {}
    exec(compile(tree, "judge_v326.py", "exec"), env)
    base = {"J1": "#DIV/0!"}
    results = {}
    for name, expected, seen in [
        ("static", base, base),
        ("gone", base, {}),
        ("partial", dict(base, J2="#N/A"), base),
        ("code", base, {"J1": "#REF!"}),
        ("moved", base, {"J2": "#DIV/0!"}),
        ("missing", base, None),
        ("astar", base, base),
        ("added", {}, base),
    ]:
        try:
            env["check_batch"](
                {"k": name == "astar"},
                {"k": 1},
                {} if seen is None else {"k": seen},
                expected,
                {"X1"},
            )
        except ValueError:
            results[name] = "REJECT"
        else:
            results[name] = "PASS"
    s = load(A / "selftest.json")
    assert (
        s["contract"]
        == results
        == {n: "PASS" if n == "static" else "REJECT" for n in results}
    )
    assert s["model_calls"] == s["new_unseals"] == s["leak_hits"] == 0
    prompts = load(A / "prompt_parity.json")
    assert len(prompts) == s["dev03_prompts"] == 8
    assert {(p["layout"], p["state"]) for p in prompts} == {
        (l, k) for l in ("B", "Astar") for k in "CKUH"
    }
    assert all(
        p["expected"] == p["actual"] and re.fullmatch("[0-9a-f]{64}", p["actual"])
        for p in prompts
    )
    route = load(A / "route.json")
    assert (
        route["output_parity"]
        and set(route["families"]) == {f"dev_0{i}" for i in range(1, 5)}
        and s["dev4"] == 4
    )
    assert all(
        r["canonical_match"] and r["B_U_731_match"] and 731 in r["matched_seeds"]
        for r in route["families"].values()
    )
    assert s["external"] == ["failed", "success"] and load(
        A / "external_summary.json"
    ) == dict(
        first=dict(status="failed", slots=0), second=dict(status="success", slots=8)
    )
    print("A: contract 1/7, prompts 8/8, route 4/4, external 0/8 slots")


def track_b(tmp):
    m = runpy.run_path(str(B / "summarize_v326.py"))
    mut = load(B / "mutation_test_results.json")
    assert (
        mut["passed"]
        and mut["missing"] == "未核实"
        and m["aggregate"]({}) == ["未核实"] * 5
    )
    (tmp / "step2").mkdir()
    for case, (n, reason) in zip(
        mut["cases"],
        [(0, "endpoint"), (37, "contaminated closure"), (37, "endpoint")],
        strict=True,
    ):
        r = dict(
            version="M2+_v325_step2",
            eligible=1,
            strict_count=1,
            terminal_fallback=False,
            selected=None,
            items=[],
            H_alarms=n,
            attempts=[dict(target="S!B2", reject=reason)],
        )
        p = tmp / "step2/C999.json"
        p.write_text(json.dumps(r))
        m["main"](tmp, tmp)
        missing, actual = load(tmp / "exported_funnel_v325.json")
        assert missing["status"] == "未核实" and actual["trace_sha256"] == sha(p)
        assert (
            actual["H_alarms"] == n == case["H_alarms"]
            and actual["attempt_reasons"] == {reason: 1}
            and case["reject"] == reason
        )
        assert (
            sha(tmp / "funnel.md") == case["markdown"]
            and hashlib.sha256((tmp / "funnel.csv").read_text().encode()).hexdigest() == case["csv"]
        )
        assert table(tmp / "funnel.csv")[0]["H_alarms"] == "未核实"
    rows = load(B / "exported_funnel_v325.json")
    assert [(r["step"], r["family"]) for r in rows] == [
        (s, f) for s in ("step1", "step2") for f in ("C058", "C063")
    ]
    csvrows = table(B / "funnel.csv")
    for r in rows:
        (line,) = [
            l for l in csvrows if (l["阶段"], l["编号"]) == (r["step"], r["family"])
        ]
        assert [int(line[k]) for k in ("候选", "尝试", "H_alarms", "槽数")] == [
            r[k] for k in ("eligible", "attempts", "H_alarms", "slots")
        ]
        assert (
            sum(r["attempt_reasons"].values())
            == r["attempts"]
            == r["eligible"] - r["unattempted"]
        )
    for a, b in zip(rows[:2], rows[2:]):
        assert (
            a["derived"]["H_alarms"]["step2_same_canonical"] == b["trace_sha256"]
            and a["H_alarms"] == b["H_alarms"]
        )
    d = load(B / "c058_three_stage_diagnosis.json")
    reason = "shared rebuild: rebuild ValueError"
    assert (
        Counter(x["reject"] for x in d["attempts"])
        == d["first_rejections"]
        == {"endpoint": 3, "contaminated closure": 3, reason: 2}
    )
    assert len(d["attempts"]) == rows[0]["attempts"] == rows[2]["attempts"] == 8
    assert len(d["rebuild"]) == 2 and {x["target"] for x in d["rebuild"]} == {
        x["target"] for x in d["attempts"] if x["reject"] == reason
    }
    for x in d["rebuild"]:
        assert x["cause"] == "B_vertical_headings_differ" and any(
            v.startswith("series_audit.py:") for v in x["source"]
        )
        assert (
            x["B"]["distinct_headings"] == 12
            and not x["B"]["interior"]
            and not x["baseline_overlap"]
        )
    assert len(d["alarms"]["full"]) == 10 and d["alarms"]["scoped"] == {
        "Trend (IS)": [],
        "Trend (BS)": [],
    }
    assert all(
        d["controls"][k]["slots"] == 0
        for k in ("strict_full_workbook", "sheet_exact_map", "sheet_series_precheck")
    )
    print("B: dynamic mutations 0/37 and missing OK, C058 3+3+2, scoped slots 0")


def track_c():
    for name in ("c063_unsupported_combos", "c063_terminal32_single_factor"):
        data = load(C / (name + ".json"))
        assert table(C / (name + ".csv")) == [
            {k: str(v) for k, v in r.items()} for r in data["rows"]
        ]
        if name.endswith("combos"):
            x, y = data["rows"]
            assert (x["functions"], y["functions"]) == ("ABS", "ABS,IFERROR")
            assert (
                x["count"] == data["abs_only"] == 154
                and y["count"] == 77
                and x["count"] + y["count"] == data["total"] == 231
            )
    ab = load(C / "abs_only_ablation.json")
    a, b = ab["original"], ab["abs_only"]
    assert (a["unsupported"], b["unsupported"]) == (231, 77)
    assert b["parsed"] - a["parsed"] == ab["recovered"] == 154
    for r in (a, b):
        assert (
            r["pairs"] == r["strict_candidates"] == r["attempted"] == 0
            and sum(r["static_rejections"].values()) == r["parsed"]
        )
    assert (
        data["diagnostic_only"] and data["interior"] == 32 and len(data["rows"]) == 64
    )
    for i in range(1, 33):
        a, b = [r for r in data["rows"] if r["point"] == f"T{i:02}"]
        assert a["injection_sha256"] == b["injection_sha256"]
        for r, rule, hits, other in [(a, "original", 0, 0), (b, "relaxed", 1, 37)]:
            assert (
                r["rule"] == rule
                and r["U_hits_target"] == hits
                and r["H_orig_alarms"] == r["U_other_alarms"] == other
            )
            assert r["other_equals_H"] == 1 and r["unique_hit"] == 0
    print(
        "C: 231=154+77, recovered 154, candidates/pairs 0, hits 0->32, other per point 0->37, unique 0->0"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        integrity(tmp)
        track_a()
        track_b(tmp)
        track_c()
