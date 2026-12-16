"""No model calls. Run against the sealed pair or its original local build."""

import unittest
from .design import (
    ROOT,
    old,
    JOB,
    ARMS,
    read,
    digest,
    locks,
    PREDICT,
    mechanisms,
    observable,
)
from .build import readback
from .run import plan


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = (
            old.DEFAULT / JOB
            if (old.DEFAULT / JOB / "inventory.json").exists()
            else ROOT
        )
        cls.lock = read(cls.root / "protocol.json")

    def test_schedule_and_anchors(self):
        self.assertEqual(locks(), self.lock["frozen_assets"]["source_locks"])
        self.assertEqual(plan(), self.lock["blocks"])
        self.assertEqual(
            digest(self.root / "protocol.json"),
            (self.root / "protocol.sha256").read_text(),
        )
        self.assertEqual(len({r["id"] for b in plan() for r in b}), 6)
        for b in plan():
            self.assertEqual(sorted(x["arm"] for x in b), list(ARMS))
            self.assertTrue(all(x["client_requested_effort"] == "low" for x in b))

    def test_one_fact_and_signatures(self):
        datasets = []
        for i, arm in enumerate(ARMS):
            d, c = readback(self.root / "assets" / arm / "P_A")
            datasets.append(d)
            ms = mechanisms(d)
            for k, pred in PREDICT.items():
                self.assertEqual(ms[k]["total"], pred[i])
                self.assertEqual(
                    observable(ms[k]),
                    self.lock["frozen_assets"]["arms"][arm]["expectations"][k],
                )
            self.assertEqual(
                observable(ms["normal"]) == observable(ms["drop06"]), bool(i)
            )
        datasets[1]["src"]["delivery_batches"][10]["inspection_score"] = 86
        self.assertEqual(datasets[0], datasets[1])

    def test_native_controls(self):
        cases = read(self.root / "gate/regression.json")
        self.assertEqual(len(cases), 17)
        self.assertTrue(all(x["passed"] for x in cases))
        for x in cases:
            ev = read(
                self.root / "gate/controls" / x["arm"] / x["case"] / "evaluation.json"
            )
            self.assertEqual(
                [k for k in old.TRACKS if not ev["tracks"][k]], x["expected"]
            )

    def test_first_delivery_links(self):
        rev = read(self.root / "receipt_review/base_2/review.json")
        self.assertFalse(rev["replaces_original"])
        for f, h in rev["linked_sha256"].items():
            self.assertEqual(
                digest(self.root / "receipt_review/base_2/linked_first_delivery" / f), h
            )
        self.assertEqual(
            rev["linked_evaluation"]["observed"],
            self.lock["frozen_assets"]["arms"]["base"]["expectations"]["normal"],
        )
