"""P11 UCIE public-evidence -> first-party experience, opt-in closed loop.

This is bounded *experience-based experiment selection*, not model-weight
training or trusted third-party code ingestion. Only one anonymous GET per
5-minute collector opportunity, rotating exactly the 5 approved public GitHub
repos. Keep title HASH, merge identity and allowlisted tags, never source code,
PR title, payload text or private project data.

Public evidence is NOT a proven fix/usable skill. Local synthetic experiments
measure UCIE-authored alternatives, attach to an UNVERIFIED lead label and
feed only the next experiment/workload choice. No automatic rule approval,
signing, code deployment or production algorithm swap.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from .public_discovery import (
    SOURCES, public_feed_url, public_feed_get, discover_public_leads,
    DiscoveryError, CATEGORIES, classify_stage10_discovery_error,
)
from .capability_trials import evaluate_ucie_owned_recipe
from .p11_improvement_gate import (
    classify_existing, assess_new, ImprovementGateError,
    GOOD as IMPROVEMENT_GOOD, PROPOSAL as IMPROVEMENT_PROPOSAL,
)
from . import pending_queue as queue
from . import p11_rate_guard_v03 as rate_guard

SCHEMA = "UCIE_P11_PUBLIC_EXPERIENCE_CLOSED_LOOP_V1"
ERROR_TABLE = "p11_last_public_failure_v02"
PUBLIC_FAILURE_CLASSES = frozenset((
    "UPSTREAM_HTTP_429", "UPSTREAM_HTTP_403", "UPSTREAM_HTTP_OTHER",
    "UPSTREAM_NETWORK_FAILURE", "UPSTREAM_IO_OR_TIMEOUT",
    "PUBLIC_JSON_INVALID", "DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED",
    "OTHER_FAILURE",
))
DB_NAME = "ucie_p11_public_experience.sqlite3"
OPT_IN = "ucie_p11_closed_loop_opt_in.txt"
TOKEN = "UCIE_P11_PUBLIC_EXPERIENCE_OPT_IN_V1"
MAX_LEADS = 2400
MIN_GET_INTERVAL = timedelta(minutes=5)
# No new evidence for 30 minutes after >=10 successful GETs: cap redundant
# collection at one GET every 20 minutes; rotate approved sources unchanged.
# Any fetch failure retains the original 5-minute retry cooldown.
QUIET_AFTER = timedelta(minutes=30)
QUIET_GET_INTERVAL = timedelta(minutes=20)
QUIET_MIN_GETS = 10
RECIPES = {
    "SECURITY": "SKILL_TEST_AUTOMATION",
    "CRASH": "ENGINE_INCREMENTAL_BUILD",
    "REGRESSION": "LEARNING_FEEDBACK_LOOP",
    "COMPATIBILITY": "SKILL_TEST_AUTOMATION",
    "TESTING": "LEARNING_FEEDBACK_LOOP",
}
PRIORITIES = ("SECURITY", "CRASH", "REGRESSION", "COMPATIBILITY", "TESTING")
WORKLOADS = (128, 256, 512)


class P11Error(ValueError):
    pass


def _paths(root: Path) -> tuple[Path, Path]:
    root = Path(root)
    if (root.name.casefold() != "ucie" or root.is_symlink()
            or not root.is_dir()):
        raise P11Error("UCIE-only root required")
    runtime = root / "runtime"
    if not runtime.is_dir() or runtime.is_symlink():
        raise P11Error("UCIE runtime directory required")
    db, marker = runtime / DB_NAME, runtime / OPT_IN
    if db.is_symlink() or marker.is_symlink():
        raise P11Error("unsafe P11 file link")
    if db.exists() and not db.is_file():
        raise P11Error("unsafe P11 database")
    return db, marker


def _stamp(t: datetime) -> str:
    if not isinstance(t, datetime) or t.tzinfo is None:
        raise P11Error("timezone-aware timestamp required")
    if t.utcoffset() != timedelta(0):
        raise P11Error("UTC only")
    return t.isoformat(timespec="microseconds")


def _parse(stamp: str) -> datetime:
    if type(stamp) is not str or len(stamp) > 55:
        raise P11Error("invalid observed time")
    try:
        value = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        _stamp(value)
    except ValueError as exc:
        raise P11Error("invalid observed time") from exc
    return value


def enabled(root: Path) -> bool:
    db, marker = _paths(root)
    if not marker.exists():
        return False
    if not marker.is_file() or marker.stat().st_size > 100:
        raise P11Error("invalid P11 opt-in marker")
    if marker.read_text(encoding="utf-8").strip() != TOKEN:
        raise P11Error("invalid opt-in token")
    if not db.is_file():
        raise P11Error("P11 enabled without initialized database")
    return True


def _conn(root: Path, *, create: bool = False) -> sqlite3.Connection:
    db, _ = _paths(root)
    if not create and not enabled(root):
        raise P11Error("P11 not activated")
    conn = sqlite3.connect(str(db), isolation_level=None, timeout=0.25)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=250")
    return conn


def activate(root: Path) -> dict:
    """Idempotent explicit activation; not a scheduled task installation.

    If SQLite schema initialization fails, no opt-in marker is created.
    """
    db, marker = _paths(root)
    if marker.exists():
        if not enabled(root):
            raise P11Error("bad preexisting P11 marker")
        return status(root)
    if not queue._root(Path(root)).exists():
        raise P11Error("P10 queue must already be initialized")
    with closing(_conn(root, create=True)) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS cursor (
            slot INTEGER PRIMARY KEY CHECK(slot=1),
            source_index INTEGER NOT NULL CHECK(source_index BETWEEN 0 AND 4),
            last_attempt_at TEXT,
            last_attempt_failed INTEGER NOT NULL DEFAULT 0 CHECK(last_attempt_failed IN (0,1)),
            total_public_gets INTEGER NOT NULL CHECK(total_public_gets>=0)
        );
        INSERT OR IGNORE INTO cursor(slot,source_index,total_public_gets)
            VALUES(1,0,0);
        CREATE TABLE IF NOT EXISTS leads (
            source TEXT NOT NULL,
            pr_number INTEGER NOT NULL,
            merged_at TEXT NOT NULL,
            commit_sha TEXT,
            title_sha256 TEXT NOT NULL,
            tags TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            reviewed INTEGER NOT NULL DEFAULT 0 CHECK(reviewed IN (0,1)),
            PRIMARY KEY(source,pr_number)
        );
        CREATE TABLE IF NOT EXISTS experience (
            source TEXT NOT NULL,
            pr_number INTEGER NOT NULL,
            recipe TEXT NOT NULL,
            workload INTEGER NOT NULL,
            baseline_ops INTEGER NOT NULL,
            candidate_ops INTEGER NOT NULL,
            exact_equal INTEGER NOT NULL CHECK(exact_equal IN (0,1)),
            hypothesis_status TEXT NOT NULL CHECK(hypothesis_status IN (
                'SYNTHETIC_UNVERIFIED_PROMISING','NEEDS_REVIEW')),
            observed_at TEXT NOT NULL,
            receipt_sha256 TEXT NOT NULL,
            PRIMARY KEY(source,pr_number),
            FOREIGN KEY(source,pr_number)
                REFERENCES leads(source,pr_number)
        );
        CREATE INDEX IF NOT EXISTS leads_unreviewed
            ON leads(reviewed,observed_at,source,pr_number);
        """)
    fd, tmp = tempfile.mkstemp(prefix=".p11_optin_", suffix=".tmp",
                                dir=marker.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(TOKEN + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        # Existing P11 marker cannot be replaced without an explicit
        # operator choosing this mode. We checked absence above.
        if marker.exists():
            raise P11Error("concurrent opt-in marker appeared")
        os.replace(tmp, marker)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return {
        "schema": SCHEMA, "status": "P11_OPTED_IN_ISOLATED_LEDGER",
        "public_api_gets_this_call": 0,
        "scheduler_modified": False, "legacy_miner_modified": False,
        "auto_promoted": False, "model_weights_changed": False,
    }


def _record_public_failure(root: Path, *, index: int, attempt: str,
                           failure_class: str, error: BaseException,
                           now: datetime) -> None:
    """Commit only a first-party enum to P11's isolated ledger, never text.

    Called after the existing failed-attempt cursor reservation; refuses
    stale concurrent attempts and never performs a GET or touches P10.
    """
    if (type(index) is not int or not 0 <= index < len(SOURCES)
            or type(attempt) is not str
            or failure_class not in PUBLIC_FAILURE_CLASSES):
        raise P11Error("unapproved P11 failure receipt")
    with closing(_conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT source_index, last_attempt_at, last_attempt_failed "
            "FROM cursor WHERE slot=1").fetchone()
        if (row is None or row["source_index"] != index
                or row["last_attempt_at"] != attempt
                or row["last_attempt_failed"] != 1):
            raise P11Error("P11 failure receipt cursor drift")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS " + ERROR_TABLE + " ("
            "slot INTEGER PRIMARY KEY CHECK(slot=1),"
            "source_index INTEGER NOT NULL CHECK(source_index BETWEEN 0 AND 4),"
            "attempt_utc TEXT NOT NULL,"
            "failure_class TEXT NOT NULL CHECK(failure_class IN ("
            "'UPSTREAM_HTTP_429','UPSTREAM_HTTP_403','UPSTREAM_HTTP_OTHER',"
            "'UPSTREAM_NETWORK_FAILURE','UPSTREAM_IO_OR_TIMEOUT',"
            "'PUBLIC_JSON_INVALID','DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED',"
            "'OTHER_FAILURE')))"
        )
        conn.execute(
            "INSERT INTO " + ERROR_TABLE +
            "(slot,source_index,attempt_utc,failure_class) "
            "VALUES(1,?,?,?) ON CONFLICT(slot) DO UPDATE SET "
            "source_index=excluded.source_index,"
            "attempt_utc=excluded.attempt_utc,"
            "failure_class=excluded.failure_class",
            (index, attempt, failure_class))
        # RATE failure and the bounded classification are a SINGLE
        # SQLite commit, so no HTTP 403/429 can lose its pause receipt
        # while retaining only generic RETRYABLE_ERROR.
        prior = rate_guard.existing(conn)
        advice = rate_guard.calculate(error, now=now, prior=prior)
        if advice is not None:
            rate_guard.persist(conn, source_index=index,
                               attempt_utc=attempt, advice=advice)
        else:
            rate_guard.clear_on_success(conn)
        conn.execute("COMMIT")


def _shared_skip(status, reason):
    return {"schema": SCHEMA, "status": status, "reason": reason,
            "public_api_gets_this_call": 0, "new_unverified_leads": 0,
            "source_cursor_advanced": False, "auto_promoted": False}


def collect_one(root: Path, *, fetch=public_feed_get,
                now: datetime | None = None, shared_core_quota=None) -> dict:
    """Existing P10 worker/CLI entrypoint: guarded by default, no bootstrap."""
    from .shared_core_authority import approved, owner_runtime_requires_authority
    from .shared_core_quota import SharedCoreQuota, CoreQuotaHold
    from .worker import _single_instance
    root = Path(root)
    if not enabled(root):
        raise P11Error("P11 explicit opt-in required")
    if fetch is not public_feed_get:
        # Preserve the existing offline dependency-injection contract, never
        # allow alternate transport for the operating Windows root.
        if owner_runtime_requires_authority(root) or shared_core_quota is not None:
            raise P11Error("P11 operating transport cannot be replaced")
        return _collect_one_impl(root, fetch=fetch, now=now)
    if not approved(root, "p11"):
        return _shared_skip("P11_SHARED_CORE_OWNER_HOLD_NO_GET","OWNER_OPT_IN_REQUIRED")
    quota = shared_core_quota if shared_core_quota is not None else SharedCoreQuota(root)
    if (not isinstance(quota, SharedCoreQuota)
            or quota.root.resolve() != root.resolve()):
        raise P11Error("P11 shared CORE root mismatch")
    if (owner_runtime_requires_authority(root)
            and (now is not None or shared_core_quota is not None)):
        raise P11Error("P11 operating clock and quota cannot be replaced")
    with _single_instance(root / "runtime") as acquired:
        if not acquired:
            return _shared_skip("P11_SHARED_CORE_WAIT_NO_GET","BASE_OR_DEPENDENT_LOCK_BUSY")
        try:
            admission = quota.dependent_admission("P11")
        except (CoreQuotaHold, OSError):
            return _shared_skip("P11_SHARED_CORE_OWNER_HOLD_NO_GET","CORE_LEDGER_UNAVAILABLE")
        if not admission["admitted_preview"]:
            state = quota.inspect()
            sticky = (state["phase"] == "ABSENT" or
                      state["phase"] == "HOLD" and state["reason"] not in
                      ("STALE_WINDOW","LOW_CORE_REMAINING"))
            return _shared_skip("P11_SHARED_CORE_OWNER_HOLD_NO_GET" if sticky else
                                "P11_SHARED_CORE_WAIT_NO_GET",admission["reason"])
        return _collect_one_impl(root, fetch=fetch, now=now, shared_core_quota=quota)


def _collect_one_impl(root: Path, *, fetch, now=None, shared_core_quota=None) -> dict:
    """One GET maximum, one source per 5-minute opportunity, round robin.

    A failed or malformed source does not advance the cursor; recorded attempt
    throttles repeated 429s. Any exception is surfaced to P10's per-job
    PENDING retry handler rather than blocking a different worker.
    """
    now = datetime.now(timezone.utc) if now is None else now
    time_value = _stamp(now)
    if not enabled(root):
        raise P11Error("P11 explicit opt-in required")
    # Under the P10 single-job lease there is one collector at a time;
    # the first tiny transaction reserves the last attempt, including 429.
    with closing(_conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            "SELECT source_index,last_attempt_at,last_attempt_failed,total_public_gets FROM cursor "
            "WHERE slot=1").fetchone()
        if cursor is None:
            raise P11Error("missing P11 cursor")
        previous = cursor["last_attempt_at"]
        rate = rate_guard.view(conn, source_index=cursor["source_index"],
                               now=now)
        if rate["active"]:
            conn.execute("COMMIT")
            return {
                "schema": SCHEMA,
                "status": "P11_UPSTREAM_RATE_PAUSED_NO_GET",
                "public_api_gets_this_call": 0,
                "rate_pause_reason": rate["reason"],
                "rate_pause_until_utc": rate["not_before_utc"],
                "rate_owner_review_required": rate["owner_review_required"],
                "new_unverified_leads": 0,
                "source_cursor_advanced": False,
                "auto_promoted": False,
            }
        # Source-neutral, no-new-evidence idle backoff. Reuse the existing
        # ledger/cursor only: NO schema migration, no extra API request.
        # Pending experiments and failed sources always use the base cadence.
        latest_new = conn.execute(
            "SELECT MAX(observed_at) FROM leads").fetchone()[0]
        pending = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE reviewed=0").fetchone()[0]
        quiet = (
            cursor["last_attempt_failed"] == 0
            and cursor["total_public_gets"] >= QUIET_MIN_GETS
            and (latest_new is None or now >= _parse(latest_new) + QUIET_AFTER)
            and _only_coverage_deferred(conn,pending)
        )
        interval = QUIET_GET_INTERVAL if quiet else MIN_GET_INTERVAL
        if previous and now < _parse(previous) + interval:
            conn.execute("COMMIT")
            # Never acknowledge a failed API fetch as a completed job only
            # because the retry cooldown has not elapsed. P10 keeps this
            # source job PENDING; other independent jobs still proceed.
            return {
                "schema": SCHEMA,
                "status": ("P11_FAILED_SOURCE_REMAINS_PENDING" if
                           cursor["last_attempt_failed"] else
                           "P11_RATE_WINDOW_NOT_DUE"),
                "public_api_gets_this_call": 0,
                "unverified_new_leads": 0,
                "quiet_collection_backoff": quiet,
                "interval_minutes": int(interval.total_seconds() // 60),
                "auto_promoted": False,
            }
        selected = cursor["source_index"]
        if shared_core_quota is None:
            conn.execute("UPDATE cursor SET last_attempt_at=?,last_attempt_failed=1 "
                         "WHERE slot=1", (time_value,))
        conn.execute("COMMIT")
    marked = shared_core_quota is None
    def mark_attempt():
        nonlocal marked
        with closing(_conn(root)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            changed = conn.execute(
                "UPDATE cursor SET last_attempt_at=?,last_attempt_failed=1 "
                "WHERE slot=1 AND source_index=? AND last_attempt_at IS ? "
                "AND last_attempt_failed=? AND total_public_gets=?",
                (time_value, selected, previous, cursor["last_attempt_failed"],
                 cursor["total_public_gets"]))
            if changed.rowcount != 1:
                raise P11Error("P11 cursor drift before HTTP")
            conn.execute("COMMIT")
        marked = True
    source = SOURCES[selected]
    # Existing first-party exact allowlisted route and redirect-denying GET.
    try:
        if shared_core_quota is not None:
            payload = fetch(public_feed_url(source), core_quota=shared_core_quota,
                            core_role="P11", before_http=mark_attempt)
        else:
            payload = fetch(public_feed_url(source))
        extracted = discover_public_leads(payload, source=source, now=now)
        if (extracted.get("schema") != "UCIE_APPROVED_PUBLIC_DISCOVERY_V1"
                or extracted.get("source") != source
                or type(extracted.get("leads")) is not list
                or extracted.get("raw_text_retained") is not False
                or extracted.get("proposals_promoted") != 0):
            raise P11Error("original discovery contract changed")
        leads = extracted["leads"]
        for row in leads:
            if (row["source"] != source or row["status"] != "UNVERIFIED_PUBLIC_LEAD"
                    or not isinstance(row["tags"], list)
                    or any(tag not in CATEGORIES for tag in row["tags"])
                    or len(row["title_sha256"]) != 64):
                raise P11Error("untrusted candidate outside source contract")
    except Exception as exc:
        # The historical RETRYABLE_ERROR loses its cause; from this point
        # forward retain only a closed-vocabulary category. No raw exception
        # message, URL, response body, PR title, or credentials are stored.
        if shared_core_quota is not None and not marked:
            # A race/hold before reservation or before committing the attempt
            # does not advance cursor, consume retry cadence or invent a GET.
            return _shared_skip("P11_SHARED_CORE_WAIT_NO_GET","CORE_PRE_GET_DENIED")
        failure_class = classify_stage10_discovery_error(exc)
        _record_public_failure(root, index=selected, attempt=time_value,
                               failure_class=failure_class, error=exc,
                               now=now)
        raise
    added = 0
    with closing(_conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        before = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        known = {(r["source"], r["pr_number"]) for r in conn.execute(
            "SELECT source,pr_number FROM leads WHERE source=?", (source,))}
        if before + sum((source, r["pr_number"]) not in known for r in leads) > MAX_LEADS:
            raise P11Error("P11 bounded candidate ledger full")
        for lead in leads:
            try:
                result = conn.execute(
                    "INSERT OR IGNORE INTO leads"
                    "(source,pr_number,merged_at,commit_sha,title_sha256,"
                    "tags,observed_at) VALUES(?,?,?,?,?,?,?)",
                    (source, lead["pr_number"], lead["merged_at"],
                     lead["merge_commit_sha"], lead["title_sha256"],
                     json.dumps(lead["tags"], separators=(",", ":")),
                     time_value))
            except sqlite3.Error as exc:
                raise P11Error("failed first-party metadata insert") from exc
            added += result.rowcount
        # A truly completed public GET clears prior rate pause in the same
        # transaction that advances the validated source cursor.
        rate_guard.clear_on_success(conn)
        # Advance only after the validated metadata and deduping have committed.
        conn.execute("UPDATE cursor SET source_index=?,last_attempt_failed=0,"
                     "total_public_gets=total_public_gets+1 WHERE slot=1",
                     ((selected + 1) % len(SOURCES),))
        conn.execute("COMMIT")
    return {
        "schema": SCHEMA, "status": "P11_PUBLIC_HASH_METADATA_STAGED_UNVERIFIED",
        "source_id": "repo:" + source,
        "public_api_gets_this_call": 1, "public_api_gets_upper_bound": 1,
        "new_unverified_leads": added,
        "titles_or_upstream_code_retained": False,
        "original_miner_modified": False, "auto_promoted": False,
    }


def _select_novel_workload(rows, feedback):
    """Bounded coverage-first plan. No synthetic PASS is created by a skip."""
    import re
    if (type(rows) is not list or len(rows)>MAX_LEADS
            or feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
            or feedback.get("recommendations_available") is not True
            or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
            or feedback.get("receipt_hash_unmatched")!=0):
        raise P11Error("P11 learning history linkage held")
    advice={item["purpose_code"]:item for item in feedback["recipes"]}
    if len(advice)!=3 or set(advice)!=set(RECIPES.values()):
        raise P11Error("P11 learning recipe coverage mismatch")
    identities=feedback["experience_items"]
    if (len(identities)!=feedback["recorded_experiments"]
            or len({item["experience_id"] for item in identities})!=len(identities)):
        raise P11Error("P11 learning receipt identity mismatch")
    fingerprint=sha256(json.dumps(sorted(item["experience_id"] for item in identities),
                                  separators=(",",":")).encode("ascii")).hexdigest()
    counts={"eligible":0,"coverage_deferred":0,"regression_held":0,"missing_revision":0}
    candidates=[]
    seen=set()
    for row in rows:
        if (row["source"] not in SOURCES or type(row["pr_number"]) is not int
                or row["pr_number"]<1
                or type(row["title_sha256"]) is not str
                or re.fullmatch("[a-f0-9]{64}",row["title_sha256"]) is None
                or type(row["tags"]) is not str or len(row["tags"])>300
                or _parse(row["merged_at"])>_parse(row["observed_at"])):
            raise P11Error("invalid pending public lead identity")
        key=(row["source"],row["pr_number"])
        if key in seen:
            raise P11Error("duplicate pending public lead identity")
        seen.add(key)
        tags=json.loads(row["tags"])
        if (type(tags) is not list or any(type(t) is not str or t not in CATEGORIES for t in tags)
                or len(set(tags))!=len(tags)):
            raise P11Error("invalid pending public lead tags")
        tag=next((t for t in PRIORITIES if t in tags),None)
        if tag is None:
            raise P11Error("no supported public lead recipe")
        if row["commit_sha"] is None:
            # Preserve the metadata, but do not create an experience which
            # cannot satisfy the existing source-revision receipt contract.
            counts["missing_revision"]+=1
            continue
        if type(row["commit_sha"]) is not str or re.fullmatch("[a-f0-9]{40}",row["commit_sha"]) is None:
            raise P11Error("invalid pending merge identity")
        recipe=RECIPES[tag]
        decision=advice[recipe]
        if decision["held_by_existing_gate"]:
            counts["regression_held"]+=1
        elif decision["recommended_next_action"]=="SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER":
            counts["coverage_deferred"]+=1
        elif (decision["recommended_next_action"]=="TEST_UNOBSERVED_NOMINAL_WORKLOAD"
              and decision["recommended_workload"] in WORKLOADS
              and decision["recommended_workload"] not in decision["positive_nominal_workloads"]):
            counts["eligible"]+=1
            candidates.append((PRIORITIES.index(tag),_parse(row["observed_at"]),
                               row["source"],row["pr_number"],row,recipe,
                               decision["recommended_workload"]))
        else:
            raise P11Error("invalid existing learning advice")
    best=min(candidates,key=lambda item:item[:4]) if candidates else None
    return {"best":None if best is None else best[4],
            "recipe":None if best is None else best[5],
            "workload":None if best is None else best[6],
            "counts":counts,"history_sha256":fingerprint,
            "held_recipes":sorted(code for code,item in advice.items()
                                  if item["held_by_existing_gate"])}


def _learning_selection(conn):
    """One existing P11 transaction; inspect the entire bounded backlog.

    Do not starve an eligible lead behind 60 deferred leads. Receipt checks
    reuse the existing R2/R3 reader, not a second trust implementation.
    """
    rows=[dict(row) for row in conn.execute(
        "SELECT source,pr_number,merged_at,commit_sha,title_sha256,tags,observed_at "
        "FROM leads WHERE reviewed=0 ORDER BY observed_at,source,pr_number LIMIT ?",
        (MAX_LEADS+1,)).fetchall()]
    if not rows:
        return None
    if len(rows)>MAX_LEADS:
        raise P11Error("P11 pending lead bound exceeded")
    from .experience_application import _p11_feedback_from_connection
    feedback=_p11_feedback_from_connection(conn,include_records=True)
    if (conn.execute("SELECT COUNT(*) FROM leads WHERE reviewed=1").fetchone()[0]
            !=feedback["recorded_experiments"]):
        raise P11Error("P11 reviewed/experience count mismatch")
    return _select_novel_workload(rows,feedback)


def _only_coverage_deferred(conn,pending):
    """Retain original idle backoff for coverage-only deferred leads.

    Never treat held/invalid/missing-revision/eligible leads as quiet.
    A learning-data error leaves the original conservative cadence intact.
    """
    if pending==0:
        return True
    try:
        plan=_learning_selection(conn)
        return (plan is not None and plan["best"] is None
                and plan["counts"]["coverage_deferred"]==pending)
    except (ValueError,KeyError,TypeError,sqlite3.Error):
        return False


def learn_one(root: Path, *, now: datetime | None = None) -> dict:
    """One new nominal workload when justified; otherwise preserve the leads.

    Already-observed nominal conditions are not claimed to be identical
    executable revisions. A new hypothesis needs a separately reviewed
    recipe/workload. Historical errors hold only their recipe.
    """
    now=datetime.now(timezone.utc) if now is None else now
    moment=_stamp(now)
    if not enabled(root):
        raise P11Error("P11 explicit opt-in required")
    from .shared_core_authority import approved, owner_runtime_requires_authority
    if owner_runtime_requires_authority(root) and not approved(root, "p11"):
        return {"schema":SCHEMA,"status":"P11_IMPROVEMENT_REVIEW_HOLD_NO_GO",
                "reason":"OWNER_OPT_IN_REQUIRED","new_experiments":0,
                "experience_ledger_writes":0,"network_requests":0,
                "auto_promoted":False,"production_algorithm_changed":False}
    with closing(_conn(root)) as conn:
        conn.execute("BEGIN")
        plan=_learning_selection(conn)
        conn.execute("COMMIT")
    if plan is None or plan["best"] is None:
        from .experience_application import run_one_operation_matrix
        try:
            matrix=run_one_operation_matrix(root,now=now)
        except (ValueError,OSError,sqlite3.Error,KeyError,TypeError) as exc:
            # A separately held matrix path does not fabricate an experience,
            # retry a failed rule or turn an ordinary learning hold into a
            # scheduler failure. Legacy R5 eligible work still has priority.
            return {"schema":SCHEMA,"status":"P11_IMPROVEMENT_REVIEW_HOLD_NO_GO",
                    "reason":"OPERATION_MATRIX_REVIEW_HELD",
                    "error_type":type(exc).__name__,"new_experiments":0,
                    "experience_ledger_writes":0,"network_requests":0,
                    "auto_promoted":False,"production_algorithm_changed":False}
        if matrix is not None:
            # Preserve the existing P10 successful-completion contract.
            # This is NOT a nominal synthetic performance experiment, and
            # a recorded negative matrix is not a successful classifier.
            return {"schema":SCHEMA,"status":"P11_FIRST_PARTY_EXPERIENCE_RECORDED_NO_GO",
                    "experience_kind":"UCIE_OPERATION_CONTRACT_MATRIX",
                    "matrix_id":matrix["selected"]["matrix_id"],
                    "matrix_family":matrix["selected"]["family"],
                    "experiment_receipt_sha256":matrix["receipt_sha256"],
                    "matrix_outcome":matrix["trial"]["status"],
                    "matched_cases":matrix["trial"]["matched_cases"],
                    "mismatched_cases":matrix["trial"]["mismatched_cases"],
                    "next_run_uses_prior_experience":True,
                    "new_operation_matrix_trials":1,"new_nominal_experiments":0,
                    "experience_ledger_writes":1,"network_requests":0,
                    "production_algorithm_changed":False,"auto_promoted":False,
                    "approved_skill_count":0,"v1_accepted":False}
        # After the original nominal and source-linked matrix work, use
        # the existing reviewed comparison experience for one new typed
        # compositional improvement. No live reviewer is replaced.
        from .operation_improvement_learning import run_one as improve_one
        try:
            # Legacy isolated roots have no installed comparison context.
            # Keep their original no-work behavior; the exact-root check
            # inside the new learner remains fail-closed for direct calls.
            improvement=(improve_one(root,now=now)
                         if Path(root).resolve()==Path(__file__).resolve().parents[2] else None)
        except (ValueError,OSError,sqlite3.Error,KeyError,TypeError) as exc:
            return {"schema":SCHEMA,"status":"P11_IMPROVEMENT_REVIEW_HOLD_NO_GO",
                    "reason":"COMPOSITIONAL_IMPROVEMENT_REVIEW_HELD",
                    "error_type":type(exc).__name__,"new_experiments":0,
                    "experience_ledger_writes":0,"network_requests":0,
                    "auto_promoted":False,"production_algorithm_changed":False}
        if improvement is not None:
            trial=improvement["trial"]
            return {"schema":SCHEMA,"status":"P11_FIRST_PARTY_EXPERIENCE_RECORDED_NO_GO",
                    "experience_kind":"UCIE_COMPOSITIONAL_IMPROVEMENT",
                    "hypothesis_id":improvement["hypothesis_id"],"domain":improvement["domain"],
                    "experiment_receipt_sha256":improvement["receipt_sha256"],
                    "comparison_outcome":trial["status"],"baseline_exact":trial["baseline_exact"],
                    "candidate_exact":trial["candidate_exact"],"corrected_cases":trial["corrected_cases"],
                    "regressions":trial["regressions"],"next_run_uses_prior_experience":True,
                    "new_compositional_trials":1,"new_nominal_experiments":0,
                    "experience_ledger_writes":1,"network_requests":0,"auto_promoted":False,
                    "production_algorithm_changed":False,"approved_skill_count":0,"v1_accepted":False}
    if plan is None:
        return {"schema":SCHEMA,"status":"P11_NO_NEW_UNVERIFIED_LEADS",
                "new_experiments":0,"network_requests":0,"auto_promoted":False}
    if plan["best"] is None:
        # Existing P10 recognizes this as a non-error review hold. Preserve
        # all unreviewed leads; do not fabricate a new trial or reviewed row.
        return {"schema":SCHEMA,"status":"P11_IMPROVEMENT_REVIEW_HOLD_NO_GO",
                "reason":"NO_NOVEL_ELIGIBLE_NOMINAL_WORKLOAD",
                "pending_lead_dispositions":plan["counts"],
                "held_first_party_recipes":plan["held_recipes"],
                "new_experiments":0,"improvement_proposals_written":0,
                "experience_ledger_writes":0,"network_requests":0,
                "auto_promoted":False,"production_algorithm_changed":False}
    best,recipe,rows_count=plan["best"],plan["recipe"],plan["workload"]
    if _parse(best["observed_at"])>now:
        raise P11Error("selected lead observed after experiment time")
    outcome = evaluate_ucie_owned_recipe(
        recipe, rows=rows_count, queries=24, repeats=2)
    gate = assess_new(outcome, recipe=recipe, workload=rows_count)
    equal = outcome["exact_result_equivalence_observed"] is True
    improvement = gate["decision"] == IMPROVEMENT_PROPOSAL
    hyp = gate["hypothesis_status"]
    canonical = json.dumps({
        "source": best["source"], "pr_number": best["pr_number"],
        "merge_sha": best["commit_sha"], "title_sha256": best["title_sha256"],
        "recipe_id": outcome["recipe_id"], "workload_sha256": outcome["workload_sha256"],
        "exact_equal": equal, "baseline_ops": outcome["baseline_operations"],
        "candidate_ops": outcome["candidate_operations_including_setup"],
        "review_status": hyp,
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = sha256(canonical.encode("ascii")).hexdigest()
    with closing(_conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Revalidate all receipt identities and the selected workload while
        # holding the write lock; concurrent trials cannot commit a duplicate
        # nominal cell or attach a result to changed public metadata.
        current=_learning_selection(conn)
        if (current is None or current["best"]!=best
                or current["recipe"]!=recipe or current["workload"]!=rows_count
                or current["history_sha256"]!=plan["history_sha256"]):
            raise P11Error("learning plan changed during isolated experiment")
        conn.execute(
            "INSERT INTO experience(source,pr_number,recipe,workload,"
            "baseline_ops,candidate_ops,exact_equal,hypothesis_status,"
            "observed_at,receipt_sha256) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (best["source"], best["pr_number"], recipe, rows_count,
             outcome["baseline_operations"],
             outcome["candidate_operations_including_setup"], int(equal),
             hyp, moment, digest))
        # Atomic with P11 experiment + reviewed state. Existing opt-in P11
        # roots migrate lazily on the next NEW trial; 65 historical trials
        # remain historical, never backfilled as new improvement evidence.
        conn.execute("""CREATE TABLE IF NOT EXISTS improvement_review (
            source TEXT NOT NULL, pr_number INTEGER NOT NULL,
            receipt_sha256 TEXT NOT NULL,
            recipe TEXT NOT NULL, workload INTEGER NOT NULL,
            decision TEXT NOT NULL CHECK(decision IN (
                'FIRST_PARTY_RETEST_PROPOSAL_NOT_ADOPTED',
                'FIRST_PARTY_REGRESSION_HOLD_NO_GO')),
            mismatches INTEGER NOT NULL CHECK(mismatches>=0),
            operation_reduction_ppm INTEGER NOT NULL
                CHECK(operation_reduction_ppm BETWEEN 0 AND 1000000),
            observed_at TEXT NOT NULL,
            PRIMARY KEY(source,pr_number)
        )""")
        conn.execute(
            "INSERT INTO improvement_review VALUES (?,?,?,?,?,?,?,?,?)",
            (best["source"], best["pr_number"], digest,
             recipe, rows_count, gate["decision"],
             gate["mismatched_queries"],
             gate["relative_operation_reduction_ppm"], moment))
        conn.execute(
            "UPDATE leads SET reviewed=1 WHERE source=? AND pr_number=?",
            (best["source"], best["pr_number"]))
        conn.execute("COMMIT")
    return {
        "schema": SCHEMA, "status": "P11_FIRST_PARTY_EXPERIENCE_RECORDED_NO_GO",
        "source_id": "repo:" + best["source"],
        "experiment_receipt_sha256": digest,
        "recipe": recipe, "workload": rows_count,
        "exact_result_equivalence": equal,
        "synthetic_operations_reduced": improvement,
        "next_run_uses_prior_experience": True,
        "learning_selection_policy": "COVERAGE_FIRST_NOMINAL_V01",
        "pending_lead_dispositions_before_trial": plan["counts"],
        "improvement_gate_decision": gate["decision"],
        "improvement_proposal_created": improvement,
        "improvement_review_records_written": 1,
        "improvement_operation_reduction_ppm":
            gate["relative_operation_reduction_ppm"],
        "production_algorithm_changed": False,
        "experience_ledger_writes": 1, "network_requests": 0,
        "original_miner_modified": False,
        "model_weights_changed": False, "auto_promoted": False,
        "approved_skill_count": 0, "v1_accepted": False,
    }


def status(root: Path) -> dict:
    """Read only; do not create P11 marker or SQLite DB."""
    db, _ = _paths(root)
    if not enabled(root):
        return {
            "schema": SCHEMA, "status": "P11_NOT_ENABLED_READ_ONLY",
            "new_experiences": 0, "api_calls_this_request": 0,
            "auto_promoted": False,
        }
    with closing(sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True,
                                 timeout=0.25)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        cursor = conn.execute(
            "SELECT source_index,last_attempt_at,last_attempt_failed,total_public_gets FROM cursor"
        ).fetchone()
        leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        unchecked = conn.execute(
            "SELECT COUNT(*) FROM leads WHERE reviewed=0").fetchone()[0]
        events = conn.execute("SELECT COUNT(*) FROM experience").fetchone()[0]
        good = conn.execute(
            "SELECT COUNT(*) FROM experience WHERE exact_equal=1").fetchone()[0]
        last_new = conn.execute(
            "SELECT MAX(observed_at) FROM leads").fetchone()[0]
        has_reviews = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' "
            "AND name='improvement_review'").fetchone()[0] == 1
        if has_reviews:
            review_rows = conn.execute(
                "SELECT decision,COUNT(*) FROM improvement_review "
                "GROUP BY decision").fetchall()
            review_counts = {r[0]: r[1] for r in review_rows}
        else:
            review_counts = {}
        has_failure = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (ERROR_TABLE,)).fetchone() is not None
        failure_row = (
            conn.execute("SELECT source_index,attempt_utc,failure_class "
                         "FROM " + ERROR_TABLE + " WHERE slot=1").fetchone()
            if has_failure else None
        )
        now=datetime.now(timezone.utc)
        rate_info = rate_guard.view(conn,source_index=cursor[0],now=now)
        quiet = (
            cursor[2] == 0 and cursor[3] >= QUIET_MIN_GETS
            and (last_new is None or now >= _parse(last_new) + QUIET_AFTER)
            and _only_coverage_deferred(conn,unchecked)
        )
        conn.execute("COMMIT")
    interval = QUIET_GET_INTERVAL if quiet else MIN_GET_INTERVAL
    next_due = (
        _stamp(_parse(cursor[1]) + interval) if cursor[1] else None
    )
    if rate_info["active"]:
        if rate_info["owner_review_required"]:
            next_due = None  # No unattended GET for ambiguous 403/headers.
        elif rate_info["not_before_utc"] is not None:
            if next_due is None or _parse(next_due) < _parse(
                    rate_info["not_before_utc"]):
                next_due = rate_info["not_before_utc"]
    return {
        "schema": SCHEMA,
        "status": "P11_PUBLIC_EVIDENCE_EXPERIENCE_READ_ONLY",
        "sources": len(SOURCES), "next_source_id": "repo:" + SOURCES[cursor[0]],
        "last_public_attempt_utc": cursor[1],
        "last_public_attempt_failed": bool(cursor[2]),
        "last_failed_public_attempt_category": (
            failure_row[2] if (cursor[2] and failure_row is not None
                               and failure_row[0] == cursor[0]
                               and failure_row[1] == cursor[1]
                               and failure_row[2] in PUBLIC_FAILURE_CLASSES)
            else ("HISTORICAL_CAUSE_NOT_RECORDED" if cursor[2] else None)
        ),
        "quiet_collection_backoff": quiet,
        "effective_interval_minutes": int(interval.total_seconds() // 60),
        "next_public_get_due_utc": next_due,
        "rate_guard_active": rate_info["active"],
        "rate_guard_reason": rate_info["reason"],
        "rate_guard_not_before_utc": rate_info["not_before_utc"],
        "rate_guard_owner_review_required":
            rate_info["owner_review_required"],
        "public_rate_budget_independently_verified": False,
        "total_successful_public_gets": cursor[3],
        "unverified_leads": leads, "awaiting_synthetic_experiment": unchecked,
        "unreviewed_count_includes_deferred_leads": True,
        "first_party_experiences": events, "synthetic_equivalence_observed": good,
        "improvement_review_record_count": sum(review_counts.values()),
        "first_party_retest_proposals_not_adopted":
            review_counts.get("FIRST_PARTY_RETEST_PROPOSAL_NOT_ADOPTED", 0),
        "first_party_regression_holds":
            review_counts.get("FIRST_PARTY_REGRESSION_HOLD_NO_GO", 0),
        "prior_experience_auto_backfilled": False,
        "production_improvements_auto_applied": 0,
        "approved_rules": 0, "approved_skills": 0,
        "network_requests": 0, "auto_promoted": False,
        "production_algorithm_changed": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="UCIE P11 source metadata + synthetic experience")
    p.add_argument("--ucie-root", required=True, type=Path)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--status", action="store_true")
    modes.add_argument("--activate", action="store_true")
    modes.add_argument("--collect", action="store_true")
    modes.add_argument("--learn", action="store_true")
    args = p.parse_args()
    try:
        if args.status:
            result = status(args.ucie_root)
        elif args.activate:
            result = activate(args.ucie_root)
        elif args.collect:
            result = collect_one(args.ucie_root)
        else:
            result = learn_one(args.ucie_root)
    except (P11Error, ImprovementGateError, DiscoveryError,
            sqlite3.Error, OSError, ValueError) as exc:
        result = {
            "schema": SCHEMA, "status": "P11_FAIL_CLOSED",
            "error_type": type(exc).__name__, "auto_promoted": False,
            "scheduler_modified": False,
        }
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "P11_FAIL_CLOSED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
