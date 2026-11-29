"""Windows exact Git/CPython B4 native review: inert and fail-closed tests.

These tests never invoke an installed Git or scan user directories. The
only real runner binary trial is the separately labeled Windows workflow.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b4_exact_windows_native_review_v01 as win
from ucie_miner.b4_exact_native_version_trial_v01 import NativeVersionError


class _ExactVersion(tuple):
    releaselevel = "final"


def fake_python():
    return SimpleNamespace(
        version_info=_ExactVersion((3, 15, 2)),
        implementation=SimpleNamespace(name="cpython"),
    )


CI_ENV = {
    "UCIE_B4_WINDOWS_EXACT_CI_ONLY": "1",
    "GITHUB_ACTIONS": "true",
    "RUNNER_OS": "Windows",
    "GITHUB_REPOSITORY": "tmdrkdtn1-project/UCIE",
    "GITHUB_EVENT_NAME": "pull_request",
}

PY_OK = [{"probe_id": p, "status": "PASS"} for p in win.PYTHON_PROBES]
GIT_OK = [{"probe_id": p, "passed": True} for p in win.GIT_PROBES]


class WindowsB4ExactNativeTests(TestCase):
    def _fake_native(self, *, python=None, git=None):
        return (
            patch.object(win, "sys", fake_python()),
            patch.object(win.platform, "system", return_value="Windows"),
            patch.object(win.shutil, "which", return_value="C:/Program Files/Git/cmd/git.exe"),
            patch.object(win, "_git_call", return_value=(
                b"git version 2.56.1.windows.1\n" if git is None else git)),
            patch.object(win, "_python_trials",
                         return_value=PY_OK if python is None else python),
            patch.object(win, "_native_git_probes", return_value=GIT_OK),
        )

    def test_preview_is_inert_and_contains_history_link_only(self):
        with patch.object(win, "_git_call",
                          side_effect=AssertionError("GIT_SHOULD_NOT_RUN")), \
             patch.object(win, "_python_trials",
                          side_effect=AssertionError("PY_SHOULD_NOT_RUN")):
            out = win.review_windows_native()
        self.assertEqual(out["status"], "WINDOWS_EXACT_NATIVE_NOT_RUN_HOLD")
        self.assertEqual(out["native_probe_count"], 0)
        self.assertFalse(out["native_opt_in"])
        self.assertTrue(out["linux_trial_not_reexecuted"])
        self.assertEqual(out["known_linux_exact_trial_receipt_sha256"],
                         win.PR_LINUX_NATIVE_EVIDENCE_SHA256)

    def test_executing_on_owner_or_non_ci_host_refused_before_any_probe(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}, clear=False), \
             patch.object(win, "_git_call",
                          side_effect=AssertionError("NO_GIT")):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_NON_CI_OR_OWNER_HOST_EXECUTION_DENIED_HOLD")
        self.assertFalse(out["owner_windows_host_attested"])
        self.assertEqual(out["native_probe_count"], 0)

    def test_exact_ci_fields_required_no_forged_non_ucie_scope(self):
        for field, wrong in (
            ("GITHUB_REPOSITORY", "other-project/repo"),
            ("RUNNER_OS", "Linux"),
            ("GITHUB_EVENT_NAME", "push"),
            ("UCIE_B4_WINDOWS_EXACT_CI_ONLY", "0"),
        ):
            env = {**CI_ENV, field: wrong}
            with self.subTest(field=field), patch.dict(
                os.environ, env, clear=True
            ), patch.object(
                win, "_git_call", side_effect=AssertionError("NO_GIT")
            ):
                out = win.review_windows_native(run_native=True)
                self.assertEqual(out["status"],
                                 "WINDOWS_NON_CI_OR_OWNER_HOST_EXECUTION_DENIED_HOLD")

    def test_ci_python_wrong_patch_fails_before_git(self):
        with patch.dict(os.environ, CI_ENV, clear=True), \
             patch.object(win.platform, "system", return_value="Windows"), \
             patch.object(win, "PYTHON_EXACT", (3, 15, 1)), \
             patch.object(win, "sys", fake_python()), \
             patch.object(win, "_git_call",
                          side_effect=AssertionError("NO_GIT")):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_EXACT_PYTHON_VERSION_OR_OS_MISMATCH_HOLD")

    def test_wrong_windows_git_patch_fails_closed_no_trials(self):
        m = self._fake_native(git=b"git version 2.56.1.windows.2\n")
        with patch.dict(os.environ, CI_ENV, clear=True), \
             m[0], m[1], m[2], m[3], \
             patch.object(win, "_python_trials",
                          side_effect=AssertionError("NO_TRIAL")):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"], "WINDOWS_GIT_EXACT_PATCH_MISMATCH_HOLD")
        self.assertFalse(out["windows_exact_git_for_windows_confirmed"])
        self.assertEqual(out["native_probe_count"], 0)

    def test_missing_git_binary_holds_without_probe(self):
        with patch.dict(os.environ, CI_ENV, clear=True), \
             patch.object(win, "sys", fake_python()), \
             patch.object(win.platform, "system", return_value="Windows"), \
             patch.object(win.shutil, "which", return_value=None), \
             patch.object(win, "_python_trials",
                          side_effect=AssertionError("NO_TRIAL")):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"], "WINDOWS_GIT_BINARY_MISSING_HOLD")

    def test_exact_mocked_pair_still_only_review_not_release(self):
        m = self._fake_native()
        with patch.dict(os.environ, CI_ENV, clear=True), \
             m[0], m[1], m[2], m[3], m[4], m[5]:
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_EXACT_NATIVE_FIRST_PARTY_PASS_REVIEW_HOLD")
        self.assertEqual(out["native_probe_count"], 6)
        self.assertEqual(out["native_passed_count"], 6)
        self.assertEqual(out["native_failed_probe_ids"], [])
        self.assertTrue(out["windows_exact_python_confirmed"])
        self.assertTrue(out["windows_exact_git_for_windows_confirmed"])
        self.assertFalse(out["human_approved"])
        self.assertFalse(out["commercial_release_approved"])
        self.assertFalse(out["linux_windows_git_binary_bitwise_identical"])

    def test_failed_python_probe_keeps_negative_ids(self):
        py = [
            {"probe_id": win.PYTHON_PROBES[0], "status": "PASS"},
            {"probe_id": win.PYTHON_PROBES[1], "status": "FAIL"},
            {"probe_id": win.PYTHON_PROBES[2], "status": "PASS"},
        ]
        m = self._fake_native(python=py)
        with patch.dict(os.environ, CI_ENV, clear=True), \
             m[0], m[1], m[2], m[3], m[4], m[5]:
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
        self.assertEqual(out["native_failed_probe_ids"],
                         [win.PYTHON_PROBES[1]])
        self.assertFalse(out["original_skillbook_modified"])

    def test_wrong_probe_contract_never_succeeds(self):
        m = self._fake_native()
        with patch.dict(os.environ, CI_ENV, clear=True), \
             m[0], m[1], m[2], m[3], m[4], \
             patch.object(win, "_native_git_probes",
                          return_value=[{"probe_id": "UNLISTED", "passed": True}]):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
        self.assertEqual(out["native_failed_probe_ids"],
                         ["WINDOWS_NATIVE_DISPOSABLE_TRIAL_FAILED"])

    def test_sensitive_exception_content_not_returned(self):
        m = self._fake_native()
        with patch.dict(os.environ, CI_ENV, clear=True), \
             m[0], m[1], m[2], m[3], \
             patch.object(win, "_python_trials",
                          side_effect=NativeVersionError("PRIVATE_PATH_SENTINEL")):
            out = win.review_windows_native(run_native=True)
        self.assertEqual(out["status"],
                         "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
        self.assertNotIn("PRIVATE_PATH_SENTINEL", str(out))

    def test_native_win_env_isolated_from_git_author_credentials(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix="UCIE_FIRST_PARTY_WIN_ENV_") as root:
            environment = win._native_windows_environment(Path(root))
        self.assertEqual(environment["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(environment["GIT_TERMINAL_PROMPT"], "0")
        self.assertNotIn("GIT_ASKPASS", environment)
        self.assertNotIn("GH_TOKEN", environment)
        self.assertNotIn("GITHUB_TOKEN", environment)
        self.assertNotIn("USERPROFILE", environment)

    def test_wrong_opt_in_types_fail_closed(self):
        for value in (None, "true", 0, 1, {}, []):
            with self.subTest(value=value), self.assertRaises(NativeVersionError):
                win.review_windows_native(run_native=value)

    def test_default_cli_is_read_only_json_and_unsafe_params_rejected(self):
        output = StringIO()
        with redirect_stdout(output), patch.object(
            win, "_git_call", side_effect=AssertionError("NO_GIT")
        ):
            rc = win.main([])
        self.assertEqual(rc, 0)
        out = json.loads(output.getvalue())
        self.assertEqual(out["status"], "WINDOWS_EXACT_NATIVE_NOT_RUN_HOLD")
        self.assertFalse(out["original_skillbook_modified"])
        for argv in (["--directory", "D:/UCIE"],
                     ["--git-version", "2.56.1"],
                     ["--approve"], ["--repo", "other"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                win.main(argv)

    def test_original_capsules_are_pinned_and_statuses_separated(self):
        out = win.review_windows_native()
        self.assertEqual(out["source_ids"],
                         ["doc:python/cpython", "doc:git/git"])
        self.assertEqual(len(out["parent_b4_sha256"]), 64)
        self.assertEqual(len(out["receipt_sha256"]), 64)
        for flag in (
            "cross_os_all_versions_compatible",
            "official_binary_signature_independently_verified",
            "independent_qa_verified", "original_skillbook_modified",
            "version_change_automatically_approved", "human_approved",
            "rights_approved", "commercial_release_approved",
            "owner_windows_host_attested", "customer_data_used",
            "operating_db_written", "persistent_journal_written",
            "upstream_code_executed", "external_network_in_fixture",
            "other_project_access",
        ):
            self.assertFalse(out[flag], flag)


if __name__ == "__main__":
    import unittest
    unittest.main()
