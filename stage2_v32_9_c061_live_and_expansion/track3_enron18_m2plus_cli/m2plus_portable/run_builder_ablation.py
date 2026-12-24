from auto_discover import *


def static(g, base, drift, rng, r):
    pool = []
    rejects = collections.Counter()
    for k in g.nodes:
        try:
            m = g.candidate(k, base)
            c = cell(g.w, k)
            if any(
                re.search(
                    r"/\$?" + c.column_letter + r"\$?" + str(c.row) + r"\b",
                    cell(g.w, t).value,
                )
                for t in g.rev[k]
                if not cell(g.w, t).value.startswith("=IF(" + c.coordinate + "=0,")
            ):
                raise ValueError("blank denominator")
            m["closure"] = g.closure(m["scope"] + m["downstream"])
            if set(g.closure(m["scope"]) + m["downstream"]) & drift:
                raise ValueError("core drift")
            assign(g, m, base)
            pool.append(m)
        except Exception as ex:
            rejects[str(ex)] += 1
    rng.shuffle(pool)
    pool.sort(key=lambda m: (m["kind"] != "sum", len(m["closure"])))
    r.update(static_rejections=dict(rejects), unsupported=len(g.bad))
    return pool
