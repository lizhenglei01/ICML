from build_taskF import R, M, save
import csv, json


def load(p):
    return json.loads(p.read_bytes())


def compute():
    m = load(M)
    res = load(R / "first_run_results.json")
    calc = load(R / "recalculations.json")
    costs = {
        h: b["elapsed"] / len(b["hashes"]) for b in calc["batches"] for h in b["hashes"]
    }
    rows = []
    for item, r in zip(m["items"], res["records"], strict=True):
        assert item["id"] == r["id"]
        g = r["grade"]
        for j, tier in enumerate(m["tiers"]):
            v = g["scores"][m["mode"]][tier]
            stop = v is None or g["primary_status"].startswith("stopped")
            rows.append(
                dict(
                    id=r["id"],
                    structure=item["structure"],
                    mechanism=item["mechanism"],
                    label=item["label"],
                    tier=tier,
                    result="Stopped" if stop else "PASS" if v else "FAIL",
                    probes=[0, 0, g["r_probe_count"], g["dual_probe_count"]][j],
                    shared_grade_s=r["seconds"],
                    allocated_recalc_s=sum(
                        costs[h] for h in r["states"][: (1 if j < 2 else 5)]
                    ),
                )
            )
    stats = []
    for mech in ["ALL"] + sorted({x["mechanism"] for x in rows}):
        for tier in m["tiers"]:
            group = [
                x for x in rows if x["tier"] == tier and mech in ("ALL", x["mechanism"])
            ]

            def count(label, result):
                return sum(x["label"] == label and x["result"] == result for x in group)

            fa = count("FAIL", "PASS")
            fr = count("PASS", "FAIL")
            n = len(group)
            stats.append(
                dict(
                    mechanism=mech,
                    tier=tier,
                    n=n,
                    false_accept=fa,
                    false_reject=fr,
                    FAR=fa / sum(x["label"] == "FAIL" for x in group),
                    FRR=fr / sum(x["label"] == "PASS" for x in group),
                    stopped=sum(x["result"] == "Stopped" for x in group) / n,
                    probes=sum(x["probes"] for x in group),
                    shared_grade_s=sum(x["shared_grade_s"] for x in group),
                    allocated_recalc_s=sum(x["allocated_recalc_s"] for x in group),
                )
            )
    return rows, stats


if __name__ == "__main__":
    for name, rows in zip(["per_submission", "summary"], compute()):
        save(R / (name + ".json"), rows)
        with (R / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
