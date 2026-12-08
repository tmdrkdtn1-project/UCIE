"""Bounded UCIE V2 hypothesis knowledge-evolution index (review-only).

Consumes the exact source-pinned third-technology review and records original
first-party counterexample knowledge in memory. Not autonomous discovery.
No operating database, external source execution, promotion or distribution.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json

from .local_v1_priority_v01 import require_local_work
from .ucie_v2_library_third_technology_transfer_v01 import (
    build_heldout_transfer_review, TransferReviewError,
)

SCHEMA = "UCIE_V2_B4_TRANSFER_KNOWLEDGE_EVOLUTION_V01"
MAX_EVENTS = 24
SOURCE_IDS = frozenset((
    "doc:python/cpython", "doc:git/git", "repo:modelcontextprotocol/python-sdk",
))
DECISIONS = frozenset(("COUNTEREXAMPLE_RETAINED", "RETEST_PROPOSED", "NO_CHANGE"))
ALLOWED_CLAIMS = frozenset((
    "BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
    "ALL_OUTPUTS_ANONYMIZED",
    "UNIVERSAL_SDK_COMPATIBILITY",
))


class EvolutionError(ValueError):
    """Unverifiable or potentially promotive input must fail closed."""


def _digest(data: object) -> str:
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False
                             ).encode("utf-8")).hexdigest()


def _baseline() -> dict:
    review = build_heldout_transfer_review()
    source_pins = {
        row["source_id"]: row["source_sha256"]
        for row in review["parents"]
    }
    source_pins[review["third_technology"]["approved_source_id"]] = (
        review["third_technology"]["source_commit"]
    )
    if (set(source_pins) != SOURCE_IDS
            or len(review["heldout_trials"]) != 3
            or {x["claim_code"] for x in review["heldout_trials"]}
               != ALLOWED_CLAIMS
            or review["independent_qa_verified"] is not False
            or review["rights_approved"] is not False
            or review["customer_release_authorized"] is not False):
        raise EvolutionError("pinned review mismatch")
    return {"review": review, "source_pins": source_pins}


def _core(state: dict) -> dict:
    return {k: v for k, v in state.items() if k != "content_sha256"}


def build_knowledge_index() -> dict:
    """Create deduplicated concepts, not one skill per source occurrence."""
    require_local_work("VIRTUAL_LIBRARY")
    return _build_knowledge_index(_baseline())


def _build_knowledge_index(baseline: dict) -> dict:
    review = baseline["review"]
    concepts = {}
    for trial in review["heldout_trials"]:
        claim = trial["claim_code"]
        if claim in concepts:
            raise EvolutionError("ambiguous duplicate claim in baseline")
        # Stable claim identity is separate from evidence revision identity.
        concept_id = "UCIE-HYP-" + _digest({"claim": claim})[:20]
        accepted = trial["observed_first_party_review_result"] is True
        concepts[claim] = {
            "concept_id": concept_id,
            "claim_code": claim,
            "disposition": ("REVIEW_ONLY_LIMITED_TRANSFER" if accepted
                            else "REJECTED_OVERBROAD_TRANSFER"),
            "counterexamples": ([] if accepted else [trial["scenario"]]),
            "evidence_review_sha256": review["content_sha256"],
            "source_ids": sorted(SOURCE_IDS),
            "source_pins": dict(sorted(baseline["source_pins"].items())),
            "reproducible_test_module":
                review["machine_test_contract"]["reproducible_test_module"],
            "independent_qa_verified": False,
            "rights_approved": False,
            "export_allowed": False,
        }
    base = {
        "schema": SCHEMA,
        "baseline_review_sha256": review["content_sha256"],
        "concepts": [concepts[k] for k in sorted(concepts)],
        "events": [],
        "event_count": 0,
        "latest_event_hash": None,
        "source_version_current_verified": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "customer_release_authorized": False,
        "auto_promotion": False,
        "history_persisted": False,
        "operating_database_writes": 0,
        "network_requests": 0,
    }
    return {**base, "content_sha256": _digest(base)}


def _same_value(actual: object, expected: object) -> bool:
    """Canonical JSON-shaped values must match in type as well as value."""
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return (all(type(k) is str for k in actual)
                and actual.keys() == expected.keys()
                and all(_same_value(actual[k], v) for k, v in expected.items()))
    if type(expected) is list:
        return (len(actual) == len(expected)
                and all(_same_value(a, b) for a, b in zip(actual, expected)))
    return actual == expected


def _counterexample_matches(baseline: dict, source: str, claim: str) -> bool:
    # The three parent pins describe lineage, not three independent trials.
    # Here only the held-out MCP fixture is an observed counterexample.
    review = baseline["review"]
    return (source == review["third_technology"]["approved_source_id"]
            and any(row["claim_code"] == claim
                    and row["observed_first_party_review_result"] is False
                    for row in review["heldout_trials"]))


def validate_knowledge_index(index: dict) -> dict:
    """Check exact fixed source and every event, including hash chain."""
    require_local_work("VIRTUAL_LIBRARY")
    return _validate_knowledge_index(index, _baseline())


def _validate_knowledge_index(index: dict, evidence: dict) -> dict:
    baseline = _build_knowledge_index(evidence)
    if (type(index) is not dict or any(type(k) is not str for k in index)
            or set(index) != set(baseline)):
        raise EvolutionError("unknown evolution index schema")
    immutable = (set(baseline) - {
        "events", "event_count", "latest_event_hash", "content_sha256"
    })
    if any(not _same_value(index[k], baseline[k]) for k in immutable):
        raise EvolutionError("baseline or authorization drift")
    events = index["events"]
    if type(events) is not list or len(events) > MAX_EVENTS:
        raise EvolutionError("unbounded evolution events")
    previous = None
    seen = set()
    pins = evidence["source_pins"]
    for number, event in enumerate(events, 1):
        if type(event) is not dict or any(type(k) is not str for k in event) or set(event) != {
            "sequence", "previous_event_hash", "source_id", "observed_pin",
            "claim_code", "decision", "reason_code", "affected_concepts",
            "retest_proposed", "historical_evidence_preserved",
            "actual_upstream_change_verified", "test_executed",
            "event_hash",
        }:
            raise EvolutionError("unrecognized event")
        claim = event["claim_code"]
        source = event["source_id"]
        reason = event["reason_code"]
        if (type(claim) is not str or type(source) is not str
                or type(reason) is not str
                or type(event["observed_pin"]) is not str
                or type(event["decision"]) is not str
                or type(event["affected_concepts"]) is not list
                or any(type(x) is not str for x in event["affected_concepts"])
                or type(event["retest_proposed"]) is not bool
                or type(event["event_hash"]) is not str):
            raise EvolutionError("malformed event field type")
        if (type(event["sequence"]) is not int or event["sequence"] != number
                or not _same_value(event["previous_event_hash"], previous)
                or claim not in ALLOWED_CLAIMS or source not in SOURCE_IDS
                or event["observed_pin"] != pins[source]
                or event["decision"] not in DECISIONS
                or reason not in ("FIRST_PARTY_COUNTEREXAMPLE",
                                  "SOURCE_REVALIDATION_NEEDED",
                                  "UNCHANGED_PIN")
                or event["actual_upstream_change_verified"] is not False
                or event["test_executed"] is not False
                or event["historical_evidence_preserved"] is not True):
            raise EvolutionError("unsupported source or evidence")
        expected_decision = {
            "FIRST_PARTY_COUNTEREXAMPLE": "COUNTEREXAMPLE_RETAINED",
            "SOURCE_REVALIDATION_NEEDED": "RETEST_PROPOSED",
            "UNCHANGED_PIN": "NO_CHANGE",
        }[reason]
        if (event["decision"] != expected_decision
                or (reason == "FIRST_PARTY_COUNTEREXAMPLE"
                    and not _counterexample_matches(evidence, source, claim))
                or event["affected_concepts"] != (
                    [claim] if reason != "UNCHANGED_PIN" else [])
                or event["retest_proposed"] is not (
                    reason == "SOURCE_REVALIDATION_NEEDED"
                )):
            raise EvolutionError("false change impact or counterexample")
        key = (source, claim, reason)
        if key in seen:
            raise EvolutionError("duplicate evidence masquerading as new")
        seen.add(key)
        if event["event_hash"] != _digest({
            k: v for k, v in event.items() if k != "event_hash"
        }):
            raise EvolutionError("event hash mismatch")
        previous = event["event_hash"]
    if (type(index["event_count"]) is not int or index["event_count"] != len(events)
            or not _same_value(index["latest_event_hash"], previous)
            or type(index["content_sha256"]) is not str
            or index["content_sha256"] != _digest(_core(index))):
        raise EvolutionError("altered event lineage")
    return deepcopy(index)


def record_review_observation(index: dict, *, source_id: str,
                              claim_code: str, reason_code: str,
                              observed_pin: str) -> dict:
    """Append only a bounded, already-pinned UCIE review observation."""
    require_local_work("VIRTUAL_LIBRARY")
    evidence = _baseline()
    state = _validate_knowledge_index(index, evidence)
    if (type(source_id) is not str or type(claim_code) is not str
            or type(reason_code) is not str or type(observed_pin) is not str
            or source_id not in SOURCE_IDS or claim_code not in ALLOWED_CLAIMS
            or reason_code not in ("FIRST_PARTY_COUNTEREXAMPLE",
                                   "SOURCE_REVALIDATION_NEEDED", "UNCHANGED_PIN")
            or observed_pin != evidence["source_pins"][source_id]):
        raise EvolutionError("unverified or unapproved observation")
    if (reason_code == "FIRST_PARTY_COUNTEREXAMPLE"
            and not _counterexample_matches(evidence, source_id, claim_code)):
        raise EvolutionError("counterexample source or claim mismatch")
    if any((e["source_id"], e["claim_code"], e["reason_code"]) ==
           (source_id, claim_code, reason_code) for e in state["events"]):
        return state
    if len(state["events"]) >= MAX_EVENTS:
        raise EvolutionError("event capacity reached; never prune silently")
    decision = {
        "FIRST_PARTY_COUNTEREXAMPLE": "COUNTEREXAMPLE_RETAINED",
        "SOURCE_REVALIDATION_NEEDED": "RETEST_PROPOSED",
        "UNCHANGED_PIN": "NO_CHANGE",
    }[reason_code]
    payload = {
        "sequence": len(state["events"]) + 1,
        "previous_event_hash": state["latest_event_hash"],
        "source_id": source_id,
        "observed_pin": observed_pin,
        "claim_code": claim_code,
        "decision": decision,
        "reason_code": reason_code,
        "affected_concepts": ([] if reason_code == "UNCHANGED_PIN"
                              else [claim_code]),
        "retest_proposed": reason_code == "SOURCE_REVALIDATION_NEEDED",
        "historical_evidence_preserved": True,
        "actual_upstream_change_verified": False,
        "test_executed": False,
    }
    state["events"].append({**payload, "event_hash": _digest(payload)})
    state["event_count"] = len(state["events"])
    state["latest_event_hash"] = state["events"][-1]["event_hash"]
    state["content_sha256"] = _digest(_core(state))
    return _validate_knowledge_index(state, evidence)


def build_fixed_evolution_demo() -> dict:
    """Demonstrate a fixed positive, two negatives and unchanged control."""
    state = build_knowledge_index()
    pins = _baseline()["source_pins"]
    for claim in ("ALL_OUTPUTS_ANONYMIZED", "UNIVERSAL_SDK_COMPATIBILITY"):
        state = record_review_observation(
            state, source_id="repo:modelcontextprotocol/python-sdk",
            claim_code=claim, reason_code="FIRST_PARTY_COUNTEREXAMPLE",
            observed_pin=pins["repo:modelcontextprotocol/python-sdk"])
    state = record_review_observation(
        state, source_id="repo:modelcontextprotocol/python-sdk",
        claim_code="BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
        reason_code="SOURCE_REVALIDATION_NEEDED",
        observed_pin=pins["repo:modelcontextprotocol/python-sdk"])
    return record_review_observation(
        state, source_id="doc:git/git",
        claim_code="BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
        reason_code="UNCHANGED_PIN", observed_pin=pins["doc:git/git"])


# Additive review shelf: the historical V01 concept index and ledger stay intact.
VERSION_ASSET_SCHEMA = "UCIE_V2_B4_VERSION_ASSET_SHELF_V01"
VERSION_ASSET_KINDS = ("", "ENGINE", "SKILLBOOK", "NEGATIVE_LESSON")
VERSION_TEST_FILE = "test_ucie_v2_b4_falsification_revision_batch_v01.py"


def _version_review_assets() -> dict:
    """Derive one versioned shelf from the existing canonical engine review.

    Git-labelled held-out fixtures are not a third authenticated source.
    Parent W02 rows are unverified metadata; no new public fetch or execution.
    """
    from .ucie_v2_b4_falsification_revision_batch_v01 import (
        build_canonical_version_engine_review, _source_candidates,
    )
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence
    review = build_canonical_version_engine_review()
    intake = triage_w02_evidence(_source_candidates())
    if (review["status"] != "REVIEW_CANDIDATE_SYNTHETIC_GAIN"
            or review["correct_count"] != review["case_count"]
            or review["v02_false_matches"] != 0
            or any(review.get(k) is not False for k in (
                "source_revision_authenticated", "upstream_runtime_executed",
                "independent_qa_verified", "rights_approved",
                "owner_release_authorized", "auto_promotion"))
            or review["machine_engine"]["export_allowed"] is not False
            or intake["hypothesis_count"] != 0
            or any(row["export_allowed"] is not False
                   for row in intake["review_queue"])):
        raise EvolutionError("version review evidence or authority drift")
    lineage = [{
        "source_id": row["source_id"], "revision_hint": row["revision_hint"],
        "evidence_sha256": row["evidence_sha256"],
        "source_authenticated": False,
    } for row in intake["review_queue"]]
    if {r["source_id"] for r in lineage} != {
            "repo:python/cpython", "repo:PowerShell/PowerShell"} or len(lineage) != 2:
        raise EvolutionError("version review parent source drift")
    entries = []
    for kind, title, payload in (
            ("ENGINE", "정규 버전 토큰 비교 엔진", review["machine_engine"]),
            ("SKILLBOOK", "버전 토큰과 적용 범위 확인", review["skillbook_addendum"]),
            ("NEGATIVE_LESSON", "동일한 비정규 버전도 호환 증거가 아님", {
                "false_match_case_ids": review["affected_case_ids"],
                "v01_false_matches": review["v01_false_matches"],
                "v02_false_matches": review["v02_false_matches"],
            })):
        identity = "UCIE-B4-VERSION-" + kind
        row = {
            "asset_id": identity, "kind": kind, "title": title,
            "category": "VERSION_APPLICABILITY",
            "keywords": ["version", "버전", "token", "Python", "PowerShell", "Git"],
            "review_status": "FIRST_PARTY_SYNTHETIC_REVIEW_ONLY",
            "source_lineage": lineage,
            "synthetic_transfer_labels": ["Python", "PowerShell", "Git"],
            "parent_revision_sha256": review["parent_revision_sha256"],
            "review_sha256": review["content_sha256"],
            "test_module": VERSION_TEST_FILE, "payload": payload,
            "independent_qa_verified": False, "rights_approved": False,
            "export_allowed": False,
        }
        entries.append({**row, "content_sha256": _digest(row)})
    return {
        "schema": VERSION_ASSET_SCHEMA, "assets": entries,
        "source_lineage": lineage,
        "review_sha256": review["content_sha256"],
        "synthetic_case_count": review["case_count"],
        "synthetic_correct_count": review["correct_count"],
        "operating_database_writes": 0, "network_requests": 0,
        "release_authorized": False,
    }


def search_version_review_assets(query: str = "", kind: str = "") -> dict:
    """Bounded in-memory asset lookup; no private text, file or command input."""
    if (type(query) is not str or len(query) > 80
            or any(not (c.isalnum() or c in " ._-") for c in query)
            or type(kind) is not str or kind not in VERSION_ASSET_KINDS):
        raise EvolutionError("invalid version asset filter")
    shelf = _version_review_assets()
    terms = query.casefold().split()
    matched = []
    for row in shelf["assets"]:
        haystack = " ".join([row["title"], row["kind"], row["asset_id"],
                             row["category"], *row["keywords"]]).casefold()
        if (not kind or row["kind"] == kind) and all(t in haystack for t in terms):
            matched.append(row)
    return {**shelf, "assets": matched, "total_assets": len(shelf["assets"]),
            "matched_count": len(matched)}


def assess_version_asset_revision_signals(signals: tuple[dict, ...]) -> dict:
    """Affected-only proposals for this additive shelf, not the V01 graph.

    Candidate hashes are unverified signals. Only actual inherited parent
    sources affect this shelf; the Git synthetic label is not a dependency.
    """
    from .source_registry import get_source, SourceRegistryError, ACTIVE
    from .ucie_v2_revision_impact_v01 import HEX_PIN, MAX_SIGNALS
    shelf = _version_review_assets()
    pins = {r["source_id"]: r["revision_hint"] for r in shelf["source_lineage"]}
    if type(signals) is not tuple or len(signals) > MAX_SIGNALS:
        raise EvolutionError("bounded source signals required")
    seen, changed, unchanged, unlinked = set(), set(), set(), set()
    for signal in signals:
        if type(signal) is not dict or set(signal) != {
                "source_id", "previous_pin", "candidate_pin"}:
            raise EvolutionError("invalid revision signal")
        sid, previous, candidate = (signal[k] for k in (
            "source_id", "previous_pin", "candidate_pin"))
        if type(sid) is not str or sid in seen:
            raise EvolutionError("duplicate or invalid source")
        seen.add(sid)
        try:
            source = get_source(sid)
        except SourceRegistryError as exc:
            raise EvolutionError("unapproved source") from exc
        if source["status"] != ACTIVE:
            raise EvolutionError("inactive source")
        expected = pins.get(sid)
        if ((expected is None and previous is not None)
                or (expected is not None and (
                    type(previous) is not str or previous != expected))
                or type(candidate) is not str or HEX_PIN.fullmatch(candidate) is None
                or (expected is not None and len(candidate) != len(expected))):
            raise EvolutionError("invalid or stale revision pin")
        if expected is None:
            unlinked.add(sid)
        elif expected == candidate:
            unchanged.add(sid)
        else:
            changed.add(sid)
    ids = sorted(row["asset_id"] for row in shelf["assets"])
    return {
        "schema": VERSION_ASSET_SCHEMA,
        "status": "HOLD_AFFECTED_REVIEW_ONLY" if changed else "NO_LINKED_RETEST",
        "affected_assets": ids if changed else [],
        "unaffected_assets": [] if changed else ids,
        "changed_source_ids": sorted(changed),
        "unchanged_source_ids": sorted(unchanged),
        "unlinked_source_ids": sorted(unlinked),
        "proposed_test_files": [VERSION_TEST_FILE] if changed else [],
        "candidate_pin_independently_authenticated": False,
        "tests_executed_by_impact_assessment": False,
        "automatic_scheduling": False, "export_allowed": False,
        "operating_database_writes": 0, "network_requests": 0,
    }


EXECUTION_ASSET_IDS = (
    "UCIE-B4-EXECUTION-BOUNDARY-COMPILE",
    "UCIE-B4-EXECUTION-BOUNDARY-GIT-STATUS",
    "UCIE-B4-EXECUTION-BOUNDARY-MCP-SESSION",
)


def build_execution_asset_snapshot() -> dict:
    """Canonical current draft snapshot; historical source pins are not fresh proof."""
    from .ucie_v2_b4_falsification_revision_batch_v01 import (
        build_compile_transport_review_asset, build_status_capture_transfer_asset,
        build_mcp_session_transfer_asset,
    )
    rows = [build_compile_transport_review_asset(), build_status_capture_transfer_asset(),
            build_mcp_session_transfer_asset()]
    if (tuple(row["asset_id"] for row in rows) != EXECUTION_ASSET_IDS
            or any(row["content_sha256"] != _digest({
                k:v for k,v in row.items() if k != "content_sha256"})
                or row["customer_release_authorized"] is not False
                or row["rights_approved"] is not False
                or row["independent_qa_verified"] is not False
                or row["automatic_promotion"] is not False
                or row["machine_engine"]["export_allowed"] is not False
                for row in rows)
            or rows[1]["parent_compile_asset_sha256"] != rows[0]["content_sha256"]
            or rows[2]["parent_compile_asset_sha256"] != rows[0]["content_sha256"]
            or rows[2]["parent_git_asset_sha256"] != rows[1]["content_sha256"]):
        raise EvolutionError("execution asset lineage or authority drift")
    core = {"schema": "UCIE_B4_EXECUTION_ASSET_SNAPSHOT_V01", "assets": rows,
            "release_authorized": False, "source_coverage_complete": False}
    return {**core, "content_sha256": _digest(core)}


def search_technical_review_assets(query: str = "") -> dict:
    """One search across the three version and three execution review assets.

    The existing original SkillBook catalog and V01 searches remain intact.
    This is a bounded review shelf, not whole-library coverage or approval.
    """
    if (type(query) is not str or len(query) > 80
            or any(not (c.isalnum() or c in " ._-") for c in query)):
        raise EvolutionError("invalid review asset filter")
    version = search_version_review_assets()
    snapshot = build_execution_asset_snapshot()
    rows = [{"asset_id": x["asset_id"], "title": x["title"],
             "category": "VERSION_APPLICABILITY", "keywords": x["keywords"],
             "review_sha256": x["content_sha256"], "payload": x,
             "export_allowed": False} for x in version["assets"]]
    for asset, title, keywords in zip(snapshot["assets"], (
            "실행 경계 컴파일 검사", "Git 상태 결과 해석", "MCP 세션 검증"),
            (["Python", "PowerShell", "compile", "인용부호", "전송"],
             ["Git", "status", "porcelain", "종료", "출력"],
             ["MCP", "API", "JSON", "세션", "요청", "응답"])):
        rows.append({"asset_id": asset["asset_id"], "title": title,
                     "category": "EXECUTION_BOUNDARY", "keywords": keywords,
                     "review_sha256": asset["content_sha256"], "payload": asset,
                     "export_allowed": False})
    terms = query.casefold().split()
    matches = [row for row in rows if all(term in " ".join(
        [row["asset_id"], row["title"], row["category"], *row["keywords"]]).casefold()
        for term in terms)]
    return {"schema": "UCIE_B4_TECHNICAL_REVIEW_SEARCH_V01",
            "assets": matches, "total_assets": len(rows), "matched_count": len(matches),
            "execution_snapshot_sha256": snapshot["content_sha256"],
            "release_authorized": False, "network_requests": 0,
            "operating_database_writes": 0}
