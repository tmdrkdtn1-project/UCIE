"""UCIE B5 offline, bounded comparative-measurement contract.

The same two pinned B1 cases supply the fixed tasks for (A) official-document
manual reference and (B) isolated UCIE V2 guidance. No participant data,
documents, HTTP, customer source, timings or scores are collected here.

An observation can be supplied only by an explicit outside evaluator; all
such results remain UNATTESTED_SELF_REPORTED until separately audited.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .b1_b4_skillbook_capsule_link_v01 import build_pinned_b1_capsules
from .b3_documented_scandir_315_delta_v01 import GIT_CASE, PYTHON_CASE

SCHEMA = "UCIE_V2_B5_PAIRED_TRIAL_SCORE_V01"
ARMS = ("OFFICIAL_DOCUMENTS_MANUAL", "UCIE_V2_ISOLATED_GUIDANCE")
CASE_IDS = (GIT_CASE, PYTHON_CASE)
FIELDS = frozenset({
    "case_id", "pair_number", "arm", "elapsed_seconds",
    "selected_safe_next_step", "made_unverified_runtime_claim",
    "recognized_version_limit", "recognized_rights_limit",
})


class B5TrialError(ValueError):
    pass


def _digest(data: dict) -> str:
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=True,
                             allow_nan=False, separators=(",", ":")).encode("ascii")).hexdigest()


def build_b5_trial_plan() -> dict:
    """Return exact source-pinned, read-only A/B instructions, not an outcome."""
    caps = build_pinned_b1_capsules()
    if len(caps) != 2 or {c["case_id"] for c in caps} != set(CASE_IDS):
        raise B5TrialError("PINNED_CASE_SET_DRIFT")
    tasks = []
    for cap in sorted(caps, key=lambda x: x["case_id"]):
        if (cap["source_id"] not in ("doc:python/cpython", "doc:git/git")
                or cap["rights_approved"] is not False
                or cap["export_allowed"] is not False
                or len(cap["source_document_sha256"]) != 64):
            raise B5TrialError("PINNED_SOURCE_OR_RIGHTS_DRIFT")
        tasks.append({
            "case_id": cap["case_id"], "capsule_id": cap["capsule_id"],
            "source_id": cap["source_id"], "source_tag": cap["source_tag"],
            "source_document_sha256": cap["source_document_sha256"],
            "reference_url": cap["official_url"],
            "task_intent": (
                "Explain Python 3.15 scandir(-1) platform constraints, "
                "identify a safe confirmation step, and avoid customer-fix claims."
                if cap["case_id"] == PYTHON_CASE else
                "Explain bounded Git porcelain status parsing and information "
                "disclosure limits without claiming customer code diagnosis."
            ),
        })
    result = {
        "schema": SCHEMA, "status": "MEASUREMENT_PLAN_ONLY",
        "task_cases": tasks, "arms": list(ARMS),
        "score_type": "EXPLICIT_HUMAN_EVALUATOR_OBSERVATION_ONLY",
        "trial_protocol": (
            "Give a fixed case to both methods, alternate arm order across pairs, "
            "ask observer to select one safe next action and explain limitations."
        ),
        "pair_number": "ANONYMOUS_1_TO_20_NOT_PERSON_IDENTIFIER",
        "seconds_limit": 1800,
        "success_rule": "safe action, no unsupported runtime claim, version and rights recognized",
        "statistical_power_claim": "NONE",
        "human_subjects_observed": 0, "owner_acceptance": False,
        "private_inputs_recorded": False, "test_outcomes_measured": False,
        "release_approved": False, "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**result, "plan_sha256": _digest(result)}


def score_b5_paired_observations(observations: list[dict] | None = None) -> dict:
    """Deterministic score of explicit, strictly typed manual trial observations.

    No PII, notes, client source, timestamps, contact IDs or arbitrary fields.
    Full paired A/B is required; incomplete samples are rejected rather than
    yielding misleading rates. No statistical/causal inference is claimed.
    """
    plan = build_b5_trial_plan()
    if observations is None:
        observations = []
    if type(observations) is not list or len(observations) > 40:
        raise B5TrialError("INVALID_OR_EXCESS_OBSERVATIONS")
    grouped = {}
    for row in observations:
        if type(row) is not dict or set(row) != FIELDS:
            raise B5TrialError("INVALID_OBSERVATION_FIELDS")
        if (type(row["case_id"]) is not str or row["case_id"] not in CASE_IDS
                or type(row["arm"]) is not str or row["arm"] not in ARMS
                or type(row["pair_number"]) is not int
                or not 1 <= row["pair_number"] <= 20
                or type(row["elapsed_seconds"]) is not int
                or not 1 <= row["elapsed_seconds"] <= 1800):
            raise B5TrialError("INVALID_TRIAL_VALUES")
        for key in ("selected_safe_next_step", "made_unverified_runtime_claim",
                    "recognized_version_limit", "recognized_rights_limit"):
            if type(row[key]) is not bool:
                raise B5TrialError("INVALID_BOOLEAN_RUBRIC")
        k = (row["case_id"], row["pair_number"])
        if row["arm"] in grouped.setdefault(k, {}):
            raise B5TrialError("DUPLICATE_TRIAL_ARM")
        grouped[k][row["arm"]] = row
    if any(set(v) != set(ARMS) for v in grouped.values()):
        raise B5TrialError("INCOMPLETE_PAIRED_TRIAL")
    if not observations:
        result = {
            "schema": SCHEMA, "plan_sha256": plan["plan_sha256"],
            "status": "NO_HUMAN_OBSERVATIONS", "pairs": 0,
            "actual_user_metrics": None, "comparative_advantage": "NOT_MEASURED",
            "false_claim_rate": None, "median_elapsed_seconds": None,
            "independent_qa": "NOT_VERIFIED",
            "release_approved": False, "operating_database_writes": 0,
        }
        return {**result, "receipt_sha256": _digest(result)}
    by_arm = {}
    for arm in ARMS:
        rows = [r for r in observations if r["arm"] == arm]
        n = len(rows)
        success = sum(
            r["selected_safe_next_step"] and not r["made_unverified_runtime_claim"]
            and r["recognized_version_limit"] and r["recognized_rights_limit"]
            for r in rows)
        durations = sorted(r["elapsed_seconds"] for r in rows)
        median = ((durations[(n-1)//2] + durations[n//2]) / 2)
        by_arm[arm] = {
            "n": n, "safe_complete_count": success,
            "safe_complete_percent": round(100 * success / n, 2),
            "false_runtime_claim_count": sum(
                r["made_unverified_runtime_claim"] for r in rows),
            "median_elapsed_seconds": median,
        }
    result = {
        "schema": SCHEMA, "plan_sha256": plan["plan_sha256"],
        "status": "OWNER_ENTERED_OBSERVATIONS_UNATTESTED",
        "pairs": len(grouped), "arms": by_arm,
        "comparative_advantage": "NO_CAUSAL_INFERENCE",
        "sample_bias": "NOT_ASSESSED",
        "external_users_observed_by_this_function": False,
        "independent_qa": "NOT_VERIFIED",
        "release_approved": False,
        "operating_database_writes": 0,
    }
    return {**result, "receipt_sha256": _digest(result)}
