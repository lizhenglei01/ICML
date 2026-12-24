import sys, json, tempfile
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
S = ROOT.parents[1]
P = S / "v32_5_builder_generalization/task1_m2plus_v325/private_diag"
sys.path[:0] = [
    str(ROOT.parent / "trackA_error_contract_and_cli"),
    str(S / "v31_3_taskH_builder_ablation"),
]
import judge_v326 as j
import shared_control as sc
import series_audit as sa
import build_astar as ast
import build_four_state as four
from unittest.mock import patch

SHEETS = ("Trend (IS)", "Trend (BS)")
A_SHEET = "Schedule"


def prompt(sheet, state, target):
    task = {
        "C": f"在 {target} 补全缺失的活动公式。",
        "K": f"核查 {target}。",
        "H": "",
        "U": "",
    }[state]
    return (
        f"仅审计预指定工作表「{sheet}」。"
        + task
        + "检查横向或纵向连续至少三个数值或公式，纵向各行左侧全部非空文本须依次相同。只修复两侧公式平移一致且不匹配任一邻居的唯一内部中断，排除源为单点的零占位。无异常则保留。保持其他内容不变，交付 output.xlsx 和 decision.json（action、first_cell、evidence）。"
    )


class View:
    def __init__(self, w, name):
        self.w = w
        self.sheet = w[name]

    def __iter__(self):
        return iter([self.sheet])

    def __getitem__(self, k):
        return self.w[k]


def hits(w, name):
    return j.blind_hits(View(w, name))


def protection(h, u, k, drivers):
    return j.protection({"H": h, "U": u}, k, [(x, None) for x in drivers])


class Engine:
    def __init__(self, baseline, protected, astar):
        self.baseline, self.protected, self.astar = baseline, protected, astar

    def run(self, blobs):
        files = {str(i): b for i, b in enumerate(blobs)}
        data, log = j.batch(files)
        if log["exit"] or set(data) != set(files) or set(log["errors"]) != set(files):
            raise ValueError("conversion")
        for tag in files:
            j.check_errors(
                log["errors"][tag], self.baseline, self.protected, is_astar=self.astar
            )
        return [data[k] for k in files]


def inspect_series(w, m, name):
    scope = sa.audit(View(w, name))
    headings = [sa.row_heading(sc.cell(w, x)) for x in m["scope"]]
    return dict(
        scope=m["scope"],
        distinct_headings=len(set(headings)),
        nonempty=sum(map(bool, headings)),
        interior=sa.interior(m, scope),
        preexisting=scope["h_preexisting_violations"],
        translated=all(
            sa.same(sc.cell(w, m["target"]), sc.cell(w, x)) for x in m["scope"]
        ),
        H=hits(w, name),
        U=hits(sc.read(sc.patch(sc.pack(w), {m["target"]: m["fault"]})), name),
    )


def replay(h, g, base, baseline, a):
    k = a["target"]
    name = k.rsplit("!", 1)[0]
    assert name in SHEETS
    m = g.candidate(k, base)
    m["closure"] = g.closure(m["scope"] + m["downstream"])
    sc.assign(g, m, base)
    assert m["operator"] == a["operator"]
    if k not in m["scope"][1:-1]:
        return "endpoint"
    m = sc.metadata(g, k, a["operator"], m["fault"])
    if set(m["closure"]) & baseline.keys():
        return "contaminated closure"
    u = sc.patch(h, {k: m["fault"]})
    drivers = j.drivers(g.w, j.links(g.w)[0], k)
    prot = protection(
        h, u, k, [x for x, v in drivers] + [x for p in m["probes"] for x in p]
    ) | set(m["closure"])
    result = dict(
        target=k,
        B=inspect_series(sc.read(h), m, name),
        protected=len(prot),
        baseline_overlap=len(prot & baseline.keys()),
    )
    e = Engine(baseline, prot, False)
    ref = e.run([h] + [sc.patch(h, p) for p in m["probes"]])
    bad = e.run([u, sc.patch(u, m["probes"][0])])
    m["witness"] = [[v[k], ref[i][k]] for i, v in enumerate(bad)]

    def observe(b, am, values, engine):
        result["A"] = inspect_series(sc.read(b), am, A_SHEET)
        aw = sc.read(b)
        result["labels_preserved"] = all(
            sa.row_heading(sc.cell(aw, am["mapping"][x]))
            == (name + " | " + sc.label(sc.cell(g.w, x)),)
            for x in m["scope"]
        )
        result["checked_pairs"] = len(am["mapping"]) * len(values)
        original = four.audit
        with patch.object(
            four, "audit", lambda w, base: original(View(w, A_SHEET), base)
        ):
            return four.build(b, am, values, engine)

    try:
        with patch.object(ast, "build", observe):
            _, (am, states) = ast.rebuild(g, m, ref, Engine(baseline, prot, True))
    except ValueError as exc:
        if str(exc) != "unverified series []":
            raise
        result["exception"] = repr(exc)
        return result
    result["slots"] = score_pair(h, u, k, name, states, am, baseline, prot)
    return result


