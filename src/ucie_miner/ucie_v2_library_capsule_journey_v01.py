"""UCIE V2 isolated B1/B2 product bridge for reviewed Virtual Library output.

The existing MCP evidence Capsule is the sole technical-truth source for the
beginner journey. The original B4 reusable review packages are attached ONLY
as separately labelled, unapproved learning materials with pinned MCP target.
No new routes, user input, private access, browser execution or live V04 edits.
"""
from __future__ import annotations

from hashlib import sha256
from html import escape
import json

from .ucie_v2_capsule_v01 import (
    CAPSULE_ID, CASE_ID, SKILLBOOK_ID, FIX_COMMIT, Capsule,
    build_from_existing_ucie, evaluate_applicability, explain_for_beginner,
)
from .ucie_v2_original_reusable_review_package_v01 import (
    build_original_review_packages, VERSION as PACKAGE_VERSION,
)
from .ucie_v2_revision_impact_v01 import MCP_ASSET, MCP_SKILLBOOK, PINS

SCHEMA = "UCIE_V2_B1_B2_VIRTUAL_LIBRARY_BRIDGE_V01"


class LibraryJourneyError(ValueError):
    """Fail closed on false joins, version assertions or approval promotion."""


def _sha(obj: object) -> str:
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def build_review_journey(history: dict, feedback: dict, previous: dict,
                         before: dict, after: dict, *, fixture_sha256: str,
                         expected_revision_head_sha256: str,
                         version: str | None = None,
                         transport: str | None = None,
                         protocol_mode: str | None = None) -> dict:
    """Produce one truthful case/capsule journey plus *related* review assets.

    A cross-source B4 derived asset is never misrepresented as the same
    independent proof as the historic MCP SDK first-party CI receipt.
    """
    capsule = build_from_existing_ucie()
    if (type(capsule) is not Capsule
            or capsule.capsule_id != CAPSULE_ID
            or capsule.case_id != CASE_ID
            or capsule.skillbook_id != SKILLBOOK_ID
            or capsule.fixed_commit != FIX_COMMIT
            or capsule.customer_release != "NOT_AUTHORIZED"
            or capsule.rights != "NOT_APPROVED"
            or capsule.independent_qa != "NOT_VERIFIED"):
        raise LibraryJourneyError("original B1 evidence/approval mismatch")
    applicability = evaluate_applicability(
        capsule, version=version, transport=transport, protocol_mode=protocol_mode)
    explanation = explain_for_beginner(capsule, applicability)
    if (explanation["case_id"] != capsule.case_id
            or explanation["capsule_id"] != capsule.capsule_id
            or explanation["customer_release"] != "NOT_AUTHORIZED"
            or explanation["customer_pc_tested"] is not False
            or explanation["sdk_reexecuted_now"] is not False
            or explanation["actual_code_repaired"] is not False):
        raise LibraryJourneyError("beginner explanation misstates evidence")
    packaged = build_original_review_packages(
        history, feedback, previous, before, after,
        fixture_sha256=fixture_sha256,
        expected_revision_head_sha256=expected_revision_head_sha256,
    )
    if (package_VERSION := PACKAGE_VERSION) != "0.1.0-review-only":
        raise LibraryJourneyError("unexpected package version")
    related = []
    for record in packaged["review_packages"]:
        recipe = record["engine_test_contract"]
        if (record["package_version"] != package_VERSION
                or recipe["target_capsule_id"] != MCP_ASSET
                or MCP_ASSET != CAPSULE_ID
                or recipe["target_upstream_commit"] != PINS[
                    "repo:modelcontextprotocol/python-sdk"]
                or recipe["target_upstream_commit"] != capsule.fixed_commit
                or record["candidate_review_status"] not in (
                    "HOLD_UNRESOLVED_SOURCE_REVISION",
                    "HOLD_INCOMPLETE_SYNTHETIC_EVIDENCE",
                    "HOLD_NO_REVISION_RETEST_EVIDENCE",
                    "REJECT_LATEST_CHALLENGER_REVIEW_ONLY",
                    "HOLD_PRIOR_RETEST",
                    "NEXT_REVISION_DRAFT_REQUIRES_INDEPENDENT_REVIEW",
                    "RETAIN_DRAFT_AWAIT_INDEPENDENT_EVIDENCE")
                or recipe["runtime_execution_enabled"] is not False
                or recipe["approved_export_enabled"] is not False
                or recipe["independent_qa_verified"] is not False
                or record["customer_export_authorized"] is not False
                or record["rights_approved"] is not False
                or record["signed"] is not False):
            raise LibraryJourneyError("false capsule/library join or rights")
        # Cross-technology candidate != exact historical SDK test.
        related.append({
            "review_package_id": record["package_id"],
            "package_sha256": record["content_sha256"],
            "kind": recipe["kind"],
            "related_capsule_id": capsule.capsule_id,
            "connected_via": "MCP_TARGET_AND_PIN_ONLY_NOT_SAME_EXPERIMENT",
            "source_history_sha256": record["source_history_sha256"],
            "next_test_kind": recipe["next_test_kind"],
            "review_status": record["candidate_review_status"],
            "independent_sdk_compatibility_proven": False,
            "rights_approved": False,
            "export_allowed": False,
        })
    related.sort(key=lambda item:item["review_package_id"])
    if not related or len(related) > 2:
        raise LibraryJourneyError("no bounded related learning evidence")
    data = {
        "schema": SCHEMA,
        "case_id": capsule.case_id,
        "capsule_id": capsule.capsule_id,
        "skillbook_id": capsule.skillbook_id,
        "requested_environment": applicability["declared_environment"],
        "applicability": applicability["applicability"],
        "decision": applicability["decision"],
        "plain_title": explanation["title"],
        "safe_next_step": explanation["safe_next_step"],
        "what_was_tested": explanation["what_was_tested"],
        "what_is_unknown": explanation["what_is_unknown"],
        "official_source_url": capsule.official_source_url,
        "fixed_commit": capsule.fixed_commit,
        "historic_first_party_sdk_ci_url": capsule.first_party_sdk_ci_url,
        "related_review_packages": related,
        "related_packages_sha256": packaged["content_sha256"],
        "actual_customer_machine_tested": False,
        "actual_source_fix_independently_verified": False,
        "rights_approved": False,
        "customer_distribution_authorized": False,
        "export_button_enabled": False,
        "new_post_endpoint_created": False,
        "private_question_text_retained": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**data, "content_sha256": _sha(data)}


