"""UCIE B5 pretrial readiness audit from existing pinned read-only contracts.

Never conducts human studies, approves external tools or collects results.
No runtime OS probes, subprocess, filesystem, network, customer inputs or writes.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json

from .b4_cross_os_skillbook_review_v01 import build_cross_os_skillbook_review
from .b5_three_arm_study_v02 import (
    ARMS, COHORTS, MAX_BLOCK, OPTIONS, b5_arm_order, build_b5_study_plan,
    score_b5_three_arm_study,
)
from .b5_matched_block_review_v03 import score_b5_matched_review_v03
from .b5_owner_review_preview_v01 import _plan as owner_preview_plan

SCHEMA = "UCIE_V2_B5_PRETRIAL_READINESS_AUDIT_V01"
REQUIRED_ARM_SET = frozenset({
    "OFFICIAL_DOCUMENTS_MANUAL",
    "NORMAL_TOOLS_REFERENCE",
    "UCIE_V2_ISOLATED_GUIDANCE",
})
REQUIRED_COHORT_SET = frozenset({"NOVICE", "TECHNICAL_REVIEWER"})
EXPECTED_CASES = frozenset({
    "UCIE-SKILLBOOK-PY-SCANDIR-001",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002",
})
HOLD_CODES = (
    "NORMAL_TOOL_EXACT_NAME_VERSION_UNSET",
    "REAL_NOVICE_OBSERVATIONS_NOT_COLLECTED",
    "REAL_TECHNICAL_REVIEWER_OBSERVATIONS_NOT_COLLECTED",
    "B5_CONSENT_PRIVACY_AND_OWNER_EDGE_NOT_ATTESTED",
    "INDEPENDENT_TECHNICAL_RIGHTS_SECURITY_REVIEW_PENDING",
)


class B5ReadinessError(ValueError):
    """A fixed link or measurement contract drifted; do not begin a study."""


def _digest(obj: dict) -> str:
    return sha256(json.dumps(
        obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")).hexdigest()


def build_b5_pretrial_readiness() -> dict:
    """Audit only existing first-party contracts; no external approval inputs."""
    review = build_cross_os_skillbook_review()
    plan = build_b5_study_plan()
    preview = owner_preview_plan()
    score = score_b5_three_arm_study([])
    matched = score_b5_matched_review_v03([])
    if (review["status"] != "STATIC_HISTORICAL_REFERENCES_REVIEW_HOLD"
            or review["independent_qa_verified"] is not False
            or review["export_allowed"] is not False
            or review["b5_handoff"]["human_observations"] != 0
            or review["b5_handoff"]["normal_tools_exact_version_fixed"] is not False
            or plan != preview
            or plan.get("status") != "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES"
            or plan.get("actual_human_observations") != 0
            or plan.get("product_release_approved") is not False
            or plan.get("normal_tools_baseline") !=
               "OWNER_MUST_FIX_TOOL_VERSION_BEFORE_HUMAN_STUDY"
            or set(plan["arms"]) != REQUIRED_ARM_SET
            or len(plan["arms"]) != 3
            or set(plan["cohorts"]) != REQUIRED_COHORT_SET
            or len(plan["cohorts"]) != 2
            or set(OPTIONS) != EXPECTED_CASES
            or len(plan["tasks"]) != 2
            or {t["case_id"] for t in plan["tasks"]} != EXPECTED_CASES
            or score["status"] != "NO_HUMAN_OBSERVATIONS"
            or score["complete_blocks"] != 0
            or score["arms"] is not None
            or score["participant_counts"] is not None
            or matched["status"] != "NO_HUMAN_OBSERVATIONS"
            or matched["case_cohort_breakdown"] is not None
            or matched["matched_blocks"] != 0):
        raise B5ReadinessError("PINNED_B4_B5_OR_ZERO_OBSERVATION_CONTRACT_DRIFT")
    by_id = {r["case_id"]: r for r in review["skillbook_revision_candidates"]}
    if any(task["capsule_id"] != by_id[task["case_id"]]["capsule_id"] or
           task["source_tag"] != by_id[task["case_id"]]["baseline_document_tag"] or
           task["source_document_sha256"] !=
           by_id[task["case_id"]]["baseline_document_sha256"]
           for task in plan["tasks"]):
        raise B5ReadinessError("B4_B5_CAPSULE_OR_SOURCE_DRIFT")
    # Count and confirm deterministic ordering per fixed case/block;
    # no participant observations are created by calculating these orders.
    schedules = []
    for case_id in sorted(EXPECTED_CASES):
        permutations = Counter()
        for block in range(1, MAX_BLOCK + 1):
            order = b5_arm_order(case_id, block)
            if (type(order) is not tuple or len(order) != 3
                    or set(order) != REQUIRED_ARM_SET):
                raise B5ReadinessError("UNBALANCED_OR_INVALID_THREE_ARM_ORDER")
            permutations[order] += 1
        if len(permutations) != 6 or set(permutations.values()) != {2}:
            raise B5ReadinessError("UNBALANCED_ORDER_REPETITION")
        schedules.append({
            "case_id": case_id,
            "capsule_id": by_id[case_id]["capsule_id"],
            "blocks_precommitted": MAX_BLOCK,
            "distinct_arm_orders": len(permutations),
            "repetitions_per_order": 2,
            "real_participants_observed": 0,
        })
    body = {
        "schema": SCHEMA,
        "status": "INSTRUMENT_CONTRACT_REVIEWED_HUMAN_STUDY_HOLD",
        "source_b4_review_sha256": review["content_sha256"],
        "source_b5_plan_sha256": plan["plan_sha256"],
        "empty_score_receipt_sha256": score["receipt_sha256"],
        "empty_matched_review_sha256": matched["review_sha256"],
        "case_schedules": schedules,
        "three_arms": list(ARMS),
        "two_cohorts": list(COHORTS),
        "human_observations": 0,
        "metric_results": None,
        "comparison_baseline_approved": False,
        "study_start_authorized": False,
        "study_completed": False,
        "owner_edge_verified": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "release_authorized": False,
        "hold_codes": list(HOLD_CODES),
        "next_review_action": "OWNER_SELECT_EXACT_NORMAL_TOOLS_AND_CONSENT_PROTOCOL",
        "original_v04_modified": False,
        "customer_data_accessed": False,
        "network_requests": 0,
        "operating_db_writes": 0,
        "automatic_promotion": False,
    }
    if len(json.dumps(body, ensure_ascii=True)) > 12000:
        raise B5ReadinessError("AUDIT_TOO_LARGE")
    return {**body, "receipt_sha256": _digest(body)}
