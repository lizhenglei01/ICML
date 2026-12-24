from base import *
from collections import Counter


def collect():
    rows = []
    diag = load(O / "preflight.json")
    for step in (1, 2):
        root = O / f"step{step}"
        out = root / ("external_" + sha(P / "manifest.json"))
        for i in I:
            p = out / (i + ".json")
            r = load(p)
            timer = load(root / (i + "_time.json"))
            assert timer["result_sha256"] == sha(p)
            a = r.get("attempts", [])
            score = r.get("score", {})
            reason = next((t["reject"] for t in a if "reject" in t), None)
            if not reason and r["status"] != "success":
                reason = r.get("unsupported") or r.get("failure")
                if i in diag:
                    assert diag[i].startswith(r["failure"])
                    reason = diag[i].split(" xl/")[0].split("'")[-1].rstrip("()")
            base = load(O / (i + "_baseline.json"))["errors"][i]
            if "baseline_error_cells" in r:
                assert base == r["baseline_error_cells"]
            rows.append(
                dict(
                    id=i,
                    step=step,
                    layer=(
                        "terminal"
                        if r.get("terminal_fallback")
                        else (
                            "strict"
                            if step == 1
                            else (
                                "strict_repeat"
                                if "strict_count" in r
                                else "preselection"
                            )
                        )
                    ),
                    status=r["status"],
                    strict_count=r.get("strict_count"),
                    eligible=r.get("eligible"),
                    attempts=len(a),
                    first_rejection=reason,
                    rejection_counts=dict(
                        Counter(x["reject"] for x in a if "reject" in x)
                    ),
                    failed_checks=dict(
                        Counter(k for x in a for k in x.get("failed_checks", []))
                    ),
                    stop=None if r["status"]=="success" else r.get("failure") or r.get("unsupported"),
                    error_map_counts=dict(Counter(base.values())),
                    baseline_source=(
                        "run" if "baseline_error_cells" in r else "stats_only"
                    ),
                    elapsed_s=timer["elapsed_s"],
                    slots=len(r["items"]),
                    downstream=score.get("downstream"),
                    H_alarms=r.get("H_alarms"),
                    max_error=max(
                        (z[2] for v in score.get("checks", {}).values() for z in v),
                        default=None,
                    ),
                )
            )
    funnel = {}
    for layer in ("strict", "terminal", "strict_repeat", "preselection"):
        group = [t for t in rows if t["layer"] == layer]
        funnel[layer] = dict(
            families=len(group),
            screened=sum(t["eligible"] is not None for t in group),
            with_candidates=sum(bool(t["eligible"]) for t in group),
            attempts=sum(t["attempts"] for t in group),
            pairs=sum(t["status"] == "success" for t in group),
            first_rejections=dict(
                Counter(t["first_rejection"] for t in group if t["status"] != "success")
            ),
        )
    return rows, funnel


if __name__ == "__main__":
    rows, funnel = collect()
    dump("github6_blind_summary.json", rows)
    dump("github6_funnel.json", funnel)
    with open("github6_blind_summary.csv", "w") as fp:
        w = csv.DictWriter(fp, fieldnames=rows[0])
        w.writeheader()
        for t in rows:
            w.writerow(
                {k: json.dumps(v) if isinstance(v, dict) else v for k, v in t.items()}
            )
