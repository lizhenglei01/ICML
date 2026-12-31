"""Synthetic independent controls, plus the original P208 suite on both gates."""

import io, openpyxl, json
import adversarial_flip_tests as old
import minimal_diff_gate_v4_2 as g
from stream import D, session


def run():
    tests = {}

    def check(name, actual, expected):
        assert actual == expected, (name, actual, expected)
        tests[name] = actual

    def sizes(edits):
        return [len(x) for x in g.blocks(edits)]

    vertical = {f"S!B{i}": f"MAX(0,A{i}-$C$1)" for i in range(2, 12)}
    horizontal = {f"S!{c}2": f"MAX(0,{c}1-$C$1)" for c in "BCDEFGHIJK"}
    check("vertical", sizes(vertical), [10])
    check("horizontal", sizes(horizontal), [10])
    check("vertical break", sizes(vertical | {"S!B6": "A6+1"}), [4, 1, 5])
    check("horizontal break", sizes(horizontal | {"S!F2": "F1+1"}), [4, 1, 5])
    check("gap", sizes({k: v for k, v in vertical.items() if k != "S!B6"}), [4, 5])
    check("sheet boundary", sizes(vertical | {"T!B12": "MAX(0,A12-$C$1)"}), [10, 1])
    check(
        "rectangle",
        sizes({"S!B2": "A1", "S!C2": "B1", "S!B3": "A2", "S!C3": "B2"}),
        [4],
    )
    for axis in ("row", "column"):
        for tag, expected in [
            ("Quantity", True),
            ("Cash", True),
            ("Inventory", True),
            ("Cash flow", False),
            ("Retained earnings", False),
            ("Inventory turnover", False),
        ]:
            grid = {
                "S": [["", tag if axis == "column" else ""]]
                + [["", 1]] * 9
                + [[tag if axis == "row" else "FY24", 4]]
            }
            check(axis + " " + tag, g.hard(grid, ["S!B11", ">=", 0]), expected)
    wb = openpyxl.Workbook()
    sheet = wb.active
    sheet.title = "S"
    sheet.append(["Demand", "Quantity", "Volume"])
    for i in range(2, 12):
        sheet.append([10, f"=15-A{i}", 10])
    stream = io.BytesIO()
    wb.save(stream)
    b = g.Book(stream.getvalue())
    w = [dict(inputs={"S!A2": 20}, assertions=[["S!B2", ">=", 0]])]

    def trial(name, book, edits, keep, harm):
        out, log = g.gate(book.data, book.patch(edits), w)
        (audit,) = log["orthogonal"]
        assert not audit["tests"][0]["harm"]
        assert len(audit["tests"]) >= 3
        check(
            name,
            [
                book.changes(g.Book(out)) == edits,
                any(x["harm"] for x in audit["tests"][1:]),
                log["rolled_back"],
            ],
            [keep, harm, 0 if keep else len(edits)],
        )

    trial(
        "vertical atomic repair",
        b,
        {f"S!B{i}": f"MAX(0,15-A{i})" for i in range(2, 12)},
        True,
        False,
    )
    for name, formula in [
        ("max", "MAX(0,15-A2)+C2-10"),
        ("min", "MIN(C2,(15-A2+ABS(15-A2))/2)"),
        ("if", "IF(C2<5,1,IF(A2>15,0,15-A2))"),
    ]:
        trial("added " + name, b, {"S!B2": formula}, False, True)
    trial("added clean IF", b, {"S!B2": "IF(A2>15,0,15-A2)"}, True, False)
    guarded = g.Book(b.patch({"S!B2": "MAX(-10,15-A2)"}))
    trial("removed guard", guarded, {"S!B2": "(15-A2+ABS(15-A2))/2+C2-10"}, False, True)
    import minimal_diff_gate_v4_1 as prev

    check("old vertical split", [len(x) for x in prev.blocks(vertical)], [1] * 10)
    oldout, _ = prev.gate(b.data, b.patch({"S!B2": "MAX(0,15-A2)"}), w)
    check("old column blind", oldout == b.data, True)
    sheet["A2"] = "Quantity"
    sheet["B2"] = "=15-C2"
    sheet["B1"] = "FY2026"
    sheet["D1"] = "Demand"
    sheet["D2"] = 10
    stream = io.BytesIO()
    wb.save(stream)
    rowbook = g.Book(stream.getvalue())
    w[0]["inputs"] = {"S!C2": 20}
    bad = {"S!B2": "MAX(0,15-C2)+D2-10"}
    oldout, oldlog = prev.gate(rowbook.data, rowbook.patch(bad), w)
    check(
        "old added guard blind",
        [rowbook.changes(g.Book(oldout)) == bad, len(oldlog["orthogonal"])],
        [True, 0],
    )
    trial("new row harmful", rowbook, bad, False, True)
    trial("new row clean", rowbook, {"S!B2": "MAX(0,15-C2)"}, True, False)
    return tests


if __name__ == "__main__":
    assert __debug__
    with session():
        original = old.run()
        old.gate, old.Book = g.gate, g.Book
        regression = old.run()
        assert len(original) == len(regression) == 25
        assert {k: v["status"] for k, v in original.items()} == {
            k: v["status"] for k, v in regression.items()
        }
        new = run()
    (D / "flips.json").write_text(
        json.dumps(dict(original=original, regression=regression, new=new), indent=2)
    )
    print(len(new), "new and 25 regressions PASS")
