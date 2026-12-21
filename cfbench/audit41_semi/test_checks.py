from .diagnose import *
import pytest

pytestmark = pytest.mark.skipif(
    not (Y / "recalc.json").exists(), reason="requires isolated audit41 results"
)


def test_sources():
    data = read(Y / "provenance.json")
    assert data["raw"]["F4"] == data["raw"]["G4"] == 0
    assert data["refresh"] == data["frozen"] and data["refresh"]["F4"] == 2.339


def test_style_and_packages():
    x = read(Y / "private/checks.json")
    for k in ("healthy", "error", "restore"):
        assert x["syntax"][k]["arity"] == [2] * 7
    assert [
        x["syntax"][k]["exact_neighbors"] for k in ("single", "healthy", "error")
    ] == [0, 6, 0]
    for key, name in x["packages"].items():
        d = Y / "packages" / name
        assert sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()) == [
            "TASK.md",
            "input/model.xlsx",
        ]
        assert (
            sha(d / "input/model.xlsx")
            == x["sha"]["healthy" if key == "H" else "error"]
        )
        assert ("E27" in (d / "TASK.md").read_text()) == (key == "C")


def test_response():
    rows = read(Y / "recalc.json")
    assert len(rows) == 5
    for row in rows:
        assert all(v == 0 for n, v in row["diff"].items() if n != "error")
        assert not approx(row["values"]["error"], row["values"]["healthy"])
    vals = [r["values"] for r in rows]
    for k, i in [("healthy", 2), ("error", 1)]:
        assert approx(vals[0][k], vals[i][k]) and not approx(vals[0][k], vals[3 - i][k])


def test_cards():
    m = read(Y / "private/mapping.json")
    text = (Y / "reviewer/review.md").read_text()
    assert len(m) == 6 and all(
        text.count(code) == 1 and row["family"] not in text for code, row in m.items()
    )
    assert len(list((Y / "reviewer").iterdir())) == 1
