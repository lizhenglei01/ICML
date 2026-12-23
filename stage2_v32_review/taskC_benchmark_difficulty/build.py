from common import *
from trim import panel, delta
import build_astar

standard = """Audit every Net Debt bridge with the following four consecutive line items (ignore any source prefix before |): Cash and Short-Term Investments, Debt in Current Liabilities, Long-Term Debt - Total, Net Debt. Use the same value column. Each entity has its own treasury mandate. Add both debt components and subtract the eligible portion of cash. Permitted eligibility rates are 50% and 100%. The applicable mandate for every bridge here is 100%. Use live references."""
exception = """Audit Street case rows (ignore source prefix before |). Within each row, compare a cell only when its immediate left and right live reference formulas translate identically to that position. Require that translated formula unless the visible freeze register authorizes a historical rate. A link to the locked historical rate plus the separately recorded adjustment is mandatory to retain if approved (1), and forbidden if pending (0). The register covers only such links in these rows. Do not change the register."""
delivery = """ At most one error. Preserve all other content, comments, formatting and structure. Save output.xlsx and decision.json containing action (fill for blank, repair for error, preserve if clean), first_cell (sheet!address or null if clean), and evidence (list of strings)."""


def independent(c):
    return not any(
        same(p, c)
        for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]
        if (p := c.parent._cells.get((c.row + dr, c.column + dc)))
    )


def scan():
    rejected = {}
    pool = []
    for i in "1234":
        fid = "dev_0" + i
        w = read(sanitize(fid))
        g = Graph(w)
        reject = rejected[fid] = {}
        for c in cells(w):
            if c.data_type != "f":
                continue
            k = key(c)
            idx = str(w.index(c.parent) + 1) + "!" + c.coordinate
            try:
                if not independent(c):
                    raise ValueError("adjacent translated copy")
                if k in g.bad:
                    raise ValueError("unsupported syntax")
                m = g.candidate(k, {k: g.solve(k, {}, {})}, True)
                m["closure"] = g.closure([k] + m["downstream"])
                if [label(c.offset(row=j)).strip() for j in range(-3, 1)] != [
                    "Cash and Short-Term Investments",
                    "Debt in Current Liabilities",
                    "Long-Term Debt - Total",
                    "Net Debt",
                ]:
                    raise ValueError("no verified four-line treasury identity")
                if pool:
                    raise ValueError("duplicate within-source policy template")
                m.update(
                    fault="="
                    + c.offset(row=-1).coordinate
                    + "+"
                    + c.offset(row=-2).coordinate,
                    operator="omit_cash",
                )
                cash = next(iter(g.nodes[key(c.offset(row=-3))][1][0]))
                m["probes"][2:] = [{cash: cell(w, cash).value + j} for j in (-1, 1)]
                pool.append((fid, g, m))
            except Exception as e:
                reject[idx] = str(e) if type(e) == ValueError else type(e).__name__
    save(ROOT / "rejected_candidates.json", rejected)
    return pool[0]


def bridge():
    fid, g, m = scan()
    b = patch(sanitize(fid), {}, True)
    ref = calc([b] + [patch(b, p) for p in m["probes"]])
    old = build_astar.build

    # Keep the layout transformation, replacing its legacy consensus-only challenge.
    def capture(blob, meta, values, e):
        faulty = panel(patch(blob, {meta["target"]: meta["fault"]}, True), meta)
        meta["witness"] = [
            [row[0], v[meta["target"]]] for row, v in zip(faulty, values)
        ]
        assert any(not close(x, y) for x, y in meta["witness"])
        meta["audit"] = audit(read(blob))
        return blob

    capture(b, m, ref, Batch())
    build_astar.build = capture
    try:
        _, (a, star) = rebuild(g, m, ref, Batch())
    finally:
        build_astar.build = old
    return fid, {"B": (b, m), "Astar": (star, a)}


def register(b, x):
    w = read(b)
    s = w.create_sheet("Freeze register")
    for line in [
        ["controlled_synthetic_augmentation"],
        ["Street case historical rate", x],
        ["Adjustment", 0],
        ["Approval (1 approved, 0 pending)", 0],
    ]:
        s.append(line)
    s.column_dimensions["A"].width = 45
    s.column_dimensions["B"].width = 24
    return (
        patch(pack(w), {key(c): c.value for c in cells(w) if num(c.value)}, True),
        key(s.cell(s.max_row, 2)),
        [s.cell(j, 2) for j in range(2, s.max_row)],
    )


def publish(tier, fid, versions):
    results = {}
    for version, (b, m) in versions.items():
        k = m["target"]
        reg = None
        w = read(b)
        c = cell(w, k)
        if tier == "standard_tier":
            assert independent(c)
            h = b
            u = patch(b, {k: m["fault"]}, True)
            prompt = standard
        else:
            x = m["reference"][0][k]
            b, reg, drivers = register(b, x)
            m["fault"] = "=" + "+".join(
                quote_sheetname(t.parent.title) + "!" + t.coordinate for t in drivers
            )
            u = patch(b, {k: m["fault"]}, True)
            h = patch(u, {reg: 1}, True)
            prompt = exception
        assert xml(u) == xml(h)
        states = dict(C=patch(b, {k: None}, True), K=u, U=u, H=h)
        info = dict(
            family=fid,
            tier=tier,
            version=version,
            target=k,
            formula=m["formula"],
            probes=m["probes"],
            downstream=m["downstream"],
            register=reg,
            source="controlled_synthetic_augmentation",
            files={},
            panels={},
        )
        for z, blob in states.items():
            xml(blob)
            p = ROOT / "public" / digest(f"{tier}/{version}/{z}".encode())[:20]
            p.mkdir(parents=True, exist_ok=True)
            q = (
                prompt
                + delivery
                + (
                    {
                        "K": " Inspect this location: " + k + ".",
                        "C": " Fill the missing formula at " + k + ".",
                    }.get(z, "")
                )
            )
            (p / "input.xlsx").write_bytes(blob)
            (p / "prompt.txt").write_text(q)
            info["files"][z] = dict(
                folder=str(p.relative_to(ROOT)),
                sha=digest(blob),
                prompt=digest(q.encode()),
            )
        info["h_probes"] = (
            [{key(t): t.value + j} for t in drivers for j in [-0.001, 0.001]]
            if reg
            else m["probes"]
        )
        for z, blob in [("H", h), ("U", u), ("R", b)]:
            info["panels"][z] = panel(
                blob, dict(m, probes=info["h_probes"]) if z == "H" else m
            )
        assert delta(info["panels"]["R"], info["panels"]["U"]) > 1e-10
        assert all(v[0] != info["panels"]["R"][0][0] for v in info["panels"]["R"][1:])
        save(ROOT / "private" / tier / (version + ".json"), info)
        results[version] = info["panels"]
    for z in "HUR":
        assert delta(results["B"][z], results["Astar"][z]) <= 1e-10


if __name__ == "__main__":
    publish("standard_tier", *bridge())
    p = ROOT / "private/crop/dev_04"
    publish(
        "H_exception",
        p.name,
        {
            v: (
                (p / (v + "H.xlsx")).read_bytes(),
                json.loads((p / (v + ".json")).read_bytes()),
            )
            for v in ["B", "Astar"]
        },
    )
