from .verify import *
import pytest
from openpyxl import Workbook


def test_no_live():
    with pytest.raises(PermissionError):
        guard("official")
    assert len(plan()) == 105
    assert len({tuple(x.values())[:-1] for x in plan()}) == 105


def test_visibility_and_equivalence(tmp_path):
    w = Workbook()
    w.create_sheet("Data")
    s = w.active
    s["A1"] = '="A$1"'
    s["A2"] = "=Data!$B$2"
    s["A3"] = "=+Data!C3"
    p = tmp_path / "original.xlsx"
    q = tmp_path / "output.xlsx"
    w.save(p)
    ref = signature(p)
    s["A2"] = "='Data'!B2"
    s["A3"] = "=Data!C3"
    w.save(q)
    assert compare(ref, q)["code"] == "PASS"
    for state in ["hidden", "veryHidden"]:
        w["Data"].sheet_state = state
        w.save(q)
        assert compare(ref, q)["code"] == "PROTECTED"
    w["Data"].sheet_state = "visible"
    for value in ['="A1"', '="a$1"', '="A $1"', "=#REF!"]:
        s["A1"] = value
        w.save(q)
        assert compare(ref, q)["code"] == "PROTECTED"
    s["A1"] = '="A$1"'
    s["A2"] = "=Data!B3"
    w.save(q)
    assert compare(ref, q)["code"] == "REVIEW"
    s["A2"] = "=Data!B2"
    w["Data"].row_dimensions[2].hidden = True
    w.save(q)
    assert compare(ref, q)["code"] == "PROTECTED"


def test_fuse():
    for n in [2**30 - 1, 2**30]:
        with pytest.raises(RuntimeError):
            disk(n)
    disk(2**30 + 1)


@pytest.mark.skipif(
    not (ROOT / "verified.json").exists(), reason="requires archived offline batch"
)
def test_archived():
    assert validate() == read(ROOT / "verified.json")
