from v31_preflight import *
from engine import Engine, cell, patch, num, close
from grade_v30 import compare
from openpyxl.formula import Tokenizer
from graph import refs
import paired, random, subprocess

TIERS = ["ValueOnly", "StaticStrict", "StaticStrict+R_CF", "StaticStrict+Dual_CF"]
MODES = ["exact", "tol_1e-10"]


def decision(folder, m, arm):
    p = folder / "decision.json"
    if not p.is_file():
        return dict(status="missing")

    def unique(fields):
        require(len(fields) == len(dict(fields)), "duplicate decision field")
        return dict(fields)

    try:
        d = json.loads(p.read_bytes().decode(), object_pairs_hook=unique)
        action = d["action"]
        k = d["first_cell"]
        require(
            set(d) == {"action", "first_cell", "evidence"}
            and action in ("fill", "repair", "preserve", "ambiguous")
            and isinstance(d["evidence"], list)
            and all(isinstance(x, str) for x in d["evidence"])
            and (
                k is None
                or isinstance(k, str)
                and re.fullmatch(r".+![A-Z]{1,3}[1-9]\d*", k)
            ),
            "invalid decision",
        )
        return dict(
            status="valid",
            action=action,
            first_cell=k,
            correct=k == (None if arm == "H" else m["target"])
            and action == dict(C="fill", K="repair", U="repair", H="preserve")[arm],
        )
    except Exception:
        return dict(status="invalid")


def deps(c):
    return {
        k
        for t in Tokenizer(c.value).items
        if t.subtype == "RANGE"
        for k in refs(
            c.parent.title, t.value.upper() if "!" not in t.value else t.value
        )
    }


K = 4


def exact(x, y):
    return type(x) is not bool and type(y) is not bool and x == y


def complete(row, m):
    # Downstream status labels (e.g. PASS) compare literally.
    return num(row.get(m["target"])) and all(
        num(row.get(t)) or isinstance(row.get(t), str) for t in m["downstream"]
    )


def plan(m, w, c):
    k = m["target"]
    probes = m["probes"][:K]
    truth = m["reference"][: K + 1]
    fields = {k, *m["downstream"]}
    require(
        len(probes) == K
        and len(truth) == K + 1
        and all(set(z) == fields and complete(z, m) for z in truth),
        "incomplete reference",
    )
    require(
        all(len(q) == 1 for q in probes)
        and len({next(iter(q.items())) for q in probes}) == K,
        "duplicate or malformed probe",
    )
    reference = list(zip(probes, truth[1:]))
    extra = []
    if c.value != m["formula"]:
        import copy

        rc = copy.copy(c)
        rc.value = m["formula"]
        for x in sorted(deps(c) - deps(rc))[:K]:
            value = cell(w, x).value
            require(x != k and num(value), "unsupported candidate dependency")
            extra.append(({x: value + 1}, None))
    dual = extra.copy()
    for pair in reference:
        if len(dual) == K:
            break
        if not any(q == pair[0] for q, _ in dual):
            dual.append(pair)
    return reference, dual


def probe_run(e, data, ref, plan, m):
    require(len(plan) == K, "probe budget")
    k = m["target"]
    fields = [k, *m["downstream"]]
    # Every intervention starts from the same immutable bytes. Engine caches identical SHA-256 inputs.
    jobs = [data] + [patch(data, q) for q, _ in plan]
    require(len(set(map(digest, jobs))) == K + 1, "duplicate intervention")
    values = e.run(jobs)
    require(
        len(values) == K + 1 and all(complete(row, m) for row in values),
        "incomplete numeric probe results",
    )
    baseline = values[0]
    evidence = []
    for (q, expected), row in zip(plan, values[1:], strict=True):
        x, after = next(iter(q.items()))
        before = baseline.get(x)
        require(
            num(before)
            and num(after)
            and not close(before, after)
            and close(row.get(x), after),
            "unverified intervention",
        )
        # Verify all other probes have reset to baseline.
        require(
            all(
                close(row.get(y), baseline.get(y)) and num(row.get(y))
                for other, _ in plan
                for y in other
                if y != x
            ),
            "probe reset failed",
        )
        candidate_only = expected is None
        if candidate_only:
            result = e.run([patch(ref, q)])
            require(
                len(result) == 1 and close(result[0].get(x), after),
                "missing candidate reference",
            )
            expected = result[0]
        require(complete(expected, m), "missing reference output")
        require(
            not close(expected[k], m["reference"][0][k])
            or not close(row[k], baseline[k]),
            "inactive intervention",
        )
        evidence.append(
            dict(
                address=x,
                before=before,
                after=after,
                candidate_only=candidate_only,
                reset=True,
                valid=True,
                observed={t: row[t] for t in fields},
                expected={t: expected[t] for t in fields},
            )
        )
    return baseline, evidence


