from graph import Translator, Graph
from series_audit import violations
from control_engine import ControlEngine
from grade_v30 import *
from copy import deepcopy
from collections import Counter

BASE = Path(__file__).resolve().parent / "frozen_dev24"


def save(p, x):
    (BASE / p).write_text(json.dumps(x, indent=2, default=str))


def get(f):
    return ((BASE / f["folder"]) / "input.xlsx").read_bytes()


def controls(root):
    with tempfile.TemporaryDirectory() as td:
        return run_controls(root, Path(td))


def run_controls(root, tmp):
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
            raw_dir = tmp / "controls" / arm / "raw_openpyxl"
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
            d = tmp / "controls" / arm / name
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
    d = tmp / "controls/K/gold"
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
