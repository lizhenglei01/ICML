"""Counterfactual eligibility audit. Remove only the terminal exclusion."""

from run_m2plus_v325 import P, load, sc, judge, dump, ROOT
import random
from collections import Counter

from terminal_graph import Terminal


def audit(fid):
    source = P / "step1" / (fid + ".xlsx")
    b = sc.patch(source.read_bytes(), {}, True)
    d, log = judge.batch({"H": b})
    assert not log["exit"] and not log["errors"]
    g = Terminal(sc.read(b))
    nodes = {}
    terminal = {}
    for k in g.nodes:
        try:
            sc.Graph.candidate(g, k, d["H"])
        except ValueError as e:
            nodes[k] = str(e)
            if str(e) == "terminal":
                try:
                    m = g.candidate(k, d["H"])
                    terminal[k] = "interior" if k in m["scope"][1:-1] else "endpoint"
                except ValueError as ex:
                    terminal[k] = str(ex)
    checks = {}
    w = judge.load(b)
    for m in sc.static(g, d["H"], set(), random.Random(731), {}):
        k = m["target"]
        if terminal.get(k) != "interior":
            continue
        c = sc.cell(w, k)
        old = c.value
        c.value = m["fault"]
        hits = judge.blind_hits(w)
        c.value = old

        def labels(cell):
            return tuple(
                x.value.strip()
                for x in cell.parent[cell.row][: cell.column - 1]
                if x.data_type in ("s", "inlineStr")
                and isinstance(x.value, str)
                and x.value.strip()
            )

        cells = [sc.cell(w, t) for t in m["scope"]]
        checks[k] = dict(
            unique=hits == [k],
            hits=len(hits),
            vertical=len({a.column for a in cells}) == 1,
            distinct_labels=len(set(map(labels, cells))),
        )
    dump(
        P / (fid + "_reasons.json"),
        dict(nodes=nodes, bad=g.bad, terminal=terminal, checks=checks),
    )
    result = dict(
        interior_scanned=len(checks),
        unique=sum(x["unique"] for x in checks.values()),
        vertical_mixed_labels=sum(
            x["vertical"] and x["distinct_labels"] > 1 for x in checks.values()
        ),
        nodes=Counter(nodes.values()),
        bad=Counter(g.bad.values()),
        terminal=Counter(terminal.values()),
    )
    print(result)
    return result


if __name__ == "__main__":
    dump(ROOT / "C063_summary.json", audit("C063"))
