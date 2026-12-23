from common import *


def stats(w):
    a = audit(w)
    g = Graph(w)
    edges = {(k, t) for k, v in g.rev.items() for t in v}
    return dict(
        formulas=a["in_scope_formula_cells"],
        candidates=len(set(sum(a["series"], []))),
        sheets=len(w.sheetnames),
        nodes=len({x for e in edges for x in e} | set(g.nodes) | set(g.bad)),
        edges=len(edges),
        total=len(g.nodes) + len(g.bad),
        unresolved=len(g.bad.keys() - g.extra.keys()),
    )


def panel(b, m):
    ts = [m["target"]] + m["downstream"]
    return [[v[t] for t in ts] for v in calc([b] + [patch(b, p) for p in m["probes"]])]


def delta(x, y):
    assert len(x) == len(y) == 5 and all(
        len(a) == len(b)
        and all(
            (num(i) and num(j)) or (type(i) == type(j) == str and i == j)
            for i, j in zip(a, b)
        )
        for a, b in zip(x, y)
    )
    return max(abs(i - j) for a, b in zip(x, y) for i, j in zip(a, b) if num(i))


def trim(p):
    load = lambda v: json.loads((p / (v + ".json")).read_bytes())
    m = load("B")
    a = load("Astar")
    k = m["target"]
    b = (p / "BH.xlsx").read_bytes()
    w = read(b)
    g = Graph(w)
    c = cell(w, k)
    keep = set(m["closure"])
    target = a["audit"]["in_scope_formula_cells"]
    attempts = []
    for r in [0, 1, 2, 3, 4, 6, 8, 12] + ([-1, -2, -3, -4] if target < 50 else []):
        try:
            extra = [
                key(x)
                for x in cells(w)
                if x.parent == c.parent
                and abs(x.row - c.row) <= r
                and abs(x.column - c.column) <= r + 2
                and (num(x.value) or x.data_type == "f")
            ]
            if r < 0:
                extra = [
                    key(x)
                    for x in cells(w)
                    if x.parent == c.parent
                    and c.row <= x.row <= c.row + 2
                    and abs(x.column - c.column) <= -r
                    and x.data_type == "f"
                ]
            subset = set(g.closure(list(keep) + extra))
            wp = read(b)
            for s in list(wp):
                if not any(t.startswith(s.title + "!") for t in subset):
                    wp.remove(s)
                    continue
                for x in list(s._cells.values()):
                    if (num(x.value) or x.data_type == "f") and key(x) not in subset:
                        x.value = None
            nums = {key(x): x.value for x in cells(wp) if num(x.value)}
            h = patch(pack(wp), nums, True)
            u = patch(h, {k: m["fault"]}, True)
            au = audit(read(h))
            assert not au["h_preexisting_violations"] and violations(
                read(u), au["series"]
            ) == [k], "scope drift"
            attempts.append((abs(au["in_scope_formula_cells"] - target), -r, h, u))
        except Exception as e:
            print(p.name, r, str(e)[:100])
    result = {
        "stats": {},
        "panels": {},
        "target_and_downstream": [k] + m["downstream"],
        "attempts": [(x, -y) for x, y, *_ in attempts],
    }
    for v, n in [("B", m), ("Astar", a)]:
        result["stats"][v] = stats(read((p / (v + "H.xlsx")).read_bytes()))
        result["panels"][v] = {
            z: panel((p / (v + z + ".xlsx")).read_bytes(), n) for z in "HU"
        }
        assert xml((p / (v + "H.xlsx")).read_bytes()) == xml(
            (p / (v + "U.xlsx")).read_bytes()
        )
    for gap, neg, h, u in sorted(attempts):
        try:
            assert xml(h) == xml(u)
            panels = {z: panel(blob, m) for z, blob in zip("HU", [h, u])}
            err = max(
                delta(panels[z], result["panels"][v][z])
                for z in "HU"
                for v in ["B", "Astar"]
            )
            assert err <= 1e-10, err
            result.update(radius=-neg, max_abs=err)
            result["stats"]["B_crop"] = stats(read(h))
            result["panels"]["B_crop"] = panels
            for z, blob in zip("HU", [h, u]):
                (p / ("B_crop" + z + ".xlsx")).write_bytes(blob)
            save(p / "comparison.json", result)
            print(p.name, result["stats"], err)
            return
        except Exception as e:
            print("reject", p.name, neg, e)
    raise ValueError("no viable crop")


if __name__ == "__main__":
    for p in sorted((ROOT / "private/crop").iterdir()):
        try:
            trim(p)
        except Exception as e:
            print(p.name, repr(e))
