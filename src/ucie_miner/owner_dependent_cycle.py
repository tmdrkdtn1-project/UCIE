"""Existing owner BASE worker's optional, separately authorized follow-up.

Called only after BASE collection and report succeeded, under its existing
OS-held lock. Historical Stage10 403 fields stay untouched. A new optional
failure is reported separately and cannot masquerade as BASE failure/success.
"""
from .shared_core_authority import approved
from .shared_core_quota import SharedCoreQuota
from .public_discovery import classify_stage10_discovery_error, STAGE10_FAILURE_PHASES

FAILED = "DEPENDENT_COLLECTOR_FAILED_OWNER_REVIEW"
HELD = "DEPENDENT_PRIOR_FAILURE_HELD_NO_GET"
PAUSED = "DEPENDENT_BUDGET_PAUSED_NO_GET"
PARTIAL = "DEPENDENT_PARTIAL_BUDGET_NO_GO"
DONE = "DEPENDENT_CANDIDATES_STAGED_UNVERIFIED"
DISABLED = "DEPENDENT_OPT_IN_DISABLED_NO_GET"


def run_after_base(root, prior, *, quota=None):
    """Only bounded metadata receipt fields; never promote or retry a failure."""
    try:
        # Opt-out must not erase a previously failed stage's review hold.
        if prior.get("dependent_stage_status") in (FAILED, HELD):
            return {"dependent_stage_status": HELD}
        if not approved(root, "stage10"):
            return {"dependent_stage_status": DISABLED}
        if quota is None:
            quota = SharedCoreQuota(root)
        if not isinstance(quota, SharedCoreQuota) or quota.root.resolve() != root.resolve():
            raise ValueError("dependent quota root mismatch")
        from .public_hourly_staging import optional_public_skill_staging
        result = optional_public_skill_staging(
            root, shared_core_quota=quota, include_downstream_core=True)
        status = result.get("status")
        if result.get("production_approved") is not False or result.get("approved_rules_added") != 0:
            raise ValueError("dependent approval contract drift")
        if status == "STAGE10_HOURLY_DISABLED":
            return {"dependent_stage_status": DISABLED}
        if status == "STAGE10_SHARED_CORE_HELD_NO_GET":
            return {"dependent_stage_status": PAUSED, "dependent_core_gets_upper_bound": 0}
        if status not in ("STAGE10_UNVERIFIED_STAGED_NO_GO", "STAGE10_HOURLY_PARTIAL_NO_GO"):
            raise ValueError("dependent outcome rejected")
        n = result.get("shared_core_stage10_get_attempts")
        gets = result.get("shared_core_followup_get_attempts_upper_bound")
        doc = result.get("non_core_document_attempts")
        limits = {"STAGE13":5,"STAGE14":2,"STAGE15":4}
        if (type(n) is not int or not 1 <= n <= 8 or type(gets) is not dict
                or set(gets) != set(limits)
                or any(type(gets[k]) is not int or not 0 <= gets[k] <= v for k,v in limits.items())
                or type(doc) is not int or not 0 <= doc <= 1
                or result.get("stage16_self_ci_authority_held") is not True):
            raise ValueError("dependent GET counter rejected")
        history = result.get("stage13_history_status")
        official = result.get("stage14_official_status")
        fix = result.get("stage15_fix_evidence_status")
        review = result.get("stage12_review_status")
        quality = result.get("stage17_quality_status")
        choices = {
            "dependent_history_status": (history, {
                "STAGE13_EXTERNAL_HISTORY_DISABLED",
                "EXTERNAL_HISTORY_BACKFILL_OK_NO_GO",
                "EXTERNAL_HISTORY_RATE_BUDGET_PAUSED_NO_GO",
                "EXTERNAL_HISTORY_UPSTREAM_OR_METADATA_FAILED_NO_GO"}),
            "dependent_official_status": (official, {
                "STAGE14_OFFICIAL_DISABLED","STAGE14_OFFICIAL_OBSERVED_NO_GO",
                "STAGE14_OFFICIAL_RATE_PAUSED_NO_GO","STAGE14_OFFICIAL_PARTIAL_NO_GO"}),
            "dependent_fix_status": (fix, {
                "STAGE15_FIX_EVIDENCE_DISABLED","STAGE15_STRUCTURED_FIX_EVIDENCE_STAGED_NO_GO",
                "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO","STAGE15_SHARED_CORE_RATE_PAUSED_NO_GO"}),
            "dependent_review_status": (review, {
                "STAGE12_REVIEW_DISABLED","STAGE12_UNVERIFIED_REVIEW_UPDATED_NO_GO"}),
            "dependent_quality_status": (quality, {
                "STAGE17_QUALITY_DISABLED","STAGE17_QUALITY_OBSERVED_UNVERIFIED_NO_GO",
                "STAGE17_QUALITY_REVIEW_REQUIRED_NO_GO"}),
        }
        if any(type(value) is not str or value not in allowed for value,allowed in choices.values()):
            raise ValueError("dependent receipt status rejected")
        failed = (history == "EXTERNAL_HISTORY_UPSTREAM_OR_METADATA_FAILED_NO_GO"
                  or official == "STAGE14_OFFICIAL_PARTIAL_NO_GO"
                  or fix == "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO")
        state = FAILED if failed else PARTIAL if status == "STAGE10_HOURLY_PARTIAL_NO_GO" else DONE
        return {
            "dependent_stage_status": state,
            "dependent_core_gets_upper_bound": n+sum(gets.values()),
            "dependent_document_gets_upper_bound": doc,
            "dependent_stage16_self_ci_held": True,
            **{k:v[0] for k,v in choices.items()},
        }
    except Exception as exc:
        phase = getattr(exc, "ucie_stage10_phase", "STAGE10_SETUP")
        if type(phase) is not str or phase not in STAGE10_FAILURE_PHASES:
            phase = "STAGE10_SETUP"
        return {"dependent_stage_status": FAILED,
                "dependent_failure_category": classify_stage10_discovery_error(exc),
                "dependent_failure_phase": phase}
