"""B4 source delta review CLI: dry-run, explicit opt-in and fail closed."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from scripts.ucie_v2_b4_documented_revision_trial_v01 import main


class B4DocumentedRevisionCLITests(unittest.TestCase):
    def invoke(self, args):
        output = StringIO()
        with redirect_stdout(output):
            rc = main(args)
        return rc, json.loads(output.getvalue())

    def test_preview_executes_no_synthetic_probes(self):
        with patch("ucie_miner.b4_documented_revision_boundary_trial_v01."
                   "_python_trials",
                   side_effect=AssertionError("UNEXPECTED_RUNNING")):
            code, payload = self.invoke([])
        self.assertEqual(code, 0)
        self.assertEqual(payload["synthetic_probe_count"], 0)
        self.assertEqual(payload["status"],
                         "REVISION_DELTA_FIRST_PARTY_TRIAL_NOT_RUN_HOLD")
        self.assertFalse(payload["b4_chapter_modified"])

    def test_opt_in_runs_six_bounded_probes(self):
        code, payload = self.invoke(["--run-synthetic-probes"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["synthetic_probe_count"], 6)
        self.assertEqual(payload["synthetic_failed_probe_ids"], [])
        self.assertFalse(payload["native_new_version_tested"])
        self.assertFalse(payload["customer_release_approved"])

    def test_failed_probe_does_not_return_success(self):
        from ucie_miner import b4_documented_revision_boundary_trial_v01 as mod
        with patch.object(mod, "demonstrate_in_memory_consumer",
                          side_effect=RuntimeError("UCIE_PRIVATE_SENTINEL")):
            code, payload = self.invoke(["--run-synthetic-probes"])
        self.assertEqual(code, 2)
        self.assertEqual(payload["status"],
                         "BOUNDED_FIRST_PARTY_TRIAL_REGRESSION_HOLD")
        self.assertIn("GIT_SYNTHETIC_TRIAL_EXECUTION_FAIL_CLOSED",
                      payload["synthetic_failed_probe_ids"])
        self.assertNotIn("UCIE_PRIVATE_SENTINEL", str(payload))

    def test_no_unsafe_file_or_upload_arguments(self):
        for args in (
            ["--path", "D:/private"],
            ["--url", "https://example.invalid"],
            ["--approve"],
        ):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.invoke(args)


if __name__ == "__main__":
    unittest.main()
