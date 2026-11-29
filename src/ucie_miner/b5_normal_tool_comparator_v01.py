"""UCIE B5 comparator *proposal* gate; never approves tools or begins a trial.

Strict bounded metadata only. No URLs, executable commands, paths, participants,
third-party code, source expansion, data collection, persistence or networking.
"""
from __future__ import annotations

from hashlib import sha256
import json
import re

from .b5_pretrial_readiness_v01 import build_b5_pretrial_readiness
from .b5_three_arm_study_v02 import OPTIONS

SCHEMA = "UCIE_V2_B5_NORMAL_TOOLS_COMPARATOR_PROPOSAL_V01"
FIELDS = frozenset({
    "case_id", "capsule_id", "tool_name", "exact_version",
    "task_operation", "input_class", "disclosure_class",
    "same_task_rubric", "no_customer_or_private_data",
})
OPERATIONS = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": "REVIEW_PYTHON_DIRECTORY_BOUNDARY",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": "REVIEW_GIT_STATUS_RECORD_BOUNDARY",
}
INPUT_CLASSES = frozenset({"UCIE_OWNED_DISPOSABLE_FIXTURE_ONLY"})
DISCLOSURES = frozenset({"COUNT_ONLY", "EXPLICIT_SYNTHETIC_NAMES"})
TOOL_NAME = re.compile(r"[A-Za-z][A-Za-z0-9 .+_-]{1,63}\Z", re.ASCII)
VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}(?:[.+-][A-Za-z0-9.]+)?\Z", re.ASCII)


class ComparatorProposalError(ValueError):
    """Unknown, forged, unsafe, underdefined or overclaiming baseline proposal."""


def _digest(obj: dict) -> str:
    return sha256(json.dumps(
        obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")).hexdigest()


def review_normal_tool_baseline_proposals(proposals: object = None) -> dict:
    """Check two bounded review proposals; never grant tool/study approval."""
    readiness = build_b5_pretrial_readiness()
    if (readiness["status"] !=
            "INSTRUMENT_CONTRACT_REVIEWED_HUMAN_STUDY_HOLD"
            or readiness["human_observations"] != 0
            or readiness["study_start_authorized"] is not False
            or readiness["comparison_baseline_approved"] is not False
            or readiness["metric_results"] is not None):
        raise ComparatorProposalError("B5_READINESS_OR_ZERO_OBSERVATIONS_DRIFT")
    if proposals is None:
        proposals = ()
    if type(proposals) is not tuple or len(proposals) not in (0, 2):
        raise ComparatorProposalError("EXACT_TWO_CASES_OR_EMPTY_ONLY")
    capsules = {r["case_id"]: r["capsule_id"]
                for r in readiness["case_schedules"]}
    validated = []
    seen = set()
    for item in proposals:
        if type(item) is not dict or set(item) != FIELDS:
            raise ComparatorProposalError("INVALID_PROPOSAL_FIELDS")
        case = item["case_id"]
        if (type(case) is not str or case not in OPERATIONS or case in seen):
            raise ComparatorProposalError("UNKNOWN_OR_DUPLICATE_CASE")
        seen.add(case)
        if (type(item["capsule_id"]) is not str
                or item["capsule_id"] != capsules[case]
                or type(item["tool_name"]) is not str
                or TOOL_NAME.fullmatch(item["tool_name"]) is None
                or type(item["exact_version"]) is not str
                or len(item["exact_version"]) > 40
                or VERSION.fullmatch(item["exact_version"]) is None
                or type(item["task_operation"]) is not str
                or item["task_operation"] != OPERATIONS[case]
                or type(item["input_class"]) is not str
                or item["input_class"] not in INPUT_CLASSES
                or type(item["disclosure_class"]) is not str
                or item["disclosure_class"] not in DISCLOSURES
                or item["same_task_rubric"] is not True
                or item["no_customer_or_private_data"] is not True):
            raise ComparatorProposalError("UNSAFE_UNPINNED_OR_UNFAIR_COMPARATOR")
        validated.append({
            "case_id": case,
            "capsule_id": capsules[case],
            "tool_name": item["tool_name"],
            "exact_version_proposed": item["exact_version"],
            "task_operation": item["task_operation"],
            "input_class": item["input_class"],
            "disclosure_class": item["disclosure_class"],
            "structural_review": "CANDIDATE_ONLY_NOT_SELECTED",
            "runtime_installed_version_verified": False,
            "owner_approved": False,
        })
    if proposals and seen != set(OPERATIONS):
        raise ComparatorProposalError("INCOMPLETE_CASE_PAIR")
    validated.sort(key=lambda row: row["case_id"])
    body = {
        "schema": SCHEMA,
        "status": ("TWO_COMPARATOR_PROPOSALS_STRUCTURAL_REVIEW_HOLD"
                   if proposals else "NORMAL_TOOLS_COMPARATOR_UNSET_HOLD"),
        "parent_b5_readiness_sha256": readiness["receipt_sha256"],
        "b5_plan_sha256": readiness["source_b5_plan_sha256"],
        "case_proposals": validated,
        "proposal_count": len(validated),
        "comparator_selected_or_approved": False,
        "normal_tools_baseline_standardized": False,
        "exact_binary_or_tool_origin_verified": False,
        "tool_execution": False,
        "participant_trials_authorized": False,
        "human_observations": 0,
        "performance_metrics": None,
        "independent_qa": False,
        "rights_security_clearance": False,
        "export_allowed": False,
        "product_release_authorized": False,
        "holds": [
            "OWNER_TOOL_CHOICE_AND_EXACT_VERSION_ATTESTATION",
            "COMPARABLE_SAFE_WORKLOAD_AND_FAMILIARITY_REVIEW",
            "INDEPENDENT_RIGHTS_SECURITY_AND_CONSENT_REVIEW",
            "REAL_EDGE_AND_ACTUAL_HUMAN_OBSERVATIONS",
        ],
        "network_requests": 0,
        "files_read": 0,
        "files_written": 0,
        "operating_database_writes": 0,
        "other_projects_accessed": False,
    }
    if len(json.dumps(body, ensure_ascii=True)) > 9000:
        raise ComparatorProposalError("PROPOSAL_OUTPUT_TOO_LARGE")
    return {**body, "receipt_sha256": _digest(body)}
