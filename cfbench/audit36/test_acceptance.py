from .headers import *
import pytest

pytestmark = pytest.mark.skipif(
    not (Z / "regression.json").exists(), reason="local development evidence required"
)


def test_contract():
    a = read(Z / "regression.json")
    expected = {
        "pass": "unchanged resave positive quote absolute sameRange",
        "reject": "text hidden amount broken double crossref hardcode space case dollar escaped",
        "pending": "alias blank",
    }
    for f in F:
        rows = [r for r in a if r[0] == f]
        assert len(rows) == 19
        for label, keys in expected.items():
            assert {r[1] for r in rows if r[-1] == label} == set(keys.split())
        assert all(r[3] == (r[1] != "unchanged") for r in rows)
        assert all(r[2] == "PASS" for r in rows if r[1] == "hidden")


def test_blinding():
    x = read(Z / "private/key.json")
    d = Z / "reviewer"
    assert list(d.iterdir()) == [d / "review.md"]
    assert len(x) == 12 and (Z / "private/key.json").stat().st_mode & 0o077 == 0
    s = (d / "review.md").read_text()
    assert set(re.findall("^## ([0-9A-F]{8})$", s, re.M)) == set(x)
    assert not re.search(
        "manual|auto|target|source|dbg|fm[0-9]|xlsx|人工|自动|金标|路径", s, re.I
    )
    assert s.count("□ 证据不足") == 12
    for key, (f, m, pair, digest) in x.items():
        p = O / (f + ".build.json")
        assert sha(p) == digest
        assert {v[0] for v in pair} == {"target", "source"}
        for role, addr, ctx, val in pair:
            assert read(p)[m]["trials"][-1][role] == addr


def test_hits():
    d = read(Z / "cost.json")
    for label, panels in d["overlaps"].items():
        for m, series in panels.items():
            for i, quadrants in enumerate(series):
                sets = [set(map(tuple, g)) for g in quadrants]
                assert sum(map(len, sets)) == len(set.union(*sets))
                assert len(sets[0] | sets[2]) == d["curves"][label]["event"][i][-1]
                assert len(sets[1] | sets[2]) == d["curves"][label][m][i][-1]
                assert (
                    d["curves"][label]["event"][i][0]
                    == d["curves"][label]["matched"][i][0]
                )
    assert d["mincost"]["strict"]["matched"][4]["event"] is None
