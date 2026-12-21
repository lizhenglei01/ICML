from .runner import *


def check():
    d = ROOT / "controls"
    d.mkdir()
    tests = {}
    for tag, expected in [
        ("resave", "PASS"),
        ("hidden", "PROTECTED"),
        ("veryHidden", "PROTECTED"),
        ("absolute", "PASS"),
        ("broken", "PROTECTED"),
        ("format", "PROTECTED"),
        ("number", "PROTECTED"),
        ("ambiguous", "REVIEW"),
    ]:
        p = d / (tag + ".xlsx")
        w = load_workbook(G)
        s = w[TARGET[0]]
        if tag in ("hidden", "veryHidden"):
            w.worksheets[-1].sheet_state = tag
        if tag == "absolute":
            s["D16"] = "=+$D$15/$C$15-1"
        if tag == "broken":
            s["D16"] = "=#REF!"
        if tag == "format":
            s["D16"].number_format = "0.0000000%"
        if tag == "number":
            s["D16"] = 42
        if tag == "ambiguous":
            s["D16"] = "=E16"
        w.save(p)
        w.close()
        ans = grade(p, "H")
        tests[tag] = ans
        print(tag, ans["code"], flush=True)
        assert ans["code"] == expected, (tag, str(ans)[:300])
    assert norm("='WACC'!$A$1") == norm("=WACC!A1") == norm("=+WACC!A1")
    for x, y in [('="a"', '="A"'), ('="A$1"', '="A1"'), ('="A B"', '="AB"')]:
        assert norm(x) != norm(y)
    assert grade(d / "absent", "A")["code"] == "PATH"
    (d / "bad").write_bytes(b"bad")
    assert grade(d / "bad", "A")["code"] == "PACKAGE"
    save(d / "checks.json", tests)


if __name__ == "__main__":
    check()
