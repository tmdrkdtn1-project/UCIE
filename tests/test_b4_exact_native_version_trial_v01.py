"""UCIE B4 exact native runner gate tests; no vendor binary executed here."""
from __future__ import annotations

import json
from io import StringIO
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b4_exact_native_version_trial_v01 as mod


class _Version(tuple):
    releaselevel = "final"


def fixture_native_sys():
    return SimpleNamespace(
        version_info=_Version((3, 15, 2)),
        implementation=SimpleNamespace(name="cpython"),
    )


class B4ExactNativeVersionGateTests(TestCase):
    def test_preview_does_not_launch_binaries_or_run_probes(self):
        with patch.object(mod, "_git_call",
                          side_effect=AssertionError("NO_GIT_COMMAND")), \
             patch.object(mod, "_python_trials",
                          side_effect=AssertionError("NO_SCANDIR_RUN")):
            result = mod.review_exact_native_versions()
        self.assertEqual(result["status"], "NATIVE_EXACT_VERSION_TRIAL_NOT_RUN_HOLD")
        self.assertEqual(result["native_probe_count"], 0)
        self.assertFalse(result["native_opt_in"])
        self.assertFalse(result["customer_release_approved"])

    def test_requires_real_python_patch_and_linux_before_git_lookup(self):
        with patch.object(mod, "platform") as host, \
             patch.object(mod, "_git_call",
                          side_effect=AssertionError("NO_GIT_COMMAND")):
            host.system.return_value = "Windows"
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "NATIVE_RUNNER_PYTHON_VERSION_OR_OS_MISMATCH_HOLD")
        self.assertFalse(result["actual_installed_binary_versions_matched"])
        self.assertEqual(result["native_probe_count"], 0)

    def test_false_exact_python_version_never_runs_git(self):
        with patch.object(mod, "PYTHON_EXACT", (9, 9, 9)), \
             patch.object(mod, "_git_call",
                          side_effect=AssertionError("NO_GIT_COMMAND")):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "NATIVE_RUNNER_PYTHON_VERSION_OR_OS_MISMATCH_HOLD")

    def test_git_missing_binary_does_not_run_any_fixture(self):
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value=None), \
             patch.object(mod, "_python_trials",
                          side_effect=AssertionError("SHOULD_NOT_RUN")):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"], "NATIVE_GIT_BINARY_NOT_PRESENT_HOLD")

    def test_git_wrong_patch_is_not_reported_as_pass(self):
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value="/usr/bin/git"), \
             patch.object(mod, "_git_call", return_value=b"git version 2.56.0\n"), \
             patch.object(mod, "_python_trials",
                          side_effect=AssertionError("SHOULD_NOT_RUN")):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "NATIVE_GIT_EXACT_VERSION_MISMATCH_HOLD")
        self.assertFalse(result["git_version_confirmed_at_execution"])
        self.assertEqual(result["native_probe_count"], 0)

    def test_git_version_probe_failure_never_approves(self):
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value="/usr/bin/git"), \
             patch.object(mod, "_git_call",
                          side_effect=mod.NativeVersionError("FAIL")):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "NATIVE_GIT_VERSION_QUERY_FAILED_HOLD")

    def test_exact_pair_fake_probes_still_only_reviewer_candidate(self):
        py_probes = [
            {"probe_id": "PY_BOUNDARY_A", "status": "PASS"},
            {"probe_id": "PY_BOUNDARY_B", "status": "PASS"},
            {"probe_id": "PY_BOUNDARY_C", "status": "PASS"},
        ]
        git_probes = [
            {"probe_id": "GIT_NATIVE_A", "passed": True},
            {"probe_id": "GIT_NATIVE_B", "passed": True},
            {"probe_id": "GIT_NATIVE_C", "passed": True},
        ]
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value="/usr/bin/git"), \
             patch.object(mod, "_git_call",
                          return_value=b"git version 2.56.1\n"), \
             patch.object(mod, "_python_trials", return_value=py_probes), \
             patch.object(mod, "_native_git_probes", return_value=git_probes):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "EXACT_NATIVE_FIRST_PARTY_TRIAL_PASS_REVIEW_HOLD")
        self.assertEqual(result["native_probe_count"], 6)
        self.assertEqual(result["native_passed_count"], 6)
        self.assertEqual(result["native_failed_probe_ids"], [])
        self.assertFalse(result["independent_qa_verified"])
        self.assertFalse(result["customer_release_approved"])
        self.assertFalse(result["official_vendor_binary_provenance_independently_verified"])

    def test_failing_native_probe_is_preserved_and_blocks_release(self):
        py_probes = [
            {"probe_id": "PY_ONE", "status": "PASS"},
            {"probe_id": "PY_TWO", "status": "FAIL"},
            {"probe_id": "PY_THREE", "status": "PASS"},
        ]
        git_probes = [
            {"probe_id": "GIT_ONE", "passed": True},
            {"probe_id": "GIT_TWO", "passed": False},
            {"probe_id": "GIT_THREE", "passed": True},
        ]
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value="/usr/bin/git"), \
             patch.object(mod, "_git_call",
                          return_value=b"git version 2.56.1\n"), \
             patch.object(mod, "_python_trials", return_value=py_probes), \
             patch.object(mod, "_native_git_probes", return_value=git_probes):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
        self.assertEqual(result["native_failed_probe_ids"],
                         ["GIT_TWO", "PY_TWO"])
        self.assertFalse(result["human_approved"])

    def test_native_probe_exception_does_not_expose_paths(self):
        with patch.object(mod, "sys", fixture_native_sys()), \
             patch.object(mod.platform, "system", return_value="Linux"), \
             patch.object(mod.shutil, "which", return_value="/usr/bin/git"), \
             patch.object(mod, "_git_call",
                          return_value=b"git version 2.56.1\n"), \
             patch.object(mod, "_python_trials",
                          side_effect=RuntimeError("PRIVATE_TEST_SENTINEL")):
            result = mod.review_exact_native_versions(run_native=True)
        self.assertEqual(result["status"],
                         "EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
        self.assertNotIn("PRIVATE_TEST_SENTINEL", str(result))

    def test_invalid_opt_in_types_are_rejected(self):
        for value in (None, 0, 1, "true", {}, []):
            with self.subTest(value=value):
                with self.assertRaises(mod.NativeVersionError):
                    mod.review_exact_native_versions(run_native=value)

    def test_default_cli_is_inert_and_json_only(self):
        output = StringIO()
        with redirect_stdout(output), patch.object(
            mod, "_git_call", side_effect=AssertionError("GIT DISALLOWED")
        ):
            code = mod.main([])
        self.assertEqual(code, 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data["native_probe_count"], 0)
        self.assertFalse(data["source_document_code_executed"])

    def test_unsafe_arguments_are_not_accepted(self):
        for argv in (["--path", "/home/user"],
                     ["--version-override", "3.15.2"],
                     ["--url", "https://example.invalid"],
                     ["--approve"]):
            with self.subTest(args=argv), self.assertRaises(SystemExit):
                mod.main(argv)

    def test_no_cross_project_boundary_or_automatic_changes(self):
        output = mod.review_exact_native_versions()
        self.assertEqual(output["source_case_ids"],
                         ["UCIE-SKILLBOOK-PY-SCANDIR-001",
                          "UCIE-SKILLBOOK-GIT-PORCELAIN-002"])
        self.assertEqual(len(output["receipt_sha256"]), 64)
        for key in (
            "source_tag_signature_independently_verified",
            "full_upstream_regression_suite_executed",
            "rights_approved", "human_approved",
            "skillbook_auto_revised", "customer_release_approved",
            "source_document_code_executed", "unrelated_git_repository_read",
            "customer_directory_scanned", "owner_host_modified",
            "persistent_journal_written", "other_project_access",
        ):
            self.assertFalse(output[key], key)


if __name__ == "__main__":
    import unittest
    unittest.main()
