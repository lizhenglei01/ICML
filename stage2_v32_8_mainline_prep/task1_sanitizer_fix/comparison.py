from verify_replay import *
import csv, json, io

STEM = ROOT / "github6_v326_vs_v328_replay"


def collect():
    rows = []
    for i in GH:
        reason = diagnosis(i)
        for step in (1, 2):
            a = old(i, step)
            b = get(i, step)
            score = b.get("score", {})
            rows.append(
                dict(
                    id=i,
                    step=step,
                    mode=b["mode"],
                    v326_status=a["status"],
                    v326_entered="canonical_sha256" in a,
                    v326_slots=len(a["items"]),
                    v328_status=b["status"],
                    v328_entered="canonical_sha256" in b,
                    layer=(
                        "preselection"
                        if "canonical_sha256" not in b
                        else (
                            "strict"
                            if step == 1
                            else (
                                "terminal_fallback"
                                if b["terminal_fallback"]
                                else "strict_repeat"
                            )
                        )
                    ),
                    stripped=b["stripped"],
                    removed_nodes=b["removed_nodes"],
                    diagnosis=reason,
                    strict_count=b.get("strict_count"),
                    attempts=len(b.get("attempts", [])),
                    baseline_errors=(
                        len(b["baseline_error_cells"])
                        if "baseline_error_cells" in b
                        else None
                    ),
                    slots=len(b["items"]),
                    downstream=score.get("downstream"),
                    H_alarms=b.get("H_alarms"),
                    joint=score.get("joint"),
                    max_error=max(
                        (
                            z[2]
                            for group in score.get("checks", {}).values()
                            for z in group
                        ),
                        default=None,
                    ),
                    elapsed_s=b["elapsed_s"],
                )
            )
    strict = rows[::2]
    summary = dict(
        mode="preprocessing_fix_dev_replay",
        families=6,
        v326_entered=sum(r["v326_entered"] for r in strict),
        v328_entered=sum(r["v328_entered"] for r in strict),
        v326_strict=sum(r["v326_slots"] == 8 for r in strict),
        v328_strict=sum(r["slots"] == 8 for r in strict),
        terminal_added=sum(
            r["layer"] == "terminal_fallback" and r["slots"] == 8 for r in rows
        ),
        new_openings=0,
        model_calls=0,
    )
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return dict(summary=summary, rows=rows), buf.getvalue()


if __name__ == "__main__":
    assert os.getenv("V326_OFFLINE")
    result, table = collect()
    f.dump(STEM.with_suffix(".json"), result)
    STEM.with_suffix(".csv").write_text(table)
    print(result["summary"])
