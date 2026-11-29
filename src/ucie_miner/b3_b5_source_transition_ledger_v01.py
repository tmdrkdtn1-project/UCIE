"""UCIE-only same-material revision witness and unsigned in-memory review history.

Compares user-supplied versioned source FILE bytes with existing Python/Git
pins; it never authenticates the submitter, claimed commit or publisher.
Hash-chaining a review ledger detects corruption, not falsified authorship.
No network, operating database, filesystem write, rule promotion or release.
"""
from __future__ import annotations

from hashlib import sha1, sha256
import json
import re

from .b3_b5_first_party_retest_cycle_v01 import review_first_party_retest_cycle
from .skillbook_pinned_source_review_v01 import MAX_SOURCE_BYTES, _pinned_book

SCHEMA = "UCIE_V2_PINNED_REVISION_WITNESS_V01"
EVENT_SCHEMA = "UCIE_V2_REVISION_REVIEW_EVENT_V01"
LEDGER_SCHEMA = "UCIE_V2_UNSIGNED_REVISION_REVIEW_LEDGER_V01"
MAX_LEDGER_BYTES = 96000
MAX_EVENTS = 32
HEX64 = re.compile(r"[a-f0-9]{64}\Z")
HEX40 = re.compile(r"[a-f0-9]{40}\Z")
VERSION = re.compile(r"v[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\Z")
SAME = "PINNED_BYTES_EQUAL_ORIGIN_UNKNOWN"
NEW_TAG_SAME = "TAG_DIFFERS_BYTES_EQUAL_ORIGIN_UNKNOWN"
NEW_BYTES = "SOURCE_BYTES_DIFFER_ORIGIN_UNKNOWN"
CONFLICT = "SAME_TAG_DIFFERENT_SOURCE_BYTES_HOLD"
CLASSIFICATIONS = (SAME, NEW_TAG_SAME, NEW_BYTES, CONFLICT)
CYCLE_STATES = (
    "NOT_RUN_PIN_UNCHANGED", "NOT_RUN_SAME_TAG_CONFLICT",
    "AFFECTED_CASES_RETEST_NOT_RUN_HOLD",
    "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD",
    "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD",
)


class RevisionWitnessError(ValueError):
    """Unexpected source, input or history; stop without publishing."""


