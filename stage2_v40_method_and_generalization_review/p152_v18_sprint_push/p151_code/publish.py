"""Only pseudonymous IDs, hashes, thresholds and aggregate outcomes leave the scratch tree."""

from run_p151_experiments import *
import shutil, zipfile

EXP1 = "p151_exp1_old59_upgrade.csv"
EXP2 = "p151_exp2_budget_comparison.csv"
EXP3 = "p151_exp3_unseen57_generalization.csv"
TRACE = "p151_trials.json"
PILOT = D / "frozen_2x4_pilot"
BUDGETS = (5, 10, 20, 30)


def write(name, rows):
    with (D / name).open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0])
        wr.writeheader()
        wr.writerows(rows)


def as_public(t, a, method, experiment):
    s, i, p, ts, q = t
    r = a[method]
    return dict(
        experiment=experiment,
        source=s,
        task=i,
        book=sha(p.read_bytes()),
        candidate=digest([sha(p.read_bytes()), a["F"], a["G"]]),
        block=digest(sorted(a["F"])),
        width=len(a["F"]),
        f_hash=digest(a["F"]),
        g_hash=digest(a["G"]),
        operator=a["op"],
        cue=a["cue"],
        clean=a["clean"],
        method=method,
        setup=r.get("startup", a.get("setup", 0)),
        **{k: v for k, v in r.items() if k not in ("edit", "startup")},
        edit_hash=digest(r["edit"]),
        changed=len(r["edit"])
    )


def semantic_gate(t, records):
    # Conservative veto applied identically after the first numerical hit, across algorithms.
    good = [
        (a, m)
        for a in records
        for m in METHODS
        if a.get(m, {}).get("tier") in TIERS[:2]
    ]
    if not good:
        return
    w = Book(t)
    for a, m in good:
        r = a[m]
        for l, y in r["edit"].items():
            assert w.bound(l).credible(y)
            label = w.labels[l]
            if re.search(
                r"\b(?:weights?|flag|switch|toggle|dummy|yes/no|binary|indicator)\b|[?？]",
                label,
            ) or (re.search(r"\b(?:life|term|tenor)\b.*years?", label) and int(y) != y):
                r.update(tier=TIERS[2], audit="SEMANTIC_VETO")


def collect(tt):
    z = []
    for t in tt:
        s, i, p, ts, q = t
        scan = json.loads((W / (i + ".scan")).read_text())
        assert len(scan) == len(schedule(getplan(i)))
        if q:
            *comp, orig = json.loads((W / (i + ".compare")).read_text())
            semantic_gate(t, comp + [orig] + scan)
            z.append(as_public(t, orig, METHODS[-1], "1A"))
            for a in comp:
                for m in METHODS:
                    z.append(as_public(t, a, m, "2"))
        else:
            semantic_gate(t, scan)
        for a in scan:
            z.append(as_public(t, a, METHODS[-1], "1B" if q else "3"))
    return z


def reasonable(a):
    return a["tier"] in TIERS[:2] and a["clean"]


def zero(a):
    return reasonable(a) and a["cue"] == u.CUES[0]


def ranking(a):
    return (
        not zero(a),
        not reasonable(a),
        not bool(a["tier"]),
        a["tier"] != TIERS[0],
        a["changed"],
        a["n"],
        a["candidate"],
    )


def exclusions(tt):
    out = {}
    for _, i, *_ in tt:
        f = W / (i + ".base")
        if not f.exists():
            out[i] = "NONDETERMINISTIC"
        elif json.loads(f.read_text())[1]:
            out[i] = "BASELINE_ERROR"
    return out


