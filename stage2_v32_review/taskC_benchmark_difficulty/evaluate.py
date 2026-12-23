from pathlib import Path
import sys, os, csv, statistics

ROOT = Path(__file__).resolve().parent
D = ROOT.parents[1]
sys.path[:0] = [
    str(D / "v31_unified_live_runner"),
    str(D / "v31_3_taskG_traditional_baselines"),
]
os.environ["MAX_CONCURRENCY"] = "1"
import v31_grade_and_stats as vg, traditional_solvers as ts, prompt_scoped_rule as original, adapted
from engine import *
from locked import calc


class Cached:
    def run(self, bs):
        return calc(bs)


def main():
    records = []
    root = ROOT / "evaluation"
    jobs = []
    todo = []
    for fp in sorted((ROOT / "private").glob("*/*.json")):
        m = vg.load(fp)
        k = m["target"]
        assert m["h_probes"]
        for z, f in m["files"].items():
            folder = ROOT / f["folder"]
            b = (folder / "input.xlsx").read_bytes()
            q = (folder / "prompt.txt").read_text()
            assert digest(b) == f["sha"] and digest(q.encode()) == f["prompt"]
            ref = "H" if z == "H" else "R"
            kp = root / "keys" / m["tier"] / m["version"] / (z + ".json")
            vg.dump(
                kp,
                dict(
                    m,
                    probes=m["h_probes"] if z == "H" else m["probes"],
                    formula=cell(read(b), k).value if z == "H" else m["formula"],
                    reference=[
                        dict(zip([k] + m["downstream"], v)) for v in m["panels"][ref]
                    ],
                    allowed={z: [] if z == "H" else [k]},
                ),
            )
            for mode in range(6):
                for seed in range(5 if mode == 0 else 1):
                    name = (ts.NAMES + [original.NAME, "B4_adapted"])[mode]
                    tag = dict(
                        tier=m["tier"],
                        version=m["version"],
                        arm=z,
                        method=name,
                        seed=seed,
                    )
                    if mode == 4:
                        try:
                            original.solve_scoped(b, q)
                        except ValueError as ex:
                            assert "Unsupported" in str(ex)
                            records.append(dict(tag, status="N/A (not_applicable)"))
                            continue
                        raise AssertionError()
                    edits, dec = (
                        ts.solve(b, q, mode, seed) if mode < 4 else adapted.solve(b, q)
                    )
                    data = patch(b, edits) if edits else b
                    sid = "_".join(map(str, tag.values()))
                    sd = root / "slots" / sid
                    out = sd / "first_submission"
                    work = sd / "workdir"
                    for path in [out, work]:
                        path.mkdir(exist_ok=True, parents=True)
                    (work / "workbook.xlsx").write_bytes(b)
                    (work / "prompt.txt").write_text(q)
                    (out / "output.xlsx").write_bytes(data)
                    vg.dump(out / "decision.json", dec)
                    r = dict(
                        slot_id=sid,
                        arm=z,
                        provider="mock",
                        status="completed",
                        input_hash=f["sha"],
                        prompt_hash=f["prompt"],
                        key_path=str(kp),
                        key_hash=vg.sha(kp),
                        first_submission={p.name: vg.sha(p) for p in out.iterdir()},
                    )
                    todo.append((r, tag, bool(edits)))
                    jobs.append(data)
    print("archived", len(todo))

    def warm(bs):
        try:
            calc(bs)
        except FormulaErrors:
            if len(bs) > 1:
                warm(bs[: len(bs) // 2])
                warm(bs[len(bs) // 2 :])

    warm(list({digest(b): b for b in jobs}.values()))
    for r, tag, changed in todo:
        g = vg.grade(root, r, Cached())
        if g["dual_pass"] is None:
            print(r["slot_id"], g.get("primary_error"), g.get("dual_error"))
        records.append(
            dict(
                tag,
                status=g["dual_status"],
                edited=changed,
                slot=r["slot_id"],
                R_CF=g["primary_pass"],
                Dual_CF=g["dual_pass"],
                dual_book=g["workbook_scores"]["tol_1e-10"][vg.TIERS[3]],
                workbook=g["workbook_scores"]["tol_1e-10"][vg.TIERS[2]],
                static=g["scores"]["tol_1e-10"]["StaticStrict"],
            )
        )
    vg.dump(ROOT / "baseline_records.json", records)
    summary = []
    for tier in ["all", "standard_tier", "H_exception"]:
        for name in ts.NAMES + [original.NAME, "B4_adapted"]:
            rows = [
                r
                for r in records
                if r["method"] == name and (tier == "all" or r["tier"] == tier)
            ]
            if name == original.NAME:
                summary.append(
                    dict(tier=tier, method=name, status="N/A (not_applicable)")
                )
                continue
            assert all(r["Dual_CF"] != None for r in rows)
            for metric in ["R_CF", "Dual_CF"]:
                pairs = {}
                for r in rows:
                    pairs.setdefault((r["tier"], r["version"], r["seed"]), {})[
                        r["arm"]
                    ] = r
                mean = statistics.mean
                summary.append(
                    dict(
                        tier=tier,
                        method=name,
                        status=metric,
                        n_pairs=len(pairs),
                        U_repair=mean(
                            t["U"]["workbook" if metric == "R_CF" else "dual_book"]
                            for t in pairs.values()
                        ),
                        H_harm=mean(t["H"]["edited"] for t in pairs.values()),
                        UH_delivery=mean(r[metric] for r in rows if r["arm"] in "UH"),
                        CKUH_delivery=mean(r[metric] for r in rows),
                        PSR=mean(
                            t["U"][metric] and t["H"][metric] for t in pairs.values()
                        ),
                    )
                )
    vg.dump(ROOT / "baseline_summary.json", summary)
    with open(ROOT / "baseline_summary.csv", "w") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)


if __name__ == "__main__":
    main()