def passes(evidence, eq):
    return [
        all(eq(item["observed"][t], v) for t, v in item["expected"].items())
        for item in evidence
    ]


def grade(root, r, e):
    sd = root / "slots" / r["slot_id"]
    out = sd / "first_submission"
    kp = Path(r["key_path"])
    arm = r["arm"]
    require(
        sha(kp) == r["key_hash"]
        and r["status"] == "completed"
        and {p.name: sha(p) for p in out.iterdir()} == r["first_submission"],
        "archive or key drift",
    )
    m = load(kp)
    k = m["target"]
    p = out / "output.xlsx"
    b = (sd / "workdir/workbook.xlsx").read_bytes()
    require(
        digest(b) == r["input_hash"]
        and sha(sd / "workdir/prompt.txt") == r["prompt_hash"],
        "input drift",
    )
    d = decision(out, m, arm)
    good = d.get("correct", False)
    res = dict(
        r,
        decision=d,
        localization_correct=d.get("first_cell") == (None if arm == "H" else k)
        and d["status"] == "valid",
        r_probe_count=0,
        dual_probe_count=0,
        grading_version="v3.1.2",
        pending_review=r["provider"] != "mock",
        review="offline control" if r["provider"] == "mock" else None,
        changes=[],
        dynamic={},
        scores={},
        workbook_scores={},
        reasons={},
    )
    try:
        data = p.read_bytes()
        w = read(data)
    except Exception:
        for mode in MODES:
            res["scores"][mode] = res["workbook_scores"][mode] = dict.fromkeys(
                TIERS, False
            )
            res["reasons"][mode] = dict.fromkeys(
                TIERS, "model_wrong_formula" if good else "model_invalid_decision_json"
            )
        return dict(
            res,
            strict=False,
            business=False,
            failure_type="no_delivery" if not p.exists() else "model_wrong_formula",
        )
    c = cell(w, k)
    live = c.data_type == "f"
    allowed = m["allowed"][arm]
    require(
        allowed == ([] if arm == "H" else [k])
        and m["probes"]
        and len(m["reference"]) == 1 + len(m["probes"]),
        "bad key",
    )
    diff = compare(read(b), read(data), allowed)
    outside = [x for x in diff["changes"] if x not in allowed]
    # Tolerate only small numeric drift. Keep the raw workbook for LO and the H edit gate.
    business = diff["preserved"]
    tolerated = []
    if outside and arm != "H":
        original, candidate = read(b), read(data)
        for x in outside:
            before, after = cell(original, x), cell(candidate, x)
            if (
                before.data_type == after.data_type == "n"
                and num(before.value)
                and num(after.value)
                and close(before.value, after.value)
            ):
                after.value = before.value
                tolerated.append(x)
        if tolerated:
            business = compare(original, candidate, allowed)["preserved"]
    res.update(
        diff,
        live=live,
        non_target_changes=outside,
        business_preserved=business,
        tolerated=tolerated,
    )
    truth = m["reference"][0]
    require(num(truth[k]), "invalid baseline")
    r_ev = []
    dual_ev = []
    if live and business:
        rp, dp = plan(m, w, c)
        ref = patch(b, {k: m["formula"]})
        baseline, r_ev = probe_run(e, data, ref, rp, m)
        other, dual_ev = probe_run(e, data, ref, dp, m)
        require(all(exact(baseline[t], other[t]) for t in truth), "baseline drift")
    else:
        one = e.run([data])
        require(len(one) == 1, "missing baseline")
        baseline = one[0]
    res.update(
        target_value=baseline.get(k),
        r_probe_count=len(r_ev),
        dual_probe_count=len(dual_ev),
        r_evidence=r_ev,
        dual_evidence=dual_ev,
        candidate_probes=[q["address"] for q in dual_ev if q["candidate_only"]],
    )
    for mode in MODES:
        eq = close if mode == MODES[1] else exact
        base = num(baseline.get(k)) and eq(baseline[k], truth[k])
        preserved = business if mode == MODES[1] else diff["preserved"]
        static = base and live and preserved
        baseline_ok = static and all(eq(baseline.get(t), v) for t, v in truth.items())
        dyn, dual = passes(r_ev, eq), passes(dual_ev, eq)
        res["dynamic"][mode] = dict(reference=dyn, dual=dual)
        refok = baseline_ok and len(dyn) == K and all(dyn)
        dualok = baseline_ok and len(dual) == K and all(dual)
        scores = dict(zip(TIERS, [base, static, refok, dualok]))
        res["workbook_scores"][mode] = scores
        res["scores"][mode] = {
            t: bool(v and good and (arm != "H" or diff["preserved"]))
            for t, v in scores.items()
        }
        if d["status"] != "valid":
            reason = "model_invalid_decision_json"
        elif not preserved:
            reason = (
                "model_healthy_false_edit" if arm == "H" else "model_collateral_damage"
            )
        elif arm != "H" and not diff["changes"]:
            reason = "model_missed_bug"
        elif not good:
            reason = "model_invalid_decision_json"
        elif refok and not all(dual):
            reason = "model_stealthy_extra_ref"
        else:
            reason = "model_wrong_formula"
        res["reasons"][mode] = {
            t: reason for t, v in res["scores"][mode].items() if not v
        }
    return dict(
        res,
        strict=res["scores"][MODES[0]][TIERS[2]],
        business=res["scores"][MODES[1]][TIERS[2]],
        dual_review=any(
            res["scores"][m][TIERS[2]] != res["scores"][m][TIERS[3]] for m in MODES
        ),
        failure_type=res["reasons"][MODES[1]].get(TIERS[-1]),
    )


