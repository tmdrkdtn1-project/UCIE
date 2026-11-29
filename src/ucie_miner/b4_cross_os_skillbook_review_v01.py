"""UCIE B4 read-only cross-OS SkillBook applicability review; NEVER a release gate.

This assembles previously observed, separately scoped GitHub CI references.
It does NOT retrieve CI logs, verify signatures, execute probes, or grant
technical, rights, human, B5 or customer approvals. Untrusted supplied
metadata can at most match a known historical reference, never attest it.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .b4_exact_windows_native_review_v01 import _pin_parent, PYTHON_PROBES, GIT_PROBES
from .b4_full_source_revision_proof_v01 import PINNED_MATERIAL
from .b5_three_arm_study_v02 import build_b5_study_plan

SCHEMA = "UCIE_V2_B4_CROSS_OS_SKILLBOOK_APPLICABILITY_REVIEW_V01"
REPO = "tmdrkdtn1-project/UCIE"
# Historic first-party receipts: NOT newly attested by this module.
HISTORICAL = (
    {
        "platform": "LINUX_UBUNTU_2404",
        "run_id": 46239648305,
        "source_head": "cb06ffc68a87504dccec370d68d49d1299f4640f",
        "source_tree": "2191467c011f189be929b87f1dffbcb0dc2c223a",
        "receipt_sha256": "96b899bb15389142eeb6484edf517dcb9784c57dc9375863f0c3b6dcc9b29b49",
        "python_version": "3.15.2",
        "git_version": "2.56.1",
        "reported_probe_count": 6,
    },
    {
        "platform": "WINDOWS_2025",
        "run_id": 46242048774,
        "source_head": "24fbcff5c51e79c09318fa71f8c7cb28615c47c0",
        "source_tree": "1f868b2cf1f40cfc0b2cfe00c89e6cce86d9c6f3",
        "receipt_sha256": "b3a2da1802483b602fefd8039261cb49dfbc6548a295f077687d0313399e63b8",
        "python_version": "3.15.2",
        "git_version": "2.56.1.windows.1",
        "reported_probe_count": 6,
    },
)
CASE_IDS = frozenset({
    "UCIE-SKILLBOOK-PY-SCANDIR-001",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002",
})
SOURCE_IDS = frozenset({"doc:python/cpython", "doc:git/git"})


class CrossOSReviewError(ValueError):
    """Fail closed on lineage, scope or historical receipt metadata drift."""


def _digest(value: dict) -> str:
    return sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")).hexdigest()


def _metadata_matches(receipts: object) -> bool:
    if receipts is None:
        return False
    if type(receipts) is not tuple or len(receipts) != 2:
        raise CrossOSReviewError("EXACTLY_TWO_HISTORICAL_RECEIPTS_REQUIRED")
    for supplied, expected in zip(receipts, HISTORICAL):
        if type(supplied) is not dict or supplied != expected:
            raise CrossOSReviewError("HISTORICAL_CI_REFERENCE_MISMATCH")
    # Equality against constants is NOT proof of GitHub provenance.
    return True


def build_cross_os_skillbook_review(receipts: object = None) -> dict:
    """Build bounded original B4 human+machine review and a truthful B5 handoff."""
    matched_metadata = _metadata_matches(receipts)
    cases, book = _pin_parent()
    if (type(cases) is not tuple or len(cases) != 2
            or type(book) is not dict
            or book.get("export_allowed") is not False
            or book.get("released") is not False
            or {c.get("source_id") for c in cases} != SOURCE_IDS
            or {c.get("case_id") for c in cases} != CASE_IDS):
        raise CrossOSReviewError("PARENT_B1_B4_LINEAGE_MISMATCH")
    plan = build_b5_study_plan()
    if (type(plan) is not dict
            or plan.get("status") != "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES"
            or plan.get("actual_human_observations") != 0
            or plan.get("product_release_approved") is not False
            or {t.get("case_id") for t in plan.get("tasks", [])} != CASE_IDS
            or len(plan.get("tasks", [])) != 2):
        raise CrossOSReviewError("B5_NO_HUMAN_OBSERVATIONS_CONTRACT_DRIFT")
    task_by_case = {t["case_id"]: t for t in plan["tasks"]}
    for c in cases:
        task = task_by_case[c["case_id"]]
        if (task.get("capsule_id") != c.get("capsule_id")
                or task.get("source_tag") != c.get("old_tag")
                or task.get("source_document_sha256") !=
                   c.get("baseline_source_sha256")):
            raise CrossOSReviewError("B5_CAPSULE_SOURCE_OR_VERSION_DRIFT")
    rows = []
    for c in sorted(cases, key=lambda x: x["source_id"]):
        sid = c["source_id"]
        pin = PINNED_MATERIAL.get(sid)
        if (type(pin) is not dict
                or c.get("old_tag") != pin["old"]["tag"]
                or c.get("new_tag") != pin["new"]["tag"]
                or c.get("baseline_source_sha256") != pin["old"]["sha256"]
                or c.get("new_source_git_blob_sha1_provider_observed")
                   != pin["new"]["git_blob_sha1"]
                or c.get("chapter_candidate", {}).get("version_change_approved")
                   is not False
                or len(c.get("capsule_id", "")) < 10):
            raise CrossOSReviewError("SOURCE_BYTE_OR_CAPSULE_PIN_DRIFT")
        python_case = sid == "doc:python/cpython"
        rows.append({
            "case_id": c["case_id"],
            "capsule_id": c["capsule_id"],
            "baseline_capsule_sha256": c["baseline_capsule_sha256"],
            "source_id": sid,
            "baseline_document_tag": pin["old"]["tag"],
            "candidate_document_tag": pin["new"]["tag"],
            "baseline_document_sha256": pin["old"]["sha256"],
            "candidate_document_sha256": pin["new"]["sha256"],
            "original_chapter_id": c["chapter_candidate"]["chapter_id"],
            "original_chapter_text": c["chapter_candidate"]["original_ucie_guidance"],
            "allowed_recommendation": (
                "Consume a scoped os.scandir iterator inside one local with block; "
                "return copied names, not an escaping live iterator."
                if python_case else
                "Parse only explicitly supplied bounded porcelain v1 -z bytes; "
                "require both rename paths and return counts, not paths."
            ),
            "observed_native_probe_ids": list(
                PYTHON_PROBES if python_case else GIT_PROBES),
            "explicit_counterexample": (
                "Cross-thread shared live iterator safety and new-in-3.15.2 "
                "regression are NOT established by controlled close."
                if python_case else
                "Two vendor binaries and one rename fixture do NOT establish "
                "all Git statuses, versions or platform binary equivalence."
            ),
            "supported_runtime_evidence": [
                {"platform": r["platform"], "python": r["python_version"],
                 "git": r["git_version"], "run_id": r["run_id"]}
                for r in HISTORICAL
            ],
            "old_skillbook_rewritten": False,
            "version_revision_approved": False,
        })
    body = {
        "schema": SCHEMA,
        "status": ("HISTORICAL_METADATA_MATCHED_REVIEW_HOLD"
                   if matched_metadata else "STATIC_HISTORICAL_REFERENCES_REVIEW_HOLD"),
        "parent_b4_skillbook_id": book["skillbook_id"],
        "parent_b4_sha256": book["content_sha256"],
        "historical_ci_references": [
            {**r, "run_url": "https://github.com/" + REPO +
             "/actions/runs/" + str(r["run_id"])} for r in HISTORICAL
        ],
        "historical_reference_metadata_match_only": matched_metadata,
        "ci_logs_fetched_by_this_module": False,
        "ci_source_sha_new_commit_retested": False,
        "native_probes_executed_by_this_module": False,
        "upstream_provenance_signature_verified": False,
        "skillbook_revision_candidates": rows,
        "generalization": {
            "type": "UCIE_AUTHORED_REVIEWABLE_HYPOTHESIS_NOT_UPSTREAM_FACT",
            "candidate": "Explicit ownership/lifetime and bounded inputs help "
                         "make metadata operations reviewable.",
            "nontransferable": "Git bytes have no live iterator: Git parsing "
                               "cannot certify Python shared-iterator safety.",
            "cross_technology_universality_proven": False,
        },
        "machine_contract": {
            "type": "REVIEW_ONLY_READ_ONLY_NO_EXECUTION",
            "one_case_one_capsule": True,
            "exact_two_approved_sources": True,
            "historical_ci_metadata_can_never_grant_approval": True,
            "actual_b5_triplet_measurement": "NOT_RUN",
        },
        "b5_handoff": {
            "case_ids": sorted(CASE_IDS),
            "three_arm_plan_only": True,
            "normal_tools_exact_version_fixed": False,
            "human_observations": 0,
            "owner_edge_review": "PENDING",
            "actual_user_trials": "NOT_RUN",
        },
        "independent_qa_verified": False,
        "rights_approved": False,
        "human_technical_review_approved": False,
        "owner_approved": False,
        "old_skillbooks_modified": False,
        "auto_promotion": False,
        "export_allowed": False,
        "customer_release_approved": False,
        "owner_host_changed": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "other_project_access": False,
    }
    if len(json.dumps(body, ensure_ascii=True)) > 18000:
        raise CrossOSReviewError("REVIEW_SIZE_LIMIT_EXCEEDED")
    return {**body, "content_sha256": _digest(body)}


def render_cross_os_review_markdown(review: dict) -> str:
    """Only render exact no-input review content, never arbitrary supplied text."""
    if type(review) is not dict or review != build_cross_os_skillbook_review():
        raise CrossOSReviewError("REVIEW_CONTENT_OR_GATE_DRIFT")
    lines = ["# UCIE B4 SkillBook 001/002 cross-OS review (DRAFT)", "",
             "This is a historic first-party CI reference, not fresh native "
             "verification, human approval, independent QA or export permission.", ""]
    for row in review["skillbook_revision_candidates"]:
        lines += ["## " + row["case_id"], "",
                  "B1 capsule: " + row["capsule_id"],
                  "Old/new source: " + row["baseline_document_tag"] + " / " +
                  row["candidate_document_tag"],
                  "UCIE-authored safe boundary: " + row["allowed_recommendation"],
                  "Counterexample: " + row["explicit_counterexample"], ""]
    lines += ["## Decision", "", "B4: review only; no original book mutation.",
              "B5: no observed participants; normal-tools version unselected.",
              "Rights, independent technical QA, owner acceptance and B6: HOLD.", ""]
    text = "\n".join(lines)
    if len(text.encode("utf-8")) > 12000:
        raise CrossOSReviewError("RENDER_SIZE_LIMIT_EXCEEDED")
    return text
