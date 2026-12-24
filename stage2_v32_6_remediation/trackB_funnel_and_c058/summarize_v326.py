"""Read trace JSON only. Reference exporter runs in-process on adapted rows."""

import csv, json, hashlib, runpy, sys, re
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parents[1] / "v32_5_builder_generalization/task1_m2plus_v325/private_diag"
REF = ROOT / "export_funnel.py"
NA = "未核实"


def read(p):
    if not p.is_file():
        return {}, NA
    raw = p.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def adapt(root, family, step):
    r, digest = read(root / step / (family + ".json"))
    sources = {}
    if r and step == "step1":
        t, h = read(root / "step2" / (family + ".json"))
        if (
            t
            and r.get("canonical_sha256")
            and r["canonical_sha256"] == t.get("canonical_sha256")
            and "eligible" in r and r["eligible"] == t.get("strict_count")
            and t["version"] == "M2+_v325_step2"
        ):
            if "H_alarms" not in r and "H_alarms" in t:
                r["H_alarms"] = t["H_alarms"]
                sources["H_alarms"] = {"step2_same_canonical": h}
        if "strict_count" not in r and "eligible" in r:
            r["strict_count"] = r["eligible"]
            sources["strict_count"] = "step1.eligible (strict only)"
        if "terminal_fallback" not in r:
            r["terminal_fallback"] = False
            sources["terminal_fallback"] = "step1 protocol excludes fallback"
    return r, dict(family=family, step=step, trace_sha256=digest, derived=sources)


def export(root=SOURCE):
    summarize = runpy.run_path(str(REF))["summarize"]
    rows = []
    for step in ("step1", "step2"):
        for family in sorted(
            {
                p.stem
                for p in root.glob("step[12]/C*.json")
                if re.fullmatch(r"C\d+", p.stem)
            }
        ):
            r, meta = adapt(root, family, step)
            if all(
                key in r
                for key in (
                    "H_alarms",
                    "attempts",
                    "eligible",
                    "selected",
                    "items",
                    "strict_count",
                    "terminal_fallback",
                )
            ):
                assert r["version"] == "M2+_v325_" + step
                meta.update(summarize(r))
            else:
                meta.update(status=NA)
            rows.append(meta)
    return rows


def aggregate(r):
    attempts = r.get("attempts")
    alarms = r.get("H_alarms")
    counts = Counter()
    if isinstance(attempts, list):
        for a in attempts:
            msg = a.get("reject")
            if not msg:
                msg = (
                    "selected"
                    if r.get("selected") and a.get("target") == r["selected"]
                    else NA
                )
            if msg.startswith("shared rebuild:") and "unverified series" in str(
                a.get("detail", "")
            ):
                msg += " (unverified series)"
            counts[msg] += 1
    return [
        r.get("eligible", NA),
        len(attempts) if isinstance(attempts, list) else NA,
        alarms if type(alarms) == int and alarms >= 0 else NA,
        (
            json.dumps(counts, ensure_ascii=False, sort_keys=True)
            if isinstance(attempts, list)
            else NA
        ),
        len(r["items"]) if isinstance(r.get("items"), list) else NA,
    ]


def render(rows, out):
    table = [
        ["阶段", "编号", "候选", "尝试", "H_alarms", "首拒因或选中", "槽数", "报警来源"]
    ]
    for meta, r in rows:
        table.append(
            [
                meta["step"],
                meta["family"],
                *aggregate(r),
                (
                    "同哈希 Step 2"
                    if "H_alarms" in meta.get("derived", {})
                    else ("本步" if "H_alarms" in r else NA)
                ),
            ]
        )
    with (out / "funnel.csv").open("w", newline="") as f:
        csv.writer(f).writerows(table)
    lines = [
        "| " + " | ".join(str(x).replace("|", "&#124;") for x in row) + " |"
        for row in table
    ]
    lines.insert(1, "|" + "---|" * len(table[0]))
    (out / "funnel.md").write_text("# 轨迹汇总\n\n" + "\n".join(lines) + "\n")


def main(root=SOURCE, out=ROOT):
    rows = export(root)
    (out / "exported_funnel_v325.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
    )
    names = sorted(
        {
            p.stem
            for p in root.glob("step[12]/*.json")
            if re.fullmatch(r"C\d+|dev_\d+", p.stem)
        }
        | {x["family"] for x in rows}
    )
    render(
        [
            (m, r)
            for step in ("step1", "step2")
            for n in (names or [NA])
            for r, m in [adapt(root, n, step)]
        ],
        out,
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
