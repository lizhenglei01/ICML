from .match import matched, shape, T, read, sha
import pytest


def test_direction():
    strata = [(1, 1)] * 12 + [(1, 0), (0, 1)]
    vs = matched(4, strata, 34000)
    assert vs == matched(4, strata, 34000)
    assert len(set(map(tuple, vs))) == 14 and list(map(shape, vs)) == strata
    with pytest.raises(IndexError):
        matched(2, [(1, 1)] * 3, 34000)


def test_cost_and_errors():
    if not (T / "report.json").exists():
        pytest.skip("private evidence required")
    x = read(T / "report.json")
    assert sha(T / "frozen.json") == read(T / "frozen_sha.json")
    for f, z in x["results"].items():
        assert z["strict"] == (f not in ["fm15", "dbg11"])
        for a in z["arms"].values():
            assert a["steps"][-1]["reject"] == 0
            assert all(0 <= s["test"] <= z["n"] for s in a["steps"])
            assert a["k5_test_calls"] == 6 * (z["n"] + 2)
    assert len(read(T / "disputes.json")) == 3
