"""B4 review-only intake bridge for existing W01/W02 public candidates.

Accepts bounded W02 input, never derives a technical mechanism from PR titles
or a registry allowlist. Produces a deterministic source-bound triage queue.
Only existing separately curated B4 records may enter hypothesis comparison.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .local_v1_priority_v01 import require_local_work
from .library_entry import build_library_entry, LibraryEntryError
from .source_registry import get_source, SourceRegistryError, ACTIVE

SCHEMA = "UCIE_V2_B4_PUBLIC_EVIDENCE_HOLD_GATE_V01"
MAX_ITEMS = 24


class IntakeGateError(ValueError):
    """Reject conflicting, unauthorized or potentially promotive records."""


def _digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False
                             ).encode("utf-8")).hexdigest()


def triage_w02_evidence(records: list[dict]) -> dict:
    """Normalize approved-source metadata but hold *all* semantic assertions."""
    require_local_work("VIRTUAL_LIBRARY")
    if type(records) is not list or not 1 <= len(records) <= MAX_ITEMS:
        raise IntakeGateError("bounded nonempty public candidate list required")
    indexed = {}
    references = {}
    for record in records:
        try:
            entry = build_library_entry(record)
            source = get_source(entry["source_id"])
        except (LibraryEntryError, SourceRegistryError, ValueError,
                TypeError, KeyError) as exc:
            raise IntakeGateError("unsupported public evidence candidate") from exc
        if (source["status"] != ACTIVE
                or source["fetch_authorized_by_this_registry"] is not False
                or entry["entry_status"] != "UNVERIFIED_CANDIDATE_ONLY"
                or entry["approval_status"] != "NOT_APPROVED"
                or entry["human_approved"] is not False
                or entry["owner_signed"] is not False
                or entry["export_allowed"] is not False
                or entry["version_applicability_verified"] is not False
                or entry["independent_qa_status"] != "NOT_PERFORMED"
                or entry["source_executed"] is not False
                or entry["source_text_retained"] is not False):
            raise IntakeGateError("W01/W02 status or rights escalation")
        key = (entry["source_id"], entry["evidence_reference"])
        previous = references.get(key)
        if previous is not None and previous != entry["evidence_sha256"]:
            raise IntakeGateError("conflicting digest for exact source revision")
        references[key] = entry["evidence_sha256"]
        identity = entry["library_item_id"]
        if identity in indexed:
            previous_row = indexed[identity]
            if (previous_row["version_scope_claim"] !=
                    entry["version_scope_claim"]
                    or previous_row["kind"] != entry["kind"]
                    or previous_row["evidence_reference"] !=
                       entry["evidence_reference"]):
                raise IntakeGateError("same identity with conflicting metadata")
            continue
        indexed[identity] = {
            "library_item_id": identity,
            "source_id": entry["source_id"],
            "public_url": entry["public_url"],
            "evidence_reference": entry["evidence_reference"],
            "evidence_sha256": entry["evidence_sha256"],
            "revision_hint": entry["revision_hint"],
            "purpose_code": entry["purpose_code"],
            "kind": entry["kind"],
            "version_scope_claim": entry["version_scope_claim"],
            "triage_status": "HOLD_MECHANISM_NOT_REVIEWED",
            "missing_gates": [
                "MECHANISM_ANNOTATION_AND_COUNTEREXAMPLE",
                "SOURCE_REVISION_AUTHENTICATION",
                "FIRST_PARTY_TEST",
                "INDEPENDENT_QA",
                "RIGHTS_AND_OWNER_RELEASE",
            ],
            "hypothesis_created": False,
            "independent_qa_verified": False,
            "rights_approved": False,
            "export_allowed": False,
        }
    queue = [indexed[k] for k in sorted(indexed)]
    groups = {}
    for row in queue:
        groups.setdefault(row["purpose_code"], set()).add(row["source_id"])
    cross_source = [
        {"purpose_code": purpose, "distinct_sources": len(sources),
         "candidate_status": "SAME_PURPOSE_NOT_MECHANISM_PROOF"}
        for purpose, sources in sorted(groups.items())
        if len(sources) >= 2
    ]
    result = {
        "schema": SCHEMA,
        "submitted_count": len(records),
        "unique_count": len(queue),
        "duplicate_count": len(records) - len(queue),
        "review_queue": queue,
        "cross_source_purpose_matches": cross_source,
        "source_registry_approval_is_not_semantic_approval": True,
        "hypothesis_count": 0,
        "source_fetch_performed": False,
        "source_code_executed": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "customer_release_authorized": False,
        "auto_promoted": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**result, "content_sha256": _digest(result)}


def combined_curated_and_unreviewed(candidate_records: list[dict]) -> dict:
    """Keep unreviewed W02 intake separate from independently curated B4."""
    from .ucie_v2_b4_fourth_technology_bridge_v01 import (
        build_four_technology_review,
    )
    pending = triage_w02_evidence(candidate_records)
    curated = build_four_technology_review()
    if (curated["approved_for_export"] is not False
            or curated["independent_qa_verified"] is not False
            or pending["hypothesis_count"] != 0):
        raise IntakeGateError("review boundary bypass")
    return {
        "schema": "UCIE_V2_B4_SEPARATED_INTAKE_AND_CURATED_REVIEW_V01",
        "pending_intake": pending,
        "curated_review": curated,
        "unreviewed_evidence_used_as_hypothesis_proof": False,
        "customer_release_authorized": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }


COLLECTED_REVIEW_SCHEMA = "UCIE_V2_COLLECTED_EVIDENCE_ASSET_REVIEW_V01"


def review_collected_handoff(handoff: dict, *, offset: int = 0,
                             limit: int = 20, expanded: bool = False) -> dict:
    """Route existing W04 linked collection metadata to B3/B4 review.

    Exact source AND canonical PR URL must match a parent anchor. A new PR
    in the same repository is not a revision of that parent. W04 evidence
    digests can describe different metadata, not the upstream code bytes.
    Never use them as commit or document pins. Each page is a bounded review
    of caller-supplied data, not an authenticated or persisted observation.
    """
    from .library_search import (
        search_linked_public_candidates, SCHEMA as W04_SCHEMA, MAX_LIMIT,
    )
    from .ucie_v2_revision_impact_v01 import (
        build_integrated_review_graph, assess_integrated_revision_impacts,
        build_expanded_review_graph, assess_expanded_revision_impacts,
    )
    if type(expanded) is not bool:
        raise IntakeGateError("invalid graph selection")
    build_graph = build_expanded_review_graph if expanded else build_integrated_review_graph
    assess_impact = assess_expanded_revision_impacts if expanded else assess_integrated_revision_impacts
    from .ucie_v2_b4_falsification_revision_batch_v01 import _source_candidates
    from .ucie_v2_capsule_v01 import build_from_existing_ucie

    require_local_work("VIRTUAL_LIBRARY")
    page = search_linked_public_candidates(handoff, limit=limit, offset=offset,
                                          group_revisions=False)
    complete = page["status"] == "READ_ONLY_UNVERIFIED_LIBRARY_SEARCH_NO_GO"
    if (page["schema"] != W04_SCHEMA or page["auto_promoted"] is not False
            or page["approved_or_exportable_items"] != 0
            or page["network_requests"] != 0
            or page["operating_database_writes"] != 0):
        raise IntakeGateError("collection search authority drift")
    if not complete:
        result = {
            "schema": COLLECTED_REVIEW_SCHEMA,
            "status": "HOLD_SOURCE_LINKAGE_INCOMPLETE",
            "offset": offset, "returned_count": 0, "total_matches": None,
            "rows": [], "affected_assets": [], "proposed_test_files": [],
            "review_only": True, "source_revision_authenticated": False,
            "automatic_scheduling": False, "tests_executed": False,
            "customer_release_authorized": False, "history_persisted": False,
            "network_requests": 0, "operating_database_writes": 0,
        }
        return {**result, "content_sha256": _digest(result)}

    if (type(handoff.get("linked_revisions")) is not int
            or handoff["linked_revisions"] != page["source_linked_count"]
            or handoff["linked_revisions"] != len(handoff["tasks"])):
        raise IntakeGateError("incomplete collection snapshot counts")
    graph = build_graph()
    parent = triage_w02_evidence(_source_candidates())["review_queue"]
    capsule = build_from_existing_ucie()
    anchors = {
        row["source_id"]: (row["public_url"], row["revision_hint"])
        for row in parent
    }
    anchors["repo:modelcontextprotocol/python-sdk"] = (
        capsule.official_source_url, capsule.fixed_commit)
    if (len(anchors) != 3
            or any(pin != graph["source_pins"].get(sid)
                   for sid, (_, pin) in anchors.items())):
        raise IntakeGateError("collection parent anchor drift")

    # Route once per source/PR/commit. Keep distinct W04 evidence IDs in
    # the group: different metadata observations are not silently lost.
    grouped = {}
    for row in page["items"]:
        if (row["human_approved"] is not False or row["export_allowed"] is not False
                or row["lifecycle"] != "UNVERIFIED_CANDIDATE_ONLY"):
            raise IntakeGateError("collection row authority drift")
        key = (row["source_id"], row["public_url"], row["revision_hint"])
        group = grouped.setdefault(key, {"ids": set(), "digests": set()})
        group["ids"].add(row["review_candidate_sha256"])
        group["digests"].add(row["evidence_sha256"])

    candidates = {}
    for sid, url, pin in grouped:
        if sid in anchors and url == anchors[sid][0] and pin != anchors[sid][1]:
            candidates.setdefault(sid, set()).add(pin)

    # Pagination limits display rows, not the parent impact decision.
    # Examine all three exact parent cohorts even if no parent is visible.
    # A cohort exceeding the existing bound remains explicitly unresolved.
    whole_snapshot = offset == 0 and page["returned_count"] == page["total_matches"]
    complete_cohorts = set(candidates) if whole_snapshot else set()
    unresolved_cohorts = set()
    if not whole_snapshot:
        for sid in sorted(anchors):
            url, original_pin = anchors[sid]
            number = url.rsplit("/", 1)[-1]
            cohort = search_linked_public_candidates(
                handoff, source_id=sid, query="pr:" + number + ":",
                limit=MAX_LIMIT, group_revisions=False)
            if (cohort["status"] != page["status"]
                    or cohort["schema"] != W04_SCHEMA
                    or cohort["approved_or_exportable_items"] != 0
                    or cohort["auto_promoted"] is not False):
                raise IntakeGateError("parent cohort authority drift")
            if cohort["returned_count"] != cohort["total_matches"]:
                unresolved_cohorts.add(sid)
                continue
            exact = {row["revision_hint"] for row in cohort["items"]
                     if row["source_id"] == sid and row["public_url"] == url
                     and row["revision_hint"] != original_pin}
            if not candidates.get(sid, set()) <= exact:
                raise IntakeGateError("parent cohort snapshot mismatch")
            if exact:
                candidates[sid] = exact
                complete_cohorts.add(sid)
    signals = tuple({
        "source_id": sid, "previous_pin": anchors[sid][1],
        "candidate_pin": next(iter(pins)),
    } for sid, pins in sorted(candidates.items())
        if len(pins) == 1 and sid in complete_cohorts)
    impact = assess_impact(signals)
    # Conflicts must HOLD dependent assets even though no candidate is
    # selected for a retest proposal. An oversize cohort is also unknown.
    blocked_sources = unresolved_cohorts | {
        sid for sid, values in candidates.items() if len(values) > 1}
    blocked_assets = set()
    for sid in sorted(blocked_sources):
        previous = anchors[sid][1]
        # Hypothetical different pin solely computes dependency closure.
        # Never expose this as a candidate revision or proposed retest.
        alternate = ("0" if previous[0] != "0" else "1") + previous[1:]
        blocked = assess_impact(({
            "source_id": sid, "previous_pin": previous,
            "candidate_pin": alternate},))
        blocked_assets.update(blocked["affected_assets"])
    rows = []
    for (sid, url, pin), group in sorted(grouped.items()):
        if sid not in anchors or url != anchors[sid][0]:
            status = "HOLD_NEW_RESEARCH_CANDIDATE_NOT_PARENT_REVISION"
        elif pin == anchors[sid][1]:
            status = "KNOWN_PARENT_PIN_METADATA_ONLY_NO_RETEST"
        elif len(candidates[sid]) > 1:
            status = "HOLD_COMPETING_PARENT_REVISION_HINTS"
        elif sid not in complete_cohorts:
            status = "HOLD_PARENT_COHORT_EXCEEDS_REVIEW_BOUND"
        else:
            status = "HOLD_PARENT_REVISION_CANDIDATE_RETEST_PROPOSED"
        rows.append({
            "source_id": sid, "public_url": url, "revision_hint": pin,
            "route_status": status,
            "review_candidate_sha256s": sorted(group["ids"]),
            "evidence_sha256s": sorted(group["digests"]),
            "metadata_observation_count": len(group["ids"]),
            "mechanism_proven": False, "source_revision_authenticated": False,
            "export_allowed": False,
        })
    result = {
        "schema": COLLECTED_REVIEW_SCHEMA,
        "status": "COLLECTION_METADATA_REVIEW_ONLY",
        "offset": offset, "returned_count": page["returned_count"],
        "total_matches": page["total_matches"],
        "whole_snapshot_reviewed": whole_snapshot,
        "complete_changed_parent_cohorts": sorted(complete_cohorts),
        "unresolved_parent_source_ids": sorted(blocked_sources),
        "unresolved_parent_asset_ids": sorted(blocked_assets),
        "parent_impact_scope": "ALL_THREE_PINNED_PARENT_COHORTS",
        "next_offset": (offset + page["returned_count"]
                        if page["returned_count"]
                        and offset + page["returned_count"] < page["total_matches"]
                        else None),
        "grouped_revision_count": len(rows), "rows": rows,
        "graph_sha256": graph["graph_sha256"],
        "impact_receipt_sha256": impact["receipt_sha256"],
        "affected_assets": impact["affected_assets"],
        "proposed_test_files": impact["proposed_test_files"],
        "review_only": True, "source_revision_authenticated": False,
        "automatic_scheduling": False, "tests_executed": False,
        "customer_release_authorized": False, "history_persisted": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**result, "content_sha256": _digest(result)}


def read_existing_collection_handoff(root, *, offset: int = 0,
                                     limit: int = 20) -> dict:
    """Internal opt-in entry point through the existing query-only ledger reader.

    Only an independently authorized UCIE root may be supplied by a caller.
    Never call collection, create missing ledgers, or change operating data.
    This is not a new HTTP route, scheduled action, or write API.
    """
    from pathlib import Path
    from .verification_handoff import prepare_verification_handoff
    from .library_search import MAX_LIMIT, MAX_PAGE_OFFSET
    require_local_work("VIRTUAL_LIBRARY")
    if (type(offset) is not int or not 0 <= offset <= MAX_PAGE_OFFSET
            or type(limit) is not int or not 1 <= limit <= MAX_LIMIT):
        raise IntakeGateError("collection review page outside bounds")
    root = Path(root)
    if (root.name.casefold() != "ucie" or not root.is_dir()
            or any(p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction())
                   for p in (root, *root.parents))):
        raise IntakeGateError("dedicated UCIE checkout required")
    return prepare_verification_handoff(root)


def review_existing_collected_library(root, *, offset: int = 0,
                                      limit: int = 20) -> dict:
    return review_collected_handoff(
        read_existing_collection_handoff(root, offset=offset, limit=limit),
        offset=offset, limit=limit)