def render_isolated_journey(journey: dict) -> str:
    """Static single-column three-step evidence journey, no new route."""
    if (type(journey) is not dict or journey.get("schema") != SCHEMA
            or journey.get("case_id") != CASE_ID
            or journey.get("capsule_id") != CAPSULE_ID
            or journey.get("skillbook_id") != SKILLBOOK_ID
            or journey.get("fixed_commit") != FIX_COMMIT
            or journey.get("content_sha256") != _sha({
                k:v for k,v in journey.items() if k != "content_sha256"})
            or journey.get("actual_customer_machine_tested") is not False
            or journey.get("actual_source_fix_independently_verified") is not False
            or journey.get("rights_approved") is not False
            or journey.get("customer_distribution_authorized") is not False
            or journey.get("export_button_enabled") is not False
            or journey.get("new_post_endpoint_created") is not False
            or journey.get("private_question_text_retained") is not False
            or journey.get("network_requests") != 0
            or journey.get("operating_database_writes") != 0
            or type(journey.get("related_review_packages")) is not list
            or not 1 <= len(journey["related_review_packages"]) <= 2):
        raise LibraryJourneyError("unsafe or forged journey")
    capsule = build_from_existing_ucie()
    if journey["official_source_url"] != capsule.official_source_url:
        raise LibraryJourneyError("official source mismatch")
    declared = journey.get("requested_environment")
    if type(declared) is not dict:
        raise LibraryJourneyError("invalid requested environment")
    expected = evaluate_applicability(capsule, **declared)
    if (journey.get("applicability") != expected["applicability"]
            or journey.get("decision") != expected["decision"]
            or journey.get("safe_next_step") != capsule.safe_next_step):
        raise LibraryJourneyError("version or action mismatch")
    for row in journey["related_review_packages"]:
        if (type(row) is not dict
                or row.get("related_capsule_id") != CAPSULE_ID
                or row.get("connected_via") !=
                  "MCP_TARGET_AND_PIN_ONLY_NOT_SAME_EXPERIMENT"
                or row.get("independent_sdk_compatibility_proven") is not False
                or row.get("rights_approved") is not False
                or row.get("export_allowed") is not False):
            raise LibraryJourneyError("related asset cannot claim SDK approval")
    e=lambda value:escape(value,quote=True)
    return (
        '<main data-ucie-v2-isolated-journey="review-only">'
        '<section aria-labelledby="v2-step-1"><h2 id="v2-step-1">1. 어떤 도움이 필요하세요?</h2>'
        '<p>' + e(journey["plain_title"]) + '</p>'
        '<p>이 예제는 실제 PC나 비공개 코드를 검사하지 않아요.</p></section>'
        '<section aria-labelledby="v2-step-2"><h2 id="v2-step-2">2. 확인된 범위는 어디까지인가요?</h2>'
        '<p>' + e(journey["what_was_tested"]) + '</p>'
        '<p>' + e(journey["what_is_unknown"]) + '</p>'
        '<p>현재 상태: ' + e(journey["applicability"]) + ' / '
        + e(journey["decision"]) + '</p></section>'
        '<section aria-labelledby="v2-step-3"><h2 id="v2-step-3">3. 지금 확인할 일</h2>'
        '<p>' + e(journey["safe_next_step"]) + '</p>'
        '<p>고객 환경에서 수정 효과와 재배포 권리는 아직 확인되지 않았어요.</p></section>'
        '<details><summary>왜 이렇게 안내하나요?</summary>'
        '<p>기술 확인 기록: ' + e(journey["capsule_id"]) + '</p>'
        '<p>원본 버전: ' + e(journey["fixed_commit"]) + '</p>'
        '<p>기존 기술 안내: ' + e(journey["skillbook_id"]) + '</p>'
        '<p>추가 검토 중인 기술 가이드: ' +
        str(len(journey["related_review_packages"])) + '건 (배포 미승인)</p>'
        '</details></main>'
    )