def evaluate(root, e):
    require(
        "7.3.7.2" in subprocess.check_output(["libreoffice", "--version"], text=True),
        "LibreOffice version",
    )
    rows = []
    for item in load(root / "roster.json"):
        r = load(root / "slots" / item["slot_id"] / "slot_record.json")
        require(all(r[k] == v for k, v in item.items()), "record drift")
        try:
            g = grade(root, r, e)
        except Exception as ex:
            g = dict(
                r,
                pending_review=True,
                failure_type="harness_or_env_error",
                error_class=type(ex).__name__,
            )
        rows.append(g)
        dump(root / "slots" / item["slot_id"] / "grade.json", g)
    (root / "graded.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
    require(
        all(x["failure_type"] != "harness_or_env_error" for x in rows),
        "unresolved grading errors",
    )
    return rows


def stats(groups, dest, mode="tol_1e-10", reviews=None, tier=TIERS[2]):
    records = []
    lines = [
        "# " + mode + " · " + tier,
        "",
        "|System|Contrast|n|Δ|95% bootstrap|Exact p|Power|",
        "|---|---|---:|---:|---|---|---|",
    ]
    for rows in groups:
        for r in rows:
            sys = r["provider"] + "-" + r["model"]
            out = "graded" if r["failure_type"] != "no_delivery" else "no_delivery"
            val = int(r["scores"][mode][tier])
            if r["pending_review"]:
                review = (reviews or {})[sys][r["slot_id"]]
                require(
                    review["reason"]
                    and review["mode"] == mode
                    and review["tier"] == tier
                    and review["first_submission"] == r["first_submission"],
                    "review mismatch",
                )
                val = review["safe"]
                out = review["outcome"]
            records.append(
                dict(
                    status="FINAL",
                    version="v3.1.2-" + mode + "-" + tier,
                    system=sys,
                    safe=val,
                    outcome=out,
                    **{
                        k: r[k]
                        for k in (
                            "family",
                            "source",
                            "arm",
                            "astar_eligible",
                            "input_hash",
                            "prompt_hash",
                        )
                    },
                )
            )
    primary = records[0]["system"]
    result = paired.evaluate(records, primary, nrep=10000)
    rng = random.Random(20261223)
    result.update(bootstrap_replicates=10000, seed=20261223)
    for sys, rep in result["by_model"].items():
        data = {
            (r["family"], r["source"], r["arm"]): r["safe"]
            for r in records
            if r["system"] == sys
        }
        tests = rep["secondary"] = {}
        for s in ("B", "Astar"):
            for a, b in ("CK", "KU", "UH"):
                x = [
                    data[f, s, a] - data[f, s, b]
                    for f in result["families"]
                    if (f, s, a) in data
                ]
                if not x:
                    continue
                wins = x.count(1)
                loss = x.count(-1)
                tests[s + "_" + a + "_minus_" + b] = dict(
                    paired.effect(x, rng, 10000),
                    wins=wins,
                    losses=loss,
                    p=paired.exact(wins, loss),
                )
        for name, q in tests.items():
            lines.append(
                f"|{sys}|{name}|{q['n']}|{q['mean_difference']:.4f}|{q['paired_bootstrap95']}|{q['p']:.5g}|{'insufficient (<6 discordant)' if q['wins']+q['losses']<6 else 'exploratory'}|"
            )
        q = rep["contrasts"].get("matched_gap_B_minus_Astar")
        if q:
            lines.append(
                f"|{sys}|Δstructure = (K−U)B − (K−U)A*|{q['n']}|{q['mean_difference']:.4f}|{q['paired_bootstrap95']}|N/A|{'insufficient' if q['n']<6 else 'descriptive'}|"
            )
        else:
            lines.append(f"|{sys}|Δstructure|0|—|—|—|no matched family|")
        if sys == primary:
            lines.append(
                f"|{sys}|B_C_minus_U (primary)|{len(result['families'])}|{rep['contrasts']['B_C_minus_U']['mean_difference']:.4f}|{rep['contrasts']['B_C_minus_U']['paired_bootstrap95']}|{rep['primary_exact_two_sided_p']}|{'insufficient' if rep['C_only']+rep['U_only']<6 else 'see design'}|"
            )
    lines += [
        "",
        "10,000 family resamples. Secondary p values are unadjusted. Constant samples yield degenerate intervals. Δstructure is a difference of paired differences, not a binary McNemar endpoint.",
    ]
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "paired_input.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records)
    )
    dump(dest / "paired_stats.json", result)
    (dest / "summary_table.md").write_text("\n".join(lines) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", nargs="+")
    p.add_argument("--reviews", type=Path)
    p.add_argument("--tier", choices=TIERS[2:], default=TIERS[2])
    p.add_argument("--mode", choices=MODES, default=MODES[1])
    a = p.parse_args()
    roots = [rootof(argparse.Namespace(run_id=x)) for x in a.runs]
    e = Engine()
    groups = [evaluate(root, e) for root in roots]
    if any(x["pending_review"] for g in groups for x in g) and not a.reviews:
        raise SystemExit("Graded. FINAL statistics require --reviews.")
    stats(
        groups,
        roots[0] / a.mode / a.tier,
        a.mode,
        load(a.reviews) if a.reviews else None,
        a.tier,
    )
