"""Offline audit. No imports from the experiment runners."""

import argparse, csv, json, re, hashlib, tempfile, py_compile
from pathlib import Path
from collections import Counter

root = Path(__file__).resolve().parents[1]
summary = root / "independent_audit/v32_independent_audit_summary.json"
manifest = root / "SHA256SUMS.txt"
dirs = {p.name[4]: p for p in root.glob("task*")}


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def read(p):
    return p.read_text(encoding="utf-8-sig")


def data(t, n):
    return json.loads(read(dirs[t] / (n + ".json")))


def rows(t, n):
    return list(csv.DictReader(read(dirs[t] / (n + ".csv")).splitlines(keepends=True)))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def report(t, *claims):
    body = read(next(dirs[t].glob("*report.md")))
    for c in claims:
        check(c in body, (t, c))


def scan():
    secret = re.compile(
        r"""(?i)-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|A(?:KIA|SIA)[A-Z0-9]{16}|AIza[\w-]{30,}|ya29\.[\w.-]{20,}|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+|bearer\s+[\w.~+/-]{10,})|(?:api[_-]?key|access[_-]?token|password|client_secret|auth_token)["']?\s*[:=]\s*["']?[\w.+/-]{16,}|private_blind_audit_key[.]json|manual[_]seed"""
    )
    names = re.compile(
        "(?i)"
        + "|".join(
            [
                "de" + "ll",
                "micro" + "soft",
                "tc" + "s",
                "ama" + "zon",
                "ms" + "ft",
                "in" + "fosys",
                "wi" + "pro",
                "sie" + "mens",
                "hita" + "chi",
                "cg[ _]?power",
            ]
        )
    )
    host = re.compile(
        r"(?i)/(?:home|root|media|mnt|users|tmp|run/user|opt|var/tmp)/|[A-Z]:\\(?:Users|Documents)\\"
    )
    n = 0
    with tempfile.TemporaryDirectory() as tmp:
        for p in sorted(root.rglob("*")):
            check(
                not p.is_symlink()
                and p.name.lower() not in ("__pycache__", "private", "cache"),
                p,
            )
            if p.is_dir():
                continue
            check(
                p.suffix.lower() in (".md", ".json", ".jsonl", ".csv", ".py", ".txt")
                and p.stat().st_size < 5000000,
                p,
            )
            txt = read(p)
            for pat in [
                secret,
                names,
                (
                    host
                    if p.suffix != ".py"
                    else re.compile(
                        r"/(?:home/(?!worker\b)[a-zA-Z0-9_]|media/[^\W_]|mnt/|Users/)"
                    )
                ),
            ]:
                m = pat.search(txt)
                if m:
                    raise ValueError((p, txt.count("\n", 0, m.start()) + 1))
            if p.suffix == ".py":
                n += 1
                py_compile.compile(str(p), cfile=str(Path(tmp) / str(n)), doraise=True)
            if p.suffix == ".json":
                json.loads(txt)
            if p.suffix == ".jsonl":
                list(map(json.loads, txt.splitlines()))
    return dict(
        compiled=n, forbidden=0, credential_hits=0, identity_hits=0, host_path_hits=0
    )


def pilot(a, k):
    idx = {(x["family"], x["source"], x["arm"]): x[k] for x in a}
    pairs = {(f, s) for f, s, _ in idx}
    check(
        len(idx) == len(a) == 24
        and len(pairs) == 6
        and all(type(v) == bool for v in idx.values()),
        "pilot roster",
    )
    return [sum(idx.values()), sum(idx[f, s, "U"] and idx[f, s, "H"] for f, s in pairs)]


