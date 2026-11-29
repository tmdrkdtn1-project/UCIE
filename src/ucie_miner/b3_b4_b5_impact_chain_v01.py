"""UCIE B3/B4/B5 single pinned source-impact chain, inert review-only.

Connect the existing B1 capsules, B3/B4 proposed revision, authored B4
SkillBook, and B5 fixed evaluation tasks without adding sources or stores.
A caller-supplied revision declaration is NEVER authenticated public evidence.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .b1_b4_skillbook_capsule_link_v01 import build_pinned_b1_capsules
from .b4_revision_impact_v01 import RevisionImpactError, propose_affected_retests
from .b4_skillbook_draft_v01 import build_b4_skillbook
from .b4_transfer_boundary_v01 import build_transfer_hypothesis
from .b5_three_arm_study_v02 import build_b5_study_plan

SCHEMA = "UCIE_V2_B3_B4_B5_PINNED_IMPACT_CHAIN_V01"
SOURCE_TESTS = {
    "doc:python/cpython": (
        "tests/test_b3_documented_scandir_315_delta_v01.py",
        "tests/test_b3_first_party_callsite_audit_v01.py",
        "tests/test_ucie_skillbook_product_v01.py",
    ),
    "doc:git/git": (
        "tests/test_ucie_skillbook_002_git_porcelain_v01.py",
        "tests/test_ucie_skillbook_principle_composer_v01.py",
    ),
}
SHARED_TESTS = (
    "tests/test_b4_revision_impact_v01.py",
    "tests/test_b4_skillbook_draft_v01.py",
    "tests/test_b5_three_arm_study_v02.py",
    "tests/test_b5_matched_block_review_v03.py",
)


class ImpactChainError(ValueError):
    """A bounded review contract does not match the pinned UCIE baseline."""


def _receipt(value: dict) -> str:
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False,
                     separators=(",", ":")).encode("ascii")
    return sha256(raw).hexdigest()


def _linked_baseline() -> tuple[dict, dict, dict, dict]:
    """Fail closed if B1, B4, hypothesis and B5 disagree on a single pin."""
    caps = build_pinned_b1_capsules()
    book = build_b4_skillbook()
    hyp = build_transfer_hypothesis()
    study = build_b5_study_plan()
    if (len(caps) != 2 or len({c["source_id"] for c in caps}) != 2
            or {c["source_id"] for c in caps} != set(SOURCE_TESTS)
            or len(study["tasks"]) != 2
            or len(book["source_provenance"]) != 2
            or len(hyp["parent_source_refs"]) != 2
            or study["actual_human_observations"] != 0
            or study["product_release_approved"] is not False
            or book["released"] is not False
            or book["export_allowed"] is not False
            or book["capsule_link_status"] != "NOT_AVAILABLE_DO_NOT_INVENT"
            or book["capsule_ids"] != []
            or hyp["content_sha256"] != book["parent_hypothesis_sha256"]):
        raise ImpactChainError("BASELINE_CONTRACT_DRIFT")
    tasks = {t["case_id"]: t for t in study["tasks"]}
    provenance = {p["source_id"]: p for p in book["source_provenance"]}
    parents = {p["source_id"]: p for p in hyp["parent_source_refs"]}
    if (len(tasks) != 2 or len(provenance) != 2 or len(parents) != 2
            or set(provenance) != set(SOURCE_TESTS)
            or set(parents) != set(SOURCE_TESTS)):
        raise ImpactChainError("BASELINE_SOURCE_SET_DRIFT")
    linked = {}
    for cap in caps:
        sid, cid = cap["source_id"], cap["case_id"]
        task = tasks.get(cid)
        parent = parents[sid]
        origin = provenance[sid]
        if (task is None
                or task["capsule_id"] != cap["capsule_id"]
                or task["source_tag"] != cap["source_tag"]
                or task["source_document_sha256"] != cap["source_document_sha256"]
                or origin["sha256"] != parent["sha256"]
                or origin["sha256"] != cap["source_document_sha256"]
                or origin["tag"] != cap["source_tag"]
                or parent["tag"] != cap["source_tag"]
                or cap["rights_approved"] is not False
                or cap["independent_qa_verified"] is not False
                or cap["export_allowed"] is not False):
            raise ImpactChainError("B1_B4_B5_PROVENANCE_DRIFT")
        linked[sid] = {
            "source_id": sid,
            "case_id": cid,
            "capsule_id": cap["capsule_id"],
            "source_tag": cap["source_tag"],
            "source_sha256": cap["source_document_sha256"],
            "b5_task_id": cid,
        }
    return linked, book, hyp, study


def plan_pinned_impact_chain(changes: list[dict] | None = None) -> dict:
    """Return one deterministic *proposal*; never fetch, execute or promote.

    No observation is not an unchanged upstream source. A missing source
    report stays UNKNOWN. Even a self-asserted "independently_verified": true
    is rejected because this function has no trusted authentication channel.
    """
    if changes is None:
        changes = []
    if type(changes) is not list or len(changes) > 2:
        raise ImpactChainError("BOUNDED_DECLARED_SOURCE_REPORT_REQUIRED")
    for change in changes:
        if (type(change) is not dict
                or set(change) != {
                    "source_id", "expected_sha256", "observed_sha256",
                    "observed_tag", "independently_verified"
                }):
            raise ImpactChainError("INVALID_SOURCE_REPORT_SHAPE")
        if (type(change["source_id"]) is not str
                or type(change["expected_sha256"]) is not str
                or type(change["observed_sha256"]) is not str
                or type(change["observed_tag"]) is not str):
            raise ImpactChainError("UNTRUSTED_SOURCE_REPORT_TYPE")
        if change["independently_verified"] is not False:
            raise ImpactChainError("SELF_ASSERTED_VERIFICATION_REFUSED")
    linked, book, hyp, study = _linked_baseline()
    proposal = None
    if changes:
        try:
            proposal = propose_affected_retests(changes)
        except RevisionImpactError as exc:
            raise ImpactChainError("REVISION_DECLARATION_REJECTED") from exc
        if (proposal["hypothesis_id"] != hyp["hypothesis_id"]
                or proposal["hypothesis_sha256"] != hyp["content_sha256"]
                or proposal["revision_claims_authenticated"] is not False
                or proposal["test_execution"] != "NOT_RUN"
                or proposal["export_allowed"] is not False):
            raise ImpactChainError("REVISION_PROPOSAL_DRIFT")
    affected = {r["source_id"]: r for r in (
        proposal["affected_sources"] if proposal else [])}
    unchanged = set(proposal["unchanged_sources"]) if proposal else set()
    reported = set(affected) | unchanged
    if reported != {item["source_id"] for item in changes}:
        raise ImpactChainError("SOURCE_COVERAGE_DRIFT")
    rows = []
    for sid in sorted(linked):
        parent = linked[sid]
        changed = affected.get(sid)
        state = ("DECLARED_REVISION_REVIEW_REQUIRED" if changed else
                 "DECLARED_SAME_PIN_NOT_UPSTREAM_VERIFIED" if sid in unchanged else
                 "NOT_REPORTED_UNKNOWN")
        rows.append({
            **parent,
            "report_state": state,
            "proposed_tag": changed["proposed_tag"] if changed else None,
            "proposed_sha256": changed["proposed_sha256"] if changed else None,
            "source_authenticity": "NOT_INDEPENDENTLY_AUTHENTICATED",
            "b1_capsule_action": "REVALIDATE_PIN_AND_SCOPE" if changed else "NO_ACTION_PROVEN",
            "b4_skillbook_action": "REVIEW_DEPENDENT_CHAPTERS" if changed else "NO_ACTION_PROVEN",
            "b5_study_action": ("HOLD_CASE_RESULTS_PENDING_REPIN_AND_REVIEW"
                                if changed else "NO_NEW_VALIDITY_ASSURANCE"),
            "first_party_retest_files": list(SOURCE_TESTS[sid]) if changed else [],
            "retest_execution": "NOT_RUN",
            "owner_approved": False,
            "export_allowed": False,
        })
    affected_rows = [r for r in rows if r["report_state"] ==
                     "DECLARED_REVISION_REVIEW_REQUIRED"]
    retests = sorted({
        name for row in affected_rows for name in row["first_party_retest_files"]
    } | (set(SHARED_TESTS) if affected_rows else set()))
    status = ("DECLARED_REVISION_IMPACT_REVIEW_HOLD" if affected_rows else
              "NO_DECLARED_REVISION_NOT_SOURCE_VERIFICATION")
    result = {
        "schema": SCHEMA,
        "status": status,
        "source_report_count": len(changes),
        "pinned_source_count": len(rows),
        "affected_case_count": len(affected_rows),
        "declared_no_change_count": len(unchanged),
        "unknown_unreported_count": len(rows) - len(reported),
        "cases": rows,
        "affected_case_ids": sorted(r["case_id"] for r in affected_rows),
        "shared_principle": {
            "principle_id": book["parent_principle_id"],
            "principle_sha256": book["parent_principle_sha256"],
            "hypothesis_id": hyp["hypothesis_id"],
            "hypothesis_sha256": hyp["content_sha256"],
            "b4_skillbook_id": book["skillbook_id"],
            "b4_skillbook_sha256": book["content_sha256"],
            "action": ("REVIEW_SHARED_COMPOSITION_NOT_AUTOMATICALLY_REWRITE"
                       if affected_rows else "NO_DECLARED_IMPACT"),
        },
        "b5_plan_sha256": study["plan_sha256"],
        "b5_comparative_evidence": "NO_HUMAN_RESULTS_AUTHENTICATED",
        "normal_tools_baseline_standardized": False,
        "retest_files_proposed": retests,
        "retests_executed": 0,
        "revision_claims_authenticated": False,
        "upstream_updates_fetched": 0,
        "source_execution": False,
        "customer_code_inspected": False,
        "customer_release_approved": False,
        "owner_approved": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "export_allowed": False,
        "auto_promoted": False,
        "scheduler_changed": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "other_project_access": False,
    }
    return {**result, "receipt_sha256": _receipt(result)}
