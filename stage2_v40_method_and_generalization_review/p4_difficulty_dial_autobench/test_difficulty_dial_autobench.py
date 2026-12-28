import sys

sys.dont_write_bytecode = True
from dial_generator import *
from dial_grader import *
from discover import *
import concurrent.futures

P = Path("dialpool")
panel = "G019 B5_008 B4_004 C030 B4_012 B5_006 B5_030 B7_023".split()


def lexical(names):
    guard = (R / "pure_generic_guard_prompt.txt").read_text().casefold()
    for (
        x
    ) in "share price|stock price|tax rate|discount rate|interest convention|denominator|roi|return on investment|blank cell|lbo|dcf|pp&e|cap|30%".split(
        "|"
    ):
        assert x not in guard, x
    for x in list(names) + panel + LEVELS + MATCHED:
        assert not re.search(
            r"(?<!\w)" + re.escape(x.strip().casefold()) + r"(?!\w)",
            guard + " " + PROMPT.lower(),
        ), x
    assert not re.search(r"\b[A-Z]{1,3}\d+\b", PROMPT)


def one(i):
    build = "--freeze" in sys.argv
    folder = R / "private" / i
    if build:
        folder.mkdir(exist_ok=True, parents=True)
        for ext, name in [
            ("m2", "key.json"),
            ("g2", "gold_nocache_asset"),
            ("xlsx", "source_asset"),
        ]:
            (folder / name).write_bytes((P / (i + "." + ext)).read_bytes())
        match_controls(folder)
    m = json.loads((folder / "key.json").read_text())
    gold = (folder / "gold_nocache_asset").read_bytes()
    raw = folder / "source_asset"
    g = build_dependency_graph(raw)
    fs = g.graph["formulas"]
    n = g.graph["nums"]
    a = g.graph["analysis"]
    lexical(a.w.sheetnames)
    assert len(a.w.sheetnames) >= 4 and len(fs) >= 200 and len({k[0] for k in fs}) >= 3
    assert (
        patch(
            raw.read_bytes(),
            {k: f for k, f in fs.items() if k not in g.graph["arrays"]},
        )
        == gold
        and not m["unsupported"]
    )
    edits = {tuple(k): f for k, (op, f) in m["edits"]}
    u, v, w = edits
    assert nx.has_path(g, u, v) and len({k[0] for k in edits}) == 3
    drivers = {tuple(k): x for k, x in m["drivers"]}
    assert all(not a.guard(k) for k in drivers)
    for k, (op, f) in m["edits"]:
        assert (op, f) in list(ops(tuple(k), fs[tuple(k)], a, n))
    unrelated = next(
        k
        for k in fs
        if n.get(k)
        and not g.out_degree(k)
        and g.in_degree(k)
        and k not in g.graph["arrays"]
        and k not in edits
        and not nx.ancestors(g, k).intersection(edits)
    )
    blank = (
        "=" + col(a.w[unrelated[0]].max_column + 1) + str(a.w[unrelated[0]].max_row + 1)
    )
    books = {"gold": gold, "damage": patch(gold, {unrelated: blank})}
    books["without_upstream"] = patch(gold, {v: edits[v], w: edits[w]})
    for j, k in enumerate(edits):
        books["partial" + str(j)] = patch(gold, {k: edits[k]})
    rows_out = []
    for j, level in enumerate(LEVELS):
        t = list(edits)[:j]
        b = patch(gold, {k: edits[k] for k in t})
        h = sha(b)
        file = R / "workbooks" / (h[:20] + "_asset")
        if build:
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(b)
        assert file.read_bytes() == b and (j or gold == b)
        books[level] = file.read_bytes()
        if j:
            books["constant" + str(j)] = patch(gold, {k: n[k] for k in t})
            eq = {k: "=(" + fs[k][1:] + ")+0" for k in t}
            assert all(eq[k] != fs[k] for k in t)
            books["equiv" + str(j)] = patch(gold, eq)
    default = recalculate({"gold": gold}, drivers, False)["gold"]
    # Reuse exactly identical mutant bytes within a family.
    unique = {sha(b): b for b in books.values()}
    cached = recalculate(unique, drivers)
    runs = {z: cached[sha(b)] for z, b in books.items()}
    clean = runs["gold"]
    assert not diff(n, clean[0][0]) and compare(clean, default, edits)["passed"]
    assert edits.keys() <= diff(clean[0][0], clean[1][0]), i
    probes = calc([patch(gold, {k: x}) for k, x in drivers.items()])
    for k, p in zip(edits, m["witnesses"]):
        r, e = probes[list(drivers).index(tuple(p))]
        assert not e and k in diff(n, r)
    assert v in diff(n, runs["partial0"][0][0])
    assert v in diff(runs["without_upstream"][0][0], runs[LEVELS[3]][0][0])
    for j in (0, 1):
        assert v in diff(runs["partial" + str(j)][0][0], runs[LEVELS[2]][0][0])
    for j, level in enumerate(LEVELS):
        t = list(edits)[:j]
        b = books[level]
        r = runs[level]
        result = {z: compare(clean, runs[z], t) for z in ["gold", level]}
        assert result["gold"]["passed"] and result[level]["passed"] == (j == 0)
        assert all(not e for y, e in r) and set(t) <= diff(n, r[0][0]) & r[0][0].keys()
        if j:
            for z in ["damage", "constant" + str(j), "equiv" + str(j)] + (
                ["partial" + str(l) for l in range(j)] if j >= 2 else []
            ):
                q = result[z] = compare(clean, runs[z], t)
                sc = q["scenarios"]
                assert q["passed"] == z.startswith("equiv"), (i, z, q)
                if z == "damage":
                    assert all(
                        not a["targets"] and a["collateral"] and not a["errors"]
                        for a in sc
                    )
                if z.startswith("constant"):
                    assert not sc[0]["targets"] and sc[1]["targets"] == j, (i, z, q)
                if z.startswith("partial"):
                    assert sc[0]["targets"] and not sc[0]["errors"]
        metrics = audit(fs | {k: edits[k] for k in t}, *r[0], t)
        assert metrics["H1_hits"] == metrics["H2_hits"] == 0
        ops_used = [x[1][0] for x in m["edits"][:j]]
        assert len(set(ops_used)) >= min(j, 2)
        row = dict(
            family=i,
            source="SB2V" if i.startswith("Financial") else "MIT",
            dial_level=level,
            k=j,
            distinct_sheets=j,
            coupled=j >= 2,
            operators="|".join(ops_used),
            source_sha256=sha(raw.read_bytes()),
            gold_sha256=sha(gold),
            input_sha256=sha(b),
            workbook="workbooks/" + sha(b)[:20] + "_asset",
            prompt=PROMPT,
            **metrics
        )
        rows_out.append(dict(row=row, tests=result, metrics=metrics))
    print("PASS", i, flush=True)
    return rows_out


