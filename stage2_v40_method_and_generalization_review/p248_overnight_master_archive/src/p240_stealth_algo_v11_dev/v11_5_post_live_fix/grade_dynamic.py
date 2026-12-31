from engine import *


def leak(w, book, correct):
    wb = a.book(book)
    left = a.extract(wb)
    with zipfile.ZipFile(io.BytesIO(book)) as z:
        for n in z.namelist():
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                r = a.ET.fromstring(z.read(n))
                assert all(f.getparent().find("{*}v") is None for f in r.iter("{*}f"))
            if n.endswith(".xml"):
                assert all(
                    (">" + f[1:] + "<").encode() not in z.read(n)
                    for f in correct.values()
                )
    for k, f in correct.items():
        assert pos(k)[1] not in prompt and f not in prompt
        for j, h in left.items():
            if isinstance(h, str):
                assert not copyable(k, f, j, h), (k, j)
        for s in wb:
            for c in s._cells.values():
                for t in [
                    c.value if c.data_type != "f" else None,
                    c.comment.text if c.comment else None,
                    (c.hyperlink.target, c.hyperlink.location) if c.hyperlink else None,
                ]:
                    if isinstance(t, str):
                        assert canon(f[1:]) not in canon(t), (k, c.coordinate)


def same(g, b):
    return g.keys() == b.keys() and all(
        (
            math.isclose(x, b[k], rel_tol=1e-10, abs_tol=1e-8)
            if num(x) and num(b[k])
            else x == b[k]
        )
        for k, x in g.items()
    )


def snapshot(w, targets):
    return (
        [(s.title, s.sheet_state, sorted(map(str, s.merged_cells.ranges))) for s in w],
        sorted((n, d.attr_text) for n, d in w.defined_names.items()),
        {
            (s.title, c.coordinate): (
                c.data_type,
                str(vars(c.value)) if hasattr(c.value, "__dict__") else c.value,
                tuple(c._style or ()),
                c.comment.text if c.comment else None,
                (c.hyperlink.target, c.hyperlink.location) if c.hyperlink else None,
            )
            for s in w
            for c in s._cells.values()
            if (s.title, c.coordinate) not in targets
            and (c.value is not None or c.has_style or c.comment)
        },
    )


def grade(book, baseline, targets, calc, grids, d, vs, boxes, cache):
    try:
        w = a.book(clean_local(book))
        if snapshot(w, set(map(pos, targets))) != baseline:
            return "FAIL"

        for k in targets:
            s, p = pos(k)
            c = w[s][p]
            if c.data_type != "f" or not any(
                t.subtype == "RANGE" for t in Tokenizer(c.value).items
            ):
                return "FAIL"

        for n, v in enumerate(vs):
            b = a.patch(book, v)
            key = a.sha(b)
            if key not in cache:
                cache[key] = same(grids[n], calc.grid(b, boxes))
            if not cache[key]:
                return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def books(clean, r):
    d = r["driver"]["key"]
    for v in r["vectors"]:
        g = clean_cache(a.patch(clean, v))
        yield g, a.patch(g, r["bad"])


