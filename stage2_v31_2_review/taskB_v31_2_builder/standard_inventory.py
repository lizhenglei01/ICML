"""Read-only second pass over the static singleton inventory, no issued arms."""

from build_astar import *
from control_engine import ControlEngine


def business_rule(g, k):
    # Match business names independently of workbook identifiers / addresses.
    n, rs = g.nodes[k]
    if any(len(r) != 1 for r in rs):
        return
    names = [label(cell(g.w, t)).lower() for t in [k] + [r[0] for r in rs]]
    expr = ast.unparse(n)
    for patterns, formula, rule in [
        (
            (
                "net debt",
                "long.term debt",
                "debt in current liabilities",
                "cash and short.term investments",
            ),
            "x0 + x1 - x2",
            "long-term debt plus current debt less cash and short-term investments",
        ),
        (
            ("enterprise value", "market cap", "net cash"),
            "x0 - x1",
            "market capitalization less net cash",
        ),
        (
            ("backlog.*÷.*revenue", "order backlog", "revenue"),
            "x0 / x1",
            "backlog divided by revenue",
        ),
    ]:
        if (
            expr == formula
            and len(names) == len(patterns)
            and all(re.match(p, v) for p, v in zip(patterns, names))
        ):
            return rule


def supplement(b, inv):
    e = ControlEngine()
    g = Graph(read(b))
    results = []
    for k in inv["cells"].get("static pass pending rule review", []):
        rule = business_rule(g, k)
        rec = dict(target=k, rule=rule, paired=False)
        results.append(rec)
        if not rule:
            rec["reject"] = "business labels insufficient"
            continue
        try:
            base = e.run([b])[0]
            m = g.candidate(k, base, independent=True)
            m["closure"] = g.closure([k] + m["downstream"])
            m.update(fault="=" + str(base[k]), operator="freeze_const")
            ref = [base] + e.run([patch(b, p) for p in m["probes"]])
            for p, v in zip(m["probes"], ref[1:]):
                if not close(g.solve(k, p, {}), v[k]) or close(v[k], base[k]):
                    raise ValueError("inactive probe / mismatch")
            if not any(
                not close(v[t], base[t]) for v in ref[1:] for t in m["downstream"]
            ):
                raise ValueError("inactive downstream")
            rec["astar"] = rebuild(g, m, ref, e, inventory_only=True)
            rec["paired"] = True
        except Exception as ex:
            rec["reject"] = repr(ex)
    inv.update(
        review=results,
        rule_verified=sum(bool(r["rule"]) for r in results),
        paired=sum(r["paired"] for r in results),
        lo_calls=len(e.log),
    )
