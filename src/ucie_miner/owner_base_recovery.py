"""UCIE BASE recovery: exact reviewed failure preimage, offline backup rehearsal.

This helper grants no scheduler or network authority. It runs only under the
existing BASE worker lock for an explicit owner bootstrap recovery invocation.
"""
from __future__ import annotations

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from time import monotonic

MAX_DB_BYTES = 128 * 1024 * 1024
SCHEMA = "UCIE_BASE_CORE_RECOVERY_PREIMAGE_V01"


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def valid_sha(value) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def reviewed_failure_matches(prior: dict, operation: str) -> bool:
    """Only the known BASE list failure with the old Stage10 hold intact."""
    expected = {
        "schema": "UCIE_MINER_CYCLE_V1",
        "status": "COLLECTION_FAILED",
        "error_type": "MiningError",
        "error_phase": "BASE_COLLECTION",
        "error_public_source": "python/cpython",
        "error_public_operation": "FETCH_PR_LIST",
        "sources_checked": 0,
        "new_candidates": 0,
        "consecutive_failures": 1,
        "effective_interval_minutes": 60,
        "production_approved": False,
        "verification_pass": 0,
        "owner_base_hourly_pilot": True,
        "stage10_status": "STAGE10_HOURLY_FAILED_NO_GO",
        "stage10_error_type": "DiscoveryError",
        "stage10_error_category": "UPSTREAM_HTTP_403",
        "stage10_error_phase": "STAGE10_BATCH",
        "stage10_403_carried_forward": True,
        "owner_recovery_operation_sha256": operation,
    }
    if not isinstance(prior, dict) or not valid_sha(operation):
        return False
    if not all(type(prior.get(k)) is type(v) and prior[k] == v
               for k, v in expected.items()):
        return False
    # No explicit BASE rate/permission hold may be overridden. The earlier
    # Stage10 failure is carried separately, never cleared by BASE recovery.
    return not any(k in prior for k in (
        "error_http_status", "public_rate_pause_reason",
        "public_rate_pause_not_before_utc", "public_rate_pause_strikes",
        "owner_pilot_failure_reason_code", "owner_base_shared_core_pilot",
        "shared_core_quota_phase",
    )) and prior.get("stage13_history_status") != (
        "EXTERNAL_HISTORY_RATE_BUDGET_PAUSED_NO_GO") and prior.get(
        "stage16_safe_qa_status") not in (
        "STAGE16_SAFE_QA_RATE_PAUSED_NO_GO",
        "STAGE16_SAFE_QA_24H_BUDGET_PAUSED_NO_GO")


def _write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def _signature(conn: sqlite3.Connection) -> tuple:
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("CORE_RECOVERY_DB_INTEGRITY_HOLD")
    schema = tuple(conn.execute(
        "SELECT type,name,sql FROM sqlite_master ORDER BY type,name"))
    counts = tuple(conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
                   for table in ("candidates", "runs"))
    return schema, counts, conn.execute("PRAGMA user_version").fetchone()


def _backup(source: Path, target: Path) -> tuple:
    deadline = monotonic() + 20
    def bounded(_status, _left, _total):
        if monotonic() > deadline:
            raise TimeoutError("CORE_RECOVERY_DB_BACKUP_TIMEOUT")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro",
                                  uri=True, timeout=2)) as before:
        with closing(sqlite3.connect(target, timeout=2)) as after:
            before.backup(after, pages=128, progress=bounded, sleep=0.05)
            signature = _signature(after)
    if target.stat().st_size > MAX_DB_BYTES:
        raise ValueError("CORE_RECOVERY_DB_BACKUP_OVERSIZE")
    return signature


def preserve_recovery_preimage(root: Path, expected_sha: str,
                               expected_operation: str) -> dict:
    """Back up the precise failed receipt and verify a restored SQLite copy.

    Caller MUST hold the original UCIE BASE OS lock and have native owner
    approval. Exclusive directory creation prevents retry of the same receipt
    even after interruption. No live receipt replacement, GET or task change.
    """
    if not valid_sha(expected_sha) or not valid_sha(expected_operation):
        raise ValueError("CORE_RECOVERY_IDENTITY_INVALID")
    runtime = root / "runtime"
    last, db = runtime / "last_run.json", runtime / "public_miner.sqlite3"
    if (any(_is_link(p) for p in (root, runtime, last, db))
            or not runtime.is_dir() or not last.is_file() or not db.is_file()
            or not 2 <= last.stat().st_size <= 4096
            or not 512 <= db.stat().st_size <= MAX_DB_BYTES):
        raise ValueError("CORE_RECOVERY_SOURCE_PATH_HOLD")
    raw = last.read_bytes()
    if (sha256(raw).hexdigest() != expected_sha
            or not reviewed_failure_matches(json.loads(raw), expected_operation)):
        raise ValueError("CORE_RECOVERY_RECEIPT_DRIFT")
    directory = runtime / ("base_core_recovery_" + expected_sha)
    # Never overwrite or resume a partially consumed owner recovery.
    directory.mkdir(exist_ok=False)
    _write_new(directory / "failed_last_run.json", raw)
    snapshot = directory / "public_miner.sqlite3"
    original_signature = _backup(db, snapshot)
    with tempfile.TemporaryDirectory(prefix="restore_", dir=directory) as tmp:
        restored = Path(tmp) / "restored.sqlite3"
        if _backup(snapshot, restored) != original_signature:
            raise ValueError("CORE_RECOVERY_RESTORE_MISMATCH")
    if last.read_bytes() != raw:
        raise ValueError("CORE_RECOVERY_RECEIPT_DRIFT")
    digest = sha256()
    with snapshot.open("rb") as stream:
        while chunk := stream.read(65536):
            digest.update(chunk)
    receipt = {
        "schema": SCHEMA,
        "status": "PREIMAGE_READY_NO_GET",
        "failed_receipt_sha256": expected_sha,
        "previous_owner_operation_sha256": expected_operation,
        "snapshot_sha256": digest.hexdigest(),
        "snapshot_integrity_ok": True,
        "restore_integrity_ok": True,
        "public_gets": 0,
        "scheduler_modified": False,
        "auto_promoted": False,
    }
    _write_new(directory / "preimage.json",
               (json.dumps(receipt, sort_keys=True) + "\n").encode("ascii"))
    return receipt
