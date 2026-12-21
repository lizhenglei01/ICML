from .verify import *
import pytest

pytestmark = pytest.mark.skipif(
    not (N / "verification.json").exists(), reason="requires private development replay"
)


def test_freeze():
    assert sha(N / "private/selection.json") == read(N / "selection_hash.json")
    assert (
        sha(P(__file__).with_name("protocol.md"))
        == (N / "protocol.sha256").read_text().split()[0]
    )
    for a, b in zip(
        read(N / "private/selection.json"),
        read(VROOT / "private/selection.json"),
        strict=True,
    ):
        for key in ["family", "target", "original", "kind", "source", "correct_terms"]:
            assert a[key] == b[key]
        assert (
            a["injected"].replace("Balance Sheet - Segment 3", "BS - Segment 3")
            == b["injected"]
        )


def test_artifacts():
    assert verify() == read(N / "verification.json")


def test_contrast():
    for x in read(N / "verification.json").values():
        g, h, b, c, r, t = x["values"]
        assert approx(g, r) and approx(h, t) and approx(b, c)
        assert not approx(g, b) and not approx(g, h)


def test_no_side_channel():
    for r in read(VROOT / "private/selection.json"):
        d = VROOT / "private" / r["family"]
        with zipfile.ZipFile(d / "healthy.xlsx") as g, zipfile.ZipFile(
            d / "error.xlsx"
        ) as b, zipfile.ZipFile(d / "restored.xlsx") as h:
            targetpart = sheets(g)[r["target"][0]]
            for n in g.namelist():
                assert g.read(n) == h.read(n)
                expected = g.read(n)
                if n == targetpart:
                    old = ("<f>" + r["original"][1:] + "</f>").encode()
                    assert expected.count(old) == 1
                    expected = expected.replace(
                        old, ("<f>" + r["injected"][1:] + "</f>").encode()
                    )
                assert expected == b.read(n)
