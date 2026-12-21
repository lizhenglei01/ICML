import pytest
from openpyxl import Workbook
from .predict import classify, rank
from .reveal import verify, read, A


def test_ties():
    rows = rank(
        [{"score": [3, 4]}, {"score": [3, 3]}, {"score": [3, 3]}, {"score": [2, 2]}, {}]
    )
    assert [r.get("rank") for r in rows] == [[3, 3], [1, 2], [1, 2], [4, 4], None]


def test_translation():
    w = Workbook().active
    for c in "ABC":
        w[c + "3"] = "=" + c + "1+$B$2"
    assert classify(w._cells, 3, 2)["status"] == "match"
    w["B3"] = "=B2+$B$2"
    assert classify(w._cells, 3, 2)["score"] == [2, 2]
    del w["C3"]
    assert classify(w._cells, 3, 2)["status"] == "insufficient"


def test_no_consensus():
    w = Workbook().active
    w["B1"] = "=B8"
    w["B2"] = "=B7"
    w["B3"] = "=B6"
    assert classify(w._cells, 2, 2)["status"] == "no_consensus"


@pytest.mark.skipif(not (A / "report.json").exists(), reason="private archive only")
def test_archive():
    verify()
    data = read(A / "report.json")
    assert len(data["rows"]) == 6 and "fm01" not in data["rows"]
    for pair in data["rows"].values():
        for x in pair.values():
            assert sum(x["status"].values()) == x["formulas"]
            assert x["candidates"] == x["status"].get("candidate", 0)
            assert x["1"]["selected"] <= 1 and x["5"]["selected"] <= 5
            rows = read(A / "sealed" / (x["id"] + ".json"))
            t = x["target"]
            if "rank" not in t:
                continue

            def val(r):
                k, n = r["score"]
                return k, k / n

            scored = [val(r) for r in rows if "score" in r]
            assert t["rank"] == [
                1 + sum(s > val(t) for s in scored),
                sum(s >= val(t) for s in scored),
            ]
