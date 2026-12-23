"""Recompute U/H joint delivery rates without running any model or grader."""
from collections import defaultdict
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = "e659521a74e7494bf9a40c2998d784930865fd7286792a9647f1a2f0ba1c0d66"
NEW = "d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269"
RUN = ROOT / "track2_v314_runner"
FAMILIES = ("dev_01", "dev_02", "dev_04")
SOURCES = ("Astar", "B")


def check(ok, context):
    if not ok:
        raise ValueError(context)


def read(path):
    if not path.exists():
        path = path.with_suffix(".json.gz")
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in data.splitlines()]
    return json.loads(data)


def rate(pairs):
    wins = sum(u and h for u, h in pairs)
    return {"joint_pass": wins, "N": len(pairs), "PSR": wins / len(pairs)}


def calculate(rows, group, fields, arms):
    slots = {}
    for r in rows:
        key = (r["family"], r["source"], r.get("seed", 0), r["arm"])
        check(key not in slots, ("duplicate", group, key))
        slots[key] = r.get("grade", r) if "solver" in r else r
    seeds = range(5 if group == "B0_Random" else 1)
    check(set(slots) == set(product(FAMILIES, SOURCES, seeds, arms)), group)
    out = {}
    for field in fields:
        check(all(type(r[field]) is bool for r in slots.values()), field)
        pairs = {s: [(slots[f, s, i, "U"][field], slots[f, s, i, "H"][field])
                     for f in FAMILIES for i in seeds] for s in SOURCES}
        out[field] = {s: rate(p) for s, p in pairs.items()}
        out[field]["all"] = rate(pairs["Astar"] + pairs["B"])
    return out


def main():
    pilot = ROOT.parent / "stage2_v31_3_luna_diagnostic_pilot/pilot_report_and_logs"
    luna = read(pilot / "runs/pilot313_dev24_luna/graded.jsonl")
    replay = RUN / "runs_acceptance314_dev24_deidentified_144_slots.jsonl"
    check(sha256(replay.read_bytes()).hexdigest() ==
          "6f28bcb8ba863579f73801b1b13cd696496437f674800094c7ad2338f48b35c8", replay)
    mock = read(replay)
    baseline = read(ROOT / "taskG_v314_baselines_with_B4" /
                    "eval_frozen_dev24_taskG_baseline_results.json")
    for version, digest in (("old", OLD), ("new", NEW)):
        xml = read(ROOT / "track1_v314_builder" / f"{version}_frozen_check_xml.json")
        check(xml["roster_sha256"] == digest, version)
    audit = read(RUN / "runs_acceptance314_dev24_archive_audit.json")
    check(audit["roster_sha256"] == baseline["roster_sha256"] == NEW, "roster")
    check((len(luna), len(mock), len(baseline["rows"])) == (24, 144, 108), "counts")
    fields = ("primary_pass", "dual_pass")
    result = {"definition": "PSR = sum(U_pass AND H_pass) / N matched pairs",
              "warning": "Different rosters. No cross-version comparison.",
              "V3.1.3_Luna_pre_XML_fix_diagnostic_only": {
                  "roster_sha256": OLD, "slots": len(luna),
                  "Luna": calculate(luna, "Luna", fields, "CKUH")},
              "V3.1.4": {"roster_sha256": NEW}}
    for label, rows, column, metrics, arms, count in (
        ("offline_mock", mock, "profile", fields, "CKUH", 6),
        ("baselines", baseline["rows"], "solver",
         ("delivery_business", "delivery_strict"), "UH", 5),
    ):
        groups = defaultdict(list)
        for row in rows:
            groups[row[column]].append(row)
        check(len(groups) == count, label)
        result["V3.1.4"][label] = {
            name: calculate(group, name, metrics, arms)
            for name, group in sorted(groups.items())}
    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "psr_summary.json").write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