def _canonical(item: dict) -> bytes:
    return json.dumps(item, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise RevisionWitnessError("DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def _reject_constant(_value):
    raise RevisionWitnessError("NONSTANDARD_JSON_CONSTANT")


def witness_candidate_source(
    source_id: str, tag: str, raw: bytes, *, claimed_commit: str | None = None,
) -> dict:
    """Bind candidate FILE bytes to a pinned source material type, not HTML."""
    if (type(source_id) is not str or type(tag) is not str
            or VERSION.fullmatch(tag) is None
            or type(raw) is not bytes
            or not 1 <= len(raw) <= MAX_SOURCE_BYTES
            or claimed_commit is not None and (
                type(claimed_commit) is not str
                or HEX40.fullmatch(claimed_commit) is None)):
        raise RevisionWitnessError("BOUNDED_SOURCE_BYTES_REQUIRED")
    book = _pinned_book(source_id)
    source = book["source_evidence"]
    candidate_sha = sha256(raw).hexdigest()
    blob_sha = sha1(b"blob " + str(len(raw)).encode("ascii")
                    + b"\x00" + raw).hexdigest()
    is_same = (candidate_sha == source["source_document_sha256"]
               and blob_sha == source["source_document_git_blob_sha1"])
    tag_same = tag == source["source_tag"]
    classification = (
        SAME if is_same and tag_same else
        NEW_TAG_SAME if is_same else
        CONFLICT if tag_same else NEW_BYTES
    )
    report = {
        "schema": SCHEMA, "source_id": source_id,
        "skillbook_id": book["skillbook_id"],
        "repository": source["publisher"],
        "source_file": source["source_file"],
        "material_type": "VERSIONED_REPOSITORY_DOCUMENT_SOURCE_FILE_BYTES",
        "baseline_tag": source["source_tag"],
        "baseline_sha256": source["source_document_sha256"],
        "baseline_git_blob_sha1": source["source_document_git_blob_sha1"],
        "candidate_tag": tag, "candidate_sha256": candidate_sha,
        "candidate_git_blob_sha1": blob_sha,
        "candidate_byte_count": len(raw),
        "claimed_commit": claimed_commit,
        "classification": classification,
        "source_origin_authenticated": False,
        "claimed_commit_authenticated": False,
        "official_tag_signature_verified": False,
        "independent_qa_verified": False,
        "rights_approved": False, "release_approved": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**report, "witness_sha256": sha256(_canonical(report)).hexdigest()}


def _validate_event(event: dict) -> None:
    fields = {
        "schema", "source_id", "source_file", "skillbook_id",
        "baseline_tag", "baseline_sha256", "candidate_tag",
        "candidate_sha256", "witness_sha256", "classification",
        "cycle_status", "cycle_receipt_sha256", "failed_probe_ids",
        "synthetic_probes_requested", "source_origin_authenticated",
        "independent_qa_verified", "release_approved",
        "journal_origin_authenticated", "event_sha256",
    }
    if type(event) is not dict or set(event) != fields:
        raise RevisionWitnessError("UNKNOWN_LEDGER_EVENT_FIELDS")
    book = _pinned_book(event["source_id"])
    meta = book["source_evidence"]
    if (event["schema"] != EVENT_SCHEMA
            or event["source_file"] != meta["source_file"]
            or event["skillbook_id"] != book["skillbook_id"]
            or event["baseline_tag"] != meta["source_tag"]
            or event["baseline_sha256"] != meta["source_document_sha256"]
            or type(event["candidate_tag"]) is not str
            or VERSION.fullmatch(event["candidate_tag"]) is None
            or type(event["candidate_sha256"]) is not str
            or HEX64.fullmatch(event["candidate_sha256"]) is None
            or type(event["witness_sha256"]) is not str
            or HEX64.fullmatch(event["witness_sha256"]) is None
            or type(event["event_sha256"]) is not str
            or HEX64.fullmatch(event["event_sha256"]) is None
            or event["classification"] not in CLASSIFICATIONS
            or event["cycle_status"] not in CYCLE_STATES
            or type(event["synthetic_probes_requested"]) is not bool
            or type(event["failed_probe_ids"]) is not list
            or len(event["failed_probe_ids"]) > 20
            or len(set(event["failed_probe_ids"])) != len(event["failed_probe_ids"])
            or any(type(x) is not str
                   or re.fullmatch(r"[A-Z0-9_]{1,80}", x) is None
                   for x in event["failed_probe_ids"])
            or event["cycle_receipt_sha256"] is not None and (
                type(event["cycle_receipt_sha256"]) is not str
                or HEX64.fullmatch(event["cycle_receipt_sha256"]) is None)
            or any(event[k] is not False for k in (
                "source_origin_authenticated", "independent_qa_verified",
                "release_approved", "journal_origin_authenticated"))):
        raise RevisionWitnessError("FORGED_LEDGER_STATUS_OR_PIN")
    tag_same = event["candidate_tag"] == event["baseline_tag"]
    bytes_same = event["candidate_sha256"] == event["baseline_sha256"]
    if (event["classification"] == SAME and not (tag_same and bytes_same)
            or event["classification"] == NEW_TAG_SAME
               and (tag_same or not bytes_same)
            or event["classification"] == CONFLICT
               and (not tag_same or bytes_same)
            or event["classification"] == NEW_BYTES
               and (tag_same or bytes_same)):
        raise RevisionWitnessError("REVISION_MATERIAL_CLASSIFICATION_CONTRADICTS_PIN")
    if (event["cycle_status"] == "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD"
            and not event["failed_probe_ids"]
            or event["cycle_status"] ==
               "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD"
               and (not event["synthetic_probes_requested"]
                    or event["failed_probe_ids"])):
        raise RevisionWitnessError("CONTRADICTORY_RETEST_RESULT")
    if (event["cycle_status"].startswith("NOT_RUN_")
            and (event["cycle_receipt_sha256"] is not None
                 or event["failed_probe_ids"])):
        raise RevisionWitnessError("FALSE_NOT_RUN_RECEIPT")
    if sha256(_canonical({k: v for k, v in event.items()
                          if k != "event_sha256"})).hexdigest() != event["event_sha256"]:
        raise RevisionWitnessError("ALTERED_LEDGER_EVENT")


def inspect_unsigned_ledger(data: bytes) -> dict:
    """Validate integrity only; the log has no trustworthy signature."""
    if type(data) is not bytes or len(data) > MAX_LEDGER_BYTES:
        raise RevisionWitnessError("LEDGER_BYTE_BUDGET")
    if not data:
        return {"schema": LEDGER_SCHEMA, "events": [], "total_events": 0,
                "last_sha256": "0"*64, "origin_authenticated": False,
                "integrity_state": "EMPTY_UNSIGNED_JOURNAL"}
    if not data.endswith(b"\n"):
        raise RevisionWitnessError("TORN_LEDGER_TAIL")
    lines = data.splitlines()
    if len(lines) > MAX_EVENTS:
        raise RevisionWitnessError("LEDGER_EVENT_BUDGET")
    previous, found, events = "0"*64, set(), []
    for line in lines:
        if not 1 <= len(line) <= 4096:
            raise RevisionWitnessError("LEDGER_LINE_BUDGET")
        try:
            row = json.loads(line.decode("ascii"), object_pairs_hook=_unique_pairs,
                             parse_constant=_reject_constant)
        except (ValueError, UnicodeError) as exc:
            raise RevisionWitnessError("INVALID_LEDGER_JSON") from exc
        if (type(row) is not dict
                or set(row) != {"sequence", "previous_sha256",
                                "event", "entry_sha256"}
                or type(row["sequence"]) is not int
                or row["sequence"] != len(events) + 1
                or row["previous_sha256"] != previous
                or type(row["entry_sha256"]) is not str
                or HEX64.fullmatch(row["entry_sha256"]) is None):
            raise RevisionWitnessError("BROKEN_LEDGER_SEQUENCE")
        event = row["event"]
        _validate_event(event)
        if event["event_sha256"] in found:
            raise RevisionWitnessError("DUPLICATE_LEDGER_EVENT")
        material = {key: row[key] for key in (
            "sequence", "previous_sha256", "event")}
        if sha256(_canonical(material)).hexdigest() != row["entry_sha256"]:
            raise RevisionWitnessError("BROKEN_LEDGER_HASH_LINK")
        found.add(event["event_sha256"])
        previous = row["entry_sha256"]
        events.append(event)
    return {"schema": LEDGER_SCHEMA, "events": events,
            "total_events": len(events), "last_sha256": previous,
            "origin_authenticated": False,
            "integrity_state": "HASH_CHAIN_INTACT_BUT_UNSIGNED"}


def append_transition_review(
    previous: bytes, source_id: str, tag: str, raw: bytes,
    *, run_synthetic: bool = False, claimed_commit: str | None = None,
) -> tuple[bytes, dict]:
    """Pure append proposal: never persists to disk or approves source data."""
    if type(run_synthetic) is not bool:
        raise RevisionWitnessError("BOOLEAN_OPT_IN_REQUIRED")
    ledger = inspect_unsigned_ledger(previous)  # before any probe execution
    witness = witness_candidate_source(
        source_id, tag, raw, claimed_commit=claimed_commit)
    classification = witness["classification"]
    if classification == SAME:
        state, receipt_sha, failures = "NOT_RUN_PIN_UNCHANGED", None, []
    elif classification == CONFLICT:
        state, receipt_sha, failures = "NOT_RUN_SAME_TAG_CONFLICT", None, []
    else:
        changes = [{
            "source_id": source_id,
            "expected_sha256": witness["baseline_sha256"],
            "observed_sha256": witness["candidate_sha256"],
            "observed_tag": tag,
            "independently_verified": False,
        }]
        result = review_first_party_retest_cycle(
            changes, run_synthetic=run_synthetic)
        if (result["source_report_count"] != 1
                or result["affected_case_ids"] != [witness["skillbook_id"]]
                or result["source_revision_authentication"] != "NOT_PERFORMED"
                or result["customer_release_approved"] is not False
                or result["export_allowed"] is not False):
            raise RevisionWitnessError("B3_B5_RETEST_PROOF_DRIFT")
        state, receipt_sha = result["status"], result["receipt_sha256"]
        failures = result["failed_probe_ids"]
    event = {
        "schema": EVENT_SCHEMA, "source_id": source_id,
        "source_file": witness["source_file"],
        "skillbook_id": witness["skillbook_id"],
        "baseline_tag": witness["baseline_tag"],
        "baseline_sha256": witness["baseline_sha256"],
        "candidate_tag": tag, "candidate_sha256": witness["candidate_sha256"],
        "witness_sha256": witness["witness_sha256"],
        "classification": classification, "cycle_status": state,
        "cycle_receipt_sha256": receipt_sha,
        "failed_probe_ids": failures,
        "synthetic_probes_requested": run_synthetic,
        "source_origin_authenticated": False,
        "independent_qa_verified": False, "release_approved": False,
        "journal_origin_authenticated": False,
    }
    event["event_sha256"] = sha256(_canonical(event)).hexdigest()
    _validate_event(event)
    if event["event_sha256"] in {x["event_sha256"] for x in ledger["events"]}:
        return previous, {"status": "DUPLICATE_NOT_APPENDED",
                          "event_sha256": event["event_sha256"],
                          "ledger_sha256": ledger["last_sha256"],
                          "disk_written": False, "release_approved": False}
    if ledger["total_events"] >= MAX_EVENTS:
        raise RevisionWitnessError("LEDGER_FULL")
    entry = {"sequence": ledger["total_events"] + 1,
             "previous_sha256": ledger["last_sha256"], "event": event}
    entry["entry_sha256"] = sha256(_canonical(entry)).hexdigest()
    data = previous + _canonical(entry) + b"\n"
    if len(data) > MAX_LEDGER_BYTES:
        raise RevisionWitnessError("LEDGER_SIZE_EXCEEDED")
    inspect_unsigned_ledger(data)
    return data, {"status": "UNSIGNED_IN_MEMORY_REVIEW_EVENT",
                  "event_sha256": event["event_sha256"],
                  "ledger_sha256": entry["entry_sha256"],
                  "negative_result_recorded": bool(failures),
                  "disk_written": False, "release_approved": False}
