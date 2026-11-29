"""Small CLI proof: fictional-only, no host access, opted probes labeled."""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from scripts.ucie_v2_revision_witness_review_v01 import main


class V2RevisionWitnessCLITests(unittest.TestCase):
    def invoke(self, args):
        result = StringIO()
        with redirect_stdout(result):
            code = main(args)
        return code, json.loads(result.getvalue())

    def test_default_only_plans_and_holds(self):
        with patch(
            "ucie_miner.b3_b5_source_transition_ledger_v01."
            "review_first_party_retest_cycle",
            wraps=__import__(
                "ucie_miner.b3_b5_source_transition_ledger_v01",
                fromlist=["review_first_party_retest_cycle"]
            ).review_first_party_retest_cycle,
        ) as actual:
            code, out = self.invoke([])
        self.assertEqual(code, 0)
        self.assertEqual(out["sample"], "python")
        self.assertEqual(out["status"], "UCIE_FIRST_PARTY_FICTIONAL_REVIEW_ONLY")
        self.assertEqual(out["cycle_status"],
                         "AFFECTED_CASES_RETEST_NOT_RUN_HOLD")
        self.assertFalse(out["actual_upstream_revision_observed"])
        self.assertFalse(out["disk_written"])
        self.assertFalse(out["origin_verified"])
        self.assertEqual(actual.call_args.kwargs, {"run_synthetic": False})

    def test_git_opted_probes_still_do_not_approve(self):
        code, out = self.invoke(["--sample", "git",
                                 "--run-synthetic-probes"])
        self.assertEqual(code, 0)
        self.assertEqual(out["cycle_status"],
                         "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD")
        self.assertEqual(len(out["ledger_entry_sha256"]), 64)
        self.assertFalse(out["customer_release_approved"])
        self.assertFalse(out["actual_upstream_revision_observed"])

    def test_no_network_or_external_commands_in_fictional_preview(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("NO_NETWORK")), \
             patch("subprocess.run",
                   side_effect=AssertionError("NO_SUBPROCESS")):
            code, result = self.invoke(["--sample", "python",
                                        "--run-synthetic-probes"])
        self.assertEqual(code, 0)
        self.assertFalse(result["disk_written"])
        self.assertEqual(result["failed_probe_ids"], [])

    def test_unknown_and_extra_args_blocked(self):
        for args in (["--sample", "unapproved"], ["--file", "D:/private"],
                     ["--release"], ["--sample", "git", "--upload"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.invoke(args)


if __name__ == "__main__":
    unittest.main()
