from .protect import norm
from .search import *


def test_constants():
    for a, b in [
        ("A B", "AB"),
        ("Ab", "AB"),
        ("A$1", "A1"),
        ("i  s", "i s"),
        ('a""b', "ab"),
    ]:
        assert norm('=IF(A1,"' + a + '","")') != norm('=IF(A1,"' + b + '","")')
    assert norm("='WACC'!$C$15") == norm("=WACC!C15")
    assert norm("=A1 B2") != norm("=A1B2")
    assert norm("=SUM(A1:B1)") != norm("=SUM(A1)")


def test_archive():
    if not (O / "review.json").exists():
        import pytest

        pytest.skip("private archive required")
    x = read(O / "review.json")
    assert (
        len(x["history"]) == 90
        and sum(r["raw_false_rejection"] for r in x["history"]) == 2
    )
    for r in x["history"]:
        assert sha(D / r["file"]) == r["sha"]
    for f in F:
        a = x["cases"][f]["checks"]
        assert (
            a["semantic"]["new"] == ["hidden"]
            and not a["semantic"]["lost"]
            and not a["semantic"]["legal_alarms"]
        )
        assert a["legacy"]["legal_alarms"] == 1
    assert len(read(O / "tri.json")) == 18


def test_blind():
    for n in (2, 4, 5, 6):
        p = blind(n, 34000)
        assert len(set(p)) == min(14, 3**n - 1) and all(any(x) for x in p)


def test_greedy():
    for seed in range(10):
        p = blind(4, seed)
        ss = [{(i, v) for i, v in enumerate(r) if v} for r in p]
        ix, steps = select(p, ss)
        for k in (1, 3, 5):
            opt = max(len(set.union(*t)) for t in itertools.combinations(ss, k))
            assert sum(s[1] for s in steps[:k]) >= (1 - 1 / math.e) * opt


def test_frozen():
    if not (O / "ablation.json").exists():
        import pytest

        pytest.skip("private archive required")
    x = read(O / "ablation.json")
    assert len(x["families"]) == 6
    assert read(O / "diagnostics.json")["restart"]["replays_blocked"] == 189
    for f in F:
        a = read(O / (f + ".search.json"))
        b = read(O / (f + ".test.json"))
        assert b["selection"] == sha(O / (f + ".search.json"))
        assert a["registration"] == sha(O / "registration_v2.json")
        for m, st in a["strategies"].items():
            assert len(st["idx"]) <= 14
            assert all(
                len(set(ix)) == 5 and set(ix) <= set(st["idx"])
                for orders in st["orders"].values()
                for ix in orders
            )
        assert set(spec()["families"][f]["test"]).isdisjoint(
            spec()["families"][f]["train"]
        )
        assert x["families"][f]["records"]["static"][0]["test"] == 0
    for m, values in x["methods"].items():
        assert all(x["equivalent"] == 0 for x in values)
        assert all(v["increment"] >= -1e-9 for v in values)
