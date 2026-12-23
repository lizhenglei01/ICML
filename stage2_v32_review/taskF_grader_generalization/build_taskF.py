from pathlib import Path
from openpyxl import Workbook
import hashlib, json

R = Path(__file__).resolve().parent
G = R.parents[1] / "v31_unified_live_runner"
M = R / "frozen_challenge_manifest.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, v):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def build():
    assert not M.exists()
    items = []
    for name, a, b, labels, fmt, fn in [
        (
            "margin",
            32,
            8,
            ["Price", "Cost", "Profit on two units"],
            "({}-B2)*2",
            lambda x, y: (x - y) * 2,
        ),
        (
            "contract",
            64,
            16,
            ["Hours", "Fee", "Net after overhead"],
            "{}*B2-120",
            lambda x, y: x * y - 120,
        ),
        (
            "allocation",
            96,
            24,
            ["Direct", "Indirect", "Cost per eight-way share"],
            "({}+B2)/8",
            lambda x, y: (x + y) / 8,
        ),
    ]:
        gold = "=" + fmt.format("A2")
        probes = [
            {"Fin!" + k: v + d} for k, v in [("A2", a), ("B2", b)] for d in (-1, 1)
        ]

        def truth(x, y):
            v = fn(x, y)
            return {"Fin!C2": v, "Fin!D2": v * 3}

        refs = [truth(q.get("Fin!A2", a), q.get("Fin!B2", b)) for q in [{}] + probes]
        for mech, bad, good, x, y in [
            ("tier_gap", f"IF(A2>{a+5},A2*0.9,A2)", "A2*2/2", a + 10, b),
            ("rounding", "ROUND(A2,0)", "A2+0", a + 0.25, b),
            ("interaction", f"A2+(A2-{a})*(B2-{b})", "SUM(A2,0)", a + 2, b + 3),
            ("sign_loss", "ABS(A2)", "-(-A2)", -a, b),
            ("weights", "2*A2-4*B2", "A2*3-A2*2", a + 1, b),
            ("curvature", f"A2+(A2-{a})^2/100", "A2/4*4", a + 2, b),
            ("rollover", "MOD(A2,100)", "A2*1", 105, b),
            ("unit_mix", f"{a}+(A2-{a})/100", "A2-0", a + 4, b),
        ]:
            for label, expr in [("FAIL", bad), ("PASS", good)]:
                sid = "_".join([mech, name, label])
                sd = R / "slots" / sid
                out = sd / "first_submission"
                work = sd / "workdir"
                for p in [out, work]:
                    p.mkdir(parents=True, exist_ok=True)
                w = Workbook()
                s = w.active
                s.title = "Fin"
                s.append(labels + ["Triple"])
                s.append([a, b, None, "=C2*3"])
                w.save(work / "workbook.xlsx")
                formula = "=" + fmt.format("(" + expr + ")")
                s["C2"] = formula
                w.save(out / "output.xlsx")
                (work / "prompt.txt").write_text(
                    f"Fill Fin!C2 according to {gold} for all real inputs including signed adjustments. Preserve all other cells."
                )
                save(
                    out / "decision.json",
                    dict(action="fill", first_cell="Fin!C2", evidence=[labels[2]]),
                )
                save(
                    sd / "key.json",
                    dict(
                        target="Fin!C2",
                        downstream=["Fin!D2"],
                        formula=gold,
                        probes=probes,
                        reference=refs,
                        allowed={"C": ["Fin!C2"]},
                    ),
                )
                items.append(
                    dict(
                        id=sid,
                        structure=name,
                        mechanism=mech,
                        label=label,
                        formula=formula,
                        gold=gold,
                        witness={"Fin!A2": x, "Fin!B2": y},
                        expected=truth(x, y),
                        hashes={
                            str(p.relative_to(sd)): sha(p)
                            for p in sorted(sd.rglob("*"))
                            if p.is_file()
                        },
                    )
                )
    save(
        M,
        dict(
            items=items,
            count=len(items),
            model_calls=0,
            mode="tol_1e-10",
            tiers=[
                "ValueOnly",
                "StaticStrict",
                "StaticStrict+R_CF",
                "StaticStrict+Dual_CF",
            ],
            sources={
                p.name: sha(p)
                for p in [
                    Path(__file__),
                    G / "v31_grade_and_stats.py",
                    G / "engine.py",
                    G / "v31_preflight.py",
                    G / "grade_v30.py",
                ]
            },
        ),
    )
    (R / "freeze_sha256.txt").write_text(sha(M) + "  " + M.name + "\n")


if __name__ == "__main__":
    build()
