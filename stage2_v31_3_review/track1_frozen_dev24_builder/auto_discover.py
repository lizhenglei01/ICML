from build_astar import *
import random


def literal_tree(g, k):
    """Freeze arithmetic without rounding the live result through a cached value."""
    c = cell(g.w, k)
    if num(c.value):
        return "(" + str(c.value) + ")"
    tokens = Tokenizer(c.value).items
    for token in tokens:
        if token.subtype == "RANGE":
            r = g.resolve(c.parent.title, token.value)
            if len(r) != 1:
                raise ValueError("non-scalar freeze")
            token.value = literal_tree(g, r[0])
    result = "(" + "".join(t.value for t in tokens) + ")"
    if len(result) > 8100:
        raise ValueError("long freeze")
    return result


def assign(g, m, base):
    k = m["target"]
    c = cell(g.w, k)
    rs = g.nodes[k][1]
    if m["kind"] == "sum":
        r = rs[0]
        a, b = cell(g.w, r[0]), cell(g.w, r[-1])
        if a.row != b.row and a.column != b.column:
            raise ValueError("rectangular sum")
        for end in [0, -1]:
            if not num(base.get(r[end])) or not base[r[end]]:
                continue
            keep = r[1:] if end == 0 else r[:-1]
            prefix = (
                quote_sheetname(a.parent.title) + "!" if a.parent != c.parent else ""
            )
            m.update(
                operator="sum_range_truncation",
                fault="=SUM("
                + prefix
                + cell(g.w, keep[0]).coordinate
                + ":"
                + cell(g.w, keep[-1]).coordinate
                + ")",
                omitted=r[end],
            )
            return
        raise ValueError("zero endpoints")
    if all(cell(g.w, t).parent == c.parent for t in m["leaves"]):
        tokens = Tokenizer(c.value).items
        for token in tokens:
            if token.subtype != "RANGE":
                continue
            x = refs(c.parent.title, token.value)[0]
            a = cell(g.w, x)
            for dr, dc in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                if a.row + dr < 1 or a.column + dc < 1:
                    continue
                z = a.offset(dr, dc)
                y = key(z)
                if (
                    y not in m["closure"]
                    or y in m["downstream"] + [k]
                    or not num(base.get(y))
                    or close(base[y], base[x])
                ):
                    continue
                token.value = (
                    quote_sheetname(z.parent.title) + "!"
                    if a.parent != c.parent
                    else ""
                ) + z.coordinate
                m.update(
                    operator="wrong_period_or_neighbor_ref",
                    fault="=" + "".join(t.value for t in tokens),
                    shift=[x, y],
                )
                return
    try:
        expression = literal_tree(g, k)
    except ValueError:
        # A rounded constant is allowed only if all baseline outputs still match.
        expression = str(base[k])
    m.update(operator="freeze_const", fault="=" + expression)


def discover_and_build(workbook_path, config, seed):
    if config != {"local_development_authorized": True}:
        raise ValueError("authorization")
    b = Path(workbook_path).read_bytes()
    start = time.monotonic()
    e = Engine()
    r = dict(
        version="3.1",
        seed=seed,
        source_hash=digest(b),
        attempts=[],
        lo=e.log,
        generated=0,
    )
    products = {}
    try:
        w = read(b)
        r.update(
            sheets=len(w.sheetnames),
            populated=len(cells(w)),
            formulas=sum(c.data_type == "f" for c in cells(w)),
        )
        h = patch(b, {}, True)
        v, v2 = e.run([b, b], True)
        if v != v2:
            raise ValueError("unstable")
        base = e.run([h])[0]
        r["drift"] = {
            k: [v.get(k), base.get(k)]
            for k in sorted(v.keys() | base.keys())
            if v.get(k) != base.get(k)
        }
        g = Graph(w)
        scope = audit(read(h), base)
        r.update(scope)
        if scope["h_preexisting_violations"]:
            raise ValueError("preexisting violation")
        r["standard_tier"] = inventory(g, base, r["drift"], scope)
        reject = dict(g.bad)
        pool = []
        for k in g.nodes:
            try:
                m = g.candidate(k, base)
                if not interior(m, scope):
                    raise ValueError("not a homogeneous interior target")
                if any(
                    re.search(
                        r"/\$?"
                        + cell(w, k).column_letter
                        + r"\$?"
                        + str(cell(w, k).row)
                        + r"\b",
                        cell(w, t).value,
                    )
                    for t in g.rev[k]
                    if not cell(w, t).value.startswith(
                        "=IF(" + cell(w, k).coordinate + "=0,"
                    )
                ):
                    raise ValueError("blank denominator")
                m["closure"] = g.closure(m["scope"] + m["downstream"])
                m["core"] = sorted(set(g.closure(m["scope"]) + m["downstream"]))
                if set(m["core"]) & r["drift"].keys():
                    raise ValueError("core drift")
                assign(g, m, base)
                pool.append(m)
            except Exception as ex:
                reject[k] = str(ex)
        random.Random(seed).shuffle(pool)
        pool.sort(
            key=lambda m: (
                m["kind"] != "sum",
                len(m.get("excluded", [])),
                len(m["closure"]),
            )
        )
        r.update(
            parsed=len(g.nodes),
            static=len(pool),
            counts=dict(collections.Counter(reject.values())),
            rejections=reject,
            order=[m["target"] for m in pool],
            operators=dict(collections.Counter(m["operator"] for m in pool)),
        )
        for m in pool[:8]:
            k = m["target"]
            attempt = {"cell": k, "operator": m["operator"]}
            r["attempts"].append(attempt)
            try:
                ref = [base] + e.run([patch(h, p) for p in m["probes"]])
                for p, u in zip(m["probes"], ref[1:]):
                    if not close(g.solve(k, p, {}), u[k]) or close(base[k], u[k]):
                        raise ValueError("inactive/mismatch")
                if not any(
                    not close(base.get(t), u.get(t))
                    for t in m["downstream"]
                    for u in ref[1:]
                ):
                    raise ValueError("inactive downstream")
                states = build(h, m, ref, e)
                info, star = rebuild(g, m, ref, e)
                assert m["audit"] == scope
                info.update(star[0]["audit"])
                products = {"B": (m, states), "Astar": star}
                r.update(
                    generated=1,
                    target=k,
                    operator=m["operator"],
                    tier=m["tier"],
                    scope=m["scope"],
                    astar=info,
                    excluded=m.get("excluded", []),
                    descendants=len(m["downstream"]),
                )
                break
            except Exception as ex:
                attempt["reject"] = repr(ex)
                print(attempt, flush=True)
        if not products:
            r["reject"] = "no verified pair within eight draws"
    except Exception as ex:
        r["reject"] = repr(ex)
    r.update(seconds=time.monotonic() - start, lo_calls=len(e.log))
    return r, products
