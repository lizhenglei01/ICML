from pathlib import Path
import sys, os, json, math, tempfile

M = Path(__file__).resolve().parent
os.chdir(M)
D = M.parents[1]
C = D / "v32_wave1/taskC_benchmark_difficulty"
T = D / "v32_1_remediation/trackB_grader_holdout"
sys.path[:0] = list(map(str, [D / "v31_unified_live_runner", C, T]))
import v31_grade_and_stats as vg, locked
from engine import read, cell, patch, digest, close, num
from v31_preflight import load, sha, dump

locked.ROOT = M
tempfile.tempdir = str(M)
assert (
    sha(T / "probe_selector_v321.py") == load(T / "frozen_probe_policy.json")["sha256"]
)
from probe_selector_v321 import select


class Calc:
    def run(self, bs):
        return locked.calc(bs)


def keypath(r):
    return Path(
        os.path.relpath(
            C / "evaluation/keys" / r["tier"] / r["version"] / (r["arm"] + ".json")
        )
    )


def k6(d, m, g):
    if not g["scores"]["tol_1e-10"]["StaticStrict"]:
        return dict(verdict="FAIL", reason="static_gate")
    b = (d / "workdir/workbook.xlsx").read_bytes()
    o = (d / "first_submission/output.xlsx").read_bytes()
    ref = patch(b, {m["target"]: m["formula"]})
    leaves = list(dict.fromkeys(k for q in m["probes"] for k in q))
    base = [cell(read(b), k).value for k in leaves]
    qs = [dict(zip(leaves, q)) for q in [base] + select(base, ["real"] * 2, 6)]
    vs = locked.calc([patch(data, q) for q in qs for data in [o, ref]])
    ev = []
    for q, x, y in zip(qs, vs[::2], vs[1::2], strict=True):
        fields = list(m["reference"][0])
        valid = all(num(r.get(k)) for r in [x, y] for k in fields) and all(
            close(r[k], v) or math.isclose(r[k], v, rel_tol=1e-13)
            for r in [x, y]
            for k, v in q.items()
        )
        ev.append(
            dict(
                inputs=q,
                observed=[x.get(k) for k in fields],
                reference=[y.get(k) for k in fields],
                valid=valid,
                match=valid and all(close(x[k], y[k]) for k in fields),
            )
        )
    return dict(
        verdict=(
            "REVIEW"
            if not all(t["valid"] for t in ev)
            else "PASS" if all(t["match"] for t in ev) else "FAIL"
        ),
        evidence=ev,
    )


def process(d, r, live):
    kp = keypath(r)
    m = load(kp)
    if live:
        assert r["first_submission"] == load(d / "hashes.json")
        info = dict(
            slot_id=d.name,
            arm=r["arm"],
            provider=r["provider"],
            status="completed",
            input_hash=r["sha"],
            prompt_hash=r["prompt"],
            key_path=str(kp),
            key_hash=sha(kp),
            first_submission=r["first_submission"],
        )
        g = vg.grade(M, info, Calc())
        print(
            d.name,
            g["primary_pass"],
            g["dual_pass"],
            g.get("primary_error"),
            g.get("dual_error"),
            flush=True,
        )
        assert g["primary_status"] != "stopped_missing_evidence"
    else:
        g = load(d / "primary_r_cf.json")
        g.update(load(d / "dual_cf.json"))
        assert g["primary_pass"] == r["R_CF"] and g["dual_pass"] == r["Dual_CF"]
        assert g["first_submission"] == {
            p.name: sha(p) for p in (d / "first_submission").iterdir()
        }
    dest = M / "annotations" / (d.name + ".json")
    if not dest.exists():
        dump(dest, k6(d, m, g))


if __name__ == "__main__":
    if "--baselines" in sys.argv:
        for r in load(C / "baseline_records.json"):
            if "slot" in r:
                process(C / "evaluation/slots" / r["slot"], r, False)
    else:
        for p in sorted(M.glob("slots/*/record.json")):
            if not (M / "annotations" / (p.parent.name + ".json")).exists():
                process(p.parent, load(p), True)
