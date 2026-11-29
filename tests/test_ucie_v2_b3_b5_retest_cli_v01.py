"""UCIE B3-B5 read-only CLI input limits, opt-in and synthetic safety."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import unittest
from unittest.mock import patch

from scripts.ucie_v2_b3_b5_retest_cycle_v01 import (
    MAX_STDIN_BYTES, main,
)
from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis


class B3B5RetestCLITests(unittest.TestCase):
    def invoke(self, args, raw=b""):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result_code = main(args, stdin=BytesIO(raw))
        encoded = out.getvalue() if out.getvalue() else err.getvalue()
        return result_code, json.loads(encoded), out.getvalue(), err.getvalue()

    def test_no_args_never_runs_synthetic_first_party_probes(self):
        with patch("ucie_miner.b3_b5_first_party_retest_cycle_v01."
                   "evaluate_skillbook_scandir",
                   side_effect=AssertionError("unexpected opt-in")):
            rc, result, _, _ = self.invoke([])
        self.assertEqual(rc, 0)
        self.assertEqual(result["input_basis"], "NO_SOURCE_OBSERVATION")
        self.assertFalse(result["review"]["probe_execution"])
        self.assertEqual(result["review"]["affected_case_ids"], [])

    def test_fictional_python_tag_preview_does_not_execute(self):
        rc, result, _, _ = self.invoke(["--synthetic", "python-tag"])
        self.assertEqual(rc, 0)
        self.assertEqual(result["input_basis"],
                         "UCIE_AUTHORED_FICTIONAL_NOT_REAL_UPSTREAM")
        self.assertFalse(result["review"]["probe_execution"])
        self.assertEqual(result["review"]["status"],
                         "AFFECTED_CASES_RETEST_NOT_RUN_HOLD")

    def test_explicit_fictional_git_opt_in_executes_only_existing_recipe(self):
        rc, result, _, _ = self.invoke([
            "--synthetic", "git-digest", "--run-synthetic-probes"])
        self.assertEqual(rc, 0)
        self.assertTrue(result["review"]["probe_execution"])
        self.assertEqual(result["review"]["probe_count"], 9)
        self.assertEqual(result["review"]["failed_probes"], 0)
        self.assertEqual(result["review"]["source_revision_authentication"],
                         "NOT_PERFORMED")
        self.assertFalse(result["review"]["customer_release_approved"])

    def test_synthetic_both_does_not_claim_upstream_update(self):
        rc, result, _, _ = self.invoke([
            "--synthetic", "both-digest", "--run-synthetic-probes"])
        self.assertEqual(rc, 0)
        self.assertEqual(result["review"]["probe_count"], 18)
        self.assertEqual(result["review"]["missing_reports_remain_unknown"], 0)
        self.assertFalse(result["review"]["new_source_added"])
        self.assertEqual(result["input_basis"],
                         "UCIE_AUTHORED_FICTIONAL_NOT_REAL_UPSTREAM")

    def test_exact_pinned_stdin_declaration_does_not_authenticate(self):
        parent = build_transfer_hypothesis()["parent_source_refs"][0]
        report = [{
            "source_id": parent["source_id"],
            "expected_sha256": parent["sha256"],
            "observed_sha256": parent["sha256"],
            "observed_tag": parent["tag"],
            "independently_verified": False,
        }]
        rc, result, _, _ = self.invoke(
            ["--stdin"], json.dumps(report).encode())
        self.assertEqual(rc, 0)
        self.assertEqual(result["input_basis"],
                         "UNAUTHENTICATED_STDIN_DECLARATION")
        self.assertEqual(result["review"]["status"],
                         "NO_DECLARED_CHANGE_RETEST_NOT_RUN")

    def test_fake_claimed_independent_verification_rejected_no_echo(self):
        parent = build_transfer_hypothesis()["parent_source_refs"][0]
        report = [{
            "source_id": parent["source_id"],
            "expected_sha256": parent["sha256"],
            "observed_sha256": "a" * 64,
            "observed_tag": "UCIE_SIM",
            "independently_verified": True,
        }]
        rc, result, out, err = self.invoke(
            ["--stdin", "--run-synthetic-probes"],
            json.dumps(report).encode())
        self.assertEqual(rc, 2)
        self.assertEqual(result["status"],
                         "FAIL_CLOSED_INVALID_OR_UNTRUSTED_INPUT")
        self.assertEqual(out, "")
        self.assertNotIn("UCIE_SIM", err)

    def test_bad_injected_and_over_budget_requests_fail_closed(self):
        bad_inputs = (
            b'',
            b'[{"source_id":"a","source_id":"b"}]',
            b'NaN',
            b'{"inject":"PRIVATE_TEXT"}',
            b'\xff',
            b'[]' + b' ' * MAX_STDIN_BYTES,
            b'{"nested":[Infinity]}',
        )
        for bad in bad_inputs:
            with self.subTest(sample=bad[:30]):
                rc, result, out, err = self.invoke(["--stdin"], bad)
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertEqual(result["status"],
                                 "FAIL_CLOSED_INVALID_OR_UNTRUSTED_INPUT")
                self.assertNotIn("PRIVATE_TEXT", err)

    def test_negative_regression_returns_nonzero_and_preserves_receipt(self):
        from ucie_miner import b3_b5_first_party_retest_cycle_v01 as mod
        original = mod.demonstrate_in_memory_consumer

        def fail():
            raise RuntimeError("SECRET_PATH_NOT_VISIBLE")

        with patch.object(mod, "demonstrate_in_memory_consumer",
                          side_effect=fail):
            rc, result, out, _ = self.invoke([
                "--synthetic", "git-digest", "--run-synthetic-probes"])
        self.assertEqual(rc, 2)
        self.assertEqual(result["review"]["status"],
                         "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD")
        self.assertTrue(result["review"]["negative_result_evidence_in_receipt"])
        self.assertNotIn("SECRET_PATH", out)
        self.assertEqual(result["review"]["failed_probes"], 1)

    def test_no_runtime_network_or_external_git_process(self):
        with patch("subprocess.run",
                   side_effect=AssertionError("external subprocess forbidden")), \
             patch("urllib.request.urlopen",
                   side_effect=AssertionError("network forbidden")):
            rc, result, _, _ = self.invoke([
                "--synthetic", "git-digest", "--run-synthetic-probes"])
        self.assertEqual(rc, 0)
        self.assertEqual(result["review"]["network_requests"], 0)
        self.assertEqual(result["review"]["operating_database_writes"], 0)


if __name__ == "__main__":
    unittest.main()