def build_isolated_question_flow(question_body: bytes, history: dict | None = None,
                                 feedback: dict | None = None,
                                 previous: dict | None = None,
                                 before: dict | None = None,
                                 after: dict | None = None, *,
                                 fixture_sha256: str | None = None,
                                 expected_revision_head_sha256: str | None = None) -> dict:
    """Use the EXISTING bounded /local/ask classifier, never echo user text.

    No host handler is changed. Only mcp-prompts has an evidenced B1 capsule;
    the other three known cases use existing fixed UCIE synthetic controls.
    Unknown cases never receive a fake capsule, SkillBook, or diagnosis.
    """
    from .local_question_intake_v01 import triage_question, SCHEMA as QUESTION_SCHEMA
    from .local_b2_connected_workbench_v01 import (
        evaluate_case, SCHEMA as WORKBENCH_SCHEMA, STATUS as WORKBENCH_STATUS,
    )
    from .local_error_actionable_workflow_v01 import CASE_IDS
    receipt = triage_question(question_body)
    if (type(receipt) is not dict
            or receipt.get("schema") != QUESTION_SCHEMA
            or receipt.get("status") !=
                "BOUNDED_TEXT_CLASSIFICATION_NOT_AI_NOT_CUSTOMER_DIAGNOSIS"
            or receipt.get("question_retained") is not False
            or receipt.get("question_echoed") is not False
            or receipt.get("external_ai_called") is not False
            or receipt.get("independent_customer_fix_verified") is not False
            or receipt.get("customer_distribution_authorized") is not False
            or receipt.get("persistent_writes") != 0
            or receipt.get("network_requests") != 0):
        raise LibraryJourneyError("untrusted original question classification")
    case = receipt.get("predefined_case_id")
    if (case is not None and (type(case) is not str or case not in CASE_IDS)
            or receipt.get("matched_known_issue") is not (case is not None)):
        raise LibraryJourneyError("invalid known case identity")
    linked = None
    example = None
    if case == CASE_ID:
        if any(x is None for x in (
            history, feedback, previous, before, after, fixture_sha256,
            expected_revision_head_sha256,
        )):
            raise LibraryJourneyError("MCP capsule requires pinned library evidence")
        linked = build_review_journey(
            history, feedback, previous, before, after,
            fixture_sha256=fixture_sha256,
            expected_revision_head_sha256=expected_revision_head_sha256,
        )
        if (linked["case_id"] != case or linked["capsule_id"] != CAPSULE_ID
                or linked["decision"] != "HOLD"):
            raise LibraryJourneyError("untrusted MCP unknown-environment fallback")
    elif case is not None:
        example = evaluate_case(case, "issue")
        if (example.get("case_id") != case
                or example.get("schema") != WORKBENCH_SCHEMA
                or example.get("status") != WORKBENCH_STATUS
                or example.get("fixture_evaluated") is not True
                or example.get("actual_user_environment_inspected") is not False
                or example.get("independent_fix_validated") is not False
                or example.get("rule_or_skillbook_promoted") is not False
                or example.get("customer_distribution_authorized") is not False
                or example.get("network_requests") != 0
                or example.get("operating_database_writes") != 0):
            raise LibraryJourneyError("untrusted other-case synthetic control")
    result = {
        "schema": "UCIE_V2_ISOLATED_QUESTION_TO_EVIDENCE_V01",
        "matched_known_issue": case is not None,
        "case_id": case,
        "linked_capsule_id": CAPSULE_ID if linked is not None else None,
        "linked_skillbook_id": SKILLBOOK_ID if linked is not None else None,
        "mcp_evidence_journey": linked,
        "other_case_fixed_synthetic": example,
        "technical_evidence_state": (
            "HISTORIC_FIRST_PARTY_MCP_CAPSULE_RELATED_LIBRARY_REVIEW"
            if linked is not None else
            "FIRST_PARTY_SYNTHETIC_EXAMPLE_ONLY" if example is not None else
            "NO_SUPPORTED_CASE_NO_EVIDENCE"),
        "real_customer_fix_verified": False,
        "question_retained": False, "question_echoed": False,
        "new_http_endpoint_created": False, "automatic_ai_called": False,
        "rights_approved": False, "customer_export_authorized": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**result, "content_sha256": _sha(result)}


