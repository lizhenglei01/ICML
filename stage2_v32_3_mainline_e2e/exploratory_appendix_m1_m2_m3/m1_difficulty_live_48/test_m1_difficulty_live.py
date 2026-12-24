import ast, html, re, zipfile, csv
from export import *
from live import pre, values


def privacy(paths):
    src = ast.parse(
        (D / "v31_3_frozen_dev24/desensitize_and_build_dev24.py").read_text()
    )
    aliases = next(
        ast.literal_eval(n.value)
        for n in src.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ALIASES"
    )
    terms = [x for vs in aliases.values() for x in vs]
    names = re.compile(
        r"(?<![a-z])(?:" + "|".join(map(re.escape, terms)) + r")(?![a-z])", re.I
    )
    sensitive = re.compile(
        r'(?i)sk-[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|Bearer\s+[\w.\-]{16,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|(?:api[_-]?key|password|access_token)\s*["\x27]?\s*[:=]\s*["\x27][^"\x27]{8,}|/(?:home|media|mnt|tmp|root|Users|var|opt)/|[a-z]:\\\\Users\\\\'
    )

    def check(x):
        x = html.unescape(x)
        x = re.sub(
            r'(?i)typeface="[M]icrosoft [^"]+"|[M]icrosoft Excel Compatible|[M]icrosoft Yi Baiti|schemas\.[m]icrosoft\.com|urn:schemas-[m]icrosoft-|http[s]?://(?:www\.)?[m]icrosoft\.com',
            "",
            x,
        )
        for pat in [names, sensitive]:
            hit = pat.search(x)
            assert not hit, (str(p.relative_to(M)), hit.start(), pat == names)

    for p in paths:
        if p.suffix == ".xlsx":
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    check(n)
                    check(z.read(n).decode())
        else:
            check(p.read_text())


def test_m1():
    assert pre() == load(M / "locked_inputs.json")
    live, base = records()
    assert len(list(M.glob("slots/*"))) == len(list(M.glob("slots/*/start.json"))) == 48
    expected = {(p, f["tier"], f["version"], f["arm"]) for p in models for f in pre()}
    events = []
    missing = []
    unknown = []
    for d in M.glob("slots/*"):
        r = load(d / "record.json")
        p = r["provider"]
        f = load(d / "start.json")
        expected.remove((p, r["tier"], r["version"], r["arm"]))
        assert r["model"] == f["model"] == models[p]
        if r["runtime_models"]:
            assert r["actual_model"] == models[p] and set(r["runtime_models"]) == {
                models[p]
            }
        else:
            assert (
                p == "deepseek"
                and r["adapter_error"] == "URLError"
                and r["actual_model"] is None
                and not r["first_submission"]
            )
            unknown.append(d.name)
        if p == "codex":
            assert r["effort"] == "medium"
        if p == "deepseek":
            assert (
                len(r["runtime_models"])
                == len(r["usage"])
                == r["api_requests"] - int(r["adapter_error"] == "URLError")
            )
        events.extend([(f["start"], 1, p), (f["start"] + r["seconds"], -1, p)])
        assert (
            {a.name: sha(a) for a in (d / "first_submission").iterdir()}
            == load(d / "hashes.json")
            == r["first_submission"]
        )
        if not r["first_submission"]:
            assert (
                p == "deepseek"
                and r["adapter_error"] == "URLError"
                and r["edits"] is None
            )
            missing.append(d.name)
        else:
            assert set(r["first_submission"]) == {"output.xlsx", "decision.json"}
        w = d / "workdir"
        assert (
            sha(w / "workbook.xlsx") == r["sha"]
            and sha(w / "prompt.txt") == r["prompt"]
        )
        if r["first_submission"]:
            a, b = values(w / "workbook.xlsx"), values(
                d / "first_submission/output.xlsx"
            )
            assert r["edits"] == sorted(
                k for k in a.keys() | b.keys() if a.get(k) != b.get(k)
            )
        g = load(d / "primary_r_cf.json")
        assert (
            sha(keypath(r)) == g["key_hash"]
            and g["first_submission"] == r["first_submission"]
            and g["primary_status"] != "stopped_missing_evidence"
        )
        u = load(d / "dual_cf.json")
        assert type(u["dual_pass"]) == bool
        k = load(M / "annotations" / (d.name + ".json"))
        if g["scores"]["tol_1e-10"]["StaticStrict"]:
            ev = k["evidence"]
            assert len(ev) == 7 and all(z["valid"] for z in ev)
            m = load(keypath(r))
            leaves = list(dict.fromkeys(l for q in m["probes"] for l in q))
            base_values = [a[l][1] for l in leaves]
            assert [z["inputs"] for z in ev] == [
                dict(zip(leaves, q))
                for q in [base_values] + select(base_values, ["real"] * 2, 6)
            ]
            for z in ev:
                assert (
                    len(z["observed"]) == len(z["reference"]) == len(m["reference"][0])
                )
                assert z["match"] == all(
                    close(x, y) for x, y in zip(z["observed"], z["reference"])
                )
            assert k["verdict"] == ("PASS" if all(z["match"] for z in ev) else "FAIL")
        else:
            assert k == dict(verdict="FAIL", reason="static_gate")
    assert not expected
    assert len(list(M.glob("annotations/*.json"))) == 192
    assert len(load(M / "failure_analysis.json")) == sum(
        "target" in r for r in live + base
    )
    peak = 0
    counts = collections.Counter()
    for _, delta, p in sorted(events):
        counts[p] += delta
        peak = max(peak, sum(counts.values()))
        assert counts[p] <= 3 and peak <= 9
    assert [
        json.loads(line)
        for line in Path("deidentified_m1_48_slots.jsonl").read_text().splitlines()
    ] == live
    tab = summary(live + base)
    assert tab == load(M / "m1_comparison.json")
    assert list(csv.DictReader(open("m1_comparison.csv"))) == [
        {k: str(v) if v != None else "" for k, v in r.items()} for r in tab
    ]
    for r in load(C / "baseline_summary.json"):
        if r["status"] not in ["R_CF", "Dual_CF"]:
            continue
        q = next(
            x
            for x in tab
            if x["method"] == r["method"]
            and x["tier"] == r["tier"]
            and x["version"] == x["arm"] == "all"
        )
        assert (
            q["tol_1e-10_" + r["status"] + "_PSR"] == r["PSR"]
            and q["H_edit"] == r["H_harm"]
            and q["tol_1e-10_" + r["status"]] == r["CKUH_delivery"]
        )
    paths = [
        p
        for p in M.rglob("*")
        if p.is_file()
        and p.suffix in [".xlsx", ".json", ".jsonl", ".csv", ".md", ".txt", ".log"]
    ]
    privacy(paths)
    result = dict(
        attempts=len(live),
        submission_hashes=2 * (48 - len(missing)),
        verified_models=48 - len(unknown),
        missing=sorted(missing),
        unverified=sorted(unknown),
        peak=peak,
        leaks=0,
        complete=not missing and not unknown,
    )
    dump(M / "audit.json", result)
    print(json.dumps(result))
    if "--audit-only" not in sys.argv:
        assert result["complete"], "Incomplete submissions or unverified models"


if __name__ == "__main__":
    test_m1()
