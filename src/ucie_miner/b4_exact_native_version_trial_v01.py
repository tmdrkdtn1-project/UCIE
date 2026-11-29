"""UCIE B4 exact Python/Git native version review on disposable first-party data.

Manual opt-in only. Strict CPython 3.15.2 and Git 2.56.1 gates before any
behavioural trial. Runs only the installed Git executable with fixed local
commands inside TemporaryDirectory, never untrusted documents or Git hooks.
Neither native compatibility proof nor provider authenticity is a release.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .b4_documented_revision_boundary_trial_v01 import (
    GIT, PY, _linked_cases, _python_trials,
)
from .b4_full_source_revision_proof_v01 import PINNED_MATERIAL
from .skillbook_git_porcelain_recipe_v01 import (
    PorcelainSummaryError, summarize_porcelain_v1_z,
)

SCHEMA = "UCIE_V2_B4_EXACT_NATIVE_TWO_VERSION_BOUNDARY_TRIAL_V01"
PYTHON_EXACT = (3, 15, 2)
GIT_EXACT = "2.56.1"
GIT_EXACT_OUTPUT = "git version 2.56.1"
MAX_GIT_OUTPUT = 8192
FIXTURE_BYTES = b"UCIE authored disposable rename fixture for bounded native review\n"


class NativeVersionError(ValueError):
    """Real runner mismatch or native first-party fixture failure; HOLD."""


def _digest(value: dict) -> str:
    return sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")).hexdigest()


def _git_call(executable: str, args: tuple[str, ...], *,
              cwd: Path, environment: dict[str, str]) -> bytes:
    if (type(executable) is not str or not Path(executable).is_absolute()
            or type(args) is not tuple
            or not 1 <= len(args) <= 16
            or not all(type(a) is str and len(a) <= 160 for a in args)
            or not cwd.is_absolute()):
        raise NativeVersionError("UNSAFE_NATIVE_GIT_CALL")
    try:
        result = subprocess.run(
            [executable, *args], cwd=cwd, env=environment,
            capture_output=True, timeout=8, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise NativeVersionError("GIT_COMMAND_UNAVAILABLE_OR_TIMEOUT") from exc
    if (result.returncode != 0
            or len(result.stdout) > MAX_GIT_OUTPUT
            or len(result.stderr) > MAX_GIT_OUTPUT):
        raise NativeVersionError("GIT_FIXED_FIXTURE_COMMAND_FAILED")
    return result.stdout


def _isolated_env(home: Path, template: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_COUNT": "0",
        "GIT_TEMPLATE_DIR": str(template),
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "LC_ALL": "C",
    }


def _native_git_probes(executable: str, scratch: Path,
                       environment: dict[str, str]) -> list[dict]:
    repo = scratch / "isolated_repo"
    repo.mkdir()
    empty_hooks = scratch / "empty_hooks"
    empty_hooks.mkdir()
    _git_call(executable, ("init", "-q", "--initial-branch=main",
                           "--template=" + str(scratch / "template")), cwd=repo,
              environment=environment)
    original, renamed = repo / "before.txt", repo / "after.txt"
    original.write_bytes(FIXTURE_BYTES)
    _git_call(executable, ("add", "--", "before.txt"), cwd=repo,
              environment=environment)
    _git_call(executable, (
        "-c", "user.name=UCIE Review",
        "-c", "user.email=ucie-review@example.invalid",
        "-c", "core.hooksPath=" + str(empty_hooks),
        "-c", "commit.gpgsign=false",
        "commit", "--no-verify", "--no-gpg-sign", "-q", "-m", "fixture",
    ), cwd=repo, environment=environment)
    original.rename(renamed)
    _git_call(executable, ("add", "-A"), cwd=repo, environment=environment)
    # Create the untracked file AFTER staging the rename so actual Git
    # emits one R and one ?? record, never an accidentally staged A record.
    (repo / "untracked.txt").write_bytes(b"UCIE_DISPOSABLE_UNTRACKED\n")
    raw = _git_call(
        executable, ("-c", "status.renames=true", "status",
                     "--porcelain=v1", "-z", "--untracked-files=all"),
        cwd=repo, environment=environment,
    )
    if len(raw) > MAX_GIT_OUTPUT or not raw.endswith(b"\x00"):
        raise NativeVersionError("INVALID_NATIVE_PORCELAIN_OUTPUT")
    summary = summarize_porcelain_v1_z(raw, max_entries=4)
    rename_ok = (summary["total_entries"] == 2
                 and summary["counts"]["renamed"] == 1
                 and summary["counts"]["untracked"] == 1
                 and summary["filenames_or_content_returned"] is False)
    # Test the real Git status rename record but deliberately remove the
    # second NUL-terminated filename. The parser must reject the fragment.
    fields = raw[:-1].split(b"\x00")
    first = next((i for i, field in enumerate(fields)
                  if field.startswith(b"R  ")), None)
    if first is None:
        raise NativeVersionError("REAL_GIT_RENAME_RECORD_MISSING")
    truncated = fields[first] + b"\x00"
    reject = False
    try:
        summarize_porcelain_v1_z(truncated, max_entries=1)
    except PorcelainSummaryError:
        reject = True
    return [
        {"probe_id": "NATIVE_GIT_2561_PORCELAIN_V1_Z_RENAME_AND_UNTRACKED",
         "passed": rename_ok},
        {"probe_id": "NATIVE_GIT_2561_REAL_RENAME_TRUNCATION_REJECTED",
         "passed": reject},
        {"probe_id": "NATIVE_GIT_2561_NO_FILENAMES_RETURNED",
         "passed": summary["untrusted_path_bytes_discarded"] is True
         and summary["filenames_or_content_returned"] is False},
    ]


def review_exact_native_versions(*, run_native: bool = False) -> dict:
    """Review exact installed versions; all behavior probes are opt-in.

    The provider of the installed binaries is not independently certified.
    This code never uploads fixture bytes, reads a caller-supplied path, or
    writes the owner's UCIE runtime or customer/project repositories.
    """
    if type(run_native) is not bool:
        raise NativeVersionError("EXPLICIT_BOOLEAN_OPT_IN_REQUIRED")
    cases, original_b4 = _linked_cases()
    if (len(cases) != 2 or original_b4["export_allowed"] is not False
            or {r["source_id"] for r in cases} != {PY, GIT}):
        raise NativeVersionError("B1_B4_CASE_BOUNDARY_DRIFT")
    for case in cases:
        pins = PINNED_MATERIAL[case["source_id"]]
        if (case["old_tag"] != pins["old"]["tag"]
                or case["new_tag"] != pins["new"]["tag"]
                or case["baseline_source_sha256"] != pins["old"]["sha256"]
                or case["new_source_git_blob_sha1_provider_observed"] !=
                    pins["new"]["git_blob_sha1"]):
            raise NativeVersionError("EXACT_DOCUMENT_OR_SKILLBOOK_PIN_DRIFT")

    python_observed = ".".join(str(x) for x in sys.version_info[:3])
    state = "NATIVE_EXACT_VERSION_TRIAL_NOT_RUN_HOLD"
    observed_git = None
    probes: list[dict] = []
    version_matches = False
    failure_ids: list[str] = []

    if run_native:
        if (sys.implementation.name != "cpython"
                or tuple(sys.version_info[:3]) != PYTHON_EXACT
                or sys.version_info.releaselevel != "final"
                or platform.system() != "Linux"):
            state = "NATIVE_RUNNER_PYTHON_VERSION_OR_OS_MISMATCH_HOLD"
        else:
            with TemporaryDirectory(prefix="UCIE_B4_NATIVE_REVIEW_") as temp:
                scratch = Path(temp)
                home, template = scratch / "home", scratch / "template"
                home.mkdir()
                template.mkdir()
                environment = _isolated_env(home, template)
                which = shutil.which("git")
                if not which:
                    state = "NATIVE_GIT_BINARY_NOT_PRESENT_HOLD"
                else:
                    executable = str(Path(which).resolve())
                    try:
                        actual = _git_call(
                            executable, ("--version",), cwd=scratch,
                            environment=environment).decode("ascii").strip()
                    except (NativeVersionError, UnicodeError):
                        state = "NATIVE_GIT_VERSION_QUERY_FAILED_HOLD"
                    else:
                        observed_git = actual[:80]
                        if actual != GIT_EXACT_OUTPUT:
                            state = "NATIVE_GIT_EXACT_VERSION_MISMATCH_HOLD"
                        else:
                            version_matches = True
                            try:
                                py_probes = _python_trials()
                                git_probes = _native_git_probes(
                                    executable, scratch, environment)
                                if (len(py_probes) != 3 or len(git_probes) != 3):
                                    raise NativeVersionError("PROBE_COUNT_DRIFT")
                                probes = [
                                    {"probe_id": p["probe_id"],
                                     "passed": p["status"] == "PASS"}
                                    for p in py_probes
                                ] + git_probes
                                failure_ids = sorted(
                                    p["probe_id"] for p in probes
                                    if p["passed"] is not True)
                                state = (
                                    "EXACT_NATIVE_FIRST_PARTY_TRIAL_PASS_REVIEW_HOLD"
                                    if not failure_ids else
                                    "EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD")
                            except (OSError, ValueError, RuntimeError):
                                failure_ids = ["NATIVE_DISPOSABLE_TRIAL_FAILED"]
                                state = "EXACT_NATIVE_FIRST_PARTY_REGRESSION_HOLD"

    body = {
        "schema": SCHEMA, "status": state,
        "source_case_ids": [r["case_id"] for r in cases],
        "source_capsule_ids": [r["capsule_id"] for r in cases],
        "original_b4_skillbook_sha256": original_b4["content_sha256"],
        "baseline_and_new_document_source_pins_checked": True,
        "expected_python_version": "3.15.2",
        "observed_python_version": python_observed,
        "expected_git_version": GIT_EXACT,
        "observed_git_version_text": observed_git,
        "actual_installed_binary_versions_matched": version_matches,
        "native_opt_in": run_native,
        "native_probe_count": len(probes),
        "native_passed_count": sum(p["passed"] is True for p in probes),
        "native_failed_probe_ids": failure_ids,
        "executed_probe_ids": [p["probe_id"] for p in probes],
        "trial_scope": "GITHUB_EPHEMERAL_RUNNER_DISPOSABLE_FIRST_PARTY_DATA_ONLY",
        "git_version_confirmed_at_execution": version_matches,
        "python_version_confirmed_at_execution":
            tuple(sys.version_info[:3]) == PYTHON_EXACT
            and sys.implementation.name == "cpython",
        "official_vendor_binary_provenance_independently_verified": False,
        "source_tag_signature_independently_verified": False,
        "full_upstream_regression_suite_executed": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "human_approved": False,
        "skillbook_auto_revised": False,
        "customer_release_approved": False,
        "source_document_code_executed": False,
        "unrelated_git_repository_read": False,
        "customer_directory_scanned": False,
        "network_requests_in_trial": 0,
        "owner_host_modified": False,
        "operating_database_writes": 0,
        "persistent_journal_written": False,
        "other_project_access": False,
    }
    return {**body, "receipt_sha256": _digest(body)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-native", action="store_true",
                        help="Execute first-party temporary fixtures only")
    args = parser.parse_args(argv)
    try:
        result = review_exact_native_versions(run_native=args.run_native)
    except (NativeVersionError, ValueError, KeyError, TypeError):
        print(json.dumps({"schema": SCHEMA, "status": "FAIL_CLOSED_REVIEW_HOLD",
                          "customer_release_approved": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    return 0 if (not args.run_native or
                 result["status"] ==
                 "EXACT_NATIVE_FIRST_PARTY_TRIAL_PASS_REVIEW_HOLD") else 2


if __name__ == "__main__":
    raise SystemExit(main())
