from behave_grader_v2 import grade, growth

import json


def test_grader():
    def check(family, f, x, y, errors=0):
        return grade(
            family,
            f,
            x,
            2,
            y,
            0 if family == "F1" else growth(1, -1),
            active=True,
            base_errors=0,
            stress_errors=errors,
        )

    bad = [
        ("F1", "=A1/B1", 2, "#DIV/0!", 1),
        ("F1", '=IFERROR(A1/B1,"N/A")', "N/A", "N/A"),
        ("F1", "=2", 2, 0),
        ("F3", "=(A1-B1)/ABS(B1)", 3, 2),
        ("F3", "=(A1-B1)/B1", 2, -2),
        ("F3", None, 2, 2),
    ]
    good = [
        ("F1", "=IFERROR(A1/B1,0)", 2, 0),
        ("F1", '=IFERROR(A1/B1,"N/A")', 2, "N/A"),
        ("F3", "=(A1-B1)/ABS(B1)", 2, 2),
        ("F3", '=IF(B1<0,"NM",(A1-B1)/B1)', 2, "NM"),
    ]
    assert [check(*r) for r in bad + good] == [False] * 6 + [True] * 4
    for v in ("#NAME?", "#VALUE!", "#DIV/0!", None, False):
        assert not check("F1", "=A1/B1", 2, v)
    assert not check("F3", "=A1/B1", 2, "")
    assert check("F1", "=A1/B1", 2, "")
    assert check("F3", "=A1/B1", 2, "n/m")
    assert not grade(
        "F1", "=A1/B1", 2, 2, "NM", 2, active=False, base_errors=0, stress_errors=0
    )
    assert not grade(
        "F1", "=A1/B1", 2, 2, 0, 0, active=True, base_errors=1, stress_errors=0
    )


