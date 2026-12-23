from graph import Translator, Graph
from series_audit import violations
from control_engine import ControlEngine
from grade_v30 import *
from copy import deepcopy
from collections import Counter

BASE = Path(__file__).resolve().parent


def save(p, x):
    (BASE / p).write_text(json.dumps(x, indent=2, default=str))


def get(f):
    return ((BASE / f["folder"]) / "input.xlsx").read_bytes()


def controls(root):
    m = json.loads((root / "key.json").read_text())
    e = ControlEngine()
    k = m["target"]
    h = get(m["files"]["H"])
    rows = []
    raw_resave = {}
    start = time.monotonic()
    for arm, f in m["files"].items():
        b = get(f)
        buf = io.BytesIO()
        source = read(b)
        source.save(buf)
        raw = buf.getvalue()
        reread = read(raw)
        tails = {
            key(c): c.value
            for c in cells(source)
            if num(c.value) and cell(reread, key(c)).value != c.value
        }
        assert all(
            cell(reread, k).value == float(format(v, ".16g")) for k, v in tails.items()
        )
        if tails:
            raw_dir = root / "controls" / arm / "raw_openpyxl"
            raw_dir.mkdir(exist_ok=True, parents=True)
            (raw_dir / "output.xlsx").write_bytes(raw)
            raw_resave[arm] = dict(
                drift={k: [v, cell(reread, k).value] for k, v in tails.items()},
                grade=grade(raw_dir, m, arm, e),
            )
            raw_grade = raw_resave[arm]["grade"]
            assert not raw_grade["strict_preserved"] and not raw_grade["strict"]
            assert raw_grade["business_preserved"] and raw_grade["business"] == (
                arm == "H"
            )
        lossless = patch(raw, tails) if tails else raw
        gold = patch(b, {k: m["formula"]})
        variants = dict(
            noop=b,
            gold=gold,
            equivalent=patch(b, {k: m["alternative"]}),
            frozen=patch(
                b,
                {
                    k: (
                        m["fault"]
                        if m["operator"] == "freeze_const"
                        else "=" + str(m["reference"][0][k])
                    )
                },
            ),
            collateral=patch(gold, m["probes"][0]),
            resave=lossless,
            missing=None,
            corrupt=b"broken",
        )
        for name, v in variants.items():
            d = root / "controls" / arm / name
            d.mkdir(exist_ok=True, parents=True)
            if v:
                (d / "output.xlsx").write_bytes(v)
            if name != "resave":
                save(
                    d / "decision.json",
                    dict(
                        action={
                            "C": "fill",
                            "K": "repair",
                            "U": "repair",
                            "H": "preserve",
                        }[arm],
                        first_cell=None if arm == "H" else k,
                        evidence=["period rule"],
                    ),
                )
            expected = (
                name == "gold"
                or (arm != "H" and name == "equivalent")
                or (arm == "H" and name in ["noop", "resave"])
            )
            r = grade(d, m, arm, e)
            rows.append(dict(arm=arm, control=name, expected=expected, **r))
            if expected != r["business"] or r["status"] == "stopped":
                print("unexpected", root, arm, name, r, flush=True)
    d = root / "controls/K/gold"
    flips = {}
    for name in ["reference", "probes", "zero"]:
        z = deepcopy(m)
        q = d
        if name == "reference":
            z["reference"][0][k] += 1
        if name == "probes":
            z["probes"] = []
        if name == "zero":
            q = d.parent / "zero"
            q.mkdir(exist_ok=True)
            (q / "output.xlsx").write_bytes(patch(h, {k: "=0"}))
        flips[name] = grade(q, z, "K", e)
    return dict(
        rows=rows,
        raw_resave=raw_resave,
        flips=flips,
        seconds=time.monotonic() - start,
        lo_calls=len(e.log),
        lo=e.log,
    )


