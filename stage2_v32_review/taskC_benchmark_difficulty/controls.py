from build import *
from adapted import solve


def get(m, z):
    f = m["files"][z]
    p = ROOT / f["folder"]
    b = (p / "input.xlsx").read_bytes()
    q = (p / "prompt.txt").read_text()
    assert digest(b) == f["sha"] and digest(q.encode()) == f["prompt"]
    return b, q


def renamed(b):
    w = read(b)
    mapping = {s.title: "Tab_" + str(j) for j, s in enumerate(w)}
    for c in cells(w):
        if c.data_type == "f":
            tokens = Tokenizer(c.value).items
            for t in tokens:
                if t.subtype == "RANGE" and "!" in t.value:
                    s, a = t.value.rsplit("!", 1)
                    t.value = (
                        quote_sheetname(mapping[s.strip("'").replace("''", "'")])
                        + "!"
                        + a
                    )
            c.value = "=" + "".join(t.value for t in tokens)
    for s in w:
        s.title = mapping[s.title]
    return (
        patch(pack(w), {key(c): c.value for c in cells(w) if num(c.value)}, True),
        mapping,
    )


def controls():
    jobs = []
    tests = []
    for p in sorted((ROOT / "private").glob("*/*.json")):
        m = json.loads(p.read_bytes())
        k = m["target"]
        u, q = get(m, "U")
        h, _ = get(m, "H")
        c, _ = get(m, "C")
        assert get(m, "K")[0] == u and get(m, "H")[1] == q
        for z in "CKUH":
            b, pr = get(m, z)
            xml(b)
            e, d = solve(b, pr)
            assert (
                d["action"] == dict(C="fill", K="repair", U="repair", H="preserve")[z]
            )
            assert e == ({} if z == "H" else {k: m["formula"]})
        assert xml(u) == xml(h)
        record = dict(tier=m["tier"], version=p.stem)
        if m["register"]:
            for b, status, action in [(h, 0, "repair"), (u, 1, "preserve")]:
                flip = patch(b, {m["register"]: status}, True)
                assert flip == (u if status == 0 else h)
                assert solve(flip, q)[1]["action"] == action
            record["flipped"] = ["repair", "preserve"]
            assert delta(m["panels"]["R"], m["panels"]["U"]) > 1e-10
        else:
            reduced = re.sub(
                "The applicable mandate for every bridge here is 100%. ", "", q
            )
            assert solve(c, reduced)[1]["action"] == "ambiguous"
            f = m["formula"]
            other = f + "*0.5"
            g = Graph(read(c))
            vals = []
            for formula in (f, other):
                a = cell(g.w, k)
                a.value = formula
                g2 = Graph(g.w)
                vals.append(g2.solve(k, {}, {}))
            assert not close(*vals)
            record["without_mandate"] = dict(formulas=[f, other], results=vals)
            for state in "UH":
                data, mp = renamed(get(m, state)[0])
                s, a = k.rsplit("!", 1)
                new = mp[s] + "!" + a
                assert solve(data, q)[0] == ({new: f} if state == "U" else {})
                wc = read(data)
                cell(wc, new).value = f
                assert (
                    independent(cell(wc, new))
                    and Graph(wc).solve(new, {}, {}) == vals[0]
                )
            record["renamed"] = True
        alt = "=(" + m["formula"][1:] + ")+0"
        blob = patch(u, {k: alt})
        jobs.extend([blob] + [patch(blob, t) for t in m["probes"]])
        tests.append((m, record))
    values = calc(jobs)
    for j, (m, r) in enumerate(tests):
        v = [
            [x[t] for t in [m["target"]] + m["downstream"]]
            for x in values[5 * j : 5 * j + 5]
        ]
        r["equivalent_max_error"] = delta(v, m["panels"]["R"])
        assert r["equivalent_max_error"] <= 1e-10
    save(ROOT / "controls.json", [r for m, r in tests])


if __name__ == "__main__":
    controls()