def run():
    tempfile.tempdir = str(ROOT)
    r, t = [json.loads((P / s / "C058.json").read_text()) for s in ("step1", "step2")]
    b = (P / "step1/C058.xlsx").read_bytes()
    assert j.sha(b) == r["canonical_sha256"] == t["canonical_sha256"]
    assert len(r["attempts"]) == 8 and r["sequence"] == [
        a["target"] for a in r["attempts"]
    ]
    h = sc.patch(b, {}, True)
    g = sc.Graph(sc.read(h))
    baseline = r["baseline_error_cells"]
    base = Engine(baseline, set(), False).run([h])[0]
    attempts = []
    details = []
    for a, z in zip(r["attempts"], t["attempts"], strict=True):
        assert (a["target"], a["reject"]) == (z["target"], z["reject"])
        attempts.append(dict(target=a["target"], reject=a["reject"]))
        d = replay(h, g, base, baseline, a)
        if isinstance(d, str):
            assert d == a["reject"]
        else:
            assert d.get("exception") == z["detail"]
            details.append(d)
    alarms = j.blind_hits(g.w)
    counts = Counter(x.rsplit("!", 1)[0] for x in alarms)
    for x in alarms:
        c = sc.cell(g.w, x)
        assert "%" in c.number_format and j.agrees(c.offset(0, -1), c.offset(0, 1))
    return dict(
        historical_slots=len(r["items"]),
        attempts=attempts,
        rebuild=details,
        alarms=dict(
            full=alarms, by_sheet=counts, scoped={s: hits(g.w, s) for s in SHEETS}
        ),
    )


def score_pair(h, u, k, name, states, am, baseline, prot):
    """Score explicit layouts with full-book recalc and only the declared blind scope."""
    bstates = dict(H=h, U=u, K=u, C=sc.patch(h, {k: None}))
    original = j.structural

    def structural(files, prefix):
        sheet = {"": name, "A": A_SHEET}[prefix]
        with patch.object(j, "scan", lambda w, z: [hits(w, sheet), hits(z, sheet)]):
            r = original(files, prefix)
        if r["target"].rsplit("!", 1)[0] != sheet:
            raise ValueError("scope")
        return r

    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp)
        for prefix, sheet, target, blobs in [
            ("", name, k, bstates),
            ("A", A_SHEET, am["target"], {s: v[0] for s, v in states.items()}),
        ]:
            for state in "CKUH":
                path = folder / (prefix + state)
                path.with_suffix(".xlsx").write_bytes(blobs[state])
                path.with_suffix(".txt").write_text(prompt(sheet, state, target))
        with patch.object(j, "structural", structural):
            score = j.score(folder, baseline)
        if not score["joint"] or any(
            row[2] != 0 for rows in score["checks"].values() for row in rows
        ):
            return 0
        return len(list(folder.glob("*.xlsx")))


def diagnose():
    data = run()
    for d in data["rebuild"]:
        assert d["labels_preserved"] and all(
            not d[key]["interior"]
            and d[key]["translated"]
            and d[key]["distinct_headings"] > 1
            and not d[key]["preexisting"]
            for key in ("A", "B")
        )
        d["cause"] = "B_vertical_headings_differ"
        d["source"] = [
            "graph.py:223-237",
            "shared_control.py:9-19",
            "build_astar.py:158-163,179",
            "build_four_state.py:7-11",
            "series_audit.py:16-23,41-44,61-65",
        ]
    data["first_rejections"] = Counter(a["reject"] for a in data["attempts"])
    data["controls"] = {
        "strict_full_workbook": dict(
            slots=data["historical_slots"], source="historical"
        ),
        "sheet_exact_map": dict(
            slots=sum(d.get("slots", 0) for d in data["rebuild"]), stage="rebuild"
        ),
        "sheet_series_precheck": dict(
            slots=sum(d.get("slots", 0) for d in data["rebuild"] if d["B"]["interior"]),
            stage="B series precheck",
            astar_repair_applicable=False,
        ),
    }
    data["gates"] = "未进入最终评分"
    data["alternation"] = "B/D 金额公式同构，C 为占比，夹在二者之间；E 为另一占比。"
    data["new_unseals"] = data["model_calls"] = 0
    (ROOT / "c058_three_stage_diagnosis.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    diagnose()
