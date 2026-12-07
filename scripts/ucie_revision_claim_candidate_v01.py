"""UCIE-only durable claim candidate, not an approval issuer or active MCP tool.

The host must authenticate the principal, select a reviewed LocalGrant, and
provision an existing dedicated SQLite claim database in an ACL-protected
UCIE directory. This module never creates the database, grants, or approval.
It cannot be used as a standalone authentication boundary. No owner P11 DB,
private records, scheduler, or arbitrary commands are accepted by the tool.
"""
from __future__ import annotations

from contextlib import closing
from datetime import timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

import ucie_revision_mcp_candidate_v01 as adapter

SCHEMA = "UCIE_FIXED_SYNTHETIC_CLAIM_V01"
DB_NAME = "ucie_revision_claims_v01.sqlite3"
MAX_BYTES = 4_000_000
PRINCIPAL = re.compile(r"[A-Za-z0-9_.:@-]{1,128}\Z")
# Host-side provisioning contract, not executed by this module.
DDL = """CREATE TABLE revision_grants (
 grant_id TEXT NOT NULL PRIMARY KEY,
 grant_sha256 TEXT NOT NULL,
 principal TEXT NOT NULL,
 revoked INTEGER NOT NULL CHECK(revoked IN (0,1)),
 consumed_utc TEXT
) WITHOUT ROWID"""


def grant_digest(grant):
    if type(grant) is not adapter.LocalGrant or grant.expires_utc.tzinfo is not timezone.utc:
        raise ValueError("GRANT_IDENTITY_HOLD")
    fields = dict(schema=SCHEMA, project=grant.project, repository=grant.repository,
                  grant_id=grant.grant_id, commit=grant.commit, tree=grant.tree,
                  profile=grant.profile, runner_sha256=grant.runner_sha256,
                  expires_utc=grant.expires_utc.isoformat(timespec="microseconds"))
    return sha256(json.dumps(fields, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True).encode("ascii")).hexdigest()


def _safe_db(path):
    if (not isinstance(path, Path) or not path.is_absolute() or path.name != DB_NAME
            or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))):
        raise ValueError("CLAIM_PATH_HOLD")
    # Never create the database or follow linked sidecars. Requires trusted
    # host ACLs to prevent replacement between validation and connection.
    if not path.is_file():
        raise ValueError("CLAIM_DB_MISSING")
    total = 0
    for p in (path, *(path.with_name(path.name + s) for s in ("-wal", "-shm", "-journal"))):
        if p.is_symlink() or p.is_junction():
            raise ValueError("CLAIM_DB_LINK_HOLD")
        if p.exists():
            s = p.stat()
            if not p.is_file() or s.st_nlink != 1:
                raise ValueError("CLAIM_DB_LINK_HOLD")
            total += s.st_size
    if total > MAX_BYTES:
        raise ValueError("CLAIM_DB_BOUND_HOLD")
    return path


def _principal_matches(resolve_principal, expected):
    value = resolve_principal()
    return type(value) is str and value == expected and PRINCIPAL.fullmatch(value) is not None


def _claim_existing(path, grant, expected_principal, resolve_principal):
    """Return True only after one exact existing grant is durably consumed.

    The trusted host is responsible for ACLs, provisioning, transport identity,
    clock accuracy and revocation. No model-supplied approval field is used.
    A commit error is propagated; the adapter treats it as unknown/no replay.
    """
    if not _principal_matches(resolve_principal, expected_principal):
        return False
    path = _safe_db(path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=1)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        try:
            # An exact schema avoids accidentally using a different ledger,
            # or a trigger/view that makes a consumed grant appear unused.
            schema = conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY name").fetchall()
            if schema != [("table", "revision_grants", "revision_grants", DDL)]:
                raise ValueError("CLAIM_SCHEMA_HOLD")
            now = adapter._utc_now()
            if not adapter._valid(grant, now) or not _principal_matches(resolve_principal, expected_principal):
                conn.rollback()
                return False
            result = conn.execute("UPDATE revision_grants SET consumed_utc=? "
                                  "WHERE grant_id=? AND grant_sha256=? AND principal=? "
                                  "AND revoked=0 AND consumed_utc IS NULL",
                                  (now.isoformat(timespec="microseconds"), grant.grant_id,
                                   grant_digest(grant), expected_principal))
            if result.rowcount != 1:
                conn.rollback()
                return False
            conn.commit()
            return True
        except BaseException:
            conn.rollback()
            raise


def bind_host_synthetic_probe(grant, *, claims_db, expected_principal, resolve_principal):
    """Host-only factory; returns one no-argument synthetic probe callable.

    The server's registration code must supply the authenticated request
    principal from trusted context, not tool arguments. This candidate does
    not register itself, issue grants, or authorize owner_snapshot_revision.
    """
    if (type(expected_principal) is not str or PRINCIPAL.fullmatch(expected_principal) is None
            or not callable(resolve_principal) or not adapter._valid(grant, adapter._utc_now())):
        raise ValueError("HOST_BINDING_HOLD")
    _safe_db(claims_db)
    call = adapter.bind_synthetic_probe(grant, lambda g: _claim_existing(
        claims_db, g, expected_principal, resolve_principal))

    def ucie_run_fixed_synthetic_revision():
        # Denial before the in-process one-shot latch: an unrelated principal
        # must not exhaust a legitimate owner's invocation by calling first.
        try:
            allowed = _principal_matches(resolve_principal, expected_principal)
        except Exception:
            allowed = False
        if not allowed:
            return dict(schema=SCHEMA, status="HOST_PRINCIPAL_DENIED",
                        native_verified=False, operating_database_writes=0,
                        production_adopted=False, automatic_scheduling=False)
        return call()

    return ucie_run_fixed_synthetic_revision
