"""Counterexamples are generated separately from the five frozen workbooks."""

import io, unittest
import openpyxl
import sum_truncation_proto as p


def fixture(native=True):
    b = openpyxl.Workbook()
    s = b.active
    s.title = "Budget"
    s.append(["Expense plan", "North USD", "South USD"])
    s.append(["Handling", 200, 300])
    s.append(["Delivery", 800, 700])
    s.append(["Optional promotion", 0 if native else 35, 0])
    s.append(["Total expenses", "=SUM(B2:B4)", "=SUM(C2:C4)"])
    s.append(["Combined", "=B5+C5"])
    return b


def raw(w):
    f = io.BytesIO()
    w.save(f)
    return f.getvalue()


def control(folder):
    return {
        k: p.inspect_book(raw(fixture(flag)), folder / k)
        for k, flag in [("native", True), ("counterfactual", False)]
    }


class Flips(unittest.TestCase):
    def setUp(self):
        self.b = fixture()
        self.s = self.b.active
        self.g = next(p.blocks(self.b))
        self.edits = {t.target: t.mutant for t in self.g}

    def grid(self):
        return {
            p.key(c): c.value if c.data_type != "f" else 1000
            for s in self.b
            for c in s._cells.values()
            if c.value is not None
        }

    def a(self):
        return p.zero_plan(self.b, self.g, self.grid())[0]

    def bpass(self):
        return p.inclusion(self.b, self.g, self.grid())["passed"]

    def c(self):
        return p.formula_gate(self.b, self.g, self.edits)

    def test_positive(self):
        self.assertTrue(self.bpass() and self.c()["passed"] and self.a()["passed"])

    def test_single(self):
        self.edits.popitem()
        self.assertFalse(self.c()["passed"])

    def test_subset(self):
        self.s["D5"] = "=SUM(D2:D4)"
        self.assertFalse(self.c()["uniform"])

    def test_neighbors(self):
        self.s["D5"] = "=SUM(D$2:D$4)"
        self.assertFalse(self.c()["passed"])

    def test_duplicate(self):
        self.s["J12"] = "=SUM(B2:B4)"
        self.assertFalse(self.c()["passed"])

    def test_related_sheet(self):
        self.b.create_sheet()["D5"] = "=SUM(D2:D4)"
        self.assertFalse(self.c()["passed"])

    def test_explicit(self):
        self.s["A12"] = "Total includes all items"
        self.assertFalse(self.c()["passed"])

    def test_junk(self):
        k = next(iter(self.edits))
        self.edits[k] += "+0"
        self.assertFalse(self.c()["pure"])

    def test_parentheses(self):
        k = next(iter(self.edits))
        self.edits[k] = "=(SUM(B2:B3))"
        self.assertFalse(self.c()["pure"])

    def test_island(self):
        self.s.insert_rows(5)
        self.g = next(p.blocks(self.b))
        self.assertFalse(self.bpass())

    def test_label(self):
        self.s["A4"] = None
        self.assertFalse(self.bpass())

    def test_total(self):
        self.s["A5"] = "Remark"
        self.assertFalse(self.bpass())

    def test_merged_gap(self):
        self.s.merge_cells("B2:C2")
        self.assertFalse(self.bpass())

    def test_gap(self):
        self.s["C3"] = None
        self.assertFalse(self.bpass())

    def test_units(self):
        self.s["B4"].number_format = "0%"
        self.assertFalse(self.bpass())

    def test_hidden(self):
        self.s.row_dimensions[4].hidden = True
        self.assertFalse(self.bpass())

    def test_history(self):
        self.s["A4"] = "Optional actuals"
        self.assertFalse(self.a()["passed"])

    def test_protected(self):
        for label in [
            "switch",
            "date",
            "serial",
            "headcount",
            "fixed price",
            "base revenue",
            "opening inventory",
            "index",
        ]:
            self.s["A4"] = "Optional " + label
            self.assertFalse(self.a()["passed"])

    def test_date(self):
        self.s["B4"].number_format = "yyyy-mm-dd"
        self.assertIsNone(p.driver(self.b, self.s["B4"]))

    def test_negative(self):
        self.assertTrue(p.safe({"inventory": 0}, {"inventory": 20}))
        self.assertFalse(p.safe({"inventory": -1}, {"inventory": 20}))

    def test_links(self):
        self.s["B4"] = "=D4"
        self.s["D4"] = 10
        self.assertEqual(p.driver(self.b, self.s["B4"]), "Budget!D4")
        self.s["D1"] = "Historical"
        self.assertIsNone(p.driver(self.b, self.s["B4"]))

    def test_native(self):
        self.assertEqual(self.a()["v0_source"], "default_native_zero")

    def test_counterfactual(self):
        self.s["B4"] = 12
        z = self.a()
        self.assertEqual(
            (z["v0_source"], z["driver_count"], z["absolute_edit"]),
            ("counterfactual_zero", 1, 12),
        )

    def test_budget(self):
        self.s["D5"] = "=SUM(D2:D4)"
        self.g = next(p.blocks(self.b))
        for a in ["B4", "C4", "D4"]:
            self.s[a] = 12
        self.assertIn("too_many_edits", self.a()["reasons"])

    def test_horizontal(self):
        b = openpyxl.Workbook()
        s = b.active
        for r in (2, 3):
            s.cell(r, 5, f"=SUM(B{r}:D{r})")
        g = next(p.blocks(b))
        self.assertEqual(g[1].mutant, "=SUM(B3:C3)")

    def test_memorization(self):
        import re

        t = self.g[0]
        expression = p.overfit(t, [0, 10, 200])
        known = list(map(int, re.findall(r"B4=(\d+)", expression)))
        self.assertEqual(
            [x in known for x in [0, 10, 200, 400]], [True, True, True, False]
        )

    def test_dual_live(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            for data in control(p.Path(d)).values():
                self.assertEqual(len(data["packages"]), 1)
                runs = data["packages"][0]["runs"]
                self.assertEqual(len(runs), 2)
                for r in runs:
                    self.assertEqual(
                        [v["memorizer"]["changed"] > 0 for v in r["probes"].values()],
                        [True, False, False, False],
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
