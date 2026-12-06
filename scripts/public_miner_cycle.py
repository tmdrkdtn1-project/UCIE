"""Entrypoint restricted to the standalone D:/UCIE checkout on Windows.

No project access, no GitHub credentials, no global scheduler installation.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]


def _require_launch_root(root: Path, *, relocated: bool = False) -> None:
    # Only the already-reviewed B6 owner gate can authorize relocation.
    # Parsing and this gate run before any collector import or runtime access.
    if os.name != "nt":
        if relocated:
            raise ValueError("RELOCATION_NOT_WINDOWS")
        return
    from ucie_owner_root_gate_v01 import require_owner_runtime_root
    require_owner_runtime_root(root, relocated=relocated, platform=os.name)


def _load_runtime(root: Path):
    sys.path.insert(0, str(root / "src"))
    from ucie_miner.worker import run_cycle
    from ucie_miner.core import mine_once
    from ucie_miner.public_discovery import (
        classify_stage10_discovery_error, STAGE10_FAILURE_PHASES,
    )
    return run_cycle, mine_once, classify_stage10_discovery_error, STAGE10_FAILURE_PHASES


def _owner_hourly_provenance(
        root: Path, *, reviewed_failed_sha: str | None = None) -> str:
    """Require prior owner authorization and current exact BASE receipt."""
    if (os.name != "nt" or root.is_symlink()
            or root.resolve() != Path("D:/UCIE").resolve()):
        raise ValueError("UCIE_OWNER_HOURLY_ROOT_HOLD")
    rt=root/"runtime"
    if rt.is_symlink() or not rt.is_dir():
        raise ValueError("UCIE_OWNER_HOURLY_RUNTIME_HOLD")
    names={
        "op":"public_miner_base_recovery_once_v01.json",
        "before":"public_miner_base_recovery_prior_v01.json",
        "probe":"public_miner_stage10_403_owner_probe_v01.json",
        "now":"last_run.json",
        "queue":"ucie_internal_pending_queue_v1.sqlite3",
        "snapshot":"public_miner_base_recovery_snapshot_v01.sqlite3",
    }
    files={k:rt/n for k,n in names.items()}
    for k,p in files.items():
        if p.is_symlink() or not p.is_file():
            raise ValueError("UCIE_OWNER_HOURLY_EVIDENCE_MISSING")
        if k not in ("queue","snapshot") and not 10<=p.stat().st_size<=4096:
            raise ValueError("UCIE_OWNER_HOURLY_EVIDENCE_UNBOUNDED")
    op=json.loads(files["op"].read_text(encoding="ascii"))
    last_raw=files["now"].read_bytes()
    last=json.loads(last_raw)
    operation=op.get("operation_sha256")
    if (op.get("schema")!="UCIE_OWNER_BASE_RECOVERY_AFTER_STAGE10_V01"
            or op.get("state")!="SUCCESS"
            or op.get("public_gets_requested")!=3
            or op.get("stage10_held") is not True
            or op.get("p11_rearmed") is not False
            or op.get("auto_promoted") is not False
            or op.get("task_modified") is not False
            or type(operation) is not str or len(operation)!=64
            or any(c not in "0123456789abcdef" for c in operation)
            or op.get("old_last_run_sha256")!=sha256(
                files["before"].read_bytes()).hexdigest()
            or op.get("stage10_probe_sha256")!=sha256(
                files["probe"].read_bytes()).hexdigest()):
        raise ValueError("UCIE_OWNER_HOURLY_OPERATION_DRIFT")
    from ucie_miner.worker import _owner_hourly_base_carryover_matches
    if reviewed_failed_sha is not None:
        from ucie_miner.owner_base_recovery import valid_sha, reviewed_failure_matches
        if (not valid_sha(reviewed_failed_sha)
                or sha256(last_raw).hexdigest()!=reviewed_failed_sha
                or not reviewed_failure_matches(last,operation)):
            raise ValueError("UCIE_OWNER_CORE_REVIEWED_FAILURE_DRIFT")
    elif not _owner_hourly_base_carryover_matches(last,operation):
        raise ValueError("UCIE_OWNER_HOURLY_RATE_HOLD_OR_RECEIPT_DRIFT")
    # The owner only gets this pilot after a recoverable original DB
    # snapshot was taken. Never trust a JSON-declared hash on its own.
    expected_backup=op.get("db_backup_sha256")
    backup=files["snapshot"]
    if (type(expected_backup) is not str or len(expected_backup)!=64
            or any(c not in "0123456789abcdef" for c in expected_backup)
            or not 1024<=backup.stat().st_size<=64_000_000):
        raise ValueError("UCIE_OWNER_HOURLY_SNAPSHOT_INVALID")
    digest=sha256()
    with backup.open("rb") as stream:
        while chunk:=stream.read(65536):
            digest.update(chunk)
    if digest.hexdigest()!=expected_backup:
        raise ValueError("UCIE_OWNER_HOURLY_SNAPSHOT_SHA_DRIFT")
    with closing(sqlite3.connect(
            files["queue"].as_uri()+"?mode=ro",uri=True,timeout=2)) as c:
        if c.execute("PRAGMA quick_check").fetchone()!=("ok",):
            raise ValueError("UCIE_OWNER_HOURLY_QUEUE_CORRUPT")
        count=c.execute(
            "SELECT COUNT(*) FROM jobs WHERE kind IN "
            "('PUBLIC_INCREMENTAL_MINING','EXPERIENCE_CLOSED_LOOP') "
            "AND status IN ('PENDING','RUNNING')").fetchone()[0]
        if type(count) is not int:
            raise ValueError("UCIE_OWNER_HOURLY_P11_QUEUE_INVALID")
        if count != 0:
            # Only the explicitly authorized P11 collector sharing this
            # worker's exact OS lock and SQLite ledger can coexist.
            from ucie_miner.shared_core_authority import approved
            if reviewed_failed_sha is not None or not approved(root, "p11"):
                raise ValueError("UCIE_OWNER_HOURLY_P11_NETWORK_ACTIVE")
    return operation


def _collect_owner_base_hourly(
        root: Path, *, reviewed_bootstrap_once: bool = False) -> dict:
    """Owner-authorized BASE only; use original fetcher's durable CORE lease."""
    from ucie_miner import core
    from ucie_miner.public_discovery import classify_stage10_discovery_error
    from ucie_miner.shared_core_quota import SharedCoreQuota, CoreQuotaHold
    used=0
    local_reject_code=None

    def reject(reason_code, safe_description):
        nonlocal local_reject_code
        local_reject_code=reason_code
        raise core.MiningError(safe_description)

    def fetch(url):
        nonlocal used, local_reject_code
        if used>=3:
            reject("PILOT_REQUEST_SCOPE_OR_CAP", "UCIE_OWNER_HOURLY_URL_OR_LIMIT_HOLD")
        first=reviewed_bootstrap_once and used==0
        used+=1
        try:
            return core.fetch_public_json(
                url, core_quota=quota, reviewed_first_get=first)
        except core.MiningError as exc:
            if isinstance(exc.__cause__, CoreQuotaHold):
                local_reject_code="PILOT_CORE_LEDGER_HOLD"
            raise

    try:
        quota=SharedCoreQuota(root)
        before=quota.inspect()
        if type(reviewed_bootstrap_once) is not bool or (
                reviewed_bootstrap_once and before["phase"]!="ABSENT") or (
                not reviewed_bootstrap_once and before["phase"]=="ABSENT"):
            reject("PILOT_CORE_LEDGER_HOLD", "UCIE_OWNER_CORE_BOOTSTRAP_HOLD")
        result=core.mine_once(
            root,fetch=fetch,sources=("python/cpython",),
            max_new_per_source=1,crosscheck_origin=True,read_workers=1)
    except Exception as exc:
        # A previous production failure only recorded MiningError; preserve
        # the NEXT exact local branch without writing response text/headers.
        code=local_reject_code
        if code is None and isinstance(exc, CoreQuotaHold):
            code="PILOT_CORE_LEDGER_HOLD"
        if code is None:
            category=classify_stage10_discovery_error(exc)
            mapping={
                "UPSTREAM_HTTP_403":"PILOT_UPSTREAM_HTTP_403",
                "UPSTREAM_HTTP_429":"PILOT_UPSTREAM_HTTP_429",
                "UPSTREAM_HTTP_OTHER":"PILOT_UPSTREAM_HTTP_OTHER",
                "UPSTREAM_NETWORK_FAILURE":"PILOT_NETWORK_UNAVAILABLE",
                "UPSTREAM_IO_OR_TIMEOUT":"PILOT_NETWORK_IO_TIMEOUT",
                "PUBLIC_JSON_INVALID":"PILOT_PUBLIC_JSON_INVALID",
                "DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED":
                    "PILOT_PUBLIC_RESPONSE_REJECTED",
            }
            code=mapping.get(category,"PILOT_OTHER_COLLECTOR_FAILURE")
        exc.ucie_owner_pilot_reason_code=code
        exc.ucie_owner_pilot_gets_attempted=used
        raise
    result["owner_pilot_gets_attempted"]=used
    result["shared_core_quota_phase"]=quota.inspect()["phase"]
    return result



