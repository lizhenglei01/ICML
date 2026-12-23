import unittest, tempfile
from pathlib import Path
from openpyxl import load_workbook
from public_parser import parse
from build_aline_v28 import master, variant, MODES, TOPICS, save, signature
from shortcut_attacks_v28 import predict


class Contract(unittest.TestCase):
    def test_small(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample.xlsx"
            base, target, swap = master(TOPICS[0], 901)
            for mode in MODES:
                for bad in (True, False):
                    w = variant(base, mode, bad, target, swap)
                    save(w, p)
                    self.assertEqual(signature(load_workbook(p)), signature(base))
                    result = parse(p)
                    self.assertEqual(result["status"], "BAD" if bad else "HEALTHY")
                    self.assertEqual(result["target_key"], target if bad else None)
                    self.assertEqual(len(predict(p)), 10)
                    ledger = w["ApprovalLedger"]
                    ledger["A2"] = "unknown"
                    save(w, p)
                    self.assertEqual(parse(p)["status"], "AMBIGUOUS")


if __name__ == "__main__":
    unittest.main()
