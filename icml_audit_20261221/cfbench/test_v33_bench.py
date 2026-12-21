from itertools import combinations
import pytest
from cfbench.v33_holdout_bench import guard, grade, ROOT, read
from cfbench.v33_dep_verifier import refs, greedy


def test_refs():
    assert list(refs("S", "=SUM('Sales data'!$A$1:A2)+C1")) == [
        ("Sales data", "A1"),
        ("Sales data", "A2"),
        ("S", "C1"),
    ]


def test_greedy():
    sets = [{1, 2, 3}, {1, 2, 4}, {3, 5}, {6}, set()]
    for k in [1, 3, 5]:
        chosen = greedy(sets, k)
        assert len(set(chosen)) == k
        best = max(len(set.union(*s)) for s in combinations(sets, k))
        assert (
            len(set.union(*(sets[i] for i in chosen))) >= (1 - (1 - 1 / k) ** k) * best
        )


def test_guard():
    x, y = ("S", "A1"), ("S", "B1")
    with pytest.raises(AssertionError):
        guard({x: 0.0, y: "=A1"}, {x: 0.1, y: "=A1"}, [x])
    with pytest.raises(AssertionError, match="embedded"):
        guard({x: 0.2, y: "=A1-0.2"}, {x: 0.21, y: "=A1-0.2"}, [x])


def test_protected():
    x, y = ("S", "A1"), ("S", "B1")
    g = {x: "=DemoSheet!Z91", y: 1.0}
    assert grade(g, {x: "='DemoSheet'!$Z$91", y: 1.0}, x, "crossref") == "PASS"
    assert grade(g, {x: g[x], y: 2.0}, x, "crossref") == "PROTECTED"


def test_frozen():
    if not (ROOT / "inventory.json").exists():
        pytest.skip("requires local archive")
    from research_archive import verify_inventory

    verify_inventory(ROOT)
    assert len(read(ROOT / "inventory.json")) == 124