def main(argv: list[str] | None = None) -> int:
    # The existing Windows TaskScheduler action supplies NO arguments.
    # Hourly is a deliberate opt-in at the owner task-action cutover:
    # the default scheduled 10-minute trigger and Stage10 hold remain.
    import argparse
    import sys
    launch_args = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--owner-relocated-runtime", action="store_true")
    modes.add_argument("--effective-hourly", action="store_true")
    modes.add_argument("--owner-base-hourly", "--owner-base-shared-core",
                       action="store_true")
    modes.add_argument("--owner-base-shared-core-bootstrap-once", action="store_true")
    modes.add_argument("--owner-base-hourly-preview", action="store_true")
    parser.add_argument("--owner-reviewed-failed-receipt-sha256")
    args = parser.parse_args(launch_args)
    if args.owner_relocated_runtime and launch_args != ["--owner-relocated-runtime"]:
        parser.error("relocated runtime requires exactly the approved launch flag")
    if (args.owner_reviewed_failed_receipt_sha256 is not None
            and not args.owner_base_shared_core_bootstrap_once):
        parser.error("reviewed failure SHA requires explicit CORE bootstrap")
    try:
        _require_launch_root(ROOT, relocated=args.owner_relocated_runtime)
    except (ValueError, OSError, ImportError):
        print(json.dumps({"status": "FAIL_CLOSED",
                          "reason": "UCIE_OWNER_RUNTIME_ROOT_NOT_APPROVED"}))
        return 2
    run_cycle, mine_once, classify_stage10_discovery_error, STAGE10_FAILURE_PHASES = _load_runtime(ROOT)
    owner_core_mode = (args.owner_base_hourly or
                       args.owner_base_shared_core_bootstrap_once)
    if args.owner_base_hourly_preview:
        try:
            operation = _owner_hourly_provenance(ROOT)
            result = {
                "schema": "UCIE_OWNER_BASE_HOURLY_TASK_ACTION_V01",
                "status": "OWNER_BASE_HOURLY_PREVIEW_NO_GET",
                "prior_owner_operation_sha256": operation,
                "source_id": "repo:python/cpython",
                "maximum_gets_per_collector_cycle": 3,
                "effective_interval_minutes": 60,
                "stage10_rearmed": False,
                "p11_rearmed": False,
                "public_gets_requested": 0,
                "task_modified": False,
                "database_modified": False,
                "auto_promoted": False,
            }
        except (ValueError, OSError, sqlite3.Error, KeyError, TypeError):
            result = {
                "schema": "UCIE_OWNER_BASE_HOURLY_TASK_ACTION_V01",
                "status": "OWNER_BASE_HOURLY_PREFLIGHT_BLOCKED_NO_GET",
                "public_gets_requested": 0,
                "task_modified": False,
            }
        print(json.dumps(result,sort_keys=True,ensure_ascii=True))
        return 0 if result["status"] == "OWNER_BASE_HOURLY_PREVIEW_NO_GET" else 2
    stage10 = None

    def collect(root):
        nonlocal stage10
        if owner_core_mode:
            return _collect_owner_base_hourly(
                root, reviewed_bootstrap_once=args.owner_base_shared_core_bootstrap_once)
        # The existing two-source miner remains first and authoritative.
        # Both collectors share run_cycle's existing OS-held single-instance lock.
        legacy = mine_once(root, crosscheck_origin=True)
        try:
            from ucie_miner.public_hourly_staging import optional_public_skill_staging
            stage10 = optional_public_skill_staging(root)
        except Exception as exc:
            failure_phase = getattr(exc, "ucie_stage10_phase", "STAGE10_SETUP")
            if type(failure_phase) is not str or failure_phase not in STAGE10_FAILURE_PHASES:
                failure_phase = "STAGE10_SETUP"
            # Never roll back or falsely mark a successful legacy collection
            # as failed. But return a nonzero task result so Stage 10 failures
            # are visible to the owner; never log untrusted error strings.
            stage10 = {
                "status": "STAGE10_HOURLY_FAILED_NO_GO",
                "error_type": type(exc).__name__,
                "error_category": classify_stage10_discovery_error(exc),
                "error_phase": failure_phase,
                "approved_rules_added": 0,
                "production_approved": False,
            }
        # The worker must persist this opt-in stage's outcome alongside
        # the legacy receipt; otherwise a task exit 2 has no stored cause.
        # The worker stores only its pinned status and sanitized error TYPE.
        legacy["stage10"] = {
            "status": stage10["status"],
            **({k: stage10[k] for k in ("error_type", "error_category", "error_phase")}
               if stage10["status"] == "STAGE10_HOURLY_FAILED_NO_GO" else {}),
            **({k: stage10[k] for k in (
                "stage13_history_status", "stage13_failure_source",
                "stage13_failure_category", "stage12_review_status",
                "stage12_review_proposals_added",
                "stage15_fix_evidence_status", "stage15_failure_source",
                "stage15_failure_category",
                "stage16_safe_qa_status",
                "stage16_safe_qa_templates",
                "stage16_safe_qa_gets_upper_bound",
                "stage17_quality_status",
                "stage17_quality_candidate_count",
                "stage17_quality_candidate_delta",
            ) if k in stage10}
               if stage10["status"] in (
                   "STAGE10_UNVERIFIED_STAGED_NO_GO",
                   "STAGE10_HOURLY_PARTIAL_NO_GO") else {}),
        }
        return legacy

    try:
        operation = None
        if owner_core_mode:
            if args.owner_reviewed_failed_receipt_sha256 is not None:
                operation = _owner_hourly_provenance(
                    ROOT, reviewed_failed_sha=args.owner_reviewed_failed_receipt_sha256)
            else:
                operation = _owner_hourly_provenance(ROOT)
        if owner_core_mode:
            result = run_cycle(
                ROOT, collect=collect, enforce_schedule=True,
                effective_interval_minutes=60,
                owner_base_hourly_operation_sha256=operation,
                owner_base_core_hourly=True,
                owner_core_bootstrap_once=args.owner_base_shared_core_bootstrap_once,
                owner_failed_receipt_sha256=args.owner_reviewed_failed_receipt_sha256,
                owner_dependent_stage10=not args.owner_base_shared_core_bootstrap_once)
        elif args.effective_hourly:
            result = run_cycle(ROOT, collect=collect, enforce_schedule=True,
                               effective_interval_minutes=60)
        else:
            # Preserve the original entrypoint and B6 relocation call contract.
            result = run_cycle(ROOT, collect=collect, enforce_schedule=True)
        if result.get("status") in (
                "COLLECTED_UNVERIFIED", "COLLECTED_UNVERIFIED_PARTIAL_NO_GO") and stage10 is not None:
            result["stage10"] = stage10
    except Exception as exc:
        result = {"status": "FAIL_CLOSED", "error_type": type(exc).__name__}
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    if result.get("dependent_stage_status") in (
            "DEPENDENT_COLLECTOR_FAILED_OWNER_REVIEW",
            "DEPENDENT_PRIOR_FAILURE_HELD_NO_GET"):
        return 2
    if result.get("stage10", {}).get("status") in (
            "STAGE10_HOURLY_FAILED_NO_GO", "STAGE10_HOURLY_PARTIAL_NO_GO"):
        return 2
    # An upstream quota/permission hold is a successful SAFE SKIP, not a
    # successful collection. Keep OS task scheduled; never retry the GET.
    return 0 if result["status"] in (
        "COLLECTED_UNVERIFIED",
        "SKIPPED_NOT_DUE",
        "SKIPPED_PUBLIC_RATE_PAUSED_NO_GET",
        "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET",
    ) else (3 if result["status"] == "SKIPPED_ALREADY_RUNNING" else 2)


if __name__ == "__main__":
    raise SystemExit(main())
