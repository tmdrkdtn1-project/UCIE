"""Explicit review-only bridge from P11 history to existing asyncio assets.

No scheduler entry, ledger migration, automatic trial, or trusted promotion.
Default calls inspect only fixed source bytes. The caller may explicitly
request the existing bounded P11 reader and/or a first-party fixed trial.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from . import ucie_asyncio_revision_review_v01 as review
from .ucie_asyncio_p11_readonly_v01 import SCOPE as HISTORY_SCOPE

SCHEMA = "UCIE_ASYNCIO_LEARNING_LIBRARY_HANDOFF_V01"
FAMILY = "PY_ASYNCIO_FACTORY_CLEANUP_INTERACTION"
PUBLIC_REVISION = "ba4a0790aa8438ccd847e86910f71c9823849d05"
PUBLIC_URL = "https://github.com/python/cpython/pull/156401"
_HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class LearningHandoffError(ValueError):
    pass


def _check(ok, reason):
    if not ok:
        raise LearningHandoffError(reason)


def _hex(value):
    return type(value) is str and _HEX64.fullmatch(value) is not None


def _sealed(record):
    return (type(record) is dict and _hex(record.get("content_sha256"))
            and review.digest({k: v for k, v in record.items()
                               if k != "content_sha256"}) == record["content_sha256"])


def _read_history():
    # Reuse the installation-bound existing reader. No arbitrary root or
    # alternate DB path is accepted by this bridge. No detector trial here.
    from .ucie_asyncio_p11_readonly_v01 import read_automatic_matrix_feedback
    here = Path(__file__).absolute()
    _check(not any(p.is_symlink() or p.is_junction() for p in (here, *here.parents)),
           "HISTORY_ROOT_HOLD")
    return read_automatic_matrix_feedback(here.parents[2])


def _history_context(feedback):
    """Project only the related record from the existing validated reader.

    The P11 reader owns full semantic validation. This projection verifies
    linkage and scope, not independent authenticity or current applicability.
    No caller-supplied history is accepted by the public handoff API.
    """
    _check(type(feedback) is dict, "P11_PROJECTION_HOLD")
    if feedback.get("status") == "P11_FEEDBACK_NOT_ENABLED":
        return {"status": "P11_NOT_ENABLED", "related_matrix": None}
    _check(feedback.get("history_projection_scope") == HISTORY_SCOPE,
           "P11_PROJECTION_SCOPE_HOLD")
    n = feedback.get("recorded_experiments")
    _check(feedback.get("status") == "P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
           and type(n) is int and 0 <= n <= 2400
           and type(feedback.get("receipt_hash_matches")) is int
           and feedback["receipt_hash_matches"] == n
           and type(feedback.get("receipt_hash_unmatched")) is int
           and feedback["receipt_hash_unmatched"] == 0
           and feedback.get("recommendations_available") is True,
           "P11_RECEIPT_LINKAGE_HOLD")
    history = feedback.get("automatic_operation_matrix_history")
    _check(type(history) is dict and type(history.get("records")) is list
           and 0 <= len(history["records"]) <= 5
           and history.get("initial_observation_included") is False
           and history.get("full_history_validated") is False
           and type(history.get("record_count")) is int
           and history["record_count"] == len(history["records"])
           and history.get("auto_promoted") is False
           and history.get("production_adopted") is False,
           "P11_MATRIX_HISTORY_HOLD")
    related, seen = [], set()
    for row in history["records"]:
        _check(type(row) is dict and type(row.get("selected")) is dict,
               "P11_MATRIX_SHAPE_HOLD")
        selected = row["selected"]
        family, mid = selected.get("family"), selected.get("matrix_id")
        _check(type(family) is str and _hex(mid) and mid not in seen,
               "P11_MATRIX_IDENTITY_HOLD")
        seen.add(mid)
        if family != FAMILY:
            continue
        raw = {k: v for k, v in row.items() if k != "receipt_sha256"}
        t = row.get("trial")
        _check(row.get("origin") == "P11_AUTOMATIC_FIRST_PARTY_TRIAL"
               and _hex(row.get("receipt_sha256"))
               and review.digest(raw) == row["receipt_sha256"]
               and selected.get("source_id") == "repo:python/cpython"
               and selected.get("public_url") == PUBLIC_URL
               and selected.get("public_revision") == PUBLIC_REVISION
               and selected.get("contract_source_sha256") == review.PINNED_MODULES["static_asyncio_resource"]
               and type(t) is dict and t.get("matrix_id") == mid
               and type(t.get("case_count")) is int and 1 <= t["case_count"] <= 16
               and type(t.get("matched_cases")) is int
               and type(t.get("mismatched_cases")) is int
               and 0 <= t["mismatched_cases"] <= t["case_count"]
               and t["matched_cases"] + t["mismatched_cases"] == t["case_count"]
               and t.get("status") == ("FIRST_PARTY_MATRIX_REGRESSION_HELD" if t["mismatched_cases"]
                    else "FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED")
               and all(row.get(k) is False for k in ("production_adopted", "auto_promoted",
                    "upstream_fix_verified", "independent_qa", "export_allowed")),
               "P11_RELATED_MATRIX_LINKAGE_HOLD")
        related.append(dict(matrix_id=mid, receipt_sha256=row["receipt_sha256"],
                            historical_matched_cases=t["matched_cases"],
                            historical_mismatched_cases=t["mismatched_cases"],
                            relation="RELATED_SCOPE_NOT_PARENT_EVIDENCE_OR_APPROVAL"))
    _check(len(related) <= 1, "P11_RELATED_MATRIX_DUPLICATE_HOLD")
    if not related:
        return {"status": "NO_RELATED_MATRIX_IN_VERIFIED_VIEW", "related_matrix": None}
    row = related[0]
    return {"status": ("HISTORICAL_REGRESSION_REVIEW_REQUIRED" if row["historical_mismatched_cases"]
                       else "RELATED_HISTORICAL_OBSERVATION_ONLY"), "related_matrix": row}


def _check_bundle(bundle):
    _check(_sealed(bundle) and bundle.get("schema") == review.SCHEMA
           and all(bundle.get(k) is False for k in ("production_adopted", "rights_approved",
               "independent_qa_verified", "automatic_training", "auto_promoted",
               "release_authorized", "export_allowed")), "ASSET_AUTHORITY_HOLD")
    receipt, chapter, machine = (bundle.get(k) for k in ("receipt", "chapter", "machine"))
    _check(type(receipt) is dict and type(chapter) is dict and type(machine) is dict
           and receipt.get("source_pins") == review.PINNED_MODULES
           and all(receipt.get(k) is False for k in ("production_adopted", "rights_approved",
               "independent_qa", "auto_promoted", "release_authorized", "fixture_source_executed"))
           and receipt.get("first_party_static_fixture_only") is True
           and type(receipt.get("cases")) is int
           and receipt["cases"] == sum(review.CASE_COUNTS.values())
           and _hex(bundle.get("receipt_sha256"))
           and review.digest(receipt) == bundle["receipt_sha256"]
           and chapter.get("receipt_sha256") == machine.get("receipt_sha256") == bundle["receipt_sha256"]
           and chapter.get("publication_status") == "REVIEW_ONLY_NOT_APPROVED"
           and type(chapter.get("text")) is str
           and len(chapter["text"]) <= 16000
           and sha256(chapter["text"].encode("utf-8")).hexdigest() == chapter.get("text_sha256")
           and machine.get("cohort_sha256") == receipt.get("cohort_sha256")
           and machine.get("fixture_source_execution_allowed") is False
           and machine.get("independent_qa_verified") is False
           and machine.get("candidate_sha256") == review.PINNED_MODULES["static_asyncio_resource_review_v04"]
           and machine.get("runtime_execution_enabled") is False
           and machine.get("customer_data_input_allowed") is False
           and machine.get("rights_approved") is False
           and machine.get("export_allowed") is False
           and bundle.get("status") in ("FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED", "REVISION_REGRESSION_HOLD"),
           "ASSET_RECEIPT_LINKAGE_HOLD")


def prepare_review(*, include_history=False, run_fixed_trial=False):
    """Return bounded review context and, only when requested, draft assets.

    A source-byte match is not a runtime pass. Old P11 observations are
    context only. This function neither dispatches nor records learning.
    """
    _check(type(include_history) is bool and type(run_fixed_trial) is bool,
           "EXPLICIT_REVIEW_FLAGS_REQUIRED")
    plan = review.preview_dependency_retest()
    _check(_sealed(plan) and plan.get("schema") == "UCIE_ASYNCIO_DEPENDENCY_RETEST_PROPOSAL_V01"
           and plan.get("baseline_source_pins") == review.PINNED_MODULES
           and plan.get("status") in ("DEPENDENCY_DRIFT_REVIEW_REQUIRED", "NO_LINKED_DEPENDENCY_BYTE_CHANGE")
           and plan.get("historical_result_is_current_pass") is False
           and plan.get("automatic_scheduling") is False,
           "DEPENDENCY_REVIEW_HOLD")
    context = {"status": "NOT_REQUESTED", "related_matrix": None}
    bundle = None
    history_called = False
    trial_called = False
    if plan["status"] == "DEPENDENCY_DRIFT_REVIEW_REQUIRED":
        status = "DEPENDENCY_DRIFT_HOLD"
    else:
        if include_history:
            history_called = True
            try:
                context = _history_context(_read_history())
            except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, ImportError):
                context = {"status": "P11_HISTORY_HELD", "related_matrix": None}
        if context["status"] in ("P11_HISTORY_HELD", "P11_NOT_ENABLED", "HISTORICAL_REGRESSION_REVIEW_REQUIRED"):
            status = "HISTORICAL_CONTEXT_HOLD"
        elif run_fixed_trial:
            trial_called = True
            bundle = review.build_review_bundle()
            _check_bundle(bundle)
            status = ("FIRST_PARTY_DRAFT_ASSETS_READY_NOT_ADOPTED" if
                      bundle["status"] == "FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED"
                      else "FIXED_TRIAL_REGRESSION_HOLD")
        else:
            status = "REVIEW_PLAN_ONLY_NO_TRIAL"
    payload = dict(schema=SCHEMA, status=status, dependency_review=plan,
                   history_context=context, draft_assets=bundle,
                   history_projection_scope=HISTORY_SCOPE if history_called else "NOT_REQUESTED",
                   full_historical_matrix_chain_validated=False,
                   existing_history_reader_called=history_called,
                   fixed_trial_called=trial_called,
                   historical_result_is_current_pass=False,
                   worker_policy_changed=False, automatic_scheduling=False,
                   operating_database_writes=0, experience_ledger_writes=0,
                   network_requests=0, production_adopted=False, auto_promoted=False,
                   independent_qa_verified=False, rights_approved=False,
                   release_authorized=False, export_allowed=False)
    return {**payload, "content_sha256": review.digest(payload)}
