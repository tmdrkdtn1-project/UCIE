"""UCIE SkillBook 002: strict, bounded Git porcelain v1 -z summary.

Parse *supplied bytes only*. Never invoke git, inspect a repository,
resolve a path, or reveal filenames. This is NOT a safe-command runner,
malware scanner, authorization decision, or repository status oracle.

Official contract: git/git v2.51.0 Documentation/git-status.adoc,
"Porcelain Format Version 1", including -z rename/copy field ordering.
"""
from __future__ import annotations

SCHEMA = "UCIE_SKILLBOOK_GIT_PORCELAIN_V1_Z_SUMMARY_V01"
MAX_ENTRIES = 64
MAX_BYTES = 8192
MAX_PATH_BYTES = 1024
_TRACKED_CHARS = frozenset(b" MADRCUT")


class PorcelainSummaryError(ValueError):
    """Invalid, incomplete, ambiguous, or over-budget Git status bytes."""


def _opaque_relative_name(
    name: bytes, *, allow_directory_suffix: bool = False
) -> None:
    """Verify an opaque name; Git allows trailing slash on untracked dirs."""
    normalized = (
        name[:-1] if allow_directory_suffix and name.endswith(b"/") else name
    )
    if (not normalized or len(name) > MAX_PATH_BYTES
            or normalized.startswith(b"/") or b"\\" in normalized
            or b":" in normalized[:2]
            or any(part in (b"", b".", b"..")
                   for part in normalized.split(b"/"))):
        raise PorcelainSummaryError("unsafe or ambiguous opaque path component")


def summarize_porcelain_v1_z(
    payload: bytes, *, max_entries: int = MAX_ENTRIES
) -> dict:
    """Count up to 64 supplied porcelain-v1 NUL-terminated entries.

    Each ordinary record: XY + space + opaque path + NUL.
    R/C records: XY + space + DESTINATION + NUL + SOURCE + NUL,
    per Git's documented -z reversed field order. Never print these names.
    No headers (-b), porcelain v2, line output, or unbounded status data.
    """
    if (type(payload) is not bytes
            or len(payload) > MAX_BYTES or type(max_entries) is not int
            or not 1 <= max_entries <= MAX_ENTRIES):
        raise PorcelainSummaryError("invalid supplied bytes or fixed budget")
    counts = {
        "tracked_changed": 0,
        "renamed": 0,
        "copied": 0,
        "conflicted": 0,
        "untracked": 0,
        "ignored": 0,
    }
    if not payload:
        return _report(counts, 0)
    if not payload.endswith(b"\x00"):
        raise PorcelainSummaryError("incomplete NUL-delimited status record")
    # Each entry uses at most two NUL-delimited fields. Reject an impossible
    # field count before allocating the split list.
    if payload.count(b"\x00") > 2 * max_entries:
        raise PorcelainSummaryError("Git status field budget exceeded")
    fields = payload[:-1].split(b"\x00")
    i, entries = 0, 0
    while i < len(fields):
        record = fields[i]
        i += 1
        if len(record) < 4 or record[2:3] != b" ":
            raise PorcelainSummaryError("invalid porcelain v1 status header")
        xy = record[:2]
        name = record[3:]
        _opaque_relative_name(
            name, allow_directory_suffix=xy in (b"??", b"!!"))
        if xy == b"??":
            category = "untracked"
        elif xy == b"!!":
            category = "ignored"
        elif (xy == b"  " or any(c not in _TRACKED_CHARS for c in xy)):
            raise PorcelainSummaryError("unknown or unsupported Git XY status")
        elif xy in (b"DD", b"AA") or b"U" in xy:
            category = "conflicted"
        elif b"R" in xy:
            category = "renamed"
        elif b"C" in xy:
            category = "copied"
        else:
            category = "tracked_changed"
        if category in ("renamed", "copied"):
            if i >= len(fields):
                raise PorcelainSummaryError("missing second -z rename/copy path")
            _opaque_relative_name(fields[i])
            i += 1
        counts[category] += 1
        entries += 1
        if entries > max_entries:
            raise PorcelainSummaryError("total Git status entry budget exceeded")
    return _report(counts, entries)


def _report(counts: dict[str, int], entries: int) -> dict:
    return {
        "schema": SCHEMA,
        "total_entries": entries,
        "counts": counts,
        "untrusted_path_bytes_discarded": True,
        "filenames_or_content_returned": False,
        "git_process_executed": False,
        "repository_or_directory_scanned": False,
        "source_code_executed": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "other_project_access": False,
        "security_boundary_certified": False,
    }


# Additive process-result boundary; the historical bytes-only parser is unchanged.
STATUS_CAPTURE_ARGS = ("status", "--porcelain=v1", "-z", "--untracked-files=all",
                       "--ignore-submodules=none")
CAPTURE_SCHEMA = "UCIE_GIT_STATUS_CAPTURE_REVIEW_V01"


def classify_status_capture(returncode: object, stdout: object, stderr: object,
                            *, capture_complete: bool, argv_suffix: tuple) -> dict:
    """Classify a caller-supplied result for the exact bounded status request.

    A zero exit code is not a clean repository. Even empty output is only
    meaningful after successful complete capture for the declared command.
    The caller's completeness/argv claims are NOT independently authenticated.
    Ignored files and any scope outside the status command are not assessed.
    No process launch, repository scan, permission grant or pathname output.
    """
    summary = None
    if (type(capture_complete) is not bool or not capture_complete
            or type(argv_suffix) is not tuple or argv_suffix != STATUS_CAPTURE_ARGS
            or type(returncode) is not int or returncode != 0
            or type(stdout) is not bytes or len(stdout) > MAX_BYTES
            or type(stderr) is not bytes or stderr != b""):
        result = "STATUS_CAPTURE_UNVERIFIED"
    else:
        try:
            summary = summarize_porcelain_v1_z(stdout)
        except PorcelainSummaryError:
            result = "STATUS_FORMAT_OR_BUDGET_REJECTED"
        else:
            result = ("STATUS_CHANGES_REPORTED" if summary["total_entries"]
                      else "STATUS_NO_CHANGES_REPORTED")
    return {
        "schema": CAPTURE_SCHEMA, "result": result,
        "total_entries": summary["total_entries"] if summary else None,
        "counts": summary["counts"] if summary else None,
        "actual_repository_clean_verified": False,
        "capture_origin_authenticated": False,
        "ignored_files_assessed": False,
        "git_process_executed_by_classifier": False,
        "filenames_or_content_returned": False,
        "customer_release_authorized": False,
        "operating_database_writes": 0,
    }
