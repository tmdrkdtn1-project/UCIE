"""UCIE V2 review-only immutable-by-contract Virtual Library revision history.

Bounded, independently hash-checked snapshots of UCIE original library bundles.
A chain is tamper-evident against accidental changes, NOT authenticated proof
of origin. A separately owner-designated scratch store can persist snapshots;
never touch the operating SQLite, customer data, scheduler or source registry.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

from .ucie_v2_original_library_assets_v01 import (
    SCHEMA as ASSET_SCHEMA, BUNDLE_ID, _digest as asset_digest,
)
from .ucie_v2_revision_impact_v01 import PINS, PY_BOOK, GIT_BOOK, MCP_ASSET

SCHEMA = "UCIE_V2_REVIEW_HISTORY_LEDGER_V01"
ENTRY_SCHEMA = "UCIE_V2_REVIEW_HISTORY_EVENT_V01"
MAX_ENTRIES = 32
MAX_JSON_BYTES = 512_000
STORE_FILENAME = "ucie_v2_review_history.json"
STORE_MARKER = ".ucie_v2_review_store"
STORE_MARKER_VALUE = "UCIE_V2_REVIEW_STORE_ONLY_V01\n"
STATES = (
    "REVIEW_ACTIVE_UNVERIFIED",
    "REVIEW_HOLD_CANDIDATE_SOURCE_CHANGE",
    "REVIEW_HOLD_INCOMPLETE_PAIRED_FIXTURE",
)
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class ReviewHistoryError(ValueError):
    """Never interpret a changed review receipt as approved evidence."""


def _hash(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False
                             ).encode("utf-8")).hexdigest()


def new_review_history() -> dict:
    base = {"schema": SCHEMA, "bundle_id": BUNDLE_ID, "events": [],
            "record_count": 0, "latest_hash": None, "history_persisted": False,
            "rights_approved": False, "customer_release_authorized": False,
            "independent_qa_verified": False}
    return {**base, "content_sha256": _hash(base)}


def _validate_bundle(bundle: object) -> None:
    if type(bundle) is not dict or set(bundle) != {
        "schema", "bundle_id", "chapter", "machine", "revision",
        "synthetic_transfer_status", "source_facts_independently_verified",
        "real_upstream_tested", "actual_human_evidence",
        "independent_qa_verified", "rights_approved", "release_authorized",
        "automatic_training", "automatic_promotion", "automatic_distribution",
        "network_requests", "operating_database_writes", "content_sha256",
    }:
        raise ReviewHistoryError("unapproved or incomplete library bundle")
    chapter, machine, revision = (bundle.get("chapter"),
                                   bundle.get("machine"), bundle.get("revision"))
    if any(type(x) is not dict for x in (chapter, machine, revision)):
        raise ReviewHistoryError("library assets missing")
    digest = bundle.get("content_sha256")
    if (type(digest) is not str or not HEX64.fullmatch(digest)
            or digest != asset_digest({k:v for k,v in bundle.items()
                                      if k != "content_sha256"})
            or bundle.get("schema") != ASSET_SCHEMA
            or bundle.get("bundle_id") != BUNDLE_ID
            or chapter.get("asset_kind") !=
                "UCIE_ORIGINAL_HUMAN_SKILLBOOK_CHAPTER_DRAFT"
            or type(chapter.get("text")) is not str
            or sha256(chapter["text"].encode("utf-8")).hexdigest()
                  != chapter.get("text_sha256")
            or chapter.get("publication_status") != "REVIEW_ONLY_NOT_APPROVED"
            or machine.get("asset_kind") !=
                "UCIE_FIRST_PARTY_MACHINE_ENGINE_TEST_CONTRACT"
            or machine.get("runtime_execution_enabled") is not False
            or machine.get("external_code_execution_allowed") is not False
            or machine.get("rights_approved") is not False
            or machine.get("independent_qa_verified") is not False
            or machine.get("export_allowed") is not False
            or machine.get("autonomous_training_enabled") is not False
            or machine.get("source_hypothesis_sha256") !=
                revision.get("previous_hypothesis_sha256")
            or chapter.get("hypothesis_id") != machine.get("hypothesis_id")
            or machine.get("hypothesis_id") != revision.get("hypothesis_id")
            or revision.get("asset_kind") !=
                "UCIE_BOUNDED_REVISION_DISPOSITION_NOT_PRODUCTION"
            or revision.get("review_status") not in STATES
            or revision.get("candidate_source_authenticated") is not False
            or revision.get("actual_tests_executed_by_disposition") is not False
            or revision.get("retest_scheduled") is not False
            or revision.get("history_persisted") is not False
            or any(bundle.get(key) is not False for key in (
                "source_facts_independently_verified", "real_upstream_tested",
                "actual_human_evidence", "independent_qa_verified",
                "rights_approved", "release_authorized", "automatic_training",
                "automatic_promotion", "automatic_distribution"))
            or bundle.get("network_requests") != 0
            or bundle.get("operating_database_writes") != 0):
        raise ReviewHistoryError("review bundle hash or authority contract drift")
    sources = chapter.get("source_lineage")
    counterexample = machine.get("counterexample")
    if (type(counterexample) is not dict
            or type(sources) is not list or len(sources) != 2
            or {p.get("source_id") for p in sources if type(p) is dict}
                != {"doc:python/cpython", "doc:git/git"}
            or any(type(p) is not dict or
                   type(p.get("document_sha256")) is not str or
                   HEX64.fullmatch(p["document_sha256"]) is None for p in sources)
            or counterexample.get("result") !=
                "REJECTED_BY_EXPLICIT_DIFFERING_OUTPUT_CONTRACTS"
            or counterexample.get("claim") !=
                "ALL_BOUNDED_METADATA_PROCESSES_HIDE_SOURCE_NAMES"
            or set(counterexample.get("different_output_contracts", ())) != {
                "SORTED_TUPLE_OF_REGULAR_FILENAMES_ONLY",
                "BOUNDED_INTEGER_COUNTS_WITH_NO_PATH_BYTES",
            }
            or machine.get("target_upstream_commit") !=
                PINS["repo:modelcontextprotocol/python-sdk"]
            or machine.get("transfer_target_capsule_id") != MCP_ASSET
            or machine.get("expected_fixtures") != [
                {"fixture": "missing_required_argument", "expected": "CONTRACT_MATCH"},
                {"fixture": "OLD_NONCOMPLIANT_ERROR_CODE", "expected": "CONTRACT_VIOLATION"},
                {"fixture": "prompt_execution_error", "expected": "CONTROL_ONLY"},
            ]
            or {p["source_id"]: (p.get("document_sha256"), p.get("skillbook_id"))
                for p in sources} != {
                "doc:python/cpython": (PINS["doc:python/cpython"], PY_BOOK),
                "doc:git/git": (PINS["doc:git/git"], GIT_BOOK),
            }):
        raise ReviewHistoryError("source lineage or negative lesson missing")


def validate_review_history(history: object) -> dict:
    if type(history) is not dict or set(history) != {
        "schema", "bundle_id", "events", "record_count", "latest_hash",
        "history_persisted", "rights_approved", "customer_release_authorized",
        "independent_qa_verified", "content_sha256",
    } or history["schema"] != SCHEMA or history["bundle_id"] != BUNDLE_ID:
        raise ReviewHistoryError("invalid history schema")
    entries = history["events"]
    if type(entries) is not list or len(entries) > MAX_ENTRIES:
        raise ReviewHistoryError("unbounded history")
    prior = None
    seen = set()
    for index, entry in enumerate(entries):
        if type(entry) is not dict or set(entry) != {
            "schema", "sequence", "previous_hash", "bundle", "event_hash",
        }:
            raise ReviewHistoryError("invalid event fields")
        if (entry["schema"] != ENTRY_SCHEMA
                or type(entry["sequence"]) is not int
                or entry["sequence"] != index + 1
                or entry["previous_hash"] != prior):
            raise ReviewHistoryError("history chain or order drift")
        _validate_bundle(entry["bundle"])
        digest = entry["bundle"]["content_sha256"]
        if digest in seen:
            raise ReviewHistoryError("duplicate bundle replay")
        seen.add(digest)
        payload = {k: v for k,v in entry.items() if k != "event_hash"}
        if type(entry["event_hash"]) is not str or _hash(payload) != entry["event_hash"]:
            raise ReviewHistoryError("event hash mismatch")
        prior = entry["event_hash"]
    if (history["record_count"] != len(entries)
            or history["latest_hash"] != prior
            or history["history_persisted"] is not False
            or history["rights_approved"] is not False
            or history["customer_release_authorized"] is not False
            or history["independent_qa_verified"] is not False
            or type(history["content_sha256"]) is not str
            or _hash({k:v for k,v in history.items()
                      if k != "content_sha256"}) != history["content_sha256"]):
        raise ReviewHistoryError("history summary or approval forged")
    return deepcopy(history)


def append_review_bundle(history: dict, bundle: dict) -> dict:
    current = validate_review_history(history)
    _validate_bundle(bundle)
    existing = {e["bundle"]["content_sha256"] for e in current["events"]}
    if bundle["content_sha256"] in existing:
        return current
    if len(current["events"]) >= MAX_ENTRIES:
        raise ReviewHistoryError("history capacity reached: no automatic pruning")
    prior = current["latest_hash"]
    payload = {"schema": ENTRY_SCHEMA, "sequence": len(current["events"]) + 1,
               "previous_hash": prior, "bundle": deepcopy(bundle)}
    event = {**payload, "event_hash": _hash(payload)}
    base = {k: v for k,v in current.items() if k != "content_sha256"}
    base["events"].append(event)
    base["record_count"] = len(base["events"])
    base["latest_hash"] = event["event_hash"]
    return validate_review_history({**base, "content_sha256": _hash(base)})


def review_negative_lessons(history: dict) -> dict:
    """Do not erase failed hypotheses: index counterexamples and current HOLDs."""
    state = validate_review_history(history)
    lessons = []
    for event in state["events"]:
        bundle = event["bundle"]
        review = bundle["revision"]
        counter = bundle["machine"]["counterexample"]
        lessons.append({
            "sequence": event["sequence"],
            "bundle_sha256": bundle["content_sha256"],
            "hypothesis_id": review["hypothesis_id"],
            "review_status": review["review_status"],
            "rejected_claim": counter["claim"],
            "counterexample_disposition": counter["result"],
            "affected_assets": list(review["affected_assets"]),
            "proposed_affected_only_tests":
                list(review["proposed_affected_only_tests"]),
            "usable_as_proven_rule": False,
        })
    return {
        "schema": "UCIE_V2_REVIEW_NEGATIVE_LESSONS_V01",
        "history_head": state["latest_hash"],
        "reusable_review_only_lessons": lessons,
        "negative_lessons_preserved": len(lessons),
        "independent_qa_verified": False,
        "automatic_promotion": False,
    }


def _designated_path(directory: str | Path) -> Path:
    original = Path(directory)
    if original.is_symlink():
        raise ReviewHistoryError("symlinked review root denied")
    root = original.resolve(strict=True)
    if not root.is_dir() or root.name != "ucie_v2_review_store":
        raise ReviewHistoryError("dedicated review-only store directory required")
    marker = root / STORE_MARKER
    if marker.is_symlink() or not marker.is_file() or marker.read_text(
            encoding="utf-8") != STORE_MARKER_VALUE:
        raise ReviewHistoryError("UCIE-only review store marker missing")
    target = root / STORE_FILENAME
    if target.is_symlink():
        raise ReviewHistoryError("symlinked review ledger denied")
    return target


def read_review_store(directory: str | Path) -> dict:
    target = _designated_path(directory)
    if not target.exists():
        return new_review_history()
    if not target.is_file() or target.stat().st_size > MAX_JSON_BYTES:
        raise ReviewHistoryError("invalid or oversized review store")
    try:
        return validate_review_history(json.loads(target.read_text(encoding="utf-8")))
    except (UnicodeError, OSError, json.JSONDecodeError, ValueError) as exc:
        raise ReviewHistoryError("stored review ledger invalid") from exc


def write_review_store(directory: str | Path, candidate: dict, *,
                       expected_previous_sha256: str,
                       approve_write: bool = False) -> dict:
    """Opt-in CAS review-store write, never operating DB; default preview.

    Local tamper detection is not a signed authoritative upstream receipt.
    External concurrent writers must use a separate file lock.
    """
    target = _designated_path(directory)
    current = read_review_store(directory)
    validated = validate_review_history(candidate)
    if (type(expected_previous_sha256) is not str
            or current["content_sha256"] != expected_previous_sha256):
        raise ReviewHistoryError("stale review-store head")
    prefix = current["events"]
    if (validated["events"][:len(prefix)] != prefix
            or validated["record_count"] < current["record_count"]):
        raise ReviewHistoryError("non-append review history denied")
    if validated["content_sha256"] == current["content_sha256"]:
        return {"status": "UNCHANGED_NO_WRITE",
                "history_head": validated["content_sha256"]}
    if not approve_write:
        return {"status": "PREVIEW_ONLY_NO_WRITE",
                "history_head": validated["content_sha256"]}
    content = json.dumps(validated, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(content) > MAX_JSON_BYTES:
        raise ReviewHistoryError("review store payload exceeds limit")
    # One bounded atomic replacement, same folder and same filesystem.
    path = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".ucie_review_",
                                         suffix=".tmp", delete=False) as handle:
            path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if read_review_store(directory)["content_sha256"] != expected_previous_sha256:
            raise ReviewHistoryError("store changed during prepared write")
        os.replace(path, target)
        return {"status": "REVIEW_STORE_WRITTEN_NOT_PRODUCTION",
                "history_head": validated["content_sha256"],
                "entries": validated["record_count"]}
    finally:
        if path is not None and path.exists():
            path.unlink()


# Additive paired archive in the existing designated review store.
# Keep the legacy history file and both V01 content hashes unchanged.
PAIRED_SCHEMA = "UCIE_V2_PAIRED_REVIEW_ARCHIVE_V01"
PAIRED_FILENAME = "ucie_v2_paired_review_archive.json"
PAIRED_LOCK = ".ucie_v2_paired_review.lock"
MAX_PAIRED_BYTES = 2_000_000


def _history_prefix(history: dict, count: int) -> dict:
    core = {k: deepcopy(v) for k, v in history.items() if k != "content_sha256"}
    core["events"] = core["events"][:count]
    core["record_count"] = count
    core["latest_hash"] = core["events"][-1]["event_hash"] if count else None
    return validate_review_history({**core, "content_sha256": _hash(core)})


def _paired_value(history: dict, registries: list, execution_snapshot=None) -> dict:
    core = {"schema": PAIRED_SCHEMA, "history": history,
            "registries": registries, "signed": False,
            "automatic_promotion": False, "customer_release_authorized": False}
    if execution_snapshot is not None:
        core["execution_asset_snapshot"] = execution_snapshot
    return {**core, "content_sha256": _hash(core)}


def validate_paired_review_archive(archive: object) -> dict:
    from .ucie_v2_feedback_registry_v01 import validate_feedback_registry
    from .ucie_v2_hypothesis_reassessment_v01 import reassess_library_hypotheses
    required = {"schema", "history", "registries", "signed", "automatic_promotion",
                "customer_release_authorized", "content_sha256"}
    if (type(archive) is not dict or set(archive) not in (
            required, required | {"execution_asset_snapshot"})
            or archive["schema"] != PAIRED_SCHEMA
            or any(archive[k] is not False for k in (
                "signed", "automatic_promotion", "customer_release_authorized"))
            or type(archive["registries"]) is not list
            or len(archive["registries"]) > MAX_ENTRIES + 1):
        raise ReviewHistoryError("invalid paired archive")
    history = validate_review_history(archive["history"])
    reassess_library_hypotheses(history)
    previous = -1
    for entry in archive["registries"]:
        if (type(entry) is not dict or set(entry) != {"record_count", "registry"}
                or type(entry["record_count"]) is not int
                or not previous < entry["record_count"] <= history["record_count"]):
            raise ReviewHistoryError("invalid archived history reference")
        previous = entry["record_count"]
        registry = validate_feedback_registry(
            _history_prefix(history, previous), entry["registry"])
        for event in registry["events"]:
            evidence = event["evidence"]
            if (set(evidence) != {"candidate_reviews", "history_head_sha256",
                                  "cycle_sha256", "iteration_sha256"}
                    or any(type(evidence[k]) is not str or
                           HEX64.fullmatch(evidence[k]) is None
                           for k in ("cycle_sha256", "iteration_sha256"))):
                raise ReviewHistoryError("invalid archived feedback metadata")
    snapshot = archive.get("execution_asset_snapshot")
    if "execution_asset_snapshot" in archive:
        from .ucie_v2_transfer_knowledge_evolution_v01 import build_execution_asset_snapshot
        if snapshot != build_execution_asset_snapshot():
            raise ReviewHistoryError("unknown execution snapshot revision; preserve for migration")
    checked = _paired_value(history, archive["registries"], snapshot)
    if checked != archive:
        raise ReviewHistoryError("paired archive digest mismatch")
    return deepcopy(checked)


def extend_paired_review_archive(archive: dict, history: dict, registry: dict) -> dict:
    """Append revision history and exact-head feedback, retaining older heads."""
    current = validate_paired_review_archive(archive)
    history = validate_review_history(history)
    from .ucie_v2_feedback_registry_v01 import validate_feedback_registry
    registry = validate_feedback_registry(history, registry)
    prior = current["history"]
    if history["events"][:prior["record_count"]] != prior["events"]:
        raise ReviewHistoryError("history rollback or rewrite denied")
    entries = current["registries"]
    count = history["record_count"]
    if entries and entries[-1]["record_count"] == count:
        old = entries[-1]["registry"]["events"]
        if registry["events"][:len(old)] != old:
            raise ReviewHistoryError("feedback rollback or rewrite denied")
        entries[-1]["registry"] = registry
    else:
        entries.append({"record_count": count, "registry": registry})
    return validate_paired_review_archive(_paired_value(
        history, entries, current.get("execution_asset_snapshot")))


def attach_execution_asset_snapshot(archive: dict) -> dict:
    """Attach one exact current draft set without changing prior history.

    Existing V01 archives remain readable. A different future snapshot must
    use a separately reviewed migration; never silently replace old content.
    """
    from .ucie_v2_transfer_knowledge_evolution_v01 import build_execution_asset_snapshot
    current = validate_paired_review_archive(archive)
    return validate_paired_review_archive(_paired_value(
        current["history"], current["registries"], build_execution_asset_snapshot()))


def _paired_path(directory) -> Path:
    original = Path(directory)
    if not original.is_absolute():
        raise ReviewHistoryError("absolute designated store required")
    for item in (original, *original.parents):
        if (item.is_symlink() or (hasattr(item, "is_junction") and item.is_junction())
                or item.name.casefold() == "ucie"):
            raise ReviewHistoryError("linked or operating checkout store denied")
    root = _designated_path(original).parent
    for filename in (STORE_MARKER, STORE_FILENAME, PAIRED_FILENAME, PAIRED_LOCK):
        item = root / filename
        if (item.is_symlink() or (hasattr(item, "is_junction") and item.is_junction())
                or (item.exists() and not item.is_file())):
            raise ReviewHistoryError("unsafe paired archive path")
    return root / PAIRED_FILENAME


def _unique_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReviewHistoryError("duplicate JSON key")
        result[key] = value
    return result


def read_paired_review_archive(directory) -> dict:
    target = _paired_path(directory)
    legacy = read_review_store(directory)
    if not target.exists():
        return _paired_value(legacy, [])
    try:
        with target.open("rb") as handle:
            raw = handle.read(MAX_PAIRED_BYTES + 1)
        if len(raw) > MAX_PAIRED_BYTES:
            raise ReviewHistoryError("paired archive too large")
        archive = validate_paired_review_archive(json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_json_pairs))
        if archive["history"]["events"][:legacy["record_count"]] != legacy["events"]:
            raise ReviewHistoryError("legacy history advanced or diverged")
        return archive
    except (OSError, UnicodeError, ValueError, TypeError, KeyError) as exc:
        raise ReviewHistoryError("invalid paired archive or legacy lineage") from exc


def write_paired_review_archive(directory, candidate: dict, *,
                                expected_previous_sha256: str,
                                approve_write: bool = False) -> dict:
    """Single atomic opt-in transaction. No automatic pruning or promotion."""
    if type(approve_write) is not bool:
        raise ReviewHistoryError("explicit boolean write permit required")
    target = _paired_path(directory)
    checked = validate_paired_review_archive(candidate)

    def check_transition():
        old = read_paired_review_archive(directory)
        if old["content_sha256"] != expected_previous_sha256:
            raise ReviewHistoryError("stale paired archive head")
        if checked["history"]["events"][:old["history"]["record_count"]] != old["history"]["events"]:
            raise ReviewHistoryError("history rollback denied")
        if ("execution_asset_snapshot" in old and
                checked.get("execution_asset_snapshot") != old["execution_asset_snapshot"]):
            raise ReviewHistoryError("execution asset snapshot removal or rewrite denied")
        previous = old["registries"]
        newer = checked["registries"]
        if len(newer) < len(previous):
            raise ReviewHistoryError("archived registry deletion denied")
        for i, entry in enumerate(previous):
            next_entry = newer[i]
            if (entry["record_count"] != next_entry["record_count"]
                    or next_entry["registry"]["events"][:len(entry["registry"]["events"])]
                        != entry["registry"]["events"]
                    or (i < len(previous)-1 and entry != next_entry)):
                raise ReviewHistoryError("archived feedback rewrite denied")
        return old

    old = check_transition()
    receipt = {"archive_sha256": checked["content_sha256"],
               "history_entries": checked["history"]["record_count"],
               "registry_heads": len(checked["registries"]),
               "operating_database_writes": 0, "automatic_promotion": False}
    if checked == old:
        return {**receipt, "status": "UNCHANGED_NO_WRITE"}
    raw = json.dumps(checked, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_PAIRED_BYTES:
        raise ReviewHistoryError("paired archive capacity reached")
    if not approve_write:
        return {**receipt, "status": "PREVIEW_ONLY_NO_WRITE"}
    lock = target.parent / PAIRED_LOCK
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise ReviewHistoryError("paired archive writer already active") from exc
    pending = None
    try:
        os.close(fd)
        check_transition()
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".ucie_paired_",
                                         suffix=".tmp", delete=False) as handle:
            pending = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        check_transition()
        os.replace(pending, target)
        if read_paired_review_archive(directory) != checked:
            raise ReviewHistoryError("paired archive readback mismatch")
        return {**receipt, "status": "PAIRED_REVIEW_ARCHIVE_WRITTEN_NOT_PRODUCTION"}
    finally:
        if pending is not None and pending.exists():
            pending.unlink()
        lock.unlink()


def paired_archive_review_context(archive: dict) -> dict:
    """Recover exact current registry plus unresolved prior failure lessons."""
    checked = validate_paired_review_archive(archive)
    history = checked["history"]
    from .ucie_v2_feedback_registry_v01 import empty_feedback_registry
    current = empty_feedback_registry(history)
    failures = {}
    for entry in checked["registries"]:
        registry = entry["registry"]
        if entry["record_count"] == history["record_count"]:
            current = registry
        for event in registry["events"]:
            for row in event["evidence"]["candidate_reviews"]:
                if row["decision"] == "REJECT_SYNTHETIC_CONTROL_FAILURE":
                    key = (registry["history_head_sha256"], row["candidate_id"])
                    failures[key] = {
                        "history_sha256": key[0], "candidate_id": key[1],
                        "candidate_kind": row["candidate_kind"],
                        "test_names": row["proposed_test_names"],
                        "resolution_verified": False,
                    }
    return {"history": history, "registry": current,
            "historical_failures": [failures[k] for k in sorted(failures)],
            "archived_registry_heads": len(checked["registries"]),
            "archive_sha256": checked["content_sha256"]}
