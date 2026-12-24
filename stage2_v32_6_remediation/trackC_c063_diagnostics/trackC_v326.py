from pathlib import Path
import sys, inspect, random, csv, json, ast, hashlib, tempfile
from collections import Counter
from unittest.mock import patch

OUT = Path(__file__).resolve().parent
SRC = OUT.parents[1] / "v32_5_builder_generalization/task1_m2plus_v325"
sys.path.insert(0, str(SRC))
import run_m2plus_v325 as f
from terminal_graph import Terminal

s, j = f.sc, f.judge
SOURCE = SRC / "private_diag/step1/C063.xlsx"


def variant(fn, a, b):
    code = inspect.getsource(fn)
    assert code.count(a) == 1
    ns = {}
    exec(code.replace(a, b), fn.__globals__, ns)
    return ns[fn.__name__]


relaxed = variant(j.blind_hits, "tuple(labels[c.row])", "()")
abs_parse = variant(s.parse, '("SUM(", "IF(")', '("SUM(", "IF(", "ABS(")')


def abs_eval(n, x):
    if isinstance(n, ast.Call) and n.func.id == "ABS" and len(n.args) == 1:
        return abs(abs_eval(n.args[0], x))
    return s.evaluate(n, x)


def scan(formula):
    funcs, ops = set(), set()
    for t in s.Tokenizer(formula).items:
        if t.type == "FUNC" and t.subtype == "OPEN":
            funcs.add(t.value[:-1].upper())
        elif t.type.startswith("OPERATOR"):
            ops.add(t.value)
        elif t.subtype not in ("RANGE", "NUMBER") and t.value.strip() not in (
            "",
            "(",
            ")",
            ",",
        ):
            raise ValueError("unclassified token")
    unsupported = funcs - {"SUM", "IF"} | (ops - set("+-*/=<>") - {"<>", ">=", "<="})
    assert unsupported
    return (
        "+".join(sorted(unsupported)),
        ",".join(sorted(funcs)),
        ",".join(sorted(ops)),
    )


def save(name, data):
    f.dump(OUT / (name + ".json"), data)
    if "rows" in data:
        with (OUT / (name + ".csv")).open("w", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(data["rows"][0]))
            writer.writeheader()
            writer.writerows(data["rows"])


def combos(g):
    counts = Counter(scan(s.cell(g.w, k).value) for k in g.bad)
    rows = [
        dict(unsupported=a, functions=b, operators=c, count=n)
        for (a, b, c), n in sorted(counts.items())
    ]
    return dict(
        total=len(g.bad),
        abs_only=sum(r["count"] for r in rows if r["unsupported"] == "ABS"),
        rows=rows,
    )


def build(b):
    r = {}
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        f.build(Path(tmp), "C063", b, r, 1)
    assert not r["terminal_fallback"]
    return dict(
        parsed=r["nodes"],
        unsupported=len(r["bad"]),
        parse_reasons=dict(Counter(r["bad"].values())),
        static_rejections=r["static_rejections"],
        strict_candidates=r["strict_count"],
        closure_excluded=r["nodes"]
        - sum(r["static_rejections"].values())
        - r["strict_count"],
        baseline_errors=len(r["baseline_error_cells"]),
        drift=len(r["drift"]),
        H_alarms=r["H_alarms"],
        attempted=len(r["attempts"]),
        dynamic_rejections=dict(
            Counter(a["reject"] for a in r["attempts"] if "reject" in a)
        ),
        pairs=int(r["selected"] is not None),
        terminal_fallback=False,
    )


def terminals(b):
    h = s.patch(b, {}, True)
    data, log = j.batch({"H": h})
    assert not log["errors"] and not log["exit"]
    g = Terminal(s.read(h))
    pool = s.static(g, data["H"], set(), random.Random(731), {})
    w = j.load(h)
    rules = {"original": j.blind_hits, "relaxed": relaxed}
    clean = {name: set(fn(w)) for name, fn in rules.items()}
    rows = []
    for m in pool:
        k = m["target"]
        if k not in m["scope"][1:-1]:
            continue
        assert not g.rev[k]
        cells = [s.cell(w, t) for t in m["scope"]]
        assert len({c.column for c in cells}) == 1
        labels = {
            tuple(
                x.value.strip()
                for x in c.parent[c.row][: c.column - 1]
                if x.data_type in ("s", "inlineStr")
                and isinstance(x.value, str)
                and x.value.strip()
            )
            for c in cells
        }
        assert len(labels) > 1
        c = s.cell(w, k)
        old = c.value
        c.value = m["fault"]
        digest = hashlib.sha256(json.dumps([k, m["fault"]]).encode()).hexdigest()
        for name, fn in rules.items():
            hits = fn(w)
            rows.append(
                dict(
                    point="T%02d" % (1 + len(rows) // 2),
                    injection_sha256=digest,
                    rule=name,
                    H_orig_alarms=len(clean[name]),
                    other_equals_H=int(set(hits) - {k} == clean[name]),
                    U_hits_target=int(k in hits),
                    U_other_alarms=len(set(hits) - {k}),
                    unique_hit=int(hits == [k]),
                )
            )
        c.value = old
    return dict(
        pool=len(pool),
        interior=len(rows) // 2,
        formal_budget=8,
        diagnostic_only=True,
        rows=rows,
    )


def main():
    b = SOURCE.read_bytes()
    g = s.Graph(s.read(b))
    save("c063_unsupported_combos", combos(g))
    orig = build(b)
    with patch.dict(s.Graph.__init__.__globals__, parse=abs_parse, evaluate=abs_eval):
        plus = build(b)
    save(
        "abs_only_ablation",
        dict(
            original=orig,
            abs_only=plus,
            recovered=plus["parsed"] - orig["parsed"],
            new_unseal=0,
            model_calls=0,
        ),
    )
    save("c063_terminal32_single_factor", terminals(b))


if __name__ == "__main__":
    main()
