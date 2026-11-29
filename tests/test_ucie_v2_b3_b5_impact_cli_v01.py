"""Offline CLI for source-impact planning never claims external changes or release."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
import unittest
from unittest.mock import patch

from scripts.ucie_v2_b3_b5_impact_preview_v01 import (
    MAX_STDIN_BYTES, main,
)
from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis


class B3B5ImpactCLITests(unittest.TestCase):
    @staticmethod
    def run_cli(args, raw: bytes | None = None):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args, stdin=BytesIO(raw or b""))
        data = json.loads(stdout.getvalue() if code == 0 else stderr.getvalue())
        return code, data, stdout.getvalue(), stderr.getvalue()

    def test_default_baseline_is_all_unknown(self):
        code, data, _, err = self.run_cli([])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(data["input_kind"], "NO_SOURCE_OBSERVATION")
        self.assertEqual(data["review"]["unknown_unreported_count"], 2)
        self.assertEqual(data["review"]["affected_case_count"], 0)
        self.assertFalse(data["customer_release_approved"])

    def test_python_synthetic_tag_change_only_one_case(self):
        code, data, _, _ = self.run_cli(["--synthetic", "python-tag"])
        self.assertEqual(code, 0)
        self.assertEqual(data["input_kind"],
                         "UCIE_AUTHORED_SYNTHETIC_NOT_REAL_UPSTREAM")
        self.assertEqual(data["review"]["affected_case_ids"],
                         ["UCIE-SKILLBOOK-PY-SCANDIR-001"])
        self.assertEqual(data["review"]["retests_executed"], 0)
        self.assertEqual(data["review"]["upstream_updates_fetched"], 0)

    def test_git_and_both_synthetic_are_not_authenticated(self):
        for scenario, expected in (("git-digest", 1), ("both-digest", 2)):
            with self.subTest(scenario=scenario):
                code, data, _, _ = self.run_cli(["--synthetic", scenario])
                self.assertEqual(code, 0)
                self.assertEqual(data["review"]["affected_case_count"], expected)
                self.assertFalse(data["review"]["revision_claims_authenticated"])
                self.assertEqual(data["review"]["network_requests"], 0)

    def test_stdin_bounded_real_parent_unchanged_never_proves_upstream(self):
        source = build_transfer_hypothesis()["parent_source_refs"][0]
        value = [{
            "source_id": source["source_id"],
            "expected_sha256": source["sha256"],
            "observed_sha256": source["sha256"],
            "observed_tag": source["tag"],
            "independently_verified": False,
        }]
        code, data, _, _ = self.run_cli(
            ["--stdin"], json.dumps(value).encode("utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(data["input_kind"], "UNATTESTED_STDIN_DECLARATION")
        self.assertEqual(data["review"]["declared_no_change_count"], 1)
        self.assertEqual(data["review"]["unknown_unreported_count"], 1)

    def test_duplicate_keys_nonfinite_and_untrusted_input_blocked(self):
        examples = (
            b'[{"source_id":"a","source_id":"b"}]',
            b'NaN',
            b'["../secret", Infinity]',
            b'{"kind":"write"}',
            b'[]' + b' ' * MAX_STDIN_BYTES,
            b'\xff',
            b'',
        )
        for raw in examples:
            with self.subTest(raw=raw[:40]):
                code, data, out, err = self.run_cli(["--stdin"], raw)
                if raw == b'[]' + b' ' * MAX_STDIN_BYTES:
                    self.assertEqual(code, 2)
                elif raw == b'':
                    self.assertEqual(code, 2)
                else:
                    self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(data["status"], "FAIL_CLOSED")
                self.assertNotIn("secret", err)
                self.assertFalse(data["owner_approved"])

    def test_self_asserted_verification_is_rejected(self):
        source = build_transfer_hypothesis()["parent_source_refs"][0]
        value = [{
            "source_id": source["source_id"],
            "expected_sha256": source["sha256"],
            "observed_sha256": source["sha256"],
            "observed_tag": source["tag"],
            "independently_verified": True,
        }]
        code, data, _, _ = self.run_cli(["--stdin"], json.dumps(value).encode())
        self.assertEqual(code, 2)
        self.assertEqual(data["status"], "FAIL_CLOSED")

    def test_synthetic_data_does_not_enter_repository_or_network(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network forbidden")):
            code, data, _, _ = self.run_cli(["--synthetic", "both-digest"])
        self.assertEqual(code, 0)
        self.assertFalse(data["review"]["source_execution"])
        self.assertFalse(data["review"]["export_allowed"])
        self.assertEqual(data["review"]["operating_database_writes"], 0)


if __name__ == "__main__":
    unittest.main()
