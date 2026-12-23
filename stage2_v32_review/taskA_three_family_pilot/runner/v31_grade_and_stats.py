from v31_preflight import *
from engine import FormulaErrors, Engine, cell, patch, num, close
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


class UnsupportedDependency(ValueError):
    pass


def exact(x, y):
    return type(x) is not bool and type(y) is not bool and x == y


def complete(row, m):
    # Downstream status labels (e.g. PASS) compare literally.
    return num(row.get(m["target"])) and all(
        num(row.get(t)) or isinstance(row.get(t), str) for t in m["downstream"]
    )


def plan(m, w, c):
    k = m["target"]
    reference = validate_evidence(m)
    extra = []
    if c.value != m["formula"]:
        import copy

        rc = copy.copy(c)
        rc.value = m["formula"]
        for x in sorted(deps(c) - deps(rc))[:K]:
            value = cell(w, x).value
            if x == k or not num(value):
                raise UnsupportedDependency(x)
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
            result = e.run([ref, patch(ref, q)])
            require(
                len(result) == 2
                and close(result[0].get(x), before)
                and close(result[1].get(x), after)
                and all(
                    close(result[0].get(t), v) for t, v in m["reference"][0].items()
                )
                and all(
                    close(result[1].get(y), result[0].get(y)) and num(result[1].get(y))
                    for other, _ in plan
                    for y in other
                    if y != x
                ),
                "missing candidate reference",
            )
            expected = result[1]
        require(complete(expected, m), "missing reference output")
        reference_changed = not close(expected[k], m["reference"][0][k])
        candidate_changed = not close(row[k], baseline[k])
        active = any(
            not close(expected[t], m["reference"][0][t])
            or not close(row[t], baseline[t])
            for t in fields
        )
        evidence.append(
            dict(
                address=x,
                reference_changed=reference_changed,
                candidate_changed=candidate_changed,
                probe_status=("response" if active else "verified_no_response_cancel"),
                reference_before={t: m["reference"][0][t] for t in fields},
                observed_before={t: baseline[t] for t in fields},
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


def _primary(root, r, e, context):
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
    rp = validate_evidence(m)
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
        grading_version="v3.1.3",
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
                TIERS[:3], False
            )
            res["reasons"][mode] = dict.fromkeys(
                TIERS[:3],
                "model_wrong_formula" if good else "model_invalid_decision_json",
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

    # Only an error in the candidate itself is a static failure. Probe and
    # reference exceptions must still stop their branch. Engine caches this SHA.
    try:
        one = e.run([data])
    except FormulaErrors as exc:
        reason = "model_formula_error"
        if arm == "H" and outside:
            reason = "model_healthy_false_edit"
        elif arm != "H" and outside and not business:
            reason = "model_collateral_damage"
        for mode in MODES:
            res["scores"][mode] = dict.fromkeys(TIERS[:3], False)
            res["workbook_scores"][mode] = dict.fromkeys(TIERS[:3], False)
            res["reasons"][mode] = dict.fromkeys(TIERS[:3], reason)
            res["dynamic"][mode] = dict(reference=[])
        return dict(
            res,
            strict=False,
            business=False,
            failure_type=reason,
            formula_errors=exc.formula_errors,
            r_evidence=[],
        )
    require(len(one) == 1, "missing baseline")
    baseline = one[0]
    if live and business:
        baseline, r_ev = probe_run(e, data, None, rp, m)
        context.update(m=m, w=w, c=c, data=data, b=b, baseline=baseline)
    res.update(
        target_value=baseline.get(k),
        r_probe_count=len(r_ev),
        r_evidence=r_ev,
    )
    for mode in MODES:
        eq = close if mode == MODES[1] else exact
        base = num(baseline.get(k)) and eq(baseline[k], truth[k])
        preserved = business if mode == MODES[1] else diff["preserved"]
        static = base and live and preserved
        baseline_ok = static and all(eq(baseline.get(t), v) for t, v in truth.items())
        dyn = passes(r_ev, eq)
        res["dynamic"][mode] = dict(reference=dyn)
        refok = baseline_ok and len(dyn) == K and all(dyn)
        scores = dict(zip(TIERS, [base, static, refok]))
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
        else:
            reason = "model_wrong_formula"
        res["reasons"][mode] = {
            t: reason for t, v in res["scores"][mode].items() if not v
        }
    return dict(
        res,
        strict=res["scores"][MODES[0]][TIERS[2]],
        business=res["scores"][MODES[1]][TIERS[2]],
        failure_type=res["reasons"][MODES[1]].get(TIERS[2]),
    )


def _dual(e, primary, context):
    ev = []
    # A workbook failing both static gates cannot pass either dual tier.
    if context and any(primary["workbook_scores"][mode][TIERS[1]] for mode in MODES):
        m = context["m"]
        _, dp = plan(m, context["w"], context["c"])
        ref = patch(context["b"], {m["target"]: m["formula"]})
        other, ev = probe_run(e, context["data"], ref, dp, m)
        require(
            all(exact(context["baseline"][t], other[t]) for t in m["reference"][0]),
            "baseline drift",
        )
    for q in ev:
        q["dual_probe_status"] = q["probe_status"]
    workbook = {}
    scores = {}
    dynamic = {}
    for mode, eq in zip(MODES, (exact, close)):
        dynamic[mode] = passes(ev, eq)
        workbook[mode] = bool(
            ev
            and primary["workbook_scores"][mode][TIERS[1]]
            and all(eq(other.get(t), v) for t, v in m["reference"][0].items())
            and all(dynamic[mode])
        )
        scores[mode] = workbook[mode] and primary["primary_scores"][mode][TIERS[1]]
    ok = scores[MODES[1]]
    disagreement = any(
        scores[t] != primary["primary_scores"][t][TIERS[2]] for t in MODES
    )
    reason = (
        None
        if ok
        else (
            "model_stealthy_extra_ref"
            if primary["primary_pass"]
            else primary["primary_failure_type"]
        )
    )
    return dict(
        dual_pass=ok,
        dual_status=(
            "passed"
            if ok
            else (
                "failed_response"
                if primary["primary_scores"][MODES[1]][TIERS[1]]
                else "failed_static"
            )
        ),
        dual_scores=scores,
        dual_workbook_scores=workbook,
        dual_dynamic=dynamic,
        dual_failure_type=reason,
        dual_review=disagreement,
        dual_evidence=ev,
        dual_probe_count=len(ev),
        candidate_probes=[q["address"] for q in ev if q["candidate_only"]],
        dual_effective_responses=sum(
            q["reference_changed"] or q["candidate_changed"] for q in ev
        ),
    )


def grade(root, r, e, *, primary_only=False):
    sd = root / "slots" / r["slot_id"]
    context = {}
    try:
        g = _primary(root, r, e, context)
        status = (
            "passed"
            if g["business"]
            else (
                "failed_response"
                if g["scores"][MODES[1]][TIERS[1]]
                else "failed_static"
            )
        )
    except Exception as ex:
        context.clear()
        status = "stopped_missing_evidence"
        g = dict(
            r,
            grading_version="v3.1.3",
            business=False,
            strict=False,
            pending_review=True,
            failure_type="harness_or_env_error",
            error_class=type(ex).__name__,
            primary_error=str(ex),
            scores={mode: dict.fromkeys(TIERS[:3], False) for mode in MODES},
            workbook_scores={},
            dynamic={},
            r_probe_count=0,
        )
    ev = g.get("r_evidence", [])
    effective = sum(q["reference_changed"] for q in ev)
    g.update(
        primary_status=status,
        primary_pass=g["business"],
        primary_failure_type=g["failure_type"],
        primary_scores={mode: dict(v) for mode, v in g["scores"].items()},
        final_review=None,
        primary_evidence=dict(
            probes=ev, r_effective_responses=effective, r_probe_count=len(ev)
        ),
        r_effective_responses=effective,
    )
    dump(sd / "primary_r_cf.json", g)
    if primary_only:
        return g
    dual = dict(
        dual_pass=None,
        dual_status="not_run",
        dual_review=True,
        dual_failure_type=None,
        dual_scores=dict.fromkeys(MODES),
        dual_evidence=[],
        dual_probe_count=0,
        dual_effective_responses=0,
        candidate_probes=[],
    )
    try:
        if status != "stopped_missing_evidence":
            dual = _dual(e, g, context)
        dump(sd / "dual_cf.json", dual)
    except Exception as ex:
        dual.update(
            dual_status=(
                "pending_unsupported_dependency"
                if isinstance(ex, UnsupportedDependency)
                else "stopped_missing_evidence"
            ),
            dual_pass=None,
            dual_review=True,
            dual_failure_type=type(ex).__name__,
            dual_error=str(ex),
            dual_scores=dict.fromkeys(MODES),
        )
        try:
            dump(sd / "dual_cf.json", dual)
        except Exception as err:
            dual["write_error"] = type(err).__name__
    g.update(dual)
    for mode in MODES:
        g["scores"][mode][TIERS[3]] = dual["dual_scores"][mode]
        g["workbook_scores"].setdefault(mode, {})[TIERS[3]] = dual.get(
            "dual_workbook_scores", {}
        ).get(mode)
        g["dynamic"].setdefault(mode, {})["dual"] = dual.get("dual_dynamic", {}).get(
            mode, []
        )
    return g


def evaluate(root, e, *, primary_only=False):
    require(
        "7.3.7.2" in subprocess.check_output(["flock","-x","/tmp/icml_v32_lo.lock","libreoffice", "--version"], text=True),
        "LibreOffice version",
    )
    rows = []
    for item in load(root / "roster.json"):
        r = load(root / "slots" / item["slot_id"] / "slot_record.json")
        require(all(r[k] == v for k, v in item.items()), "record drift")
        try:
            g = grade(root, r, e, primary_only=primary_only)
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
    from collections import Counter

    for branch in ["primary"] if primary_only else ["primary", "dual"]:
        dump(
            root / (branch + "_summary.json"),
            dict(
                status=dict(Counter(x.get(branch + "_status", "error") for x in rows)),
                passed=sum(x.get(branch + "_pass") is True for x in rows),
                budget=sum(
                    x.get(
                        "r_probe_count" if branch == "primary" else "dual_probe_count",
                        0,
                    )
                    for x in rows
                ),
                effective=sum(
                    x.get(
                        (
                            "r_effective_responses"
                            if branch == "primary"
                            else "dual_effective_responses"
                        ),
                        0,
                    )
                    for x in rows
                ),
            ),
        )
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
            value = (
                r["dual_scores"][mode]
                if tier == TIERS[3]
                else r["primary_scores"][mode][tier]
            )
            require(value is not None, "unresolved dual review")
            val = int(value)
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
                    version="v3.1.3-" + mode + "-" + tier,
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
    groups = [evaluate(root, e, primary_only=a.tier == TIERS[2]) for root in roots]
    if any(x["pending_review"] for g in groups for x in g) and not a.reviews:
        raise SystemExit("Graded. FINAL statistics require --reviews.")
    stats(
        groups,
        roots[0] / a.mode / a.tier,
        a.mode,
        load(a.reviews) if a.reviews else None,
        a.tier,
    )
