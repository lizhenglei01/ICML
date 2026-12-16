"""Offline mutation controls for the new substrate, never touch a sealed file."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from shutil import copytree
from .model import SOURCE, RUN, dual, fixture, core_pair, graph, LAYOUT
from .build import DEFAULT, read
from .office import unpack, encode, normalized_office_bytes
from .forecast import risk, consequences
from .audit import extract, compare


class ProcurementTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = read(DEFAULT / SOURCE / "unified_case/case/private/graph.json")
        cls.d = fixture(cls.g)
        cls.b = core_pair(cls.g, cls.d)
        cls.root = Path("artifacts") / RUN
        if not cls.root.exists():
            cls.root = DEFAULT / RUN

    def test_graph_and_cutoff(self):
        a = dual(self.d, self.b)
        high = [k for k, v in a["rows"].items() if v["net"] == 500000]
        self.assertEqual(len(high), 1)
        s = high[0]
        self.assertNotEqual(a["rows"][s]["issuer"], dual(self.d, self.b, "strict")["rows"][s]["issuer"])
        self.assertEqual(
            a, dual(dict(self.d, cert=self.d["cert"][::-1], ledger=self.d["ledger"][::-1]), self.b)
        )
        self.assertEqual(sum(v["units"] for v in a["rows"].values()), 100)
        self.assertEqual(
            set(x["status"] for x in a["rows"].values()), {"候补", "缺证", "超界", "争议", "授标"}
        )

    def test_ordinal_features_not_amounts(self):
        plan = graph(self.g, self.d)
        other = dict(self.d, bids=[[s, r, p + 100, c] for s, r, p, c in self.d["bids"]])
        a = risk(plan, self.d)
        self.assertEqual(a, risk(plan, other))
        self.assertEqual(set(a["groups"]), set(LAYOUT))
        self.assertNotEqual(a["groups"]["P_A"]["high_risk"], a["groups"]["P_C"]["high_risk"])

    def test_full_counterfactuals(self):
        fx = consequences(self.d, self.b)
        self.assertEqual(fx["joint"]["count"], 512)
        self.assertTrue(fx["joint"]["field_interactions"])
        self.assertTrue(fx["root_not_identifiable"])
        self.assertTrue(
            any(len(fx["single"][k]["other_suppliers_reranked"]) >= 2 for k in fx["cascade_witnesses"])
        )
        self.assertEqual(fx["single"]["rule/default"]["signature"], fx["single"]["rule/orders"]["signature"])

    def test_negative_controls(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name in LAYOUT:
                copytree(self.root / name, base / name)
            target = base / "P_C"
            self.assertEqual(extract(target)[0], self.d)
            for filename, part, a, b in [
                ("policy.docx", "word/footnotes.xml", "500000", "500001"),
                ("review.xlsx", "xl/comments1.xml", "负数", "枚举各凭证组合"),
                ("review.xlsx", "xl/workbook.xml", "<x:sheet ", '<x:sheet state="hidden" '),
                ("briefing.pptx", "ppt/slides/slide1.xml", "报价核准登记", "内部提示"),
            ]:
                f = target / filename
                original = f.read_bytes()
                parts = unpack(original)
                self.assertIn(a.encode(), parts[part])
                parts[part] = parts[part].replace(a.encode(), b.encode(), 1)
                f.write_bytes(normalized_office_bytes(encode(parts)))
                cause = {
                    "word/footnotes.xml": "policy slots",
                    "xl/comments1.xml": "worlds",
                    "xl/workbook.xml": "hidden sheet",
                    "ppt/slides/slide1.xml": "briefing.pptx",
                }[part]
                with self.assertRaisesRegex(ValueError, cause):
                    if filename == "briefing.pptx":
                        compare(base)
                    else:
                        extract(target)
                f.write_bytes(original)
