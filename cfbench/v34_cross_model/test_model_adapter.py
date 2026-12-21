import tempfile
import unittest
from pathlib import Path

import model_adapter as ma


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fake = self.root / "fake.py"
        self.fake.write_text("import os,sys,time\n"
            "mode=os.environ.get('FAKE_MODE','ok')\n"
            "if mode=='sleep': time.sleep(2)\n"
            "print(sys.argv[1] if len(sys.argv)>1 else 'ok')\n"
            "sys.exit(7 if mode=='fail' else 0)\n")
        import sys
        self.shim = self.root / "shim"
        self.shim.write_text("#!/bin/sh\nexec " + sys.executable + " " + str(self.fake) + "\n")
        self.shim.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def invoke(self, model, prompt="p", mode="ok", timeout=3):
        import os, sys
        env = os.environ.copy()
        env["FAKE_MODE"] = mode
        # Fake executable consumes adapter argv then runs local script; no model CLI/network.
        shim = self.root / "shim"
        shim.write_text("#!/bin/sh\nexec " + sys.executable + " " + str(self.fake) + " '" + model + "'\n")
        shim.chmod(0o755)
        old = os.environ.get("FAKE_MODE")
        os.environ["FAKE_MODE"] = mode
        try:
            return ma.run(model, prompt, sandbox_argv=[], log_dir=self.root / "logs", timeout=timeout,
                          codex_bin=str(shim), agy_bin=str(shim))
        except ValueError as e:
            if "sandbox_argv" in str(e):
                return ma.run(model, prompt, sandbox_argv=[str(shim)], log_dir=self.root / "logs", timeout=timeout,
                              codex_bin=str(shim), agy_bin=str(shim))
            raise
        finally:
            if old is None: os.environ.pop("FAKE_MODE", None)
            else: os.environ["FAKE_MODE"] = old

    def test_command_shapes(self):
        for mid in ("gpt-6-luna", "gpt-6.3-astra"):
            cmd = ma.command_for(ma.BACKENDS[mid])
            self.assertIn("exec", cmd); self.assertTrue(any("high" in x for x in cmd))
        self.assertIn("--print", ma.command_for(ma.BACKENDS["gemini-4"]))

    def test_all_backends_and_paths(self):
        # Use backend labels with isolated per-backend ledgers to exercise each adapter path.
        for mid in ma.BACKENDS:
            r = ma.run(mid, "unique-" + mid, sandbox_argv=[str(self.shim)],
                       log_dir=self.root / mid, codex_bin=str(self.shim), agy_bin=str(self.shim))
            self.assertEqual(r["status"], "ok")
            self.assertTrue(Path(r["session_path"]).is_file())
            self.assertTrue(Path(r["rollout_path"]).is_file())

    def test_timeout(self):
        import os
        os.environ["FAKE_MODE"] = "sleep"
        r = ma.run("gemini-4", "slow", sandbox_argv=[str(self.shim)], log_dir=self.root / "t",
                   timeout=.05, agy_bin=str(self.shim))
        self.assertEqual((r["status"], r["exit_code"]), ("timeout", 124))

    def test_nonzero(self):
        import os
        os.environ["FAKE_MODE"] = "fail"
        r = ma.run("gpt-6-luna", "bad", sandbox_argv=[str(self.shim)], log_dir=self.root / "f",
                   codex_bin=str(self.shim))
        self.assertEqual((r["status"], r["exit_code"]), ("nonzero_exit", 7))

    def test_ledger_key_separates_models_and_blocks_duplicate(self):
        ledger = self.root / "ledger.jsonl"
        for mid in ("gpt-6-luna", "gpt-6.3-astra"):
            ma.run(mid, "same prompt", sandbox_argv=["/bin/true"], log_dir=self.root / mid,
                   ledger_path=ledger)
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            ma.run("gpt-6-luna", "same prompt", sandbox_argv=["/bin/true"], log_dir=self.root / "dup",
                   ledger_path=ledger)


if __name__ == "__main__":
    unittest.main()