def render_isolated_question_flow(flow: dict) -> str:
    """Display only validated fixed evidence in the isolated single-column view."""
    if (type(flow) is not dict
            or flow.get("schema") != "UCIE_V2_ISOLATED_QUESTION_TO_EVIDENCE_V01"
            or flow.get("content_sha256") != _sha({
                k: v for k, v in flow.items() if k != "content_sha256"})
            or any(flow.get(k) is not False for k in (
                "real_customer_fix_verified", "question_retained",
                "question_echoed", "new_http_endpoint_created",
                "automatic_ai_called", "rights_approved",
                "customer_export_authorized"))
            or flow.get("network_requests") != 0
            or flow.get("operating_database_writes") != 0):
        raise LibraryJourneyError("unsafe question evidence result")
    case, mcp, example = (flow.get("case_id"),
                          flow.get("mcp_evidence_journey"),
                          flow.get("other_case_fixed_synthetic"))
    if (case is None and (mcp is not None or example is not None
                          or flow.get("matched_known_issue") is not False)):
        raise LibraryJourneyError("unknown case has invented evidence")
    if case == CASE_ID:
        if (type(mcp) is not dict or example is not None
                or flow.get("linked_capsule_id") != CAPSULE_ID
                or flow.get("linked_skillbook_id") != SKILLBOOK_ID
                or flow.get("matched_known_issue") is not True):
            raise LibraryJourneyError("MCP case/capsule mismatch")
        return render_isolated_journey(mcp)
    if case is None:
        return ('<main data-ucie-v2-isolated-question="unsupported">'
                '<h2>아직 이 문제에 맞는 안내가 없어요</h2>'
                '<p>확인하지 않은 원인을 추측하지 않겠습니다.</p>'
                '<p>개인 코드나 로그는 입력하지 마세요.</p></main>')
    from .local_b2_connected_workbench_v01 import (
        EXPECTED, SCHEMA as WORKBENCH_SCHEMA, STATUS as WORKBENCH_STATUS,
    )
    if (case not in EXPECTED or type(example) is not dict
            or flow.get("linked_capsule_id") is not None
            or flow.get("linked_skillbook_id") is not None
            or flow.get("matched_known_issue") is not True
            or example.get("schema") != WORKBENCH_SCHEMA
            or example.get("status") != WORKBENCH_STATUS
            or example.get("case_id") != case
            or example.get("scenario") != "issue"
            or example.get("result_code") != EXPECTED[case][0]
            or example.get("fixture_origin") != "UCIE_AUTHORED_FIXED_SYNTHETIC"
            or example.get("fixture_evaluated") is not True
            or example.get("actual_user_environment_inspected") is not False
            or example.get("customer_distribution_authorized") is not False
            or example.get("rule_or_skillbook_promoted") is not False
            or example.get("network_requests") != 0
            or example.get("operating_database_writes") != 0):
        raise LibraryJourneyError("unknown other-case synthetic evidence")
    # Fixed, read-only guidance for the validated example case, never a
    # diagnosis or a command automatically executed on a user's device.
    next_actions = {
        "python-env": "패키지를 설치할 때 사용한 Python과 프로그램을 실행할 때 사용한 Python이 같은지 확인해 보세요.",
        "powershell-command": "실행하려던 명령의 이름을 Get-Command로 확인해 보세요. 명령이 여러 개 나오면 어떤 명령이 먼저 선택되는지 살펴보세요.",
        "git-repository": "Git 명령을 실행한 폴더가 프로젝트 저장소 안에 있는지 확인해 보세요. 그 위치에서 git rev-parse --show-toplevel로 확인할 수 있습니다.",
    }
    e = lambda value: escape(value, quote=True)
    return (
        '<main data-ucie-v2-isolated-question="fixed-example">'
        '<section><h2>1. 어떤 도움이 필요하세요?</h2><p>' +
        e(example["label"]) + '</p></section>'
        '<section><h2>2. 비슷한 문제를 찾았어요</h2><p>' +
        e(example["observed_synthetic_result"]) + '</p>'
        '<p>실제 PC를 검사한 결과가 아니라 UCIE가 만든 예제입니다.</p></section>'
        '<section><h2>3. 지금 확인할 일</h2><p>' +
        '<strong data-safe-next-action="fixed">' + e(next_actions[case]) + '</strong></p>'
        '<p>' + e(example["limitation"]) + '</p></section>'
        '<details><summary>왜 이렇게 안내하나요?</summary><p>' +
        e(example["official_source_label"]) + '</p></details>'
        '</main>'
    )
