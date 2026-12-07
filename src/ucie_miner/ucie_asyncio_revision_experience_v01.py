"""UCIE-only isolated revision experience journal; not a worker or release.

Append one real fixed-cohort result per exact reviewed identity. Negative
results consume their identity as well. Keep the legacy P11 tables unchanged.
Only an existing disposable UCIE installation directly under the system temp
folder is writable by this prototype. No arbitrary path, caller receipt,
source code, scheduler, production opt-in, or external transport is accepted.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

from . import ucie_asyncio_revision_review_v01 as review
from . import ucie_asyncio_revision_learning_v01 as bridge

SCHEMA = "UCIE_ASYNCIO_REVISION_EXPERIENCE_SANDBOX_V01"
TABLE = "p11_asyncio_revision_experience_v01"
DDL = ("CREATE TABLE " + TABLE + " (revision_id TEXT PRIMARY KEY NOT NULL, "
       "receipt_json TEXT NOT NULL, receipt_sha256 TEXT NOT NULL)")
MAX_RECORDS = 64
MAX_RECEIPT = 256000
PREFIX = "ucie_revision_sandbox_"
PINS = {
    "ucie_asyncio_revision_review_v01": "f8f6e3aa155d008ab5ca37adcef095c685e6c91350ac07d7357c2d3561809a24",
    "ucie_asyncio_revision_learning_v01": "b93861a82dc3e57ce30a8c6c1795d2997ce37cdb8fa95b6f8a680d0dc3968f7e",
    "ucie_asyncio_p11_readonly_v01": "9a5d422986b95ec523f74fe8f15723d4f0e7f17211a54d48a2f34b10841e6c26",
}
AUTHORITY_FLAGS = ("production_adopted", "auto_promoted", "rights_approved",
                   "independent_qa_verified", "release_authorized", "export_allowed")


class ExperienceError(ValueError):
    pass


def _require(ok, reason):
    if not ok:
        raise ExperienceError(reason)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _digest(value):
    return sha256(_canonical(value).encode("ascii")).hexdigest()


def _hex(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _file_pin(path):
    _require(not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))
             and path.is_file() and 1 <= path.stat().st_size <= 128000, "REVISION_SOURCE_PATH_HOLD")
    return sha256(path.read_bytes()).hexdigest()


def _cohort():
    """Rebuild expected identity from fixed fixtures, not observed detector outputs."""
    package = Path(review.__file__).absolute().parent
    for name, pin in {**review.PINNED_MODULES, **PINS}.items():
        _require(_file_pin(package / (name + ".py")) == pin, "REVISION_SOURCE_PIN_HOLD")
    modules = review._modules()
    cases = modules["ucie_asyncio_revision_fixtures_v01"].fixed_cases()
    rows = [dict(group=g, case_id=n, fixture_sha256=sha256(s.encode("utf-8")).hexdigest(),
                 expected_count=int(e)) for g, n, s, e in cases]
    _require(len(rows) == sum(review.CASE_COUNTS.values())
             and len({r["case_id"] for r in rows}) == len(rows)
             and len({r["fixture_sha256"] for r in rows}) == len(rows), "REVISION_COHORT_HOLD")
    return rows


def _runtime():
    return dict(implementation=sys.implementation.name, version=sys.version.split()[0], platform=sys.platform)


def _runtime_ok(r):
    return (type(r) is dict and set(r) == {"implementation", "version", "platform"}
            and r["implementation"] == "cpython" and r["platform"] in ("linux", "win32")
            and type(r["version"]) is str and re.fullmatch(r"3\.(13|15)\.\d+", r["version"]) is not None)


def _identity(cohort, runtime, implementation):
    _require(_runtime_ok(runtime) and _hex(implementation), "REVISION_RUNTIME_HOLD")
    review_id = _digest(dict(source_pins=review.PINNED_MODULES, cohort_sha256=_digest(cohort),
                             runtime=runtime, base_main=review.BASE_MAIN, schema=review.SCHEMA))
    return _digest([SCHEMA, PINS, implementation, review_id]), review_id


def _context_ok(c):
    if type(c) is not dict or set(c) != {"status", "related_matrix"}:
        return False
    if c["status"] == "NO_RELATED_MATRIX_IN_VERIFIED_VIEW":
        return c["related_matrix"] is None
    if c["status"] != "RELATED_HISTORICAL_OBSERVATION_ONLY":
        return False
    r = c["related_matrix"]
    return (type(r) is dict and set(r) == {"matrix_id", "receipt_sha256", "historical_matched_cases",
                                         "historical_mismatched_cases", "relation"}
            and _hex(r["matrix_id"]) and _hex(r["receipt_sha256"])
            and type(r["historical_matched_cases"]) is int and 1 <= r["historical_matched_cases"] <= 16
            and type(r["historical_mismatched_cases"]) is int and r["historical_mismatched_cases"] == 0
            and r["relation"] == "RELATED_SCOPE_NOT_PARENT_EVIDENCE_OR_APPROVAL")


def _validate_bundle(bundle, cohort, runtime, implementation):
    bridge._check_bundle(bundle)
    revision_id, review_id = _identity(cohort, runtime, implementation)
    r = bundle["receipt"]
    _require(bundle.get("review_id") == review_id and r.get("runtime") == runtime
             and r.get("base_main") == review.BASE_MAIN and r.get("base_blob") == review.BASE_BLOB
             and r.get("prior_receipt_sha256") == review.PRIOR_RECEIPT_SHA
             and r.get("cohort_sha256") == _digest(cohort)
             and r.get("independently_authenticated_history") is False
             and r.get("real_upstream_fix_verified") is False
             and bundle["machine"].get("expected_fixtures") == cohort, "REVISION_BUNDLE_ID_HOLD")
    _require(all(type(x.get(k)) is int and x[k] == 0
                 for x in (r, bundle) for k in ("network_requests", "operating_database_writes"))
             and bundle["machine"].get("rule_id") == review.RULE
             and bundle["machine"].get("candidate_module") == "ucie_miner.static_asyncio_resource_review_v04"
             and bundle.get("revision", {}).get("historical_receipt_valid_for_new_candidate") is False
             and bundle["revision"].get("operating_history_mutated") is False
             and bundle["revision"].get("retest_scheduled") is False
             and bundle["revision"].get("current_windows_validation") is False,
             "REVISION_ASSET_SCOPE_HOLD")
    rows = r.get("rows")
    keys = ("baseline_count", "v03_count", "candidate_count")
    _require(type(rows) is list and len(rows) == len(cohort), "REVISION_OBSERVATIONS_HOLD")
    totals = dict.fromkeys(keys, 0)
    regressions = 0
    for want, row in zip(cohort, rows, strict=True):
        _require(type(row) is dict and set(row) == set(want) | set(keys)
                 and all(type(row[k]) is type(v) and row[k] == v for k, v in want.items())
                 and all(type(row[k]) is int and 0 <= row[k] <= 20 for k in keys), "REVISION_OBSERVATION_HOLD")
        exact = {k: row[k] == want["expected_count"] for k in keys}
        for k in keys:
            totals[k] += exact[k]
        regressions += not exact["candidate_count"] and (exact["baseline_count"] or exact["v03_count"])
    _require(type(r.get("totals")) is dict and r["totals"] == totals
             and all(type(n) is int for n in r["totals"].values())
             and type(r.get("regressions")) is int
             and r["regressions"] == regressions, "REVISION_ARITHMETIC_HOLD")
    matched = totals["candidate_count"] == len(cohort) and regressions == 0
    _require(bundle["status"] == ("FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED" if matched else
                                 "REVISION_REGRESSION_HOLD"), "REVISION_OUTCOME_HOLD")
    return revision_id


def _exists(conn):
    row = conn.execute("SELECT type,sql FROM sqlite_master WHERE name=?", (TABLE,)).fetchone()
    if row is None:
        return False
    _require(row[0] == "table" and row[1] == DDL and conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='trigger' AND tbl_name=?", (TABLE,)).fetchone() is None,
        "REVISION_TABLE_SCHEMA_HOLD")
    return True


def _decode(raw):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            _require(k not in out, "REVISION_DUPLICATE_FIELD_HOLD")
            out[k] = v
        return out
    _require(type(raw) is str and 1 <= len(raw) <= MAX_RECEIPT, "REVISION_RECEIPT_SIZE_HOLD")
    return json.loads(raw, object_pairs_hook=unique)


def _utc(value):
    _require(isinstance(value, datetime) and value.tzinfo is not None and
             value.utcoffset() == timedelta(0), "REVISION_TIMESTAMP_HOLD")
    return value.isoformat(timespec="microseconds")


def _history(conn, cohort, implementation):
    """Validate retained records without repeating any detector trial."""
    if not _exists(conn):
        return []
    rows = conn.execute("SELECT revision_id,receipt_json,receipt_sha256 FROM " + TABLE +
                        " ORDER BY revision_id LIMIT ?", (MAX_RECORDS + 1,)).fetchall()
    _require(len(rows) <= MAX_RECORDS, "REVISION_CAPACITY_HOLD")
    out = []
    fields = {"schema", "revision_id", "observed_utc", "implementation_sha256", "review_source_pins",
              "runtime", "history_scope", "history_context", "bundle", "network_requests",
              "full_history_validated", "operating_database_writes", *AUTHORITY_FLAGS}
    for rid, raw, digest in rows:
        r = _decode(raw)
        _require(type(r) is dict and set(r) == fields and raw == _canonical(r) and _digest(r) == digest
                 and r["schema"] == SCHEMA and r["revision_id"] == rid
                 and r["implementation_sha256"] == implementation and r["review_source_pins"] == PINS
                 and r["history_scope"] == bridge.HISTORY_SCOPE and _context_ok(r["history_context"])
                 and _utc(datetime.fromisoformat(r["observed_utc"])) == r["observed_utc"]
                 and all(r[k] is False for k in (*AUTHORITY_FLAGS, "full_history_validated"))
                 and all(type(r[k]) is int and r[k] == 0 for k in ("network_requests", "operating_database_writes"))
                 and _validate_bundle(r["bundle"], cohort, r["runtime"], implementation) == rid,
                 "REVISION_RECEIPT_LINKAGE_HOLD")
        out.append({**r, "receipt_sha256": digest})
    return out


def _result(status, *, row=None, trial=0, writes=0):
    return dict(schema=SCHEMA, status=status, experience=row, fixed_trials_executed=trial,
                sandbox_ledger_writes=writes, operating_database_writes=0, network_requests=0,
                full_history_validated=False, historical_result_is_current_pass=False,
                automatic_scheduling=False, **dict.fromkeys(AUTHORITY_FLAGS, False))


def _record_locked(conn, *, now):
    """Internal: caller holds one IMMEDIATE transaction in disposable P11 DB."""
    _require(conn.in_transaction, "REVISION_TRANSACTION_REQUIRED")
    moment = _utc(now)
    cohort = _cohort()
    implementation = _file_pin(Path(__file__).absolute())
    runtime = _runtime()
    rid, _ = _identity(cohort, runtime, implementation)
    history = _history(conn, cohort, implementation)
    # The original reader checks current nominal/automatic matrix linkage.
    # Its read-only connection observes the same DB while the write lock is held.
    plan = bridge.prepare_review(include_history=True, run_fixed_trial=False)
    _require(bridge._sealed(plan) and plan["fixed_trial_called"] is False and plan["draft_assets"] is None,
             "REVISION_PLAN_LINKAGE_HOLD")
    if (plan["status"] != "REVIEW_PLAN_ONLY_NO_TRIAL" or not _context_ok(plan["history_context"])
            or plan["history_projection_scope"] != bridge.HISTORY_SCOPE):
        return _result("REVISION_CONTEXT_HELD_NO_TRIAL")
    old = next((r for r in history if r["revision_id"] == rid), None)
    if old is not None:
        return _result("REVISION_ALREADY_RECORDED_NO_RETEST", row=old)
    if len(history) >= MAX_RECORDS:
        return _result("REVISION_CAPACITY_HELD_NO_TRIAL")
    bundle = review.build_review_bundle()
    _require(_validate_bundle(bundle, cohort, runtime, implementation) == rid, "REVISION_RESULT_ID_HOLD")
    r = dict(schema=SCHEMA, revision_id=rid, observed_utc=moment, implementation_sha256=implementation,
             review_source_pins=dict(PINS), runtime=runtime, history_scope=bridge.HISTORY_SCOPE,
             history_context=plan["history_context"], bundle=bundle, network_requests=0,
             full_history_validated=False, operating_database_writes=0, **dict.fromkeys(AUTHORITY_FLAGS, False))
    raw, digest = _canonical(r), _digest(r)
    _require(len(raw) <= MAX_RECEIPT, "REVISION_RECEIPT_SIZE_HOLD")
    if not _exists(conn):
        conn.execute(DDL)
    conn.execute("INSERT INTO " + TABLE + " VALUES(?,?,?)", (rid, raw, digest))
    # Fail closed and rollback if the actual persisted bytes cannot be re-read.
    saved = next(x for x in _history(conn, cohort, implementation) if x["revision_id"] == rid)
    _require(saved == {**r, "receipt_sha256": digest}, "REVISION_READBACK_HOLD")
    status = ("REVISION_EXPERIENCE_RECORDED_REVIEW_ONLY" if bundle["status"] ==
              "FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED" else "REVISION_NEGATIVE_EXPERIENCE_RECORDED_HOLD")
    return _result(status, row=saved, trial=1, writes=1)


def _sandbox_db():
    # No production write permission exists in this V01 prototype.
    here = Path(__file__).absolute()
    root = here.parents[2]
    _require(root.name == "UCIE" and root.parent.name.startswith(PREFIX)
             and root.parent.parent.resolve() == Path(tempfile.gettempdir()).resolve()
             and not any(p.is_symlink() or p.is_junction() for p in (here, *here.parents)),
             "DISPOSABLE_UCIE_INSTALLATION_REQUIRED")
    from . import p11_closed_loop as p11, experience_application as exp
    from . import shared_core_authority as authority, ucie_asyncio_p11_readonly_v01 as reader
    _require(all(Path(m.__file__).absolute().parent == here.parent
                 for m in (p11, exp, authority, reader, review, bridge)), "SANDBOX_MODULE_ROOT_HOLD")
    _require(not authority.owner_runtime_requires_authority(root), "OWNER_RUNTIME_WRITE_FORBIDDEN")
    db, marker = p11._paths(root)
    _require(p11.enabled(root) and db.is_file() and db.stat().st_size <= 64000000
             and not any(p.is_symlink() or p.is_junction() for p in
                         (root / "runtime", db, marker, db.with_name(db.name+"-wal"), db.with_name(db.name+"-shm"))),
             "SANDBOX_P11_BOUNDARY_HOLD")
    _require(all(p.is_file() and p.stat().st_nlink == 1 and p.stat().st_size <= 64000000
                 for p in (db, db.with_name(db.name+"-wal"), db.with_name(db.name+"-shm")) if p.exists()),
             "SANDBOX_DATABASE_LINK_OR_SIZE_HOLD")
    return db


def run_one_sandbox(*, now=None):
    """Explicit one-shot development entry; never called by the live worker."""
    db = _sandbox_db()
    now = datetime.now(timezone.utc) if now is None else now
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True, timeout=1)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("BEGIN IMMEDIATE")
        try:
            result = _record_locked(conn, now=now)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    return result


def read_sandbox():
    """Read historical draft evidence without executing a trial or writing."""
    db = _sandbox_db()
    cohort, implementation = _cohort(), _file_pin(Path(__file__).absolute())
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=1)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        return _history(conn, cohort, implementation)
