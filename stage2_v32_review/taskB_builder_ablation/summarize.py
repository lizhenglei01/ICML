import json, collections, csv, hashlib
from pathlib import Path

D = Path(__file__).resolve().parent
H = D.parents[1] / "v31_3_taskH_builder_ablation"


def read(path):
    return json.loads(path.read_bytes())


def dump(name, x):
    (D / name).write_text(json.dumps(x, ensure_ascii=False, indent=2))


def table(name, rows):
    with open(D / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


keys = ["stable", "witness", "unique", "valid", "matched", "joint"]


def row(x):
    old = x.get("score")
    s = read(D / "scores_v32" / (x["folder"] + ".json"))
    if old:
        old = old.copy()
        old["matched"] = old["shared_astar_control"]["matched"]
        old["joint"] = old["matched"] and old["valid"]
    c = x["shared_astar_control"]
    if x.get("files"):
        assert s["U"] == x["files"]["U"]
    return dict(
        method=x["method"].split("_")[0],
        book=x["book"],
        seed=x["seed"],
        folder=x["folder"],
        U=s.get("U"),
        attempts=len(x["attempts"]),
        rejects="|".join(a["reject"] for a in x["attempts"] if "reject" in a),
        stage=c["stage"],
        control_reject=c.get("reject", ""),
        main=x["lo_runs"],
        extra=c["lo_runs"],
        main_s=x["seconds"],
        extra_s=c["seconds"],
        **{"old_" + k: old[k] if old else None for k in keys},
        **{k: s[k] for k in keys}
    )


def agg(rows, old=False):
    m = rows[0]["method"]
    prefix = "old_" if old else ""
    sums = {k: sum(x[prefix + k] for x in rows) for k in keys}
    v = [x for x in rows if x[prefix + "valid"]]
    joint = [x for x in rows if x[prefix + "joint"]]
    a, b, c, d, e = [
        sum(x[k] for x in rows)
        for k in ["main", "extra", "main_s", "extra_s", "attempts"]
    ]
    return dict(
        method=m,
        judge="old" if old else "new",
        n=len(rows),
        **sums,
        **{k + "_rate": v / len(rows) for k, v in sums.items()},
        distinct_U=len({x["U"] for x in rows if x["U"]}),
        valid_U=len({x["U"] for x in v}),
        valid_families=len({x["book"] for x in v}),
        joint_families=len({x["book"] for x in joint}),
        attempts=e,
        main=a,
        extra=b,
        main_s=c,
        extra_s=d,
        s_per_valid=c / len(v) if v else None,
        lo_per_valid=a / len(v) if v else None,
        s_per_joint=(c + d) / len(joint) if joint else None,
        lo_per_joint=(a + b) / len(joint) if joint else None,
        rejects=dict(
            collections.Counter(t for x in rows for t in x["rejects"].split("|") if t)
        ),
        control_failures=dict(
            collections.Counter(
                x["stage"] + " " + x["control_reject"]
                for x in rows
                if x["control_reject"]
            )
        )
    )


def main():
    raw = read(H / "taskH_ablation_results.json")["rows"]
    plus = read(D / "plus.json")
    assert len(plus) == 24
    rows = list(map(row, raw + plus))
    table("runs.csv", rows)
    methods = ["M0", "M1", "M2", "M2+", "M2++", "M3"]
    groups = {m: [x for x in rows if x["method"] == m] for m in methods}
    summary = [
        agg(g, old)
        for m, g in groups.items()
        for old in ([True, False] if "+" not in m else [False])
    ]
    table("summary.csv", summary)
    dump("summary.json", summary)
    # Reuse validated M3 output for identical B and mutation. Count skipped endpoints as attempts.
    lookup = {x["U"]: x for x in groups["M3"]}
    for f in (D / "private").glob("fixed_extra*"):
        info = read(D / (f.name + ".json"))
        s = read(D / "scores_v32" / (f.name + ".json"))
        lookup[s["U"]] = dict(
            groups["M3"][0],
            folder=f.name,
            U=s["U"],
            main=info["lo_runs"],
            main_s=info["seconds"],
            **{k: s[k] for k in keys}
        )
    fixed = []
    for x in groups["M2++"]:
        y = lookup[x["U"]]
        fixed.append(
            dict(
                {k: v for k, v in y.items() if not k.startswith("old_")},
                book=x["book"],
                seed=x["seed"],
                attempts=x["attempts"],
                rejects=x["rejects"],
            )
        )
    table("fixed_M3.csv", fixed)
    budget = []
    for m, g in dict(groups, M3=fixed).items():
        for cap in [2, 17, 18]:
            eligible = [x for x in g if x["main"] <= cap]
            complete = [x for x in g if x["main"] + x["extra"] <= cap]
            budget.append(
                dict(
                    method=m,
                    cap=cap,
                    main_completed=len(eligible),
                    main_valid=sum(x["valid"] for x in eligible),
                    pair_pipeline_completed=len(complete),
                    joint=sum(x["joint"] for x in complete),
                    full_cost=sum(x["main"] + x["extra"] for x in complete),
                    full_s=sum(x["main_s"] + x["extra_s"] for x in complete),
                    attempts=sum(x["attempts"] for x in complete),
                )
            )
    table("budget.csv", budget)
    logs = list(map(json.loads, (D / "conversions.jsonl").read_text().splitlines()))
    physical = dict(
        judge_processes=len(logs),
        judge_workbooks=sum(l["files"] for l in logs),
        judge_seconds=sum(l["seconds"] for l in logs),
        plus_main=sum(x["physical_lo"] for x in plus),
        plus_control=sum(
            x["shared_astar_control"]["lo_runs"] for x in plus if "reuse" not in x
        ),
        fixed_extra=sum(read(p)["lo_runs"] for p in D.glob("fixed_extra*.json")),
    )
    dump(
        "results.json",
        dict(
            model_calls=0,
            physical=physical,
            summary=summary,
            budget=budget,
            fixed=agg(fixed),
            rows=rows,
            details={p.stem: read(p) for p in (D / "scores_v32").glob("*.json")},
        ),
    )


if __name__ == "__main__":
    main()