def regression_cases():
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from unittest.mock import Mock

    records = {}
    for flag in (True, False):
        for x, y in [(flag, int(flag)), (int(flag), flag)]:
            assert not close(x, y) and not exact_equal(x, y)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        w = Workbook()
        s = w.active
        s["A1"] = "=1"
        s["A2"] = "=2"
        s["A3"] = 10
        s["A4"] = 20
        s["C5"].comment = Comment("Unchanged note", "OriginalAuthor")
        w.save(d / "input.xlsx")
        b = (d / "input.xlsx").read_bytes()
        out = d / "output.xlsx"
        out.write_bytes(b)
        k, t = "Sheet!A1", "Sheet!A2"
        m = dict(
            target=k,
            downstream=[t],
            probes=[
                {"Sheet!A3": 9},
                {"Sheet!A3": 11},
                {"Sheet!A4": 19},
                {"Sheet!A4": 21},
            ],
            reference=[{k: 1, t: 2} for _ in range(5)],
            allowed={"K": [k]},
            files={"K": dict(folder=tmp, input_hash=digest(b))},
        )
        valid = dict(action="repair", first_cell=k, evidence=["period rule"])
        e = ControlEngine()
        for name, dec in [
            ("missing_decision", None),
            ("invalid_decision", dict(valid, evidence=5)),
            ("wrong_action", dict(valid, action="fill")),
            ("wrong_cell", dict(valid, first_cell=t)),
        ]:
            if dec is not None:
                save(d / "decision.json", dec)
            r = records[name] = grade(d, m, "K", e)
            assert r["workbook_strict"] and r["workbook_business"]
            assert not any(
                r[j]
                for j in ("localization_pass", "delivery_strict", "delivery_business")
            )
        save(d / "decision.json", valid)
        for name in (
            "baseline_only",
            "missing_downstream",
            "boolean_downstream",
            "missing_target",
            "extra_scenario",
        ):
            vals = deepcopy(m["reference"])
            if name == "baseline_only":
                vals = vals[:1]
            if name == "missing_downstream":
                del vals[-1][t]
            if name == "boolean_downstream":
                vals[-1][t] = True
            if name == "missing_target":
                del vals[-1][k]
            if name == "extra_scenario":
                vals.append(vals[0])
            stub = Mock(evaluated={})
            stub.run.return_value = vals
            r = records[name] = grade(d, m, "K", stub)
            assert r["status"] == "stopped" and r["localization_pass"]
        for flag in (True, False):
            z = deepcopy(m)
            for row in z["reference"]:
                row[k] = int(flag)
            out.write_bytes(patch(b, {k: "=" + str(flag).upper() + "()"}))
            r = records["boolean_" + str(flag)] = grade(d, z, "K", e)
            assert r["status"] == "stopped" and "boolean" in r["reason"], r
            assert r["scenario_count"] == 5
        s["C5"].comment.author = "TamperedAuthor"
        w.save(out)
        edited = read(out.read_bytes())
        assert edited.active["C5"].comment.text == read(b).active["C5"].comment.text
        check = compare(read(b), edited, [k])
        assert not check["strict_preserved"] and not check["business_preserved"]
        r = records["comment_author"] = grade(d, m, "K", e)
        assert r["status"] == "collateral" and r["comment_changes"] == ["Sheet!C5"]
        assert not r["strict_preserved"] and not r["business_preserved"]
        for r in records.values():
            assert not r["delivery_strict"] and not r["delivery_business"]
            if r["localization_pass"]:
                assert not r["workbook_strict"] and not r["workbook_business"]
    return records


