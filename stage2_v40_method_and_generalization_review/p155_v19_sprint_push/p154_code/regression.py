"""Small deterministic unit tests. No workbook I/O. The frozen cases provide real LO integration tests."""

import sys

sys.dont_write_bytecode = True
import visibility_solver_v2 as v
from fault_mutator_v2 import variants, OPS
from types import SimpleNamespace


def fixture(spec):
    w = object.__new__(v.Book)
    w.bad = ""
    w.inputs = {}
    w.c = {}
    w.labels = {}
    w.bounds = {}
    w.forms = {}
    w.hash = "fixture"
    for a, x, label, fmt in spec:
        k = "Test" + "!" + a
        r, c = v.rc(a)
        w.inputs[k] = x
        w.c[k] = SimpleNamespace(row=r, column=c, number_format=fmt)
        w.labels[k] = label
    w.vals = w.inputs
    return w


def fixture_range(column, end):
    return f"{column}1:{column}{end}"


def selftest():
    name = "Test" + "!"
    a, b, c, d = [name + t + "1" for t in "ABCD"]
    w = fixture([("A1", 0, "unscaled", "General"), ("B1", 0, "units", "0")])

    class Pair:
        def run(self, jobs, targets):
            x, y = [(w.inputs | jobs[0][1])[k] for k in (a, b)]
            return [({d: x + y}, {}), ({d: 2 * y}, {})]

    w.lo = Pair()

    def solve(budget):
        return v.solve_visibility(
            w, [d], {d: "=A1+B1"}, {d: "=2*B1+0*A1"}, budget, v.METHODS[-1]
        )

    z = solve(2)
    assert z["tier"] == v.TIERS[2] and z["first_n"] == z["hit_n"] == z["n"] == 2
    z = solve(5)
    assert z["tier"] == v.TIERS[0] and z["first_n"] == 2 < z["hit_n"] == z["n"]
    assert z["edit"] == {b: 1}
    # Force a stress-only crossing, then spend the remainder on valid alternatives.
    w.labels[b] = "unscaled"
    w.bounds.clear()
    z = solve(5)
    assert z["tier"] == v.TIERS[2] and z["hit_n"] == z["first_n"] == 2 and z["n"] == 5
    for label in ("toggle", "units"):
        w = fixture(
            [
                ("A1", 5, "price", "General"),
                ("B1", 6, "price", "General"),
                ("C1", 0, label, "0"),
            ]
        )

        class Interaction:
            def run(self, jobs, targets):
                vals = w.inputs | jobs[0][1]
                return [({d: vals[k] * vals[c]}, {}) for k in (a, b)]

        w.lo = Interaction()
        F, G = {d: "=A1*C1"}, {d: "=B1*C1"}
        U, V = v.space(w, F, G)
        assert c in U and c not in V
        z = v.solve_visibility(w, [d], F, G, 2, v.METHODS[-1])
        assert z["edit"] == {c: 1} and z["tier"] == v.TIERS[0]
    w = fixture(
        [
            ("A1", 0, "units", "0"),
            ("A376", 123, "amount", "0"),
            ("A500", 30, "amount", "0"),
        ]
    )
    for f in ("SUM", "AVERAGE", "MAX", "MIN", "COUNT"):
        F, G = {d: "=" + f + "(" + fixture_range("A", 500) + ")"}, {d: "=" + f + "(" + fixture_range("A", 499) + ")"}
        U, V = v.space(w, F, G)
        assert set(U) == set(w.inputs) and V == [name + "A500"]
        assert OPS[3] in {op for op, _ in variants(d, F[d], w)}
        assert set(v.space(w, {d: "=" + f + "(" + fixture_range("A", 1000000) + ")"}, G)[0]) == set(w.inputs)
    for label, x, y, fmt, ok in [
        ("salary", 100, 0, "0", False),
        ("other income", 300, 0, "0", False),
        ("income", 200, 1e-10, "0", False),
        ("dividend", 30, 0, "0", True),
        ("sales growth", 0.03, -1, "0%", False),
        ("margin", 0.04, -0.03, "0%", True),
        ("growth", 0.02, 0, "0%", True),
        ("term", 10, 4, "0", True),
        ("term", 10, 3, "0", False),
        ("units", 10, 15, "0", True),
        ("switch", 1, 0, "0", True),
        ("switch", 1, 0.5, "0", False),
        ("units", 10, 16, "0", False),
    ]:
        w = fixture([("A1", x, label, fmt)])
        bound = w.bound(a)
        assert bool(bound.valid(y)) == bool(bound.credible(y)) == ok
        for method in v.METHODS:
            assert all(
                bound.valid(e[a])
                for e, _ in v.proposals(
                    w, {d: "=A1*2"}, {d: "=A1+2"}, [a], [a], method, False
                )
            )
    for op, forms in [
        (
            OPS[5],
            [
                "IF(A1>0,A1,B1)",
                "MIN(A1,B1)",
                "MAX(0,A1)",
                'COUNTIF(' + fixture_range("A", 4) + ',">0")',
                'SUMIF(' + fixture_range("A", 4) + ',">0",' + fixture_range("B", 4) + ')',
            ],
        ),
        (OPS[4], ["SUM(A1,B1,C1)", "A1-B1", "A1+B1", "A1*(1-B1)", "A1*B1*C1"]),
        (
            OPS[2],
            [
                "ROUND(A1,0)",
                "INT(A1)",
                "ROUNDUP(A1,2)",
                "ROUNDDOWN(A1,0)",
                "A1>=B1",
                "A1>B1",
                "A1<=B1",
                "A1<B1",
            ],
        ),
    ]:
        for f in forms:
            assert op in {kind for kind, _ in variants(d, "=" + f, w)}, f


if __name__ == "__main__":
    selftest()
    print("solver and mutation self-tests passed")
