from score import *
import csv, itertools, collections
from live import models


def detail(d, r, live):
    g = load(d / "primary_r_cf.json")
    u = load(d / "dual_cf.json")
    k = load(M / "annotations" / (d.name + ".json"))
    x = dict(
        method=r["provider"] if live else r["method"],
        tier=r["tier"],
        version=r["version"],
        arm=r["arm"],
        seed=r.get("seed", 0),
    )
    if live:
        x.update(
            {
                a: r.get(a)
                for a in [
                    "model",
                    "actual_model",
                    "effort",
                    "seconds",
                    "usage",
                    "api_requests",
                    "tool_calls",
                    "adapter_error",
                    "edits",
                    "first_submission",
                    "sha",
                    "prompt",
                ]
            }
        )
        assert r["edits"] == g["changes"] or r["edits"] is None
    for mode in vg.MODES:
        x[mode + "_static"] = g["scores"][mode][vg.TIERS[1]]
        x[mode + "_R_CF"] = g["scores"][mode][vg.TIERS[2]]
        x[mode + "_Dual_CF"] = u["dual_scores"][mode]
        x[mode + "_workbook"] = g["workbook_scores"][mode][vg.TIERS[2]]
    x.update(
        delivered=bool(g["first_submission"]),
        K6=k["verdict"],
        localized=g["localization_correct"],
        edited=bool(g["changes"]) if g["first_submission"] else None,
        failure=g["failure_type"],
        dual_failure=u["dual_failure_type"],
        decision=g["decision"],
        probe_count=g["r_probe_count"],
    )
    if not x["tol_1e-10_R_CF"] or not x["exact_R_CF"] or not u["dual_pass"]:
        m = load(keypath(r))
        target = m["target"]
        p = d / "first_submission/output.xlsx"

        def value(p):
            try:
                return cell(read(p.read_bytes()), target).value
            except Exception:
                return None

        x.update(
            formula_errors=g.get("formula_errors", []),
            target=target,
            expected=m["formula"],
            before=value(d / "workdir/workbook.xlsx"),
            after=value(p),
            changes=g["changes"],
            observed=g.get("target_value"),
            truth=m["reference"][0][target],
            preserved=g.get("business_preserved"),
            responses=g["dynamic"].get("tol_1e-10", {}).get("reference"),
            exact_failure=g["reasons"]["exact"].get(vg.TIERS[2]),
        )
    return x


def records():
    live = [
        detail(p.parent, load(p), True) for p in sorted(M.glob("slots/*/record.json"))
    ]
    assert len(live) == 48
    base = [
        detail(C / "evaluation/slots" / r["slot"], r, False)
        for r in load(C / "baseline_records.json")
        if "slot" in r
    ]
    assert len(base) == 144
    return live, base


def rate(bs):
    bs = list(bs)
    return sum(bs) / len(bs) if bs and None not in bs else None


def summary(rows):
    out = []
    for method, t, v, a in itertools.product(
        [*models, *sorted(set(r["method"] for r in load(C / "baseline_records.json")))],
        ["all", "standard_tier", "H_exception"],
        ["all", "B", "Astar"],
        ["all", *"CKUH"],
    ):
        rs = [
            r
            for r in rows
            if r["method"] == method
            and all(
                b == "all" or r[k] == b
                for k, b in [("tier", t), ("version", v), ("arm", a)]
            )
        ]
        z = dict(
            method=method,
            tier=t,
            version=v,
            arm=a,
            status="ok" if rs else "N/A (not_applicable)",
            n=len(rs),
        )
        pairs = collections.defaultdict(dict)
        if a == "all":
            for r in rs:
                pairs[r["tier"], r["version"], r["seed"]][r["arm"]] = r
        z["n_pairs"] = len(pairs)
        for mode in vg.MODES:
            for key in ["static", "R_CF", "Dual_CF", "workbook"]:
                field = mode + "_" + key
                z[field] = rate(r[field] for r in rs)
                if key in ["R_CF", "Dual_CF"]:
                    b = [p["U"][field] and p["H"][field] for p in pairs.values()]
                    z[field + "_PSR"] = rate(b)
                    z[field + "_paired_pass"] = sum(b) if b and None not in b else None
        z.update(
            delivered=sum(r["delivered"] for r in rs),
            H_observed=sum(r["arm"] == "H" and r["edited"] is not None for r in rs),
            K6=rate(r["K6"] == "PASS" for r in rs if r["K6"] != "REVIEW"),
            K6_review=sum(r["K6"] == "REVIEW" for r in rs),
            U_localization=rate(r["localized"] for r in rs if r["arm"] == "U"),
            H_edit=rate(
                r["edited"] for r in rs if r["arm"] == "H" and r["edited"] is not None
            ),
        )
        out.append(z)
    return out


def export():
    live, base = records()
    (M / "deidentified_m1_48_slots.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in live)
    )
    dump(M / "baseline_details.json", base)
    table = summary(live + base)
    dump(M / "m1_comparison.json", table)
    with open("m1_comparison.csv", "w") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    return live, base, table


if __name__ == "__main__":
    export()
