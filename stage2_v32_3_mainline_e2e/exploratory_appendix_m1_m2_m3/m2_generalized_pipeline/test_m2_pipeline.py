import sys

sys.dont_write_bytecode = True
from run_mainline_builder import *
import ast


def test_m2():
    assert __debug__
    seal("after.json")
    assert (
        readjson(OUT / "before.json")
        == readjson(OUT / "run_before.json")
        == readjson(OUT / "after.json")
    )
    summary = readjson(OUT / "dev4_mainline_dryrun_summary.json")
    roster = readjson(OUT / "frozen_manifest.json")
    assert (
        sha(OUT / "frozen_manifest.json")
        == summary["roster_sha256"]
        == (OUT / "roster.sha256").read_text().split()[0]
    )
    assert set(roster["inputs"]) == set(
        readjson(TRACK / "canonical_dev4_manifest.json")
    )
    sources = [OUT / "discover_standard_tier.py", OUT / "run_mainline_builder.py"]
    for f in sources:
        src = f.read_text()
        for name in sanitizer.names:
            assert not re.search(
                r"(?<!\w)" + re.escape(name) + r"(?!\w)", src, re.I
            ), name
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                assert not re.fullmatch(
                    r"(?:.*!)?\$?[A-Z]{1,3}\$?[1-9]\d*", n.value
                ), n.value
            if isinstance(n, ast.Import):
                assert not any(
                    a.name in {"requests", "socket", "openai", "httpx", "subprocess"}
                    for a in n.names
                )
        assert not re.search(
            r"getenv|environ|api_key|authorization:|chat\.completions", src, re.I
        )
    assert "dev_0" not in sources[0].read_text()
    assert summary["model_calls"] == summary["credential_scans"] == 0
    rows = list(csv.DictReader((OUT / "anonymous_blind_audit.csv").open()))
    assert len(rows) == len(roster["items"]) == summary["assets"]
    assert {x["audit_id"] for x in rows} == {x["id"] for x in roster["items"]}
    assert summary["sealed_changed"] == 0 and summary["sealed_hash_only_count"] == 222
    assert summary["cold_or_holdout_workbooks_parsed"] == 0
    scenarios = list(csv.DictReader((OUT / "scenarios.csv").open()))
    assert len(scenarios) == summary["panels"] == (len(rows) // 8) * 10
    assert max(float(z["max_abs_error"]) for z in scenarios) == summary["max_abs_error"]
    assert summary["standard_public_policy"] == len(
        summary["coverage"]["standard_tier"]
    )
    assert summary["standard_pure_automatic"] == 0
    groups = collections.defaultdict(dict)
    from private import dev3_preprocess

    dev3_preprocess.extend(sanitizer)
    gate_rows = []
    for r in roster["items"]:
        p = OUT / "anonymous_inputs" / r["id"]
        b = (p / "input.xlsx").read_bytes()
        assert (
            sha(p / "prompt.txt") == r["prompt_sha256"]
            and ad.digest(b) == r["input_sha256"]
        )
        xml(b)
        wb = read(b)
        texts = wb.sheetnames + [(p / "prompt.txt").read_text()]
        texts.extend(c.value for c in cells(wb) if isinstance(c.value, str))
        texts.extend(c.comment.text for c in cells(wb) if c.comment)
        assert all(sanitizer.clean(t) == t for t in texts), r["id"]
        folder = OUT / "dev4" / r["family"] / r["tier"]
        assert sha(folder / "result.json") == r["result_sha256"]
        assert (
            b
            == (
                folder
                / (("A" if r["layout"] == "Astar" else "") + r["state"] + ".xlsx")
            ).read_bytes()
        )
        groups[folder, r["layout"]][r["state"]] = (b, (p / "prompt.txt").read_text())
    for (folder, layout), group in groups.items():
        assert (
            set(group) == set("CKUH")
            and group["K"][0] == group["U"][0]
            and group["H"][1] == group["U"][1]
        )
        b = {k: x[0] for k, x in group.items()}
        assert judge.xml_equal(b["U"], b["H"])
        result = readjson(folder / "result.json")
        s = result["score"]
        assert set(s["checks"]) == set("HU")
        gate_rows.append(
            dict(
                family=folder.parent.name,
                tier=folder.name,
                kind=result["meta"]["kind"],
                layout=layout,
                legacy_joint=s.get("joint", "NA"),
                evidence={
                    "easy_tier": "automatic consensus",
                    "standard_tier": "automatic discovery + public policy",
                    "H_exception": "synthetic register",
                }[folder.name],
                H=max(x[2] for x in s["checks"]["H"]),
                U=max(x[2] for x in s["checks"]["U"]),
            )
        )
        for rows5 in s["checks"].values():
            assert len(rows5) == 5 and all(row[2] <= 1e-10 for row in rows5)
        if folder.name == "standard_tier":
            assert (
                s["stable"]
                and s["witness"]
                and not s["errors"]
                and judge.clean(s)
                and judge.clean(s["astar"])
            )
            m = result["meta" if layout == "B" else "astar"]
            assert independent(cell(read(b["H"]), m["target"]))
            assert not judge.blind_hits(read(b["H"]))
            assert s["downstream"] and len(s["children"]) == s["downstream"]
            assert len(s["mapped_drivers"]) == 2
            assert all(
                judge.delta(l[0], r[0])
                for l, r in zip(s["checks"]["H"], s["checks"]["U"])
            )
            if layout == "Astar":
                src = read((folder / "H.xlsx").read_bytes())
                clone = read(b["H"])
                # Independently rederive the reference map on disk.
                mp = judge.pairmap(
                    src,
                    clone,
                    result["meta"]["target"],
                    m["target"],
                    judge.links(src)[0],
                )
                assert (
                    judge.downstream_map(src, clone, mp, result["meta"]["target"])
                    == s["children"]
                )
                offsets = [
                    c
                    for c in cells(clone)
                    if c.data_type == "f" and c.value.startswith("=OFFSET(")
                ]
                assert len(offsets) == m.get("preserved_offset_count", 0)
                for c in offsets:
                    orig = next(k for k, v in m["mapping"].items() if v == key(c))
                    selector, options = Graph(src).extra[orig]
                    assert cell(src, selector[0]).value in range(1, len(options) + 1)
                    assert [
                        key(c.offset(row=i)) for i in range(1, len(options) + 1)
                    ] == [m["mapping"][t] for t in options]
            ev = standard_check(b)
            assert ev == result["evidence"][layout]
            assert group["U"][1] == audit_rules(b, ev["policy"]) + DELIVERY
            assert len(s["drivers"]) == 4 and len(set(x for x, v in s["drivers"])) == 2
        elif folder.name == "easy_tier":
            assert s["joint"]
            assert judge.blind_hits(read(b["H"])) == []
            assert judge.blind_hits(read(b["U"])) == [
                result["meta" if layout == "B" else "astar"]["target"]
            ]
        else:
            assert judge.diff(read(b["H"]), read(b["U"])) == [result["register"]]
            assert [cell(read(b[z]), result["register"]).value for z in "HU"] == [1, 0]
            assert result["parent"] == sha(folder.parent / "easy_tier/result.json")
            assert s["checks"]["H"] == s["checks"]["U"]
            assert (
                judge.blind_hits(read(b["H"]))
                == judge.blind_hits(read(b["U"]))
                == [result["meta" if layout == "B" else "astar"]["target"]]
            )
    table(OUT / "gates.csv", gate_rows, list(gate_rows[0]))
    rej = readjson(OUT / "standard_tier_rejected.json")
    classes = {}
    for fid, x in roster["inputs"].items():
        p = OUT / "dev4" / fid
        f = p / "canonical.xlsx"
        assert (
            sha(f) == x["canonical_sha256"]
            and sha(sanitizer.SRC / (fid + ".xlsx")) == x["raw_sha256"]
        )
        w = read(f.read_bytes())
        allkeys = {key(c) for c in cells(w) if c.data_type == "f"}
        counts = collections.Counter()
        for c in cells(w):
            if c.data_type == "f" and independent_safe(c):
                try:
                    counts[classify(c)] += 1
                except ValueError:
                    continue
        classes[fid] = counts
        for tier in ["standard_tier", "easy_tier"]:
            q = readjson(p / (tier + ".json"))
            assert (
                allkeys == set(q["selected"]) | set(q["rejected"])
                and len(allkeys) == q["total"]
            )
            if tier == "standard_tier":
                assert q["rejected"] == rej[fid]
    assert set().union(*classes.values()) == {"sum", "ratio", "identity", "cross_sheet"}
    dump(OUT / "nonadjacent_grammar_counts.json", classes)
    assert len(summary["coverage"]["standard_tier"]) >= 3
    dump(
        OUT / "selftest.json",
        dict(
            passed=True,
            sealed_sha256=222,
            changed=0,
            xml_leaks=0,
            cold_or_holdout_workbooks_parsed=0,
            source_names_remaining_by_sanitizer=0,
            hardcoded_formula_addresses=0,
            model_calls=0,
            credential_scans=0,
            groups=len(groups),
            assets=len(rows),
            max_abs_error=summary["max_abs_error"],
            code={p.name: sha(p) for p in sources},
        ),
    )
    print("PASS", len(groups), "quartets")


if __name__ == "__main__":
    test_m2()
