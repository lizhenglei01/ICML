import csv, hashlib, json, re, tempfile
from pathlib import Path
from collections import Counter
import summarize_v326 as summary
import sheet_scoped_v326 as scoped
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


def mutation():
    results = []
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)
        step = root / "step2"
        step.mkdir()
        for n, reason in [
            (0, "endpoint"),
            (37, "contaminated closure"),
            (37, "endpoint"),
        ]:
            row = dict(
                version="M2+_v325_step2",
                eligible=1,
                strict_count=1,
                terminal_fallback=False,
                selected=None,
                items=[],
                H_alarms=n,
                attempts=[dict(target="S!B2", reject=reason)],
            )
            (step / "C999.json").write_text(json.dumps(row))
            summary.main(root, root)
            c, m = [(root / ("funnel." + s)).read_text() for s in ("csv", "md")]
            rows = list(csv.DictReader(c.splitlines()))
            assert rows[0]["H_alarms"] == "未核实" and "未核实" in m.splitlines()[-2]
            assert int(rows[1]["H_alarms"]) == n and json.loads(
                rows[1]["首拒因或选中"]
            ) == {reason: 1}
            assert f"| {n} |" in m.splitlines()[-1] and reason in m.splitlines()[-1]
            results.append(
                dict(
                    H_alarms=n,
                    reject=reason,
                    csv=hashlib.sha256(c.encode()).hexdigest(),
                    markdown=hashlib.sha256(m.encode()).hexdigest(),
                )
            )
        for key in ["csv", "markdown"]:
            assert len({r[key] for r in results}) == 3
        assert summary.aggregate({}) == ["未核实"] * 5
    (ROOT / "mutation_test_results.json").write_text(
        json.dumps(
            dict(cases=results, missing="未核实", passed=True),
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def contract():
    for astar, err in [
        (False, {}),
        (False, {"z": "#REF!"}),
        (False, {"x": "#N/A"}),
        (True, {"x": "#REF!"}),
        (False, None),
    ]:
        with patch.object(
            scoped.j,
            "batch",
            return_value=(
                {"0": {}},
                {"exit": 0, "errors": {} if err is None else {"0": err}},
            ),
        ):
            try:
                scoped.Engine({"x": "#REF!"}, {"y"}, astar).run([b""])
            except ValueError:
                continue
            raise AssertionError("accepted invalid evidence")
    for sheet in (*scoped.SHEETS, scoped.A_SHEET):
        for state in "CKUH":
            assert "仅审计预指定工作表「" + sheet + "」" in scoped.prompt(
                sheet, state, "X"
            )


def verify():
    data = json.loads((ROOT / "c058_three_stage_diagnosis.json").read_text())
    trace = json.loads((scoped.P / "step1/C058.json").read_text())
    assert data["attempts"] == [
        dict(target=a["target"], reject=a["reject"]) for a in trace["attempts"]
    ]
    assert len(data["attempts"]) == 8 and Counter(
        x["reject"] for x in data["attempts"]
    ) == {
        "endpoint": 3,
        "contaminated closure": 3,
        "shared rebuild: rebuild ValueError": 2,
    }
    assert [x["target"] for x in data["rebuild"]] == ["Trend (IS)!D8", "Trend (IS)!D7"]
    for d in data["rebuild"]:
        assert (
            d["exception"] == "ValueError('unverified series []')"
            and not d["baseline_overlap"]
            and d["labels_preserved"] and d["checked_pairs"] == 185
        )
        for key in ["B", "A"]:
            z = d[key]
            assert z["distinct_headings"] == z["nonempty"] == len(z["scope"]) == 12
            assert (
                z["translated"]
                and not z["interior"]
                and z["H"] == z["U"] == z["preexisting"] == []
            )
    assert data["alarms"]["by_sheet"] == {"Common Size (BS)": 8, "Common Size (IS)": 2}
    assert data["alarms"]["scoped"] == {s: [] for s in scoped.SHEETS}
    assert all(c["slots"] == 0 for c in data["controls"].values())
    assert data["new_unseals"] == data["model_calls"] == 0
    assert summary.export() == json.loads(
        (ROOT / "exported_funnel_v325.json").read_text()
    )
    assert not list(ROOT.glob("*.xlsx"))
    for p in ROOT.iterdir():
        if p.suffix in {".json", ".md", ".csv"}:
            assert not re.search(
                r"/(?:media|home|tmp|mnt|Users)/|[A-Za-z]:\\\\|sk-[\w-]{16,}|Bearer\s+\S+|(?:password|api_key)\s*[:=]",
                p.read_text(),
                re.I,
            )


if __name__ == "__main__":
    assert __debug__
    mutation()
    contract()
    verify()
    print("PASS Track B")