def details(tt, z, excluded):
    origin = {t[1]: g[3] for t, g in zip(tt, src.groups())}
    old = []
    new = []
    for s, i, p, ts, q in tt:
        row = dict(source=s, task=i, sha256=sha(p.read_bytes()))
        row["source_sha256"] = origin.get(i, row["sha256"])
        if q:
            row.update(
                original_U_sha256=sha(q.read_bytes()), targets_hash=digest(sorted(ts))
            )
        for exp, prefix in [("1A", "A_"), ("1B", "B_")] if q else [("3", "")]:
            g = [a for a in z if a["task"] == i and a["experiment"] == exp]
            top = min(g, key=ranking) if g else {}
            if g:
                reason = (
                    top["reason"]
                    if top["tier"]
                    else "|".join(sorted({a["reason"] for a in g}))
                )
            else:
                reason = excluded.get(i, "NO_CANDIDATE")
            vals = dict(
                tested=len(g),
                evaluations=sum(a["n"] for a in g),
                status=top.get("status", FAIL),
                reason=reason,
                strict=int(any(reasonable(a) and a["tier"] == TIERS[0] for a in g)),
                active=int(any(reasonable(a) and a["tier"] == TIERS[1] for a in g)),
                plausible=int(any(map(reasonable, g))),
                numerical=int(any(a["tier"] for a in g)),
                zero_plausible=int(any(map(zero, g))),
                zero_strict=int(any(zero(a) and a["tier"] == TIERS[0] for a in g)),
            )
            good = [a for a in g if reasonable(a)]
            vals.update(
                plausible_questions=len({a["candidate"] for a in good}),
                independent_blocks=len({a["block"] for a in good}),
                operators="|".join(sorted({a["operator"] for a in good})),
                operator_count=len({a["operator"] for a in good}),
            )
            vals.update(
                {
                    k: top.get(k, "")
                    for k in (
                        "candidate",
                        "operator",
                        "tier",
                        "cue",
                        "clean",
                        "width",
                        "inputs",
                        "focus",
                        "n",
                        "base",
                        "hidden",
                        "exposed",
                        "action",
                        "edit_hash",
                        "f_hash",
                        "g_hash",
                    )
                }
            )
            row.update({prefix + k: v for k, v in vals.items()})
        (old if q else new).append(row)
    return old, new


def budget_table(z):
    out = []
    for b, m in itertools.product(BUDGETS, METHODS):
        g = [a for a in z if a["experiment"] == "2" and a["method"] == m]
        assert len(g) == len(
            {(a["book"], a["block"]) for a in g}
        ) == 120 and collections.Counter(a["source"] for a in g) == dict.fromkeys(
            u.SOURCES, 30
        )
        hits = [a for a in g if a["tier"] and a["n"] <= b]
        pl = [a for a in hits if reasonable(a)]
        seconds = sum(a["seconds"] if a["n"] <= b else a["trace"][b - 1][1] for a in g)
        row = dict(
            budget=b,
            method=m,
            N=len(g),
            strict_natural=sum(a["tier"] == TIERS[0] for a in pl),
            plausible_union=len(pl),
            total_numerical=len(hits),
            zero_local_cue_plausible=sum(map(zero, pl)),
        )
        for k in list(row)[3:]:
            row[k + "_rate"] = round(row[k] / len(g), 6)
        row.update(
            mean_first_hit=round(st.mean(a["n"] for a in hits), 4) if hits else "",
            evaluations=sum(min(b, a["n"]) for a in g),
            total_seconds=round(seconds + sum(a["setup"] for a in g), 4),
            solve_seconds=round(seconds, 4),
            setup_seconds=round(sum(a["setup"] for a in g), 4),
        )
        for op in OPS:
            n = sum(a["operator"] == op for a in g)
            r = sum(a["operator"] == op for a in pl)
            row.update(
                {
                    op + "_n": n,
                    op + "_plausible": r,
                    op + "_rate": round(r / n, 6),
                    op + "_numerical": sum(a["operator"] == op for a in hits),
                }
            )
        out.append(row)
    return out


def dump(p, v):
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


ENVS = ("env0_hidden", "env1_exposed")