def verify(c, clean, w, boxes, F, r, pids, control=False):
    bad = r["bad"]
    correct = {k: F[k] for k in bad}
    k = next(iter(bad))
    d = r["driver"]["key"]
    assert d not in safety(w[pos(d)[0]])
    assert not any(syntax_leak(f) for f in bad.values())
    vs = r["points"]
    for key in r["vectors"][0]:
        assert key not in safety(w[pos(key)[0]])
    assert len(r["vectors"]) == 4 and all(
        set(v) == set(r["vectors"][0]) and v[d] == vs[i]
        for i, v in enumerate(r["vectors"])
    )
    pairs = list(books(clean, r))
    grids = []
    ev = []
    cache = {}
    for n, (gold, fault) in enumerate(pairs):
        if not control:
            leak(w, fault, correct)
        assert diff(values(a.book(gold)), values(a.book(fault))) == set(map(pos, bad))
        g = c.grid(gold, boxes)
        b = c.grid(fault, boxes)
        grids.append(g)
        ab, rel = delta(g, b, bad)
        if control:
            assert g != b
        else:
            assert (g == b) == (n == 0)
            if n in (1, 2):
                assert exposed(g, b, bad), "partial_exposure_anchoring"
        if not control and n == 1:
            assert 0 < rel < 0.3
        if not control and n == 2:
            assert rel >= 0.3 and ab > ev[1]["abs"]
        if n == 3:
            assert ab > 0
        for s in [] if control else w:
            for cell in s._cells.values():
                if cell.data_type == "s":
                    for key in bad:
                        if abs(g[key]) >= 1000:
                            assert f"{g[key]:,.0f}" not in str(cell.value)
        ev.append(
            dict(
                gold=datahash(g),
                fault=datahash(b),
                abs=ab,
                relative=rel,
                targets={j: [g[j], b[j]] for j in bad},
                file=a.sha(fault),
            )
        )
    with Calc(c.errors, pids) as rev:
        for n in reversed(range(4)):
            for j, key in [(1, "fault"), (0, "gold")]:
                assert datahash(rev.grid(pairs[n][j], boxes)) == ev[n][key]
        assert pids[-1] != pids[0]
        for n, (gold, fault) in enumerate(pairs[:3]):
            base = snapshot(a.book(fault), set(map(pos, bad)))
            fixed = a.patch(fault, correct)
            f = correct[k][1:]
            other = next((j for j in F if j not in bad and isinstance(F[j], str)), None)
            if other:
                extra = a.patch(
                    fixed, {other: "=1234567" if F[other] != "=1234567" else "=1234568"}
                )
                kind = "formula"
            else:
                wb = a.book(fixed)
                candidates = [
                    (s.title + "!" + t.coordinate, t)
                    for s in wb
                    for t in s._cells.values()
                    if num(t.value) or (t.data_type == "s" and t.value)
                ]
                other, t = min(
                    candidates, key=lambda pair: (pair[0] == d, not num(pair[1].value))
                )
                kind = "number" if num(t.value) else "text"
                t.value = (
                    (0 if t.value else 1)
                    if kind == "number"
                    else "changed" if t.value != "changed" else "changed2"
                )
                stream = io.BytesIO()
                wb.save(stream)
                extra = stream.getvalue()
            assert diff(values(a.book(extra)), values(a.book(fixed))) == {pos(other)}
            ev[n].update(extra_kind=kind, extra_cell=other)
            ref = quote_sheetname(pos(d)[0]) + "!" + pos(d)[1]
            lucky = a.patch(fixed, {k: f"=({f})+({ref}-{vs[n]})"})
            assert same(grids[n], rev.grid(lucky, boxes))
            constant = a.book(fixed)
            constant[pos(k)[0]][pos(k)[1]] = grids[n][k]
            buf = io.BytesIO()
            constant.save(buf)
            tests = dict(
                repair=fixed,
                equivalent=a.patch(fixed, {k: f"=({f})+0"}),
                literal=buf.getvalue(),
                constant_formula=a.patch(fixed, {k: "=" + str(grids[n][k])}),
                wrong=a.patch(fixed, {k: f"=({f})+1"}),
                current_only=lucky,
                extra=extra,
                input_edit=a.patch(fixed, {d: vs[-1]}),
                unchanged=fault,
            )
            res = {
                name: grade(b, base, bad, rev, grids, d, r["vectors"], boxes, cache)
                for name, b in tests.items()
            }
            assert list(res.values()) == ["PASS"] * 2 + ["FAIL"] * 7, res
            ev[n]["tests"] = res
    return ev


if __name__ == "__main__":
    r = json.loads(Path(sys.argv[1]).read_text())
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from execute import source

    with source(r["i"]) as x:
        _, clean, w, boxes, F = prepare(x)
    with Calc() as c:
        c.grid(clean, boxes)
        pairs = list(books(clean, r["result"]))
        bad = r["result"]["bad"]
        print(
            grade(
                Path(sys.argv[3]).read_bytes(),
                snapshot(a.book(pairs[int(sys.argv[2])][1]), set(map(pos, bad))),
                bad,
                c,
                [c.grid(g, boxes) for g, b in pairs],
                r["result"]["driver"]["key"],
                r["result"]["vectors"],
                boxes,
                {},
            )
        )