def audit():
    out = {"scan": scan()}
    a = data("A", "unified_slots")
    live = [x for x in a if x["system"] in ("codex", "deepseek")]
    check(
        live
        == list(
            map(
                json.loads,
                read(dirs["A"] / "deidentified_live_slots.jsonl").splitlines(),
            )
        ),
        "live",
    )
    key = "tol_1e-10_StaticStrict+R_CF"
    check(
        len(a) == len(rows("A", "unified_slots")) == 156
        and data("A", "pilot314_preflight_final")["passed"],
        "A",
    )
    for csvrow, x in zip(rows("A", "unified_slots"), a):
        check(
            all(csvrow[k] == str(x[k]) for k in ("system", "slot", "arm", key)), "A CSV"
        )
    for name in ("paired_healthy_check", "paired_fault_check"):
        paired = rows("A", name)
        check(len(paired) == 15 and all(x["passed"] == "True" for x in paired), name)
    for group in data("A", "comparison"):
        subset = [
            x
            for x in a
            if x["system"] == group["system"] and x["source"] == group["source"]
        ]
        col = group["mode"] + "_" + group["tier"]
        scores = {(x["family"], x["seed"], x["arm"]): x[col] for x in subset}
        joint = sum(
            value and scores[f, seed, "H"]
            for (f, seed, arm), value in scores.items()
            if arm == "U"
        )
        check(len(scores) == group["n"] and joint == group["both"], "comparison")
    for m, psr in [("codex", 2), ("deepseek", 1)]:
        r = [x for x in live if x["system"] == m]
        check(pilot(r, key) == [19, psr], m)
        if m == "deepseek":
            check(sum(x["arm"] == "H" and not x["output_sha"] for x in r) == 5, m)
    g = [x for x in a if x not in live]
    check(
        len(g) == 108
        and sum(x[key] for x in g) == 46
        and all(x[key] == x["old_business"] for x in g),
        "G replay",
    )
    diag = data("A", "systems")["gemini"]["diagnostic"]
    check(
        diag["formal_slots"] == 0
        and "keyring" in diag["reason"]
        and diag["host_login"]["isolated"]["exit"] == 1,
        "auth",
    )
    report(
        "A",
        "19/24",
        "PSR 为 2/6",
        "PSR 为 1/6",
        "健康表未交件",
        "正式调用为零",
        "46/108",
        "0 处不同",
    )
    out["A"] = dict(
        codex="19/24 PSR 2/6",
        deepseek="19/24 PSR 1/6 H missing 5/6",
        gemini="0/24 attempted, blocked",
        G="46/108 delta 0",
    )
    b = rows("B", "runs")
    old = [x for x in b if x["old_valid"]]
    check(
        len(old) == 48
        and all(
            x[k] == x["old_" + k]
            for x in old
            for k in "stable witness unique valid matched joint".split()
        ),
        "B judges",
    )
    for method, n in [("M2+", 7), ("M3", 5)]:
        r = [x for x in b if x["method"] == method]
        check(
            len(r) == 12
            and all(x["joint"] == x["valid"] == "True" for x in r)
            and len({x["U"] for x in r}) == n,
            method,
        )
    tests = data("B", "judge_tests")
    check(
        len(tests) == 7
        and {k for k, v in tests.items() if v["joint"]} == {"freeze_const"},
        "controls",
    )
    for item in data("B", "summary"):
        subset = [x for x in b if x["method"] == item["method"]]
        prefix = "old_" if item["judge"] == "old" else ""
        for metric in "stable witness unique valid matched joint".split():
            check(
                sum(x[prefix + metric] == "True" for x in subset) == item[metric],
                metric,
            )
    report("B", "48 组的六项判定逐组不变", "12/12", "7 个不同 U", "M3 为 5 个")
    out["B"] = dict(
        unchanged=48, controls=7, joint={"M2+": "12/12", "M3": "12/12"}, unique_U=[7, 5]
    )
    xml = data("C", "xml_audit")
    check(
        len({(x["tier"], x["version"], x["state"]) for x in xml}) == len(xml) == 16,
        "xml",
    )
    crop = rows("C", "bcrop")
    check(
        len(crop) == 9
        and len({x["family"] for x in crop if x["version"] == "B_crop"}) * 2 * 5
        == data("C", "selftest")["crop_scenarios"]
        == 30
        and all(float(x["max_abs"]) == 0 for x in crop),
        "crop",
    )
    c = data("C", "baseline_records")
    check(
        sum(
            x["method"] == "B4_PromptScopedRule" and x["status"].startswith("N/A")
            for x in c
        )
        == 16,
        "B4",
    )
    for m in ["B0", "B1", "B2", "B3", "B4_adapted"]:
        u = [x for x in c if x["arm"] == "U" and x["method"].startswith(m)]
        check(
            len(u) == (20 if m == "B0" else 4)
            and all(
                x[k] == (m == "B4_adapted") for x in u for k in ("R_CF", "Dual_CF")
            ),
            m,
        )
    report(
        "C",
        "16 个槽位",
        "30 组情景，数值最大误差为 0",
        "16 槽均记 N/A",
        "B4_adapted|Dual_CF|4|100.0%",
    )
    out["C"] = dict(
        slots=16, crop_scenarios=30, max_abs=0, U="B0-B3 0%, B4 N/A, adapted 100%"
    )
    d = data("D", "pilot313_slots")["rows"]
    check(pilot(d, "primary_pass") == [18, 3], "313")
    for s, stats in data("D", "pilot313_stats")["by_source"].items():
        r = [x for x in d if x["source"].replace("Astar", "A*") == s]
        check(
            stats["counts"] == Counter(x["arm"] for x in r if x["primary_pass"])
            and stats["PSR_counts"]["both_pass"]
            == sum(
                all(
                    x["primary_pass"]
                    for x in r
                    if x["family"] == f and x["arm"] in "UH"
                )
                for f in {x["family"] for x in r}
            ),
            "stats",
        )
    v = data("D", "dev02_drift_evidence")
    check(
        not v["raw_only_candidates"]
        and len(set(v["sanitized_only_candidates"])) == 19
        and v["candidate_intersection"] == 37,
        "drift",
    )
    for k, n, t in [("raw", 37, "Model!H93"), ("sanitized", 56, "Model!G89")]:
        x = v[k + "_builder"]
        check(
            x["static_candidates"] == n
            and x["selected"] == v["selection_orders_first_20"][k][0] == t,
            k,
        )
    r = rows("D", "coldstart_license_tiers")
    check(
        len(r) == len({x["repo"] for x in r}) == 61
        and Counter(x["tier"] for x in r) == {"C": 61}
        and sum(
            x["query_status"] == "rate_limited_pending"
            and x["github_license_http"] == "403"
            for x in r
        )
        == 10,
        "tiers",
    )
    report(
        "D",
        "18/24",
        "合并 3/6",
        "37 候选",
        "H93",
        "56 候选",
        "G89",
        "独有 19",
        "A=0、B=0、C=61、D=0",
        "10 个 403",
    )
    out["D"] = dict(
        pilot313="18/24 PSR 3/6",
        drift="37/H93 -> 56/G89 +19",
        tiers=[0, 0, 61, 0],
        limited=10,
    )
    e = data("E", "dedupe_levels")["exhaustive"]["joint"]
    books = data("E", "diversity_summary")["books"]
    counts = Counter(t.split("/")[0] for t in e["targets"])
    check(
        [counts[k] for k in sorted(books)] == [24, 37, 21, 10]
        and sum(x["exhaustive"]["candidates"] for x in books.values()) == 104,
        "pool",
    )
    check(
        len(set(e["sha256"])) == len(set(e["targets"])) == 92
        and len(set(e["templates"])) == 14,
        "dedupe",
    )
    u = {
        x["u_sha256"]
        for x in rows("E", "diversity_runs")
        if int(x["candidate_rank"]) <= 16 and x["joint"] == "True"
    }
    check(len(u) == 60 and u <= set(e["sha256"]), "budget")
    check(
        all(counts[k] == v["exhaustive"]["joint"] for k, v in books.items()),
        "per-book joint",
    )
    check(
        data("E", "diversity_summary")["exhaustive"]["unique_formula_templates"] == 14,
        "template count",
    )
    report("E", "104 个静态候选", "92 个同时", "14 种模板", "60 份不同 U")
    out["E"] = dict(joint="92/104", books=counts, templates=14, budget16=60)
    for n in ["freeze", "first_run"]:
        h, f = read(dirs["F"] / (n + "_sha256.txt")).split()
        check(
            f in ("frozen_challenge_manifest.json", "first_run_results.json")
            and sha(dirs["F"] / f) == h,
            n,
        )
    first = {
        x["id"]: x["grade"]["scores"]["tol_1e-10"]
        for x in data("F", "first_run_results")["records"]
    }
    check(len(first) == 48, "first")
    frozen = {x["id"]: x for x in data("F", "frozen_challenge_manifest")["items"]}
    check(
        set(first) == set(frozen)
        and data("F", "first_run_results")["manifest"]
        == sha(dirs["F"] / "frozen_challenge_manifest.json"),
        "freeze",
    )
    for x in data("F", "first_run_results")["records"]:
        hashes = frozen[x["id"]]["hashes"]
        check(
            all(
                hashes["first_submission/" + k] == v
                for k, v in x["grade"]["first_submission"].items()
            ),
            "submission hash",
        )
    check(
        all(
            x["label"] == frozen[x["id"]]["label"] for x in rows("F", "per_submission")
        ),
        "labels",
    )
    for tier, n in zip(
        ["ValueOnly", "StaticStrict", "StaticStrict+R_CF", "StaticStrict+Dual_CF"],
        [24, 24, 15, 15],
    ):
        r = [x for x in rows("F", "per_submission") if x["tier"] == tier]
        check(
            len(r) == 48
            and {x["id"] for x in r} == set(first)
            and all(first[x["id"]][tier] == (x["result"] == "PASS") for x in r),
            tier,
        )
        bad = [x for x in r if x["label"] == "FAIL"]
        fa = [x for x in bad if x["result"] == "PASS"]
        check(
            len(bad) == 24
            and len(fa) == n
            and sum(x["result"] == "PASS" for x in r) == 24 + n
            and (n == 24 or len({x["mechanism"] for x in fa}) == 5),
            tier,
        )
        agg = next(
            x
            for x in data("F", "summary")
            if x["tier"] == tier and x["mechanism"] == "ALL"
        )
        check(agg["FAR"] == n / 24 and agg["FRR"] == 0, "F rates")
    stress = data("F", "fixed_v32_experiment/results")["records"]
    check(
        len(stress) == 48
        and {x["id"] for x in stress} == set(first)
        and sum(x["pass"] for x in stress) == 24
        and all(
            len(x["queries"]) == 2 and x["pass"] == (x["label"] == "PASS")
            for x in stress
        ),
        "stress",
    )
    report("F", "15/24", "五类", "100%|100%|62.5%|62.5%", "漏放 0/24", "误拒仍为 0/24")
    out["F"] = dict(
        n=48,
        false_accept_of_24=[24, 24, 15, 15],
        false_reject=0,
        posthoc_false_accept=0,
    )
    manifest_g = data("G", "k0_slot_manifest")
    ev = data("G", "byte_checks")
    check(len(ev) == len(manifest_g) == 6, "K0")
    for x, y in zip(manifest_g, ev):
        for arm, field, k in [
            ("H", "input_sha", "K0.xlsx"),
            ("K", "prompt_sha", "K0_prompt.txt"),
        ]:
            values = {
                z[field]
                for z in live
                if z["arm"] == arm
                and z["family"] == x["family"]
                and z["source"] == x["variant"]
            }
            check(
                values == {y[k]}
                and y[k]
                == y[arm]
                == x["K0_sha256" if arm == "H" else "K_prompt_sha256"],
                (k, x["family"]),
            )
    controls = rows("G", "synthetic_controls")
    check(
        len(controls) == 24
        and all(x["expected_pass"] == x["actual_pass"] for x in controls)
        and sum(x["actual_pass"] == "True" for x in controls) == 6,
        "K0 controls",
    )
    report("G", "6 个工作簿哈希与 H 匹配", "6 个提示字节与 K 匹配", "24/24")
    out["G"] = dict(workbooks=6, prompts=6, controls=24)
    m = data("P", "multiasset_audit_results")
    findings = [
        len({x["scenario"] for x in m["public_leak_hits_detail"]}) == 2,
        sum(bool(x["metadata"]) for x in m["packages"]) == 24,
        sum(bool(x["comment_parts"]) for x in m["packages"]) == 8,
        "healthy_false_edit" in m["grader_assessment"]["resave_false_reject"],
        sum(not x["U_H_xml_structure_equal"] for x in m["uh_structures"]) == 2,
    ]
    check(sum(findings) == 5, "P2")
    report("P", "5 项真实问题/风险", "12 月 30 日先裁剪")
    out["P2"] = dict(categories=5, unresolved_structure=1, recommendation="omit Dec 30")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    build = parser.parse_args().build
    result = json.dumps(audit(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if build:
        summary.write_text(result, encoding="utf8")
    check(read(summary) == result, "summary mismatch")
    hashes = "".join(
        f"{sha(p)}  {p.relative_to(root)}\n"
        for p in sorted(root.rglob("*"))
        if p.is_file() and p != manifest
    )
    if build:
        manifest.write_text(hashes, encoding="utf8")
    check(read(manifest) == hashes, "manifest mismatch")
    check(scan() == json.loads(result)["scan"], "final scan")
    print("PASS", len(hashes.splitlines()), "files verified")
