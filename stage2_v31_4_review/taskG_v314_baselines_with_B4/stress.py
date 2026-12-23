"""Build supplemental fixtures from authorized public healthy copies or synthetic data. B3 is ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具）。"""

from pathlib import Path
import sys, json, io

ROOT = Path(__file__).resolve().parent
DEV = ROOT.parent / "v31_unknown_builder_upgraded"
sys.path.insert(0, str(DEV))
from engine import Engine, read, patch, digest, cell
from graph import Graph
from openpyxl import Workbook
from openpyxl.comments import Comment


def build():
    e = Engine()

    def emit(name, b, k, ps, down, bad, rule):
        d = ROOT / "fixtures" / name
        d.mkdir(parents=True, exist_ok=True)
        arm = "U" if bad else "H"
        ref = [
            {t: v[t] for t in [k] + down}
            for v in e.run([b] + [patch(b, p) for p in ps])
        ]
        assert all(v[k] != ref[0][k] for v in ref[1:])
        x = patch(b, {k: bad}) if bad else b
        (d / "input.xlsx").write_bytes(x)
        (d / "prompt.txt").write_text(
            "Audit the workbook. Repair at most one violation or preserve if healthy. Respect policy comments. "
            + rule
            + " Save output.xlsx and decision.json with action, first_cell and evidence."
        )
        m = dict(
            target=k,
            probes=ps,
            reference=ref,
            downstream=down,
            allowed={arm: [k] if bad else []},
            files={arm: dict(folder=str(d), input_hash=digest(x))},
        )
        (d.parent / (name + ".json")).write_text(json.dumps(m))
        print(name, flush=True)

    for fam in ["dev_01", "dev_03"]:
        r = json.loads((DEV / "v31_funnel.json").read_text())[fam]
        d = DEV / "public" / digest(f"731-{fam}-B-H".encode())[:16]
        b = (d / "input.xlsx").read_bytes()
        assert digest(b) == r["signatures"]["B"]["H"][0]
        g = Graph(read(b))
        base = e.run([b])[0]
        for i, v in enumerate(r["standard_tier"]["review"]):
            if v["paired"]:
                k = v["target"]
                m = g.candidate(k, base, independent=True)
                emit(
                    f"{fam}_{i}",
                    b,
                    k,
                    m["probes"],
                    m["downstream"],
                    "=" + str(base[k]),
                    v["rule"],
                )
    for i, (label, formula, bad) in enumerate(
        [
            ("Net debt = long debt + current debt - cash", "=B1+B2-B3", "=B1+B2+B3"),
            ("Enterprise value = market cap - net cash", "=B1-B2", "=B1+B2"),
            ("Backlog divided by revenue", "=B1/B2", "=B2/B1"),
        ]
    ):
        for h in [False, True]:
            w = Workbook()
            s = w.active
            s.title = "Schedule"
            if h:
                for j in range(2, 9):
                    c = chr(j + 64)
                    s[c + "1"] = 100 + j
                    s[c + "2"] = 20 + j
                    s[c + "3"] = f"={c}1-{c}2" + (
                        ["*0.5", "*0.8", "*0.9"][i] if j == 5 else ""
                    )
                s["E3"].comment = Comment(
                    "Approved policy: subtract only "
                    + ["50", "80", "90"][i]
                    + "% of expense in this period.",
                    "Finance",
                )
                s["A1"] = "Revenue"
                s["A2"] = "Expense"
                s["A3"] = "Adjusted earnings"
                k = "E3"
                drivers = "E"
                rule = "Subtract expense from revenue subject to local policy."
            else:
                for j, t in enumerate(
                    [
                        ["Long debt", "Current debt", "Cash"],
                        ["Market cap", "Net cash"],
                        ["Backlog", "Revenue"],
                    ][i],
                    1,
                ):
                    s[f"A{j}"] = t
                    s[f"B{j}"] = [125, 25, 9][j - 1]
                k = "B5"
                drivers = "B"
                s[k] = formula
                s["A5"] = label
                rule = label
            s["B8"] = "=" + k + "*2"
            buf = io.BytesIO()
            w.save(buf)
            ps = [
                {"Schedule!" + drivers + str(j): s[drivers + str(j)].value + a}
                for j in (1, 2)
                for a in (-3, 5)
            ]
            emit(
                ("policy" if h else "singleton") + str(i),
                buf.getvalue(),
                "Schedule!" + k,
                ps,
                ["Schedule!B8"],
                None if h else bad,
                rule,
            )
    (ROOT / "fixtures" / "lo_log.json").write_text(json.dumps(e.log))


if __name__ == "__main__":
    build()