CASES = {
    "G019": (42, "cross_sheet", "independent"),
    "B7_023": (43, "same_sheet", "independent"),
    "B5_008": (44, "cross_sheet", "coupled"),
}


def extra(i):
    folder = R / "private" / i
    raw = folder / "source_asset"
    gold = (folder / "gold_nocache_asset").read_bytes()
    g = build_dependency_graph(raw)
    fs, n, a = [g.graph[x] for x in ("formulas", "nums", "analysis")]
    ctrl = json.loads((folder / "controls.json").read_text())
    assert ctrl["edits"][0] == json.loads((folder / "key.json").read_text())["edits"][0]
    features = [match_features(g, tuple(k), op) for k, (op, f) in ctrl["edits"][1:]]
    assert [list(t) for t in features] == ctrl["features"] and list(
        match_cost(*features)
    ) == ctrl["cost"]
    match = dict(family=i)
    for label, (k, (op, f)) in zip("TPQ", ctrl["edits"]):
        match[label + "_sheet"], match[label + "_cell"] = k
        (
            match[label + "_operator"],
            match[label + "_length"],
            match[label + "_fanout"],
        ) = match_features(g, tuple(k), op)
    match.update(
        operator_mismatch=ctrl["cost"][0],
        length_gap=abs(features[0][1] - features[1][1]),
        fanout_gap=abs(features[0][2] - features[1][2]),
    )
    out = []
    for idx, level in enumerate(MATCHED + (["random_interval"] if i in CASES else [])):
        if idx < 2:
            info = ctrl
            chosen = [ctrl["edits"][j] for j in (0, 1 + idx)]
            layout = ["same_sheet", "cross_sheet"][idx]
            coupling = "independent"
        else:
            seed, layout, coupling = CASES[i]
            b = generate_parameterized(raw, (2, 4), layout, coupling, seed)
            count = random.Random(seed).randint(2, 4)
            repeated = generate_parameterized(raw, (2, 4), layout, coupling, seed)
            assert (
                b == repeated
                and b.metadata == repeated.metadata
                and b.metadata["k"] == count
            )
            info = b.metadata
            chosen = info["edits"]
            assert len(chosen) == count
        drivers = {tuple(k): x for k, x in info["drivers"]}
        assert all(not a.guard(x) and n[x] * 1.1 == v for x, v in drivers.items())
        edits = {tuple(k): (op, f) for k, (op, f) in chosen}
        t = list(edits)
        j = len(t)
        assert j == len(chosen)
        for k, o in edits.items():
            assert o in list(ops(k, fs[k], a, n))
        num_sheets = len({x[0] for x in t})
        assert num_sheets == (1 if layout == "same_sheet" else j)
        if coupling == "independent":
            assert independent(g, t) and independent(augmented(g, edits), t)
        else:
            assert any(
                x[0] != y[0] and nx.has_path(g, x, y)
                for x, y in itertools.permutations(t, 2)
            )
        book = patch(gold, {x: f for x, (_, f) in edits.items()})
        h = sha(book)
        file = R / "workbooks" / (h[:20] + "_asset")
        if idx < 2:
            if "--extend" in sys.argv or "--freeze" in sys.argv:
                file.write_bytes(book)
            assert file.read_bytes() == book
        else:
            assert b == book
        unrelated = next(
            k
            for k in fs
            if n.get(k)
            and not g.out_degree(k)
            and g.in_degree(k)
            and k not in g.graph["arrays"]
            and k not in edits
            and not nx.ancestors(g, k).intersection(t)
        )
        blank = (
            "="
            + col(a.w[unrelated[0]].max_column + 1)
            + str(a.w[unrelated[0]].max_row + 1)
        )
        eq = {x: "=(" + fs[x][1:] + ")+0" for x in t}
        assert all(eq[x] != fs[x] for x in t)
        books = {
            "gold": gold,
            level: book,
            "damage": patch(gold, {unrelated: blank}),
            "constant" + str(j): patch(gold, {x: n[x] for x in t}),
            "equiv" + str(j): patch(gold, eq),
        }
        for l, x in enumerate(t):
            books["partial" + str(l)] = patch(gold, {x: edits[x][1]})
        default = recalculate({"gold": gold}, drivers, False)["gold"]
        runs = recalculate(books, drivers)
        clean = runs["gold"]
        assert not diff(n, clean[0][0]) and set(t) <= diff(n, clean[1][0])
        assert all(
            not e and set(t) <= vals.keys()
            for series in runs.values()
            for vals, e in series
        )
        result = {z: compare(clean, r, t) for z, r in runs.items()}
        result["gold"] = compare(clean, default, t)
        assert all(
            q["passed"] == (z == "gold" or z.startswith("equiv"))
            for z, q in result.items()
        ), (i, level, result)
        assert set(t) <= diff(n, runs[level][0][0])
        assert all(
            not y["targets"] and y["collateral"] for y in result["damage"]["scenarios"]
        )
        s = result["constant" + str(j)]["scenarios"]
        assert not s[0]["targets"] and s[1]["targets"] == j
        for l, x in enumerate(t):
            r = runs["partial" + str(l)]
            assert x in diff(n, r[0][0])
            if coupling == "independent":
                for z in (0, 1):
                    assert not ((diff(clean[z][0], r[z][0]) & set(t)) - {x})
                    assert x not in diff(r[z][0], runs[level][z][0])
        metrics = audit(fs | {x: f for x, (_, f) in edits.items()}, *runs[level][0], t)
        assert metrics["H1_hits"] == metrics["H2_hits"] == 0
        row = dict(
            family=i,
            source="MIT",
            dial_level=level,
            k=j,
            distinct_sheets=num_sheets,
            coupled=coupling == "coupled",
            operators="|".join(o for o, f in edits.values()),
            source_sha256=sha(raw.read_bytes()),
            gold_sha256=sha(gold),
            input_sha256=h,
            workbook="workbooks/" + file.name if idx < 2 else "",
            prompt=PROMPT,
            **metrics
        )
        out.append(dict(row=row, tests=result, metrics=metrics))
    print("PASS controls", i, flush=True)
    return match, out


if __name__ == "__main__":
    for args in [
        (0,),
        (True,),
        ((4, 2),),
        (1, "any", "coupled"),
        (2, "same_sheet", "coupled"),
        (1, "bad"),
        (2, "any", "bad"),
    ]:
        try:
            generate_parameterized(None, *args)
        except ValueError:
            continue
        raise AssertionError(args)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="dial-version-") as t:
        assert "7.3.7.2" in subprocess.check_output(
            ["libreoffice", "-env:UserInstallation=" + Path(t).as_uri(), "--version"],
            text=True,
        )
    with concurrent.futures.ProcessPoolExecutor(8) as pool:
        data = list(itertools.chain.from_iterable(pool.map(one, panel)))
        controls = list(pool.map(extra, panel))
    from panel import verify

    verify(data, controls, "--freeze" in sys.argv, "--extend" in sys.argv)
