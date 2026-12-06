"""Bounded, single-instance local worker for public-source candidate collection.

The worker stores only local run receipts and an unverified candidate database.
It does not execute downloaded patches, use GitHub credentials, read projects,
publish knowledge, or register its own scheduler.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
import errno
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter_ns
from typing import Callable, Iterator

from .core import mine_once, report
from .schedule_policy import next_cycle
from . import p11_rate_guard_v03 as rate_guard


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _bounded_elapsed_ms(start_ns: int) -> int:
    # Local monotonic measurements only; no external text or identifiers.
    # Saturate to a bounded receipt field, never create another telemetry DB.
    return min(3_600_000, max(0, (perf_counter_ns() - start_ns) // 1_000_000))


def _runtime(repo_root: Path) -> Path:
    if repo_root.is_symlink():
        raise ValueError("UCIE repository directory must not be a symbolic link")
    runtime = repo_root / "runtime"
    if runtime.is_symlink():
        raise ValueError("runtime directory must not be a symbolic link")
    if runtime.exists() and not runtime.is_dir():
        raise ValueError("runtime is not a directory")
    runtime.mkdir(exist_ok=True)
    return runtime


@contextmanager
def _single_instance(runtime: Path) -> Iterator[bool]:
    """An OS-held byte lock, automatically released after crashes/termination."""
    lockfile = runtime / "public_miner.lock"
    if lockfile.is_symlink():
        raise ValueError("unsafe lockfile link")
    with open(lockfile, "a+b") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if isinstance(exc, BlockingIOError) or exc.errno in (errno.EAGAIN, errno.EACCES):
                yield False
                return
            raise
        try:
            yield True
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _write_receipt(runtime: Path, result: dict) -> None:
    """Save a bounded, generic receipt; never print/store exception messages."""
    data = (json.dumps(result, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    if len(data) > 4096:
        raise ValueError("oversized run receipt")
    last = runtime / "last_run.json"
    history = runtime / "run_history.jsonl"
    if last.is_symlink() or history.is_symlink():
        raise ValueError("unsafe run receipt path")
    fd, temporary = tempfile.mkstemp(prefix=".ucie_receipt_", suffix=".tmp", dir=runtime)
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(temporary, last)
    finally:
        Path(temporary).unlink(missing_ok=True)
    with open(history, "ab") as fp:
        fp.write(data)
        fp.flush()
        os.fsync(fp.fileno())


def _public_rate_failure_gate(prior: dict, *, now: datetime) -> dict | None:
    """Fail closed on prior public HTTP 403/429 before ANY new GET.

    Exact last_run.json is first-party UCIE only, not an external authority.
    No new files or task mutations. Unknown historical limit => owner HOLD.
    """
    if not isinstance(prior, dict):
        raise ValueError("untrusted public miner receipt")
    code = prior.get("error_http_status")
    category = prior.get("stage10_error_category")
    stage13 = prior.get("stage13_history_status")
    stage16 = prior.get("stage16_safe_qa_status")
    active_http = (type(code) is int and code in (403, 429))
    active_stage = (category in ("UPSTREAM_HTTP_403", "UPSTREAM_HTTP_429")
                    or stage13 == "EXTERNAL_HISTORY_RATE_BUDGET_PAUSED_NO_GO"
                    or stage16 in ("STAGE16_SAFE_QA_RATE_PAUSED_NO_GO",
                                   "STAGE16_SAFE_QA_24H_BUDGET_PAUSED_NO_GO"))
    if not active_http and not active_stage:
        return None
    pause_until = None
    if active_http and prior.get("public_rate_pause_reason") in rate_guard.RATE_REASONS:
        stamp = prior.get("public_rate_pause_not_before_utc")
        if stamp is not None:
            try:
                due = rate_guard._parse(stamp)
            except (ValueError, TypeError) as exc:
                raise ValueError("invalid public rate pause timestamp") from exc
            if now >= due and not active_stage:
                return None
            # Even after an HTTP reset, an independent Stage10/Stage13
            # shared-rate pause remains an owner-review hold.
            if now < due:
                pause_until = stamp
    return {
        "schema": "UCIE_MINER_CYCLE_V1",
        "status": ("SKIPPED_PUBLIC_RATE_PAUSED_NO_GET" if pause_until
                   else "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET"),
        "public_gets_this_run": 0, "sources_checked": 0,
        "rate_owner_review_required": pause_until is None,
        "next_allowed_utc": pause_until,
        "scheduler_modified": False,
        "verification_pass": 0, "production_approved": False,
        "auto_promoted": False,
    }


def _owner_hourly_base_carryover_matches(prior: dict, operation: str) -> bool:
    """Pilot can ignore ONLY an authenticated, carried-forward Stage10 hold.

    The existing owner operation receipt and task/root identity must also be
    verified in the entrypoint; a caller-provided SHA alone is insufficient.
    """
    return (
        type(operation) is str and len(operation) == 64
        and all(ch in "0123456789abcdef" for ch in operation)
        and prior.get("schema") == "UCIE_MINER_CYCLE_V1"
        and prior.get("status") == "COLLECTED_UNVERIFIED"
        and prior.get("sources_checked") == 1
        and prior.get("consecutive_failures") == 0
        and prior.get("production_approved") is False
        and prior.get("verification_pass") == 0
        and prior.get("stage10_status") == "STAGE10_HOURLY_FAILED_NO_GO"
        and prior.get("stage10_error_type") == "DiscoveryError"
        and prior.get("stage10_error_category") == "UPSTREAM_HTTP_403"
        and prior.get("stage10_error_phase") == "STAGE10_BATCH"
        and prior.get("stage10_403_carried_forward") is True
        and prior.get("owner_recovery_operation_sha256") == operation
        and (prior.get("owner_base_recovery") is True
             or prior.get("owner_base_hourly_pilot") is True)
        and prior.get("error_http_status") is None
        and prior.get("stage13_history_status") not in (
            "EXTERNAL_HISTORY_RATE_BUDGET_PAUSED_NO_GO",)
        and prior.get("stage16_safe_qa_status") not in (
            "STAGE16_SAFE_QA_RATE_PAUSED_NO_GO",
            "STAGE16_SAFE_QA_24H_BUDGET_PAUSED_NO_GO")
    )


def _pilot_owner_hold() -> dict:
    return {
        "schema": "UCIE_MINER_CYCLE_V1",
        "status": "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET",
        "public_gets_this_run": 0,
        "sources_checked": 0,
        "rate_owner_review_required": True,
        "verification_pass": 0,
        "production_approved": False,
        "auto_promoted": False,
        "owner_base_hourly_pilot_authorized": False,
    }


def run_cycle(
    repo_root: Path,
    *,
    collect: Callable[..., dict] = mine_once,
    write_report: Callable[[Path], Path] = report,
    enforce_schedule: bool = False,
    effective_interval_minutes: int = 10,
    owner_base_hourly_operation_sha256: str | None = None,
    owner_base_core_hourly: bool = False,
    owner_core_bootstrap_once: bool = False,
    owner_failed_receipt_sha256: str | None = None,
    owner_dependent_stage10: bool = False,
) -> dict:
    """One bounded mining+report cycle. No background threads or external auth.

    The 60-minute effective interval is OPT-IN. The existing scheduled entry
    still supplies no argument and retains its original 10-minute behavior
    and Stage10 403 hold. This is not a GitHub quota authorization.
    """
    if (type(owner_dependent_stage10) is not bool or
            owner_dependent_stage10 and (not owner_base_core_hourly or owner_core_bootstrap_once)):
        raise ValueError("dependent collection requires non-bootstrap owner BASE")
    if type(owner_base_core_hourly) is not bool or (
            owner_base_core_hourly and owner_base_hourly_operation_sha256 is None):
        raise ValueError("shared CORE requires existing owner recovery authority")
    if type(owner_core_bootstrap_once) is not bool or (
            owner_core_bootstrap_once and not owner_base_core_hourly):
        raise ValueError("CORE bootstrap requires explicit owner BASE mode")
    if owner_failed_receipt_sha256 is not None:
        from .owner_base_recovery import valid_sha
        if not owner_core_bootstrap_once or not valid_sha(owner_failed_receipt_sha256):
            raise ValueError("reviewed failure SHA requires explicit one-shot CORE bootstrap")
    if (type(effective_interval_minutes) is not int
            or effective_interval_minutes not in (10, 60)):
        raise ValueError("unsupported effective collection interval")
    if effective_interval_minutes == 60 and enforce_schedule is not True:
        raise ValueError("hourly mode requires schedule enforcement")
    if owner_base_hourly_operation_sha256 is not None:
        if (effective_interval_minutes != 60 or enforce_schedule is not True
                or type(owner_base_hourly_operation_sha256) is not str
                or len(owner_base_hourly_operation_sha256) != 64
                or any(ch not in "0123456789abcdef"
                       for ch in owner_base_hourly_operation_sha256)):
            raise ValueError("invalid owner pilot identity or cadence")
    start = _utc()
    runtime = _runtime(repo_root)
    with _single_instance(runtime) as acquired:
        if not acquired:
            return {
                "schema": "UCIE_MINER_CYCLE_V1",
                "status": "SKIPPED_ALREADY_RUNNING",
                "started_utc": start,
                "verification_pass": 0,
                "production_approved": False,
            }
        if enforce_schedule:
            last = runtime / "last_run.json"
            if last.is_symlink():
                raise ValueError("unsafe last-run receipt path")
            prior = None
            prior_started = None
            failures = 0
            if last.exists():
                try:
                    if not 2 <= last.stat().st_size <= 4096:
                        raise ValueError("unbounded prior receipt")
                    prior_raw = last.read_bytes()
                    payload = json.loads(prior_raw)
                    if not isinstance(payload, dict) or payload.get("schema") != "UCIE_MINER_CYCLE_V1":
                        raise ValueError("untrusted prior receipt")
                    stamp = payload.get("finished_utc")
                    if not isinstance(stamp, str):
                        raise ValueError("missing completion time")
                    prior = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                    start_stamp = payload.get("started_utc")
                    if start_stamp is not None:
                        if not isinstance(start_stamp, str):
                            raise ValueError("invalid prior start time")
                        prior_started = datetime.fromisoformat(
                            start_stamp.replace("Z", "+00:00"))
                    failures = payload.get("consecutive_failures", 0)
                except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                    raise ValueError("invalid prior receipt") from exc
                rate_pause = _public_rate_failure_gate(
                    payload, now=datetime.now(timezone.utc))
                if owner_base_hourly_operation_sha256 is not None:
                    if owner_failed_receipt_sha256 is not None:
                        from hashlib import sha256
                        from .owner_base_recovery import reviewed_failure_matches
                        if (sha256(prior_raw).hexdigest() != owner_failed_receipt_sha256
                                or not reviewed_failure_matches(
                                    payload, owner_base_hourly_operation_sha256)):
                            return _pilot_owner_hold()
                    elif not _owner_hourly_base_carryover_matches(
                            payload, owner_base_hourly_operation_sha256):
                        return rate_pause if rate_pause is not None else _pilot_owner_hold()
                elif rate_pause is not None:
                    return rate_pause
            elif owner_base_hourly_operation_sha256 is not None:
                return _pilot_owner_hold()
            if owner_base_core_hourly:
                # Preserve the previous B6 CORE owner's exact start-to-start
                # minimum. Legacy jitter and missing-start handling remain
                # unchanged for the non-CORE collector.
                current = datetime.now(timezone.utc)
                if (prior_started is None or prior_started.tzinfo is None
                        or prior_started.utcoffset() != timedelta(0)
                        or prior is None or prior.tzinfo is None
                        or prior.utcoffset() != timedelta(0)
                        or not prior_started <= prior <= current):
                    out = _pilot_owner_hold()
                    out["reason"] = "BASE_HOURLY_START_TIME_UNTRUSTED"
                    return out
                wait = timedelta(minutes=60) - (current - prior_started)
                if wait > timedelta(0):
                    return {
                        "schema": "UCIE_MINER_CYCLE_V1",
                        "status": "SKIPPED_NOT_DUE",
                        "retry_after_seconds": -(-wait // timedelta(seconds=1)),
                        "effective_interval_minutes": 60,
                        "public_gets_this_run": 0,
                        "verification_pass": 0,
                        "production_approved": False,
                    }
            decision = next_cycle(
                prior, now=datetime.now(timezone.utc),
                consecutive_failures=failures, last_started=prior_started,
                effective_interval_minutes=effective_interval_minutes)
            if decision["decision"] == "WAIT":
                out = {"schema": "UCIE_MINER_CYCLE_V1", "status": "SKIPPED_NOT_DUE",
                       "retry_after_seconds": decision["retry_after_seconds"],
                       "verification_pass": 0, "production_approved": False}
                if effective_interval_minutes == 60:
                    out["effective_interval_minutes"] = 60
                return out
        if owner_base_core_hourly:
            from .shared_core_quota import SharedCoreQuota, CoreQuotaHold
            try:
                admission = SharedCoreQuota(repo_root).first_get_admission(
                    reviewed_bootstrap=owner_core_bootstrap_once)
            except (CoreQuotaHold, OSError):
                admission = {"decision": "HOLD",
                             "reason": "CORE_LEDGER_PREVIEW_UNAVAILABLE"}
            if admission["decision"] == "WAIT":
                return {
                    "schema": "UCIE_MINER_CYCLE_V1",
                    "status": "SKIPPED_NOT_DUE",
                    "reason": admission["reason"],
                    "retry_after_seconds": admission["retry_after_seconds"],
                    "effective_interval_minutes": 60,
                    "public_gets_this_run": 0,
                    "verification_pass": 0, "production_approved": False,
                }
            if admission["decision"] != "ADMIT":
                out = _pilot_owner_hold()
                out["reason"] = admission["reason"]
                return out
        if owner_failed_receipt_sha256 is not None:
            from .owner_base_recovery import preserve_recovery_preimage
            try:
                preserve_recovery_preimage(
                    repo_root, owner_failed_receipt_sha256,
                    owner_base_hourly_operation_sha256)
            except (OSError, ValueError, TimeoutError):
                out = _pilot_owner_hold()
                out["reason"] = "CORE_RECOVERY_PREIMAGE_NOT_READY_NO_GET"
                return out
            except Exception:
                # SQLite corruption and unexpected backup failures are holds.
                out = _pilot_owner_hold()
                out["reason"] = "CORE_RECOVERY_PREIMAGE_NOT_READY_NO_GET"
                return out
        cycle_clock_ns = perf_counter_ns()
        receipt = {
            "schema": "UCIE_MINER_CYCLE_V1",
            "started_utc": start,
            "status": "COLLECTION_FAILED",
            "new_candidates": 0,
            "sources_checked": 0,
            "verification_pass": 0,
            "production_approved": False,
            "consecutive_failures": 0,
        }
        if owner_failed_receipt_sha256 is not None:
            receipt["owner_base_core_recovered_preimage_sha256"] = owner_failed_receipt_sha256
        if effective_interval_minutes == 60:
            receipt["effective_interval_minutes"] = 60
        if owner_base_hourly_operation_sha256 is not None:
            # Previous Stage10 failure is preserved in every pilot receipt.
            # Default scheduled runs continue to fail closed.
            receipt.update(
                owner_base_hourly_pilot=True,
                owner_recovery_operation_sha256=owner_base_hourly_operation_sha256,
                stage10_403_carried_forward=True,
                stage10_status="STAGE10_HOURLY_FAILED_NO_GO",
                stage10_error_type="DiscoveryError",
                stage10_error_category="UPSTREAM_HTTP_403",
                stage10_error_phase="STAGE10_BATCH",
            )
        try:
            failure_phase = "BASE_COLLECTION"
            collect_clock_ns = perf_counter_ns()
            try:
                result = collect(repo_root)
            finally:
                receipt["collection_elapsed_ms"] = _bounded_elapsed_ms(collect_clock_ns)
            failure_phase = "COLLECTOR_RESULT_VALIDATION"
            if (not isinstance(result, dict) or result.get("status") not in
                    ("COLLECTED_UNVERIFIED", "COLLECTED_UNVERIFIED_PARTIAL_NO_GO")):
                raise ValueError("invalid collector completion status")
            new_count = result.get("new_candidates")
            source_count = result.get("sources_checked")
            if (type(new_count) is not int or not 0 <= new_count <= 10
                    or type(source_count) is not int or not 1 <= source_count <= 2
                    or result.get("verification_pass") != 0
                    or result.get("production_approved") is not False):
                raise ValueError("invalid source statistics")
            if result["status"] == "COLLECTED_UNVERIFIED_PARTIAL_NO_GO":
                from .core import PUBLIC_SOURCES
                rejected_count = result.get("rejected_public_pr_count")
                rejected_source = result.get("rejected_public_source")
                rejected_reason = result.get("rejected_public_reason_code")
                if (type(rejected_count) is not int
                        or not 1 <= rejected_count <= source_count * 2
                        or rejected_source not in PUBLIC_SOURCES
                        or rejected_reason != "PUBLIC_PATCH_METADATA_REJECTED"):
                    raise ValueError("invalid partial collector evidence")
                receipt["collector_partial_status"] = "BASE_PUBLIC_PATCH_REJECTED_PARTIAL_NO_GO"
                receipt["collector_rejected_count"] = rejected_count
                receipt["collector_rejected_source"] = rejected_source
            elif any(key in result for key in (
                    "rejected_public_pr_count", "rejected_public_source",
                    "rejected_public_reason_code")):
                raise ValueError("unexpected rejected evidence on complete collector status")
            if owner_base_core_hourly:
                if result.get("shared_core_quota_phase") != "READY":
                    raise ValueError("owner BASE shared CORE receipt not READY")
                receipt["owner_base_shared_core_pilot"] = True
                receipt["shared_core_quota_phase"] = "READY"
            if owner_base_hourly_operation_sha256 is not None:
                attempts = result.get("owner_pilot_gets_attempted")
                if (source_count != 1 or result.get("stage10") is not None
                        or type(attempts) is not int or not 1 <= attempts <= 3):
                    raise ValueError("owner pilot must stay base-only and <=3 GET")
                receipt["owner_pilot_gets_attempted"] = attempts
            optional_stage = result.get("stage10")
            if optional_stage is not None:
                if type(optional_stage) is not dict or optional_stage.get("status") not in (
                        "STAGE10_HOURLY_DISABLED",
                        "STAGE10_UNVERIFIED_STAGED_NO_GO",
                        "STAGE10_HOURLY_PARTIAL_NO_GO",
                        "STAGE10_HOURLY_FAILED_NO_GO"):
                    raise ValueError("invalid optional public stage result")
                receipt["stage10_status"] = optional_stage["status"]
                history_status = optional_stage.get("stage13_history_status")
                if history_status is not None:
                    if history_status not in (
                            "STAGE13_EXTERNAL_HISTORY_DISABLED",
                            "EXTERNAL_HISTORY_BACKFILL_OK_NO_GO",
                            "EXTERNAL_HISTORY_RATE_BUDGET_PAUSED_NO_GO",
                            "EXTERNAL_HISTORY_UPSTREAM_OR_METADATA_FAILED_NO_GO"):
                        raise ValueError("unrecognized public history status")
                    receipt["stage13_history_status"] = history_status
                stage15_status = optional_stage.get("stage15_fix_evidence_status")
                if stage15_status is not None:
                    if stage15_status not in (
                            "STAGE15_FIX_EVIDENCE_DISABLED",
                            "STAGE15_STRUCTURED_FIX_EVIDENCE_STAGED_NO_GO",
                            "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO"):
                        raise ValueError("invalid Stage15 public evidence status")
                    receipt["stage15_fix_evidence_status"] = stage15_status
                history_failed = (
                    history_status == "EXTERNAL_HISTORY_UPSTREAM_OR_METADATA_FAILED_NO_GO"
                )
                stage15_failed = (
                    stage15_status == "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO"
                )
                partial = optional_stage["status"] == "STAGE10_HOURLY_PARTIAL_NO_GO"
                if partial != (history_failed or stage15_failed):
                    raise ValueError("Stage10 partial failure provenance mismatch")
                if history_failed or stage15_failed:
                    from .public_discovery import SOURCES
                if history_failed:
                    failure_source = optional_stage.get("stage13_failure_source")
                    failure_category = optional_stage.get("stage13_failure_category")
                    if (failure_source not in SOURCES or failure_category not in (
                            "FETCH_OR_RESPONSE_REJECTED",
                            "PUBLIC_METADATA_REJECTED")):
                        raise ValueError("invalid Stage 13 failure identity")
                    receipt["stage13_failure_source"] = failure_source
                    receipt["stage13_failure_category"] = failure_category
                if stage15_failed:
                    failure_source = optional_stage.get("stage15_failure_source")
                    failure_category = optional_stage.get("stage15_failure_category")
                    if (failure_source not in SOURCES
                            or failure_category != "PUBLIC_PATCH_OR_RELEASE_REJECTED"):
                        raise ValueError("invalid Stage 15 failure identity")
                    receipt["stage15_failure_source"] = failure_source
                    receipt["stage15_failure_category"] = failure_category
                elif (optional_stage.get("stage15_failure_source") is not None
                      or optional_stage.get("stage15_failure_category") is not None):
                    raise ValueError("unpaired Stage15 failure provenance")
                review_status = optional_stage.get("stage12_review_status")
                if review_status is not None:
                    if review_status not in (
                            "STAGE12_REVIEW_DISABLED",
                            "STAGE12_UNVERIFIED_REVIEW_UPDATED_NO_GO"):
                        raise ValueError("invalid Stage 12 review receipt")
                    receipt["stage12_review_status"] = review_status
                    proposals = optional_stage.get("stage12_review_proposals_added", 0)
                    if type(proposals) is not int or not 0 <= proposals <= 10000:
                        raise ValueError("unbounded Stage 12 review counter")
                    receipt["stage12_review_proposals_added"] = proposals
                # Stage16 is observational and unsigned. Only known safe
                # state/counters may be persisted, never a rule approval.
                stage16 = optional_stage.get("stage16_safe_qa_status")
                if stage16 is not None:
                    if stage16 not in {
                            "STAGE16_SAFE_QA_DISABLED",
                            "STAGE16_SAFE_QA_RATE_PAUSED_NO_GO",
                            "STAGE16_SAFE_QA_ALREADY_ATTEMPTED_NO_GO",
                            "STAGE16_SAFE_QA_24H_BUDGET_PAUSED_NO_GO",
                            "STAGE16_SAFE_QA_OBSERVED_REVIEW_REQUIRED",
                            "STAGE16_SAFE_QA_LEDGER_INCOMPLETE_NO_GO",
                            "STAGE16_SAFE_QA_FAILED_NO_GO"}:
                        raise ValueError("invalid Stage16 status")
                    templates = optional_stage.get("stage16_safe_qa_templates", 0)
                    gets = optional_stage.get("stage16_safe_qa_gets_upper_bound", 0)
                    if (type(templates) is not int or not 0 <= templates <= 4
                            or type(gets) is not int or gets not in (0, 9)
                            or (gets == 0 and templates != 0)
                            or (stage16 in (
                                "STAGE16_SAFE_QA_DISABLED",
                                "STAGE16_SAFE_QA_RATE_PAUSED_NO_GO",
                                "STAGE16_SAFE_QA_ALREADY_ATTEMPTED_NO_GO",
                                "STAGE16_SAFE_QA_24H_BUDGET_PAUSED_NO_GO")
                                and gets != 0)):
                        raise ValueError("invalid Stage16 read budget or templates")
                    receipt["stage16_safe_qa_status"] = stage16
                    receipt["stage16_safe_qa_templates"] = templates
                    receipt["stage16_safe_qa_gets_upper_bound"] = gets
                # Stage17 quality feedback is observational and unverified.
                # It has no rule-approval field and must never change the
                # original miner's stable public-source candidate counters.
                quality_status = optional_stage.get("stage17_quality_status")
                if quality_status is not None:
                    if quality_status not in (
                        "STAGE17_QUALITY_DISABLED",
                        "STAGE17_QUALITY_OBSERVED_UNVERIFIED_NO_GO",
                        "STAGE17_QUALITY_REVIEW_REQUIRED_NO_GO"):
                        raise ValueError("unknown Stage17 quality status")
                    quality_count = optional_stage.get(
                        "stage17_quality_candidate_count", 0)
                    quality_delta = optional_stage.get(
                        "stage17_quality_candidate_delta", 0)
                    from .library_audit_v07 import MAX_ROWS as audit_cap
                    if (type(quality_count) is not int
                            or not 0 <= quality_count <= audit_cap
                            or type(quality_delta) is not int
                            or not -audit_cap <= quality_delta <= audit_cap
                            or (quality_status == "STAGE17_QUALITY_DISABLED"
                                and (quality_count != 0 or quality_delta != 0))):
                        raise ValueError("invalid Stage17 quality counters")
                    receipt["stage17_quality_status"] = quality_status
                    receipt["stage17_quality_candidate_count"] = quality_count
                    receipt["stage17_quality_candidate_delta"] = quality_delta
                if optional_stage["status"] == "STAGE10_HOURLY_FAILED_NO_GO":
                    # Preserve error CLASS only, never exception text or data
                    # from public sources. No extra file or new observer.
                    error_name = optional_stage.get("error_type")
                    if (type(error_name) is not str or not error_name.isascii()
                            or not 1 <= len(error_name) <= 80
                            or not error_name.isidentifier()):
                        raise ValueError("invalid optional public stage error type")
                    receipt["stage10_error_type"] = error_name
                    # Older synthetic producers may omit the new category.
                    # If present it must be one of our literal safe codes.
                    category = optional_stage.get("error_category")
                    if category is not None:
                        if type(category) is not str or category not in {
                                "UPSTREAM_HTTP_429",
                                "UPSTREAM_HTTP_403",
                                "UPSTREAM_HTTP_OTHER",
                                "UPSTREAM_NETWORK_FAILURE",
                                "UPSTREAM_IO_OR_TIMEOUT",
                                "PUBLIC_JSON_INVALID",
                                "DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED",
                                "OTHER_FAILURE"}:
                            raise ValueError("invalid optional public stage error category")
                        receipt["stage10_error_category"] = category
                    phase = optional_stage.get("error_phase")
                    if phase is not None:
                        from .public_discovery import STAGE10_FAILURE_PHASES
                        if type(phase) is not str or phase not in STAGE10_FAILURE_PHASES:
                            raise ValueError("invalid optional public stage failure phase")
                        receipt["stage10_error_phase"] = phase
            failure_phase = "REPORT_WRITER"
            report_clock_ns = perf_counter_ns()
            try:
                path = write_report(repo_root)
            finally:
                receipt["report_elapsed_ms"] = _bounded_elapsed_ms(report_clock_ns)
            report_path = path.resolve(strict=True)
            report_root = (runtime / "reports").resolve(strict=True)
            if not report_path.is_relative_to(report_root):
                raise ValueError("report outside UCIE runtime area")
            receipt.update(
                status=result["status"],
                new_candidates=new_count,
                sources_checked=source_count,
                report_path=report_path.relative_to(repo_root.resolve()).as_posix(),
            )
            if owner_dependent_stage10 and receipt["status"] == "COLLECTED_UNVERIFIED":
                # Keep successful BASE and historical Stage10 403 receipt
                # separate from the new optional dependent-stage outcome.
                from .owner_dependent_cycle import run_after_base
                receipt.update(run_after_base(repo_root, payload))
        except Exception as exc:
            # Exceptions can contain externally controlled text: store type ONLY.
            receipt["status"] = "COLLECTION_FAILED"
            receipt["error_type"] = type(exc).__name__
            receipt["error_phase"] = failure_phase
            from .core import PUBLIC_SOURCES
            public_source = getattr(exc, "ucie_public_source", None)
            public_operation = getattr(exc, "ucie_public_operation", None)
            if public_source in PUBLIC_SOURCES:
                receipt["error_public_source"] = public_source
            if public_operation in ("FETCH_PR_LIST", "VALIDATE_PR_LIST",
                                    "VALIDATE_PR_ROW", "FETCH_PR_FILES",
                                    "VALIDATE_PR_FILES", "RECORD_PR", "RECORD_RUN"):
                receipt["error_public_operation"] = public_operation
            # Owner BASE pilot: first-party bounded reason codes only.
            # No exception text, URLs, response bodies or headers persisted.
            if owner_base_hourly_operation_sha256 is not None:
                allowed_reason_codes = frozenset((
                    "PILOT_REQUEST_SCOPE_OR_CAP",
                    "PILOT_DEPENDENT_BUDGET_UNAVAILABLE",
                    "PILOT_UNSAFE_HEADER_TYPE",
                    "PILOT_DUPLICATE_OR_EXCESSIVE_RATE_HEADER",
                    "PILOT_MISSING_CORE_OBSERVATION",
                    "PILOT_INVALID_CORE_RATE_HEADERS",
                    "PILOT_LOW_PRIMARY_REMAINING",
                    "PILOT_UPSTREAM_HTTP_403",
                    "PILOT_UPSTREAM_HTTP_429",
                    "PILOT_UPSTREAM_HTTP_OTHER",
                    "PILOT_NETWORK_UNAVAILABLE",
                    "PILOT_NETWORK_IO_TIMEOUT",
                    "PILOT_PUBLIC_JSON_INVALID",
                    "PILOT_PUBLIC_RESPONSE_REJECTED",
                    "PILOT_CORE_LEDGER_HOLD",
                    "PILOT_OTHER_COLLECTOR_FAILURE",
                ))
                reason = getattr(exc, "ucie_owner_pilot_reason_code", None)
                attempts = getattr(exc, "ucie_owner_pilot_gets_attempted", None)
                if type(reason) is str and reason in allowed_reason_codes:
                    receipt["owner_pilot_failure_reason_code"] = reason
                if type(attempts) is int and 0 <= attempts <= 3:
                    receipt["owner_pilot_gets_attempted"] = attempts
            from urllib.error import HTTPError
            cause = exc.__cause__
            if isinstance(cause, HTTPError) and type(cause.code) is int:
                if cause.code in (403, 404, 429, 500, 502, 503, 504):
                    receipt["error_http_status"] = cause.code
            # Persist only a bounded enum + UTC deadline derived from
            # explicit HTTPError cause and numeric rate headers. No raw
            # response/header text or URL is retained.
            try:
                previous = None
                if enforce_schedule and 'payload' in locals() and isinstance(payload, dict):
                    strikes = payload.get("public_rate_pause_strikes")
                    if type(strikes) is int and 1 <= strikes <= rate_guard.MAX_STRIKES:
                        previous = {"strikes": strikes}
                advice = rate_guard.calculate(
                    exc, now=datetime.now(timezone.utc), prior=previous)
                if advice is not None:
                    receipt["public_rate_pause_reason"] = advice["reason"]
                    receipt["public_rate_pause_not_before_utc"] = advice["not_before_utc"]
                    receipt["public_rate_pause_strikes"] = advice["strikes"]
            except (ValueError, TypeError):
                # Missing headers must never authorize a fresh GET:
                # recorded bare HTTP 403/429 still triggers owner HOLD.
                pass
            if enforce_schedule:
                receipt["consecutive_failures"] = min(6, failures + 1)
        finally:
            receipt["cycle_elapsed_ms"] = _bounded_elapsed_ms(cycle_clock_ns)
            receipt["finished_utc"] = _utc()
            _write_receipt(runtime, receipt)
        return receipt