def anonymize(raw):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as srczip, zipfile.ZipFile(out, "w") as dst:
        for item in srczip.infolist():
            content = srczip.read(item)
            if item.filename in ("docProps/core.xml", "docProps/app.xml"):
                root = sc.ET.fromstring(content)
                for a in root:
                    if sc.ET.QName(a).localname in (
                        "creator",
                        "lastModifiedBy",
                        "Company",
                        "Manager",
                    ):
                        a.text = ""
                content = sc.ET.tostring(root, xml_declaration=True, encoding="UTF-8")
            dst.writestr(item, content)
    return out.getvalue()


def cachecheck(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in sc.xml_sheet_map(z):
            root = sc.ET.fromstring(z.read(name))
            for c in root.iter(sc.N + "c"):
                assert c.find(sc.N + "f") is None or c.find(sc.N + "v") is None


def prove(path, a, t):
    hashes = {}
    files = {}
    maps = []
    form = []
    jobs = []
    assert (
        a["book"] == sha(t[2].read_bytes())
        and a["task"] == path.name == t[1]
        and reasonable(a)
    )
    for j, env in enumerate(ENVS):
        p = path / env
        assert {x.name for x in p.iterdir()} == {m + sc.book_suffix for m in "CKUH"}
        for m in "CKUH":
            raw = (p / (m + sc.book_suffix)).read_bytes()
            cachecheck(raw)
            hashes[env + "/" + m + sc.book_suffix] = sha(raw)
            files[m + str(j)] = raw
        assert files["K" + str(j)] == files["U" + str(j)]
        H, U, C = [sc.extract_cells(files[m + str(j)]) for m in "HUC"]
        assert H.keys() == U.keys()
        targets = {k for k in H if H[k] != U[k]}
        assert targets and C == {k: v for k, v in H.items() if k not in targets}
        F, G = ({k: M[k][1] for k in targets} for M in [H, U])
        assert all(H[k][0] == U[k][0] == "f" for k in targets)
        assert (
            digest(F) == a["f_hash"]
            and digest(G) == a["g_hash"]
            and digest(sorted(targets)) == a["block"]
        )
        assert all(
            not watermark(f) and watermark("=(" + f[1:] + ")") for f in G.values()
        )
        form.append((F, G))
        maps.append(H)
        files["R" + str(j)] = sc.patch_xlsx(files["C" + str(j)], F, True)
        jobs.extend([(m + str(j), {}) for m in "HUKR"])
    assert form[0] == form[1] and maps[0].keys() == maps[1].keys()
    diff = {k for k in maps[0] if maps[0][k] != maps[1][k]}
    assert len(diff) == a["changed"] > 0 and all(
        number(h[k][1]) and h[k][0] == "n" for k in diff for h in maps
    )
    idx = int(a["base"] > 1e-4)
    assert sc.extract_cells(t[2].read_bytes()) == maps[idx]
    edits = {k: maps[1 - idx][k][1] for k in diff}
    assert digest(edits) == a["edit_hash"] and all(
        v not in (-1, 0) for v in edits.values()
    )
    for j in range(2):
        e = {k: maps[1 - j][k][1] for k in diff}
        jobs.extend([(m + str(j), e) for m in "HU"])
    rows = dual(files, jobs, targets | diff, sc.workbook_ranges(files["H0"]))
    assert all(
        not any(rr[1].values()) and all(number(rr[0][k]) for k in targets)
        for rr in rows
    )
    for off in [0, 4]:
        assert rows[off][2] == rows[off + 3][2] and rows[off + 1][2] == rows[off + 2][2]

    def gap(n):
        return max(abs(rows[n][0][k] - rows[n + 1][0][k]) for k in targets)

    h, e, s0, s1 = map(gap, [0, 4, 8, 10])
    assert (
        h <= 1e-9
        and s1 <= 1e-9
        and e > 1e-4
        and s0 > 1e-4
        and math.isclose(e, s0, abs_tol=1e-9)
    )
    assert math.isclose(h, a["hidden"], abs_tol=1e-9) and math.isclose(
        e, a["exposed"], abs_tol=1e-9
    )
    assert all(rows[x][2] == rows[y][2] for x, y in [(0, 10), (1, 11), (4, 8), (5, 9)])
    return dict(
        **{
            k: a[k]
            for k in (
                "task",
                "source",
                "book",
                "candidate",
                "block",
                "operator",
                "cue",
                "tier",
                "width",
                "changed",
                "f_hash",
                "g_hash",
                "edit_hash",
                "action",
            )
        },
        hashes=hashes,
        hidden=h,
        exposed=e,
        swap0=s0,
        swap1=s1,
        watermark_caught=len(G),
        lo="7.3.7.2",
        dual_equal=True,
        formula_errors=0,
        new_calls=0,
        repaired_C_equals_H=True,
        K_equals_U=True,
        grids=[v[2] for v in rows]
    )


def freeze(arg):
    t, idx = arg
    s, i, p, ts, q = t
    a = json.loads((W / (i + ".scan")).read_text())[idx]
    r = a[METHODS[-1]]
    path = PILOT / i
    for j, env in enumerate(ENVS):
        d = path / env
        d.mkdir(parents=True, exist_ok=True)
        e = {} if j == int(r["base"] > 1e-4) else r["edit"]
        for m, f in [
            ("H", a["F"]),
            ("K", a["G"]),
            ("U", a["G"]),
            ("C", dict.fromkeys(a["F"])),
        ]:
            (d / (m + sc.book_suffix)).write_bytes(
                anonymize(sc.patch_xlsx(p.read_bytes(), e | f, True))
            )
    proof = prove(path, as_public(t, a, METHODS[-1], "1B" if q else "3"), t)
    dump(path / "proof.json", proof)
    print("verified", i, flush=True)


SUMMARY = "p151_coverage_summary.csv"
BANK = "p151_question_bank.csv"
BOOKS = "p151_per_book.csv"
REPORT = "p151_report.md"
MANIFEST = "p151_manifest.json"
CASES = {
    "T09": (4, "将两期收入调平后，错引相邻基数暂时没有影响。"),
    "T21": (0, "调整一期折旧率，固定列引用无法跟随各期假设。"),
    "T32": (2, "用割线法微调信用利差，使两个折现假设在隐藏环境相遇。"),
    "T35": (0, "变动一笔利率后，锁定行号的错误在同一组加总式中显现。"),
    "T50": (0, "将输入调至常数阈值，两种换算都得到零。单格按邻行风险保守标记。"),
    "T54": (1, "两组日流量相等时，错锁的列在年化结果上不可见。"),
    "N002": (0, "改变一期计划摊还额，错锁的列不能反映这次变化。"),
    "N019": (7, "期初余额下调两成后，删去的外层下限开始生效。"),
}


def question_table(rows, z):
    meta = {r["task"]: r for r in rows}
    bank = {}
    for a in z:
        if a["experiment"] not in ("1B", "3") or not reasonable(a):
            continue
        h = meta[a["task"]]["source_sha256"]
        logical = digest([h, a["block"], a["f_hash"], a["g_hash"]])
        q = dict(
            source_sha256=h,
            question=logical,
            **{
                k: a[k]
                for k in (
                    "task",
                    "source",
                    "book",
                    "candidate",
                    "block",
                    "width",
                    "operator",
                    "tier",
                    "cue",
                    "hidden",
                    "exposed",
                    "n",
                    "action",
                    "edit_hash",
                    "changed",
                )
            }
        )
        bank.setdefault(logical, q)
    by = {}
    for row in rows:
        h = row["source_sha256"]
        if h in by:
            continue
        g = [r for r in rows if r["source_sha256"] == h]
        items = [a for a in bank.values() if a["source_sha256"] == h]
        qs = [
            a
            for a in z
            if a["task"] in {r["task"] for r in g} and a["experiment"] in ("1B", "3")
        ]
        by[h] = dict(
            experiment="1B" if row["task"][0] == "T" else "3",
            source="MIT" if row["source"].startswith("MIT") else row["source"],
            source_sha256=h,
            tasks="|".join(a["task"] for a in g),
            versions=len({r["sha256"] for r in g}),
            tested=len({a["candidate"] for a in qs}),
            numerical=len({a["candidate"] for a in qs if a["tier"]}),
            plausible_questions=len(items),
            zero_questions=sum(a["cue"] == u.CUES[0] for a in items),
            independent_blocks=len({a["block"] for a in items}),
            operator_count=len({a["operator"] for a in items}),
            **{op: sum(a["operator"] == op for a in items) for op in OPS}
        )
    return list(bank.values()), list(by.values())


def coverage(old, new, z):
    out = []

    def add(exp, unit, rows, prefix):
        for s in (
            list(dict.fromkeys(a["source"] for a in rows))
            + (["MIT"] if rows == old else [])
            + ["ALL"]
        ):
            g = [
                a
                for a in rows
                if s == "ALL"
                or a["source"] == s
                or (s == "MIT" and a["source"].startswith("MIT"))
            ]
            groups = collections.defaultdict(list)
            for r in g:
                groups[r[unit]].append(r)
            row = dict(experiment=exp, unit=unit, source=s, N=len(groups))
            for k in (
                "strict",
                "active",
                "plausible",
                "zero_plausible",
                "zero_strict",
                "numerical",
            ):
                n = sum(any(r[prefix + k] for r in v) for v in groups.values())
                row[k] = n
                row[k + "_rate"] = round(n / len(groups), 6)
            row["unsolved"] = len(groups) - row["numerical"]
            row["unsolved_rate"] = round(row["unsolved"] / len(groups), 6)
            nums = []
            types = []
            blocks = []
            ops = set()
            good = [a for a in z if a["experiment"] == exp and reasonable(a)]
            for v in groups.values():
                ids = {r["task"] for r in v}
                a = [r for r in good if r["task"] in ids]
                nums.append(len({(r["block"], r["f_hash"], r["g_hash"]) for r in a}))
                types.append(len({r["operator"] for r in a}))
                blocks.append(len({r["block"] for r in a}))
                ops.update(r["operator"] for r in a)
            row.update(
                questions=sum(nums),
                mean=round(st.mean(nums), 4),
                median=st.median(nums),
                independent_blocks=sum(blocks),
                types=len(ops),
                mean_types=round(st.mean(types), 4),
                median_types=st.median(types),
                at_least_3_blocks=sum(x >= 3 for x in blocks),
            )
            out.append(row)

    add("1B", "source_sha256", old, "B_")
    add("3", "source_sha256", new, "")
    add("1B", "sha256", old, "B_")
    add("1B", "task", old, "B_")
    add("1A", "task", old, "A_")
    return out


def outputs(tt, z, excluded):
    x, y = details(tt, z, excluded)
    bank, books = question_table(x + y, z)
    return {
        EXP1: x,
        EXP2: budget_table(z),
        EXP3: y,
        SUMMARY: coverage(x, y, z),
        BANK: bank,
        BOOKS: books,
    }


def hashes():
    return {
        str(p.relative_to(D)): sha(p.read_bytes())
        for p in sorted([*D.glob("*.py"), *D.glob("p151_*.*"), *PILOT.rglob("*")])
        if p.is_file() and p.name != MANIFEST
    }


def dependencies():
    return {
        p.name: sha(p.read_bytes())
        for p in [
            Path(src.__file__),
            Path(u.__file__),
            Path(sc.__file__),
            sc.LO_WORKER,
            u.D / "p150_all_candidates.csv",
            sc.D / "p146_harvest_inventory.csv",
        ]
    }


def publish(tt):
    z = collect(tt)
    excluded = exclusions(tt)
    (D / TRACE).write_text(
        json.dumps(
            dict(trials=z, excluded=excluded), separators=(",", ":"), allow_nan=False
        )
    )
    tables = outputs(tt, z, excluded)
    for k, v in tables.items():
        write(k, v)
    pool(freeze, [(t, CASES[t[1]][0]) for t in tt if t[1] in CASES], 4)
    from report import report

    (D / REPORT).write_text(report(tables, z))
    dump(
        D / MANIFEST,
        dict(lo="7.3.7.2", new_calls=0, dependencies=dependencies(), hashes=hashes()),
    )
