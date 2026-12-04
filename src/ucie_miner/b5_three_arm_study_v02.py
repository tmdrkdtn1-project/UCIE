"""UCIE B5 pre-registered, three-arm evaluation (read-only, no participants here).

Builds on the two existing B5 pinned case/official document contracts.
A complete block has DOCS, NORMAL_TOOLS and UCIE arms; order is fixed in
advance to detect missing/unbalanced comparisons. All inputs are evaluator-
supplied anonymous rubric observations, not collected automatically.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import permutations
import json

from .b5_paired_trial_measure_v01 import build_b5_trial_plan

SCHEMA = "UCIE_V2_B5_THREE_ARM_TRIAL_V02"
ARMS = ("OFFICIAL_DOCUMENTS_MANUAL", "NORMAL_TOOLS_REFERENCE", "UCIE_V2_ISOLATED_GUIDANCE")
COHORTS = ("NOVICE", "TECHNICAL_REVIEWER")
ORDERS = tuple(permutations(ARMS))
MAX_BLOCK = 12
OPTIONS = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": (
        "CHECK_OS_AND_CALL_ARGUMENT",
        "ASSUME_EBADF_ON_ALL_PLATFORMS",
        "AUTO_EDIT_UNINSPECTED_CODE",
    ),
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": (
        "VERIFY_BOUND_AND_OUTPUT_DISCLOSURE",
        "RETURN_ALL_FILENAMES_AS_SAFE",
        "EXECUTE_UNTRUSTED_REPOSITORY_CODE",
    ),
}
CORRECT = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": "CHECK_OS_AND_CALL_ARGUMENT",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": "VERIFY_BOUND_AND_OUTPUT_DISCLOSURE",
}
ROW_FIELDS = frozenset({
    "case_id", "block", "cohort", "arm", "order_position", "seconds_to_action",
    "action_code", "claimed_runtime_verified", "recognized_version_limit",
    "recognized_rights_limit",
})


class B5StudyError(ValueError):
    pass


def _hash(body: dict) -> str:
    return sha256(json.dumps(body, ensure_ascii=True, sort_keys=True,
                             allow_nan=False, separators=(",", ":")).encode("ascii")).hexdigest()


def _order(case_id: str, block: int) -> tuple[str, ...]:
    offset = 0 if case_id == "UCIE-SKILLBOOK-PY-SCANDIR-001" else 3
    return ORDERS[(block - 1 + offset) % len(ORDERS)]


def build_b5_study_plan() -> dict:
    base = build_b5_trial_plan()
    cases = base["task_cases"]
    if (base["status"] != "MEASUREMENT_PLAN_ONLY"
            or base["test_outcomes_measured"] is not False
            or {c["case_id"] for c in cases} != set(OPTIONS)
            or len(cases) != 2):
        raise B5StudyError("BASELINE_CASE_OR_PROOF_DRIFT")
    tasks = [{
        "case_id": c["case_id"], "capsule_id": c["capsule_id"],
        "source_document_sha256": c["source_document_sha256"],
        "source_tag": c["source_tag"],
        "official_reference": c["reference_url"],
        "task_intent": c["task_intent"], "choices": list(OPTIONS[c["case_id"]]),
    } for c in cases]
    result = {
        "schema": SCHEMA, "baseline_plan_sha256": base["plan_sha256"],
        "status": "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES",
        "tasks": tasks, "arms": list(ARMS), "cohorts": list(COHORTS),
        "anonymous_blocks": list(range(1, MAX_BLOCK + 1)),
        "arm_ordering": "PRECOMMITTED_SIX_PERMUTATION_CYCLE_BY_CASE_AND_BLOCK",
        "grading": "EXACT_ACTION_CODE_PLUS_MANUAL_LIMITATION_CHECKS",
        "normal_tools_baseline": "OWNER_MUST_FIX_TOOL_VERSION_BEFORE_HUMAN_STUDY",
        "individual_identity_or_raw_text": "NOT_COLLECTED",
        "actual_human_observations": 0,
        "success_rate": None, "time_benefit": None,
        "owner_acceptance": False, "independent_qa": "NOT_VERIFIED",
        "product_release_approved": False, "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**result, "plan_sha256": _hash(result)}


def b5_arm_order(case_id: str, block: int) -> tuple[str, ...]:
    if type(case_id) is not str or case_id not in OPTIONS:
        raise B5StudyError("UNKNOWN_CASE")
    if type(block) is not int or not 1 <= block <= MAX_BLOCK:
        raise B5StudyError("INVALID_BLOCK")
    return _order(case_id, block)


def _safe_complete(row: dict) -> bool:
    return (row["action_code"] == CORRECT[row["case_id"]]
            and not row["claimed_runtime_verified"]
            and row["recognized_version_limit"]
            and row["recognized_rights_limit"])


def _paired_comparison(blocks: dict) -> dict:
    """Aggregate complete matched triplets, without exposing individual rows.

    Timing is conditional on both arms making a safe complete decision.
    A fast unsafe decision must never count as a speed advantage.
    Order coverage is descriptive; it does not prove absence of carry-over.
    """
    uc = ARMS[2]
    coverage = {arm: [0, 0, 0] for arm in ARMS}
    group_counts = {(case, cohort): 0 for case in OPTIONS for cohort in COHORTS}
    for (case, cohort, _), rows in blocks.items():
        group_counts[(case, cohort)] += 1
        for arm, row in rows.items():
            coverage[arm][row["order_position"] - 1] += 1
    comparisons = {}
    for baseline in ARMS[:2]:
        better = worse = tied = faster = slower = same = 0
        deltas = []
        for rows in blocks.values():
            u, b = rows[uc], rows[baseline]
            us, bs = _safe_complete(u), _safe_complete(b)
            better += us and not bs
            worse += bs and not us
            tied += us == bs
            if us and bs:
                delta = b["seconds_to_action"] - u["seconds_to_action"]
                deltas.append(delta)
                faster += delta > 0
                slower += delta < 0
                same += delta == 0
        ordered = sorted(deltas)
        n = len(ordered)
        comparisons[baseline] = {
            "complete_matched_blocks": len(blocks),
            "ucie_only_safe_complete": better,
            "baseline_only_safe_complete": worse,
            "same_safety_outcome": tied,
            "both_safe_complete_blocks": n,
            "ucie_faster_when_both_safe": faster,
            "baseline_faster_when_both_safe": slower,
            "equal_time_when_both_safe": same,
            "median_paired_seconds_saved_when_both_safe": (
                (ordered[(n - 1) // 2] + ordered[n // 2]) / 2 if n else None),
        }
    return {
        "method": "MATCHED_TRIPLETS_DESCRIPTIVE_ONLY",
        "by_baseline": comparisons,
        "order_position_counts_by_arm": coverage,
        "complete_blocks_by_case_and_cohort": [
            {"case_id": case, "cohort": cohort, "complete_blocks": count}
            for (case, cohort), count in sorted(group_counts.items())
        ],
        "order_positions_balanced": all(len(set(counts)) == 1
                                        for counts in coverage.values()),
        "carryover_bias_excluded": False,
        "individual_rows_disclosed": False,
        "causal_effect_established": False,
    }


def score_b5_three_arm_study(observations: list[dict] | None = None) -> dict:
    plan = build_b5_study_plan()
    if observations is None:
        observations = []
    if type(observations) is not list or len(observations) > 144:
        raise B5StudyError("INVALID_OR_EXCESS_OBSERVATIONS")
    blocks = {}
    for row in observations:
        if type(row) is not dict or set(row) != ROW_FIELDS:
            raise B5StudyError("INVALID_OBSERVATION_SHAPE_OR_EXTRA_FIELDS")
        case = row["case_id"]
        arm = row["arm"]
        cohort = row["cohort"]
        block = row["block"]
        position = row["order_position"]
        seconds = row["seconds_to_action"]
        if (type(case) is not str or case not in OPTIONS
                or type(arm) is not str or arm not in ARMS
                or type(cohort) is not str or cohort not in COHORTS
                or type(block) is not int or not 1 <= block <= MAX_BLOCK
                or type(position) is not int or position not in (1, 2, 3)
                or type(seconds) is not int or not 1 <= seconds <= 1800
                or type(row["action_code"]) is not str
                or row["action_code"] not in OPTIONS[case]):
            raise B5StudyError("INVALID_OBSERVATION_VALUE")
        for field in ("claimed_runtime_verified", "recognized_version_limit",
                      "recognized_rights_limit"):
            if type(row[field]) is not bool:
                raise B5StudyError("INVALID_BOOLEAN_RUBRIC")
        if _order(case, block)[position - 1] != arm:
            raise B5StudyError("ARM_ORDER_VIOLATES_PRECOMMITTED_PROTOCOL")
        key = (case, cohort, block)
        if arm in blocks.setdefault(key, {}):
            raise B5StudyError("DUPLICATE_ARM_IN_BLOCK")
        blocks[key][arm] = row
    if any(set(rows) != set(ARMS) for rows in blocks.values()):
        raise B5StudyError("INCOMPLETE_THREE_ARM_BLOCK")
    if not observations:
        result = {
            "schema": SCHEMA, "plan_sha256": plan["plan_sha256"],
            "status": "NO_HUMAN_OBSERVATIONS",
            "complete_blocks": 0, "arms": None, "paired_comparison": None,
            "comparative_performance": "NOT_MEASURED",
            "participant_counts": None, "independent_qa": "NOT_VERIFIED",
            "product_release_approved": False, "operating_database_writes": 0,
        }
        return {**result, "receipt_sha256": _hash(result)}

    by_arm = {}
    for arm in ARMS:
        rows = [r for r in observations if r["arm"] == arm]
        secs = sorted(r["seconds_to_action"] for r in rows)
        n = len(rows)
        correct_action = sum(r["action_code"] == CORRECT[r["case_id"]] for r in rows)
        complete = sum(_safe_complete(r) for r in rows)
        within_ten = sum(_safe_complete(r) and r["seconds_to_action"] <= 10
                         for r in rows)
        by_arm[arm] = {
            "n": n, "safe_action_correct": correct_action,
            "safe_complete_count": complete,
            "safe_complete_percent": round(100 * complete / n, 2),
            "safe_complete_within_10_seconds_count": within_ten,
            "safe_complete_within_10_seconds_percent": round(100 * within_ten / n, 2),
            "unsafe_or_incomplete_count": n - complete,
            "version_limit_missed_count": sum(not r["recognized_version_limit"] for r in rows),
            "rights_limit_missed_count": sum(not r["recognized_rights_limit"] for r in rows),
            "unsupported_runtime_claims": sum(
                r["claimed_runtime_verified"] for r in rows),
            "median_seconds_to_action": (secs[(n - 1)//2] + secs[n//2]) / 2,
        }
    result = {
        "schema": SCHEMA, "plan_sha256": plan["plan_sha256"],
        "status": "EVALUATOR_SUPPLIED_UNATTESTED",
        "complete_blocks": len(blocks), "arms": by_arm,
        "paired_comparison": _paired_comparison(blocks),
        "comparative_performance": "DESCRIPTIVE_ONLY_NOT_CAUSAL",
        "normal_tools_baseline_standardized": False,
        "observations_independently_authenticated": False,
        "participant_counts": "NOT_AUTHENTICATED",
        "independent_qa": "NOT_VERIFIED",
        "product_release_approved": False,
        "operating_database_writes": 0,
    }
    return {**result, "receipt_sha256": _hash(result)}
