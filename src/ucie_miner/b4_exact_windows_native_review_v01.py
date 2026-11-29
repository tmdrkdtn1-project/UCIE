"""UCIE B4 Windows exact native companion to the existing Linux B4 receipt.

Run ONLY on a labeled, throwaway Windows GitHub Actions runner. No owner host,
customer directory, source collection, upload, persistent journal or release.
Git for Windows patch is intentionally distinct from Linux upstream Git.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import sys
from tempfile import TemporaryDirectory

from .b4_documented_revision_boundary_trial_v01 import (
    GIT, PY, _linked_cases, _python_trials,
)
from .b4_full_source_revision_proof_v01 import PINNED_MATERIAL
from .b4_exact_native_version_trial_v01 import (
    NativeVersionError, PYTHON_EXACT, _git_call, _isolated_env,
    _native_git_probes,
)

SCHEMA = "UCIE_V2_B4_WINDOWS_EXACT_NATIVE_COMPANION_V01"
WINDOWS_GIT_VERSION = "2.56.1.windows.1"
WINDOWS_GIT_VERSION_OUTPUT = "git version 2.56.1.windows.1"
GITHUB_CI_OPT_IN_ENV = "UCIE_B4_WINDOWS_EXACT_CI_ONLY"
EXPECTED_CI_OWNER = "tmdrkdtn1-project/UCIE"
PR_LINUX_NATIVE_EVIDENCE_SHA256 = (
    "96b899bb15389142eeb6484edf517dcb9784c57dc9375863f0c3b6dcc9b29b49"
)
PYTHON_PROBES = (
    "PY_SCOPED_RECIPE_SORTED_TUPLE_NO_LIVE_ITERATOR",
    "PY_CONTROLLED_CROSS_THREAD_CLOSE_ENDS_ITERATION",
    "PY_FIRST_PARTY_BUDGET_REMAINS_BOUNDED",
)
GIT_PROBES = (
    "NATIVE_GIT_2561_PORCELAIN_V1_Z_RENAME_AND_UNTRACKED",
    "NATIVE_GIT_2561_REAL_RENAME_TRUNCATION_REJECTED",
    "NATIVE_GIT_2561_NO_FILENAMES_RETURNED",
)


def _hash_receipt(payload: dict) -> str:
    return sha256(json.dumps(
        payload, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")).hexdigest()


def _pin_parent() -> tuple[tuple[dict, dict], dict]:
    cases, original_book = _linked_cases()
    if (len(cases) != 2 or original_book.get("export_allowed") is not False
            or {c.get("source_id") for c in cases} != {PY, GIT}):
        raise NativeVersionError("B1_B4_SOURCE_BOUNDARY_DRIFT")
    for case in cases:
        pin = PINNED_MATERIAL[case["source_id"]]
        if (case.get("old_tag") != pin["old"]["tag"]
                or case.get("new_tag") != pin["new"]["tag"]
                or case.get("baseline_source_sha256") != pin["old"]["sha256"]
                or case.get("new_source_git_blob_sha1_provider_observed") !=
                    pin["new"]["git_blob_sha1"]
                or case.get("chapter_candidate", {}).get("version_change_approved")
                    is not False):
            raise NativeVersionError("PINNED_SOURCE_OR_B4_REVIEW_CONTRACT_DRIFT")
    return cases, original_book


def _ci_host_authorized() -> bool:
    """Defense in depth, not independent authorization or identity proof."""
    return (os.environ.get(GITHUB_CI_OPT_IN_ENV) == "1"
            and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_OS") == "Windows"
            and os.environ.get("GITHUB_REPOSITORY") == EXPECTED_CI_OWNER
            and os.environ.get("GITHUB_EVENT_NAME") == "pull_request")


def _native_windows_environment(root: Path) -> dict[str, str]:
    home, template = root / "home", root / "template"
    home.mkdir()
    template.mkdir()
    env = _isolated_env(home, template)
    # Win32 native executable launch needs Windows subsystem directories.
    # No user profile, Git credentials, custom config or caller paths copied.
    for name in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT"):
        if os.environ.get(name):
            env[name] = os.environ[name]
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def review_windows_native(*, run_native: bool = False) -> dict:
    if type(run_native) is not bool:
        raise NativeVersionError("EXPLICIT_NATIVE_OPT_IN_BOOLEAN_REQUIRED")
    cases, original_book = _pin_parent()
    python_version = ".".join(map(str, sys.version_info[:3]))
    state = "WINDOWS_EXACT_NATIVE_NOT_RUN_HOLD"
    observed_git = None
    version_match = False
    probes: list[dict] = []
    failures: list[str] = []
    ci_allowed = _ci_host_authorized()
    python_match = (
        sys.implementation.name == "cpython"
        and tuple(sys.version_info[:3]) == PYTHON_EXACT
        and sys.version_info.releaselevel == "final"
        and platform.system() == "Windows"
    )
    if run_native:
        if not ci_allowed:
            state = "WINDOWS_NON_CI_OR_OWNER_HOST_EXECUTION_DENIED_HOLD"
        elif not python_match:
            state = "WINDOWS_EXACT_PYTHON_VERSION_OR_OS_MISMATCH_HOLD"
        else:
            try:
                with TemporaryDirectory(prefix="UCIE_B4_WIN_EXACT_") as temp:
                    scratch = Path(temp)
                    env = _native_windows_environment(scratch)
                    git = shutil.which("git")
                    if not git:
                        state = "WINDOWS_GIT_BINARY_MISSING_HOLD"
                    else:
                        executable = str(Path(git).resolve())
                        try:
                            observed_git = _git_call(
                                executable, ("--version",), cwd=scratch,
                                environment=env).decode("ascii").strip()[:80]
                        except (NativeVersionError, UnicodeError):
                            state = "WINDOWS_GIT_VERSION_QUERY_FAILED_HOLD"
                        else:
                            if observed_git != WINDOWS_GIT_VERSION_OUTPUT:
                                state = "WINDOWS_GIT_EXACT_PATCH_MISMATCH_HOLD"
                            else:
                                version_match = True
                                try:
                                    py = _python_trials()
                                    gi = _native_git_probes(
                                        executable, scratch, env)
                                    if (len(py) != 3 or len(gi) != 3
                                            or tuple(p.get("probe_id") for p in py)
                                            != PYTHON_PROBES
                                            or tuple(p.get("probe_id") for p in gi)
                                            != GIT_PROBES):
                                        raise NativeVersionError(
                                            "FIXED_PROBE_CONTRACT_DRIFT")
                                    probes = [
                                        {"probe_id": p["probe_id"],
                                         "passed": p["status"] == "PASS"}
                                        for p in py
                                    ] + [
                                        {"probe_id": p["probe_id"],
                                         "passed": p["passed"] is True}
                                        for p in gi
                                    ]
                                    failures = sorted(
                                        p["probe_id"] for p in probes
                                        if p["passed"] is not True)
                                    state = (
                                        "WINDOWS_EXACT_NATIVE_FIRST_PARTY_PASS_REVIEW_HOLD"
                                        if not failures else
                                        "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD"
                                    )
                                except (OSError, ValueError, RuntimeError,
                                        KeyError, TypeError):
                                    failures = ["WINDOWS_NATIVE_DISPOSABLE_TRIAL_FAILED"]
                                    state = "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD"
            except (OSError, ValueError):
                failures = ["WINDOWS_NATIVE_SANDBOX_INITIALIZATION_FAILED"]
                state = "WINDOWS_EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD"

    body = {
        "schema": SCHEMA,
        "status": state,
        "source_ids": [c["source_id"] for c in cases],
        "case_ids": [c["case_id"] for c in cases],
        "capsule_ids": [c["capsule_id"] for c in cases],
        "parent_b4_sha256": original_book["content_sha256"],
        "known_linux_exact_trial_receipt_sha256":
            PR_LINUX_NATIVE_EVIDENCE_SHA256,
        "linux_trial_not_reexecuted": True,
        "windows_expected_python": "3.15.2",
        "windows_observed_python": python_version,
        "windows_exact_python_confirmed": python_match,
        "windows_expected_git_for_windows": WINDOWS_GIT_VERSION,
        "windows_observed_git_for_windows": observed_git,
        "windows_exact_git_for_windows_confirmed": version_match,
        "windows_ci_execution_guard_present": ci_allowed,
        "native_opt_in": run_native,
        "executed_probe_ids": [p["probe_id"] for p in probes],
        "native_probe_count": len(probes),
        "native_passed_count": sum(p["passed"] is True for p in probes),
        "native_failed_probe_ids": failures,
        "real_runner_scope": "GITHUB_WINDOWS_2025_DISPOSABLE_FIRST_PARTY_ONLY",
        "linux_windows_git_binary_bitwise_identical": False,
        "cross_os_all_versions_compatible": False,
        "official_binary_signature_independently_verified": False,
        "independent_qa_verified": False,
        "original_skillbook_modified": False,
        "version_change_automatically_approved": False,
        "human_approved": False,
        "rights_approved": False,
        "b5_human_participants_observed": 0,
        "commercial_release_approved": False,
        "owner_windows_host_attested": False,
        "customer_data_used": False,
        "operating_db_written": False,
        "persistent_journal_written": False,
        "upstream_code_executed": False,
        "external_network_in_fixture": False,
        "other_project_access": False,
    }
    return {**body, "receipt_sha256": _hash_receipt(body)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-native", action="store_true",
                        help="Only exact versioned ephemeral Windows CI")
    args = parser.parse_args(argv)
    try:
        report = review_windows_native(run_native=args.run_native)
    except (NativeVersionError, ValueError, KeyError, TypeError):
        print(json.dumps({"schema": SCHEMA, "status": "FAIL_CLOSED_HOLD",
                          "commercial_release_approved": False}))
        return 2
    print(json.dumps(report, sort_keys=True, ensure_ascii=True))
    return 0 if (
        not args.run_native or
        report["status"] == "WINDOWS_EXACT_NATIVE_FIRST_PARTY_PASS_REVIEW_HOLD"
    ) else 2


if __name__ == "__main__":
    raise SystemExit(main())
