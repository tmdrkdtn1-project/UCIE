"""UCIE B3-B5 scoped first-party synthetic retest and SkillBook review cycle.

Operates only on the TWO already-curated Python/Git evidence capsules. Runs
approved UCIE-authored synthetic recipes only after explicit opt-in. A clean
synthetic result never authenticates any *proposed* upstream revision.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .b3_b4_b5_impact_chain_v01 import plan_pinned_impact_chain
from .b4_skillbook_draft_v01 import build_b4_skillbook
from .b4_transfer_boundary_v01 import evaluate_transfer_case
from .skillbook_scandir_qa_v01 import evaluate_skillbook_scandir
from .skillbook_git_porcelain_product_v01 import (
    DEMO_OBSERVED, demonstrate_in_memory_consumer,
)
from .skillbook_git_porcelain_recipe_v01 import (
    PorcelainSummaryError, summarize_porcelain_v1_z,
)

SCHEMA = "UCIE_V2_B3_B5_FIRST_PARTY_RETEST_CYCLE_V01"
PY = "doc:python/cpython"
GIT = "doc:git/git"
EXPECTED_CASES = {
    PY: "UCIE-SKILLBOOK-PY-SCANDIR-001",
    GIT: "UCIE-SKILLBOOK-GIT-PORCELAIN-002",
}


class RetestCycleError(ValueError):
    """Source, review candidate or synthetic experiment contract drift."""


def _hash(value: dict) -> str:
    data = json.dumps(value, ensure_ascii=True, sort_keys=True,
                      allow_nan=False, separators=(",", ":")).encode("ascii")
    return sha256(data).hexdigest()


def _probe(probe_id: str, condition: bool) -> dict:
    return {"probe_id": probe_id, "outcome": "PASS" if condition else "FAIL"}


def _python_checks(row: dict) -> list[dict]:
    """Use existing W08 nine real first-party positive/negative experiments."""
    try:
        qa = evaluate_skillbook_scandir()
        valid = (
            type(qa) is dict
            and qa.get("skillbook_id") == row["case_id"]
            and qa.get("skillbook_source_document_sha256") == row["source_sha256"]
            and qa.get("independent_qa_verified") is False
            and qa.get("export_allowed") is False
            and qa.get("public_network_requests") == 0
            and qa.get("operating_database_writes") == 0
            and qa.get("actual_owner_directory_scanned") is False
            and type(qa.get("cases")) is list
            and qa.get("case_count") == len(qa["cases"]) == 9
            and type(qa.get("passed_count")) is int
            and type(qa.get("failed_count")) is int
            and qa["passed_count"] + qa["failed_count"] == 9
        )
        if not valid:
            return [_probe("PY_FIRST_PARTY_QA_CONTRACT", False)]
        checks = []
        for item in qa["cases"]:
            if type(item) is not dict or set(item) != {
                    "case_id", "status", "synthetic_only"}:
                return [_probe("PY_FIRST_PARTY_QA_CONTRACT", False)]
            ident = item["case_id"]
            if (type(ident) is not str
                    or not ident.isascii() or not ident.replace("_", "").isalnum()
                    or not 1 <= len(ident) <= 64):
                return [_probe("PY_FIRST_PARTY_QA_CONTRACT", False)]
            checks.append(_probe("PY_" + ident,
                                 item["status"] == "PASS"
                                 and item["synthetic_only"] is True))
        if (len({x["probe_id"] for x in checks}) != 9
                or sum(x["outcome"] == "PASS" for x in checks)
                   != qa["passed_count"]):
            return [_probe("PY_FIRST_PARTY_QA_CONTRACT", False)]
        return checks
    except Exception:
        # Never include source contents, temp paths, or exception messages.
        return [_probe("PY_FIRST_PARTY_EXECUTION_FAIL_CLOSED", False)]


def _git_checks(row: dict) -> list[dict]:
    """Use the existing real in-memory consumer and four negative controls."""
    try:
        qa = demonstrate_in_memory_consumer()
        accepted = (
            type(qa) is dict and qa.get("status") == DEMO_OBSERVED
            and qa.get("skillbook_id") == row["case_id"]
            and qa.get("source_document_sha256") == row["source_sha256"]
            and qa.get("demo_entries") == 4
            and qa.get("budget_3_rejected") is True
            and qa.get("real_ucie_recipe_executed") is True
            and qa.get("filename_or_private_data_returned") is False
            and qa.get("real_repository_inspected") is False
            and qa.get("git_subprocess_invoked") is False
            and qa.get("independent_qa_verified") is False
            and qa.get("export_allowed") is False
            and qa.get("network_requests") == 0
            and qa.get("operating_database_writes") == 0
        )
        checks = [_probe("GIT_EXISTING_FIRST_PARTY_CONSUMER", accepted)]
        denied = (
            ("MISSING_NUL", b" M missing-terminator", 2),
            ("PARENT_PATH", b"?? ../not-allowed\x00", 2),
            ("BAD_STATUS", b"XY unsupported\x00", 2),
            ("EXCEEDED_ENTRY_BUDGET", b" M one\x00?? two\x00", 1),
        )
        for ident, payload, budget in denied:
            try:
                summarize_porcelain_v1_z(payload, max_entries=budget)
            except PorcelainSummaryError:
                checks.append(_probe("GIT_" + ident, True))
            else:
                checks.append(_probe("GIT_" + ident, False))
        return checks
    except Exception:
        return [_probe("GIT_FIRST_PARTY_EXECUTION_FAIL_CLOSED", False)]


def _transfer_checks() -> list[dict]:
    """Static, first-party transfer controls; no arbitrary third source."""
    cases = (
        ("PY_AUTHORIZED_BOUNDED", "BOUNDED_SCANDIR", True,
         "CANDIDATE_WITHIN_TESTED_BOUNDARY"),
        ("GIT_AUTHORIZED_BOUNDED", "BOUNDED_GIT_PORCELAIN", True,
         "CANDIDATE_WITHIN_TESTED_BOUNDARY"),
        ("PY_MISSING_PERMISSION", "BOUNDED_SCANDIR", False, "REJECT"),
        ("THIRD_UNBOUNDED_UNSUPPORTED", "SYNTHETIC_UNBOUNDED_SERVICE_ENUMERATION",
         True, "REJECT"),
    )
    checks = []
    for ident, technology, permitted, decision in cases:
        try:
            result = evaluate_transfer_case({
                "case_id": "UCIE_" + ident,
                "technology": technology,
                "caller_authorized": permitted,
                "bounded_input": True,
                "fail_closed": True,
                "disclosure_documented": True,
                "evidence_pinned": technology !=
                    "SYNTHETIC_UNBOUNDED_SERVICE_ENUMERATION",
            })
            checks.append(_probe("TRANSFER_" + ident, (
                result["decision"] == decision
                and result["release_approved"] is False
            )))
        except Exception:
            checks.append(_probe("TRANSFER_" + ident, False))
    return checks


def review_first_party_retest_cycle(
    changes: list[dict] | None = None, *, run_synthetic: bool = False,
) -> dict:
    """Return a content-addressed, in-memory unapproved revision worksheet.

    Executed probes test only the PREVIOUS pinned UCIE-owned recipes, NEVER
    new external revision bytes. Failure is retained as a negative worksheet
    row and always blocks any recommendation/release.
    """
    if type(run_synthetic) is not bool:
        raise RetestCycleError("EXPLICIT_BOOLEAN_OPT_IN_REQUIRED")
    impact = plan_pinned_impact_chain(changes)
    base = build_b4_skillbook()
    if (base["content_sha256"] !=
            impact["shared_principle"]["b4_skillbook_sha256"]
            or base["released"] is not False
            or base["export_allowed"] is not False):
        raise RetestCycleError("B4_ORIGINAL_DRAFT_DRIFT")
    affected = set(impact["affected_case_ids"])
    rows = {r["case_id"]: r for r in impact["cases"]}
    if (set(rows) != set(EXPECTED_CASES.values())
            or len(rows) != len(impact["cases"])
            or any(rows[expected]["source_id"] != sid
                   for sid, expected in EXPECTED_CASES.items())):
        raise RetestCycleError("FIXED_B1_B5_CASE_LINK_DRIFT")
    checks = []
    if run_synthetic and affected:
        for sid, ident in sorted(EXPECTED_CASES.items()):
            if ident not in affected:
                continue
            probes = (_python_checks(rows[ident]) if sid == PY
                      else _git_checks(rows[ident]))
            checks.append({
                "source_id": sid, "case_id": ident,
                "pinned_source_sha256": rows[ident]["source_sha256"],
                "probe_results": probes,
                "synthetic_only": True,
                "tested_material": "EXISTING_CURATED_UCIE_RECIPE_NOT_DECLARED_REVISION",
            })
        checks.append({
            "source_id": "UCIE_SHARED_AUTHORED_TRANSFER",
            "case_id": "UCIE-B4-HYP-BOUNDED-METADATA-001",
            "pinned_source_sha256": base["parent_hypothesis_sha256"],
            "probe_results": _transfer_checks(),
            "synthetic_only": True,
            "tested_material": "STATIC_UCIE_TRANSFER_HYPOTHESIS_ONLY",
        })
    total = sum(len(row["probe_results"]) for row in checks)
    passed = sum(x["outcome"] == "PASS" for row in checks
                 for x in row["probe_results"])
    failures = sorted(x["probe_id"] for row in checks
                      for x in row["probe_results"] if x["outcome"] != "PASS")
    # Re-composing the authored B4 draft is pure; it neither changes the
    # original source/versions nor creates executable export assets.
    candidate = build_b4_skillbook(changes) if affected else base
    impact_proposal = candidate["impact_proposal"]
    if affected:
        if (type(impact_proposal) is not dict
                or {x["source_id"] for x in impact_proposal["affected_sources"]}
                   != {row["source_id"] for row in impact["cases"]
                       if row["case_id"] in affected}
                or candidate["version"] != base["version"]
                or candidate["source_provenance"] != base["source_provenance"]
                or candidate["released"] is not False
                or candidate["owner_approved"] is not False
                or candidate["export_allowed"] is not False):
            raise RetestCycleError("UNTRUSTED_B4_CANDIDATE_OR_VERSION")
    elif candidate != base:
        raise RetestCycleError("UNEXPECTED_REVISION_DRAFT")
    if not affected:
        state = "NO_DECLARED_CHANGE_RETEST_NOT_RUN"
    elif not run_synthetic:
        state = "AFFECTED_CASES_RETEST_NOT_RUN_HOLD"
    elif failures:
        state = "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD"
    else:
        state = "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD"
    result = {
        "schema": SCHEMA,
        "status": state,
        "impact_receipt_sha256": impact["receipt_sha256"],
        "affected_case_ids": sorted(affected),
        "source_report_count": impact["source_report_count"],
        "missing_reports_remain_unknown": impact["unknown_unreported_count"],
        "source_revision_authentication": "NOT_PERFORMED",
        "proposed_upstream_material_executed": False,
        "synthetic_opt_in": run_synthetic,
        "probe_execution": bool(checks),
        "probe_count": total,
        "passed_probes": passed,
        "failed_probes": len(failures),
        "failed_probe_ids": failures,
        "tests": checks,
        "planned_repository_test_files": impact["retest_files_proposed"],
        "repository_test_files_executed_by_this_cycle": 0,
        "b4_revision_review_candidate": {
            "skillbook_id": base["skillbook_id"],
            "original_draft_sha256": base["content_sha256"],
            "proposed_draft_sha256": candidate["content_sha256"],
            "proposed_revision_impact_sha256": (
                impact_proposal["proposal_sha256"] if affected else None),
            "same_source_pins_preserved": (
                candidate["source_provenance"] == base["source_provenance"]),
            "approval_state": (
                "NEGATIVE_RESULTS_PRESERVED_REVIEW_HOLD" if failures else
                "UNTRUSTED_SOURCE_CHANGE_REVIEW_HOLD" if affected else
                "NO_REVISION_PROPOSED"),
            "draft_written_or_promoted": False,
            "source_attribution_and_rights_review_pending": True,
            "expert_review_required": bool(affected),
            "released": False,
        },
        "negative_result_evidence_in_receipt": bool(failures),
        "prior_results_or_journal_overwritten": False,
        "actual_human_b5_results_available": False,
        "independent_qa_verified": False,
        "owner_approved": False,
        "rights_approved": False,
        "customer_release_approved": False,
        "export_allowed": False,
        "auto_promoted": False,
        "new_source_added": False,
        "operating_database_writes": 0,
        "scheduler_changed": False,
        "network_requests": 0,
        "other_project_access": False,
    }
    return {**result, "receipt_sha256": _hash(result)}
