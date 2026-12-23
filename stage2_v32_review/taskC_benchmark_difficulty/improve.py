from trim import *

for i in "12":
    p = ROOT / "private/crop" / ("dev_0" + i)
    b = (p / "BH.xlsx").read_bytes()
    w = read(b)
    g = Graph(w)
    m = json.loads((p / "B.json").read_bytes())
    k = m["target"]
    c = cell(w, k)
    target = json.loads((p / "Astar.json").read_bytes())["audit"][
        "in_scope_formula_cells"
    ]
    keep = set(m["closure"])
    scores = []

    def closure(seed):
        out = set()
        todo = list(seed)
        while todo:
            x = todo.pop()
            if x in out:
                continue
            out.add(x)
            if x in g.nodes:
                todo.extend(t for rr in g.nodes[x][1] for t in rr)
            elif x in g.extra:
                todo.extend(t for rr in g.extra[x] for t in rr)
            elif x in g.bad:
                raise ValueError("unknown")
        return out

    def choose(extra, tag):
        sub = keep | closure(extra)
        if any(t[0] == sub for t in scores):
            return
        wp = read(b)
        for s in list(wp):
            if not any(t.startswith(s.title + "!") for t in sub):
                wp.remove(s)
                continue
            for x in list(s._cells.values()):
                if (num(x.value) or x.data_type == "f") and key(x) not in sub:
                    x.value = None
        a = audit(wp)
        if a["h_preexisting_violations"]:
            return
        scores.append((sub, abs(a["in_scope_formula_cells"] - target), tag))

    if i == "1":
        for j in [-2, -3, -4, -5, -6, -7, 3, 7, 8, 9, 10]:
            for width in [1, 2, 3]:
                choose(
                    [
                        key(x)
                        for x in c.parent[c.row + j]
                        if abs(x.column - c.column) <= width and x.data_type == "f"
                    ],
                    [j, width],
                )
    else:
        for r in [35, 50, 65, 80, 90, 100, 120, 140, 160, 180, 250, 500]:
            choose(
                [
                    key(x)
                    for x in cells(w)
                    if x.parent == c.parent
                    and abs(x.row - c.row) <= r
                    and (num(x.value) or x.data_type == "f")
                ],
                r,
            )
    print(i, [(d, t) for _, d, t in scores])
    result = json.loads((p / "comparison.json").read_bytes())
    for sub, d, t in sorted(scores, key=lambda x: x[1]):
        if d >= abs(result["stats"]["B_crop"]["formulas"] - target):
            break
        wp = read(b)
        for s in list(wp):
            if not any(x.startswith(s.title + "!") for x in sub):
                wp.remove(s)
                continue
            for x in list(s._cells.values()):
                if (num(x.value) or x.data_type == "f") and key(x) not in sub:
                    x.value = None
        h = patch(pack(wp), {key(x): x.value for x in cells(wp) if num(x.value)}, True)
        u = patch(h, {k: m["fault"]}, True)
        if violations(read(u), audit(wp)["series"]) != [k]:
            continue
        assert xml(h) == xml(u)
        try:
            panels = {z: panel(blob, m) for z, blob in zip("HU", [h, u])}
        except ValueError as e:
            print(e)
            continue
        err = max(
            delta(panels[z], result["panels"][v][z])
            for z in "HU"
            for v in ["B", "Astar"]
        )
        if err > 1e-10:
            continue
        result.update(
            radius=None,
            extra_rows=t,
            max_abs=err,
            expanded_search=[(d, t) for _, d, t in scores],
        )
        result["stats"]["B_crop"] = stats(read(h))
        result["panels"]["B_crop"] = panels
        for z, blob in zip("HU", [h, u]):
            (p / ("B_crop" + z + ".xlsx")).write_bytes(blob)
        save(p / "comparison.json", result)
        print(p.name, result["stats"], err)
        break
