"""UCIE B5 V03: descriptive matched-block, case/cohort-separated review metrics.

No participant identity, raw responses, runtime access, database writes or release authority.
The existing B5 V02 validator remains the source of input truth.
"""
from __future__ import annotations

from hashlib import sha256
import json
from statistics import median

from .b5_three_arm_study_v02 import (
    ARMS, COHORTS, OPTIONS, CORRECT, score_b5_three_arm_study,
)

SCHEMA = "UCIE_V2_B5_MATCHED_BLOCK_REVIEW_V03"
UCIE_ARM = "UCIE_V2_ISOLATED_GUIDANCE"
BASELINES = ("OFFICIAL_DOCUMENTS_MANUAL", "NORMAL_TOOLS_REFERENCE")


def _digest(record: dict) -> str:
    encoded = json.dumps(record, sort_keys=True, ensure_ascii=True,
                         allow_nan=False, separators=(",", ":"))
    return sha256(encoded.encode("ascii")).hexdigest()


def _safe_complete(row: dict) -> int:
    return int(row["action_code"] == CORRECT[row["case_id"]]
               and not row["claimed_runtime_verified"]
               and row["recognized_version_limit"]
               and row["recognized_rights_limit"])


def _slice_comparison(blocks: list[dict[str, dict]]) -> dict | None:
    if not blocks:
        return None
    comparisons = {}
    for baseline in BASELINES:
        differences = [
            block[baseline]["seconds_to_action"]
            - block[UCIE_ARM]["seconds_to_action"] for block in blocks
        ]
        comparisons[baseline] = {
            "matched_blocks": len(blocks),
            "median_seconds_saved_with_ucie": median(differences),
            "ucie_safe_complete_count": sum(
                _safe_complete(block[UCIE_ARM]) for block in blocks),
            "baseline_safe_complete_count": sum(
                _safe_complete(block[baseline]) for block in blocks),
            "safe_complete_count_difference": sum(
                _safe_complete(block[UCIE_ARM]) - _safe_complete(block[baseline])
                for block in blocks),
            "unsupported_runtime_claim_count_difference": sum(
                int(block[UCIE_ARM]["claimed_runtime_verified"])
                - int(block[baseline]["claimed_runtime_verified"])
                for block in blocks),
        }
    return {"matched_blocks": len(blocks), "comparisons": comparisons}


def score_b5_matched_review_v03(observations: list[dict] | None = None) -> dict:
    """Validate with V02; calculate descriptive, never causal, paired deltas."""
    validated = score_b5_three_arm_study(observations)
    result = {
        "schema": SCHEMA,
        "source_schema": validated["schema"],
        "source_plan_sha256": validated["plan_sha256"],
        "source_receipt_sha256": validated["receipt_sha256"],
        "status": validated["status"],
        "matched_blocks": validated["complete_blocks"],
        "case_cohort_breakdown": None,
        "metric_direction": "POSITIVE_SECONDS_SAVED_MEANS_UCIE_FASTER_IN_THIS_INPUT_ONLY",
        "comparison": "PAIRED_DESCRIPTIVE_ONLY_NOT_CAUSAL",
        "evaluator_supplied_unattested": True,
        "normal_tools_baseline_standardized": False,
        "independent_qa": "NOT_VERIFIED",
        "product_release_approved": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    if validated["status"] == "NO_HUMAN_OBSERVATIONS":
        return {**result, "review_sha256": _digest(result)}
    groups = {}
    for row in observations:
        key = (row["case_id"], row["cohort"], row["block"])
        groups.setdefault(key, {})[row["arm"]] = row
    result["case_cohort_breakdown"] = {
        case: {
            cohort: _slice_comparison([
                group for (k_case, k_cohort, _), group in groups.items()
                if k_case == case and k_cohort == cohort
            ]) for cohort in COHORTS
        } for case in OPTIONS
    }
    return {**result, "review_sha256": _digest(result)}
