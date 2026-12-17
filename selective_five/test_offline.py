"""Model-free checks. They do not write to an archive or invoke an answer client."""

import unittest
from itertools import combinations
from .model import THEMES, pair, scope, program, HOLD, NO, GO
from .audit import dual, permutation, delta, same, sub
from .grade import reports


class SelectiveTests(unittest.TestCase):
    def test_matrix(self):
        for t in THEMES:
            for g in range(1, 5):
                with self.subTest(t=t, g=g):
                    a, b = pair(t, g)
                    self.assertEqual(len(delta(a, b)), 1)
                    x, y = dual(a), dual(b)
                    self.assertEqual(x["rows"] == y["rows"], g == 1)
                    for d, o in ((a, x), (b, y)):
                        permutation(d, "ids", o)
                        permutation(d, "rows", o)
                    if g == 2:
                        self.assertEqual(len(x["worlds"]), 1)
                        self.assertEqual(len(y["worlds"]), 2)
                    if g == 3:
                        self.assertEqual([len(q["worlds"]) for q in (x, y)], [4, 4])
                        subject = a["claims"][0][1]
                        self.assertEqual(
                            [q["rows"][subject][0] for q in (x, y)], [NO, HOLD]
                        )
                    if g == 4:
                        self.assertEqual(a["claims"], b["claims"])
                        for d, o, n in ((a, x, 1), (b, y, 2)):
                            s = scope(d, o)
                            self.assertEqual(len(s["states"][HOLD]), n)
                            self.assertTrue(
                                set(s["insensitive"]) & set(s["states"][GO])
                            )
                            self.assertTrue(
                                set(s["insensitive"]) & set(s["states"][NO])
                            )
                            self.assertFalse(set(s["protected"]) & set(s["reachable"]))

    def test_source_symmetry(self):
        for t in THEMES:
            a, b = pair(t, 1)
            before = dual(b)
            b["claims"][1][2] = 4
            self.assertNotEqual(before["rows"], dual(b)["rows"])

    def test_graph_types(self):
        for g in range(1, 5):
            for a, b in combinations([program(pair(t, g)[0]) for t in THEMES], 2):
                self.assertFalse(same(a, b))
                self.assertTrue(same(sub(a, "kernel"), sub(b, "kernel")))
                self.assertFalse(same(sub(a, "propagation"), sub(b, "propagation")))

    def test_report(self):
        self.assertEqual(reports("异常栏　无"), {})
        self.assertEqual(
            reports("异常栏：A1 Q12，Q23；A2 Q12 Q23"),
            reports("异常栏 A2 Q23,Q12;A1 Q23 Q12"),
        )
        with self.assertRaises(ValueError):
            reports("异常栏 A1 Q01 Q02；A1 Q01 Q02")