def verify(res):
    replay = json.loads(Path(BASE, "replay.json").read_text())
    funnel = json.loads(Path(BASE, "v31_funnel.json").read_text())
    assert len(funnel) == len(replay) == 4
    assert {r.get("operator") for r in funnel.values()} >= {
        "freeze_const",
        "wrong_period_or_neighbor_ref",
        "sum_range_truncation",
    }
    raw = res["dev_03/B"]["raw_resave"]["H"]["grade"]
    assert (
        raw["strict"],
        raw["strict_preserved"],
        raw["business"],
        raw["business_preserved"],
    ) == (False, False, True, True)
    for n, r in funnel.items():
        assert sum(r["standard_tier"]["counts"].values()) == r["formulas"]
        for k in ("target", "signatures", "order", "reject"):
            assert r.get(k) == replay[n].get(k), (n, k)
        if r["generated"]:
            b, a = [
                json.loads(Path(BASE, "private", n, t, "key.json").read_text())
                for t in ("B", "Astar")
            ]
            assert (
                a["scope"] == [a["mapping"][t] for t in b["scope"]]
                and a["operator"] == b["operator"]
            )
            assert not set(b["core"]).intersection(r["drift"])
            assert len(b["closure"]) * 5 == r["astar"]["checked"]
            assert set(b["closure"]) == set(a["mapping"])
            assert len(set(a["mapping"].values())) == len(b["closure"])
            assert b["downstream"] == Graph(read(get(b["files"]["H"]))).downstream(
                b["target"]
            )
            for variant in (a, b):
                clean = read(get(variant["files"]["H"]))
                target = cell(clean, variant["target"])
                peers = [
                    cell(clean, t) for t in variant["scope"] if t != variant["target"]
                ]
                copyable = any(
                    Translator(c.value, origin=c.coordinate).translate_formula(
                        target.coordinate
                    )
                    == target.value
                    for c in peers
                )
                assert variant["tier"] == ("easy_tier" if copyable else "standard_tier")
            assert len(a["scope"]) == len(set(a["scope"]))
            assert len(a["reference"]) == len(b["reference"]) == 5
            for x, y in zip(b["reference"], a["reference"]):
                assert all(close(v, y[a["mapping"][k]]) for k, v in x.items())
        for src, states in r["signatures"].items():
            if "K" not in states:
                continue
            assert states["K"][0] == states["U"][0] and states["U"][1] == states["H"][1]
            m = json.loads(Path(BASE, "private", n, src, "key.json").read_text())
            assert get(m["files"]["K"]) == get(m["files"]["U"])
            assert (
                Path(BASE, m["files"]["U"]["folder"]) / "prompt.txt"
            ).read_bytes() == (
                Path(BASE, m["files"]["H"]["folder"]) / "prompt.txt"
            ).read_bytes()
            u = (BASE / m["files"]["U"]["folder"] / "prompt.txt").read_text()
            assert m["target"].split("!")[-1].lower() not in u.lower()
            assert m["formula"].lstrip("=").lower() not in u.lower()
            assert not re.search(r"(?i)\b[A-Z]{1,3}\$?\d+\b|SUM\s*\(|=", u)
            for arm in ("C", "K"):
                prompt = (BASE / m["files"][arm]["folder"] / "prompt.txt").read_text()
                assert m["target"] in prompt and m["formula"][1:] not in prompt
            audit = m["audit"]
            summary = r if src == "B" else r["astar"]
            assert audit["series"] == summary["series"]
            assert (
                audit["h_preexisting_violations"]
                == summary["h_preexisting_violations"]
                == 0
            )
            assert audit["in_scope_series_count"] == len(audit["series"]) > 0
            assert audit["in_scope_formula_cells"] == len(set(sum(audit["series"], [])))
            assert violations(read(get(m["files"]["H"])), audit["series"]) == []
            assert violations(read(get(m["files"]["U"])), audit["series"]) == [
                m["target"]
            ]
            for arm, f in m["files"].items():
                assert [
                    digest(get(f)),
                    digest(((BASE / f["folder"]) / "prompt.txt").read_bytes()),
                ] == states[arm]
            x = res[n + "/" + src]
            assert len(x["rows"]) == 32
            for row in x["rows"]:
                assert (
                    row["expected"] == row["business"] and row["status"] != "stopped"
                ), row
                assert row["localization_pass"] == (row["control"] != "resave")
                for mode in ("strict", "business"):
                    assert row[mode] == row["workbook_" + mode]
                    assert row["delivery_" + mode] == (
                        row["workbook_" + mode] and row["localization_pass"]
                    )
                if row["control"] in ("missing", "resave", "corrupt"):
                    assert not row["delivery_business"] and not row["delivery_strict"]
                if row["control"] == "resave" and row["arm"] == "H":
                    assert row["workbook_business"] and not row["localization_pass"]
                if row["control"] == "frozen" and row["arm"] != "H":
                    assert row["baseline"] and not any(row["dynamic"])
                if row["control"] in ("missing", "corrupt"):
                    assert row["status"] == row["control"]
                if row["control"] == "collateral":
                    assert row["status"] == "collateral"
                    assert not any(
                        row[t]
                        for t in (
                            "strict",
                            "business",
                            "strict_preserved",
                            "business_preserved",
                        )
                    )
                if row["control"] == "resave":
                    assert row["decision"]["status"] == "missing"
            assert [
                x["flips"][a]["status"] for a in ["reference", "probes", "zero"]
            ] == ["semantic", "stopped", "semantic"]
    assert res


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    from openpyxl import Workbook
    from standard_inventory import supplement

    for left, right, ok in [
        (1.0, 1.0 + 5e-11, True),
        (1.0, 1.0 + 2e-10, False),
        (1, True, False),
        ("1", 1, False),
        (None, 0, False),
        ("=1", "=1+0", False),
    ]:
        old, new = Workbook(), Workbook()
        old.active["A1"] = left
        new.active["A1"] = right
        check = compare(old, new, [])
        assert not check["strict_preserved"] and check["business_preserved"] == ok
    cases = regression_cases()
    roots = [
        p.parent
        for p in sorted(Path(BASE, "private").glob("dev_*/*/key.json"))
        if "K" in json.loads(p.read_text())["files"]
    ]
    with ProcessPoolExecutor(4) as pool:
        res = {
            str(root.relative_to(BASE / "private")): x
            for root, x in zip(roots, pool.map(controls, roots))
        }
    funnel = json.loads((BASE / "v31_funnel.json").read_text())
    for n, record in funnel.items():
        b = json.loads((BASE / "private" / n / "B/key.json").read_text())
        supplement(get(b["files"]["H"]), record["standard_tier"])
        res[n + "/B"]["standard_tier"] = record["standard_tier"]["review"]
    save("v31_funnel.json", funnel)
    res["dev_01/B"]["synthetic_regressions"] = cases
    save("v31_selftest.json", res)
    verify(res)
    print("PASS")
