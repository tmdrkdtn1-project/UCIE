"""UCIE V2 local-first offline product walkthrough (not live V04).

Invokes the exact preexisting bounded question classifier, B1 MCP Capsule,
UCIE-authored B4 original review packages, and the isolated B2 three-step
renderer. Only four fixed, public-safe demonstration phrases can be used.
There is NO server, new route, user-code input, file write, source fetch,
external SDK invocation, promotion, signing, deployment, or owner-host change.
"""
from __future__ import annotations

from hashlib import sha256
from html import escape
import json
import sys
from urllib.parse import urlencode

from .local_v1_priority_v01 import require_local_work
from .ucie_v2_library_capsule_journey_v01 import (
    build_isolated_question_flow, render_isolated_question_flow,
)
from .ucie_v2_library_revision_ledger_v01 import (
    new_review_history, append_review_bundle,
)
from .ucie_v2_original_library_assets_v01 import assemble_original_library_assets
from .ucie_v2_feedback_registry_v01 import (
    empty_feedback_registry, append_feedback_evidence,
)
from .ucie_v2_revision_review_history_v01 import new_revision_history
from .ucie_v2_b5_comparison_contract_v01 import (
    STUDY_ID, CASE_ID, METHODS, SYNTHETIC_ORIGIN,
)

SCHEMA = "UCIE_V2_ISOLATED_LOCAL_PRODUCT_WALKTHROUGH_V01"
EXAMPLES = {
    "python-env": "Python에서 패키지를 설치했는데 ModuleNotFoundError가 발생합니다.",
    "powershell-command": "PowerShell에서 명령을 입력했는데 명령을 찾을 수 없습니다.",
    "git-repository": "Git 명령을 실행했는데 not a git repository 오류가 납니다.",
    "mcp-prompts": "MCP prompts/get 호출에서 인수 오류 -32602가 발생합니다.",
}
EXAMPLE_IDS = tuple(EXAMPLES)
PINNED_SYNTHETIC_FIXTURE_SHA256 = "a" * 64


class PreviewError(ValueError):
    """Fail closed without echoing unsupported or sensitive command arguments."""


def _hash(value: object) -> str:
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def _first_party_study_record(method: str) -> dict:
    return {
        "study_id": STUDY_ID, "case_id": CASE_ID,
        "anonymous_trial_token": "F01",
        "method": method, "cohort": "FIRST_TIME_CODER",
        "first_safe_action_time_ms": 900, "correct_safe_action": True,
        "false_version_or_rights_claim": False, "evidence_detail_found": False,
        "origin": SYNTHETIC_ORIGIN,
    }


def _first_party_case(prefix: str, index: int, *, old_wrong: bool) -> dict:
    truth = "RISK" if index < 4 else "SAFE"
    return {
        "case_id": f"{prefix}_{index}", "ground_truth": truth,
        "baseline_prediction": truth,
        "challenger_prediction": "SAFE" if old_wrong and index == 1 else truth,
        "origin": "UCIE_FIRST_PARTY_SYNTHETIC_REPLAY_ONLY",
        "source_sha256": PINNED_SYNTHETIC_FIXTURE_SHA256,
    }


def build_fixed_demo(case_id: str) -> dict:
    """Execute the same existing UCIE B1/B2/B4 code, not a mock webpage."""
    require_local_work("LOCAL_APP")
    if type(case_id) is not str or case_id not in EXAMPLES:
        raise PreviewError("only predefined UCIE public-safe cases allowed")
    question = urlencode({"question": EXAMPLES[case_id]}).encode("ascii")
    if case_id == "mcp-prompts":
        bundle = assemble_original_library_assets(
            tuple(_first_party_study_record(m) for m in METHODS), ())
        history = append_review_bundle(new_review_history(), bundle)
        reg = append_feedback_evidence(
            history, empty_feedback_registry(history), execute_synthetic=True)
        prior = new_revision_history(history)
        from .ucie_v2_feedback_registry_v01 import prioritize_review_experiments
        candidates = [x["candidate_id"] for x in
                      prioritize_review_experiments(history, reg)["priority_queue"]]
        if len(candidates) != 2:
            raise PreviewError("source-pinned review candidate count drift")
        before = {
            candidates[0]: [_first_party_case("a", i, old_wrong=True)
                            for i in range(8)],
            candidates[1]: [_first_party_case("b", i, old_wrong=False)
                            for i in range(8)],
        }
        after = {
            candidates[0]: [_first_party_case("a", i, old_wrong=False)
                            for i in range(8)],
            candidates[1]: [_first_party_case("b", i, old_wrong=False)
                            for i in range(8)],
        }
        flow = build_isolated_question_flow(
            question, history, reg, prior, before, after,
            fixture_sha256=PINNED_SYNTHETIC_FIXTURE_SHA256,
            expected_revision_head_sha256=prior["content_sha256"],
        )
    else:
        # This is the real original classifier and fixed synthetic workbench.
        # Never attach an unverified B1 MCP Capsule to unrelated cases.
        flow = build_isolated_question_flow(question)
    if (flow["case_id"] != case_id
            or flow["matched_known_issue"] is not True
            or flow["question_retained"] is not False
            or flow["customer_export_authorized"] is not False
            or flow["network_requests"] != 0
            or flow["operating_database_writes"] != 0):
        raise PreviewError("walkthrough evidence drift")
    rendered = render_isolated_question_flow(flow)
    receipt = {
        "schema": SCHEMA,
        "case_id": case_id,
        "case_evidence_sha256": flow["content_sha256"],
        "flow_kind": flow["technical_evidence_state"],
        "rendered_html_sha256": sha256(rendered.encode("utf-8")).hexdigest(),
        "actual_owner_edge_browser_tested": False,
        "actual_customer_sdk_tested_now": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "customer_distribution_authorized": False,
        "persistent_writes": 0,
        "network_requests": 0,
    }
    # For UI proof inspection, only the bounded validated review links.
    linked_rows = (
        flow["mcp_evidence_journey"]["related_review_packages"]
        if case_id == "mcp-prompts" else []
    )
    if len(linked_rows) > 2:
        raise PreviewError("too many review records")
    return {
        **receipt, "content_sha256": _hash(receipt),
        "preview_html": rendered,
        "linked_review_rows": linked_rows,
    }


def render_evidence_details(case_id: str) -> str:
    """Display inspectable *existing* evidence, without inventing verdicts.

    All values are produced by the pinned UCIE case assembly, never supplied
    by a browser field, customer source, URL parameter, or untrusted text.
    """
    from .local_b2_connected_workbench_v01 import evaluate_case
    if type(case_id) is not str or case_id not in EXAMPLES:
        raise PreviewError("unsupported evidence case")
    e = lambda value: escape(str(value), quote=True)
    if case_id != "mcp-prompts":
        issue = evaluate_case(case_id, "issue")
        control = evaluate_case(case_id, "control")
        if (issue["case_id"] != case_id or control["case_id"] != case_id
                or issue["fixture_origin"] != "UCIE_AUTHORED_FIXED_SYNTHETIC"
                or control["fixture_origin"] != "UCIE_AUTHORED_FIXED_SYNTHETIC"
                or issue["actual_user_environment_inspected"] is not False
                or control["actual_user_environment_inspected"] is not False
                or issue["independent_fix_validated"] is not False
                or control["independent_fix_validated"] is not False):
            raise PreviewError("invalid first-party example proof")
        return (
            '<details class="proof" data-proof-kind="synthetic-only">'
            '<summary>예제에서 실제로 비교한 결과</summary>'
            '<p>문제 상황: ' + e(issue["observed_synthetic_result"]) + '</p>'
            '<p>정상 통제 예제: ' + e(control["observed_synthetic_result"]) + '</p>'
            '<p>시험의 한계: ' + e(issue["limitation"]) + '</p>'
            '<p>상태: UCIE가 만든 고정 예제에서만 확인했습니다.'
            ' 실제 사용자 PC나 제품 버전은 시험하지 않았습니다.</p>'
            '</details>'
        )
    return _render_mcp_evidence_details(build_fixed_demo("mcp-prompts"))


def _render_mcp_evidence_details(preview: dict) -> str:
    """Reuse the freshly built fixed MCP journey, not a second experiment."""
    from .ucie_v2_capsule_v01 import build_from_existing_ucie
    capsule = build_from_existing_ucie()
    e = lambda value: escape(str(value), quote=True)
    if (type(preview) is not dict or preview.get("case_id") != "mcp-prompts"
            or capsule.case_id != preview["case_id"]
            or preview.get("customer_distribution_authorized") is not False
            or preview.get("actual_customer_sdk_tested_now") is not False
            or preview.get("rendered_html_sha256") != sha256(
                preview["preview_html"].encode("utf-8")).hexdigest()
            or preview["flow_kind"] !=
              "HISTORIC_FIRST_PARTY_MCP_CAPSULE_RELATED_LIBRARY_REVIEW"
            or capsule.independent_qa != "NOT_VERIFIED"
            or capsule.rights != "NOT_APPROVED"
            or capsule.customer_release != "NOT_AUTHORIZED"):
        raise PreviewError("MCP source or review boundary drift")
    # Resolve actual B4 review only through the already-computed fixed case.
    # The returned panel carries only the source-linked summarized rows.
    rows = preview["linked_review_rows"]
    if (type(rows) is not list or len(rows) != 2
            or any(type(row) is not dict for row in rows)):
        raise PreviewError("missing review evidence")
    cards = []
    for row in rows:
        if (row.get("connected_via") !=
              "MCP_TARGET_AND_PIN_ONLY_NOT_SAME_EXPERIMENT"
                or row.get("rights_approved") is not False
                or row.get("export_allowed") is not False
                or row.get("independent_sdk_compatibility_proven") is not False):
            raise PreviewError("unapproved review evidence")
        cards.append(
            '<article class="review-card">'
            '<h3>개정 후보 (검토 중)</h3>'
            '<p>자산 ID: ' + e(row["review_package_id"]) + '</p>'
            '<p>후보 SHA: <code>' + e(row["package_sha256"]) + '</code></p>'
            '<p>판정: ' + e(row["review_status"]) + '</p>'
            '<p>다음 검토: ' + e(row["next_test_kind"]) + '</p>'
            '<p>고객 사용·배포 불가, 실제 SDK 독립시험 미확인</p>'
            '</article>'
        )
    return (
        '<details class="proof" data-proof-kind="historic-sdk">'
        '<summary>왜 이렇게 안내하나요? · 공식 근거와 시험 확인</summary>'
        '<p>공식 공개 변경: <a href="' + e(capsule.official_source_url) +
        '" rel="noopener noreferrer">MCP SDK 변경 기록</a></p>'
        '<p>공식 기술 규격: <a href="' + e(capsule.official_spec_url) +
        '" rel="noopener noreferrer">MCP 오류 처리 규격</a></p>'
        '<p>기존 UCIE 시험: <a href="' + e(capsule.first_party_sdk_ci_url) +
        '" rel="noopener noreferrer">과거 첫-party CI 확인</a></p>'
        '<p>검토 대상 SDK 커밋: <code>' + e(capsule.fixed_commit) + '</code></p>'
        '<p>SkillBook: ' + e(capsule.skillbook_id) + '</p>'
        '<p>시험 범위: 기존 메모리 내 제한 조건의 역사적 관측입니다.'
        ' 현재 SDK, 실제 고객 PC, 다른 전송 방식은 재검증하지 않았습니다.</p>'
        '<p>독립 QA: 미확인 · 사용권: 미승인 · 고객 배포: 불가</p>'
        '</details>'
        '<section aria-label="가상도서관 개정 후보 비교" '
        'data-review-comparison="review-only">'
        '<h2>가상도서관에서 검토 중인 개정 후보</h2>'
        '<p>아래 후보는 위 과거 SDK 시험과 같은 시험이 아닙니다.'
        ' 원본 근거를 참조해 새로 만든 UCIE 합성시험 검토 자료입니다.</p>'
        + ''.join(cards) + '</section>'
    )


def build_fixed_revision_impact_study() -> dict:
    """Real existing B3 dependency algorithm on three UCIE-authored cases.

    Candidate digests are deliberately FAKE hypotheticals, not observed
    upstream updates. Only bounded test *proposals*; no test scheduling.
    """
    from .ucie_v2_revision_impact_v01 import (
        PINS, ASSETS, assess_revision_impacts, SCHEMA as B3_SCHEMA,
        MCP_ASSET, MCP_SKILLBOOK, GIT_BOOK, PRINCIPLE,
    )
    cases = (
        ("mcp-change-hypothesis", "repo:modelcontextprotocol/python-sdk", True),
        ("git-change-hypothesis", "doc:git/git", True),
        ("git-original-unchanged", "doc:git/git", False),
    )
    records = []
    for scenario, sid, changed in cases:
        pinned = PINS[sid]
        hypothetical = ("a" if pinned[0] != "a" else "b") * len(pinned)
        report = assess_revision_impacts(({
            "source_id": sid, "previous_pin": pinned,
            "candidate_pin": hypothetical if changed else pinned,
        },))
        if (report.get("schema") != B3_SCHEMA
                or report.get("candidate_pin_independently_authenticated") is not False
                or report.get("tests_executed") is not False
                or report.get("independent_qa_verified") is not False
                or report.get("automatic_scheduling") is not False
                or report.get("customer_release_authorized") is not False
                or report.get("network_requests") != 0
                or report.get("operating_database_writes") != 0
                or report.get("graph_scope") != "FIRST_FIVE_PINNED_ASSETS_ONLY"):
            raise PreviewError("revision proposal cannot claim real upstream change")
        impacted = report["affected_assets"]
        expected = ([MCP_ASSET, MCP_SKILLBOOK] if scenario ==
                    "mcp-change-hypothesis" else [GIT_BOOK, PRINCIPLE]
                    if scenario == "git-change-hypothesis" else [])
        tests = sorted({test for asset in expected for test in ASSETS[asset]["tests"]})
        if (impacted != sorted(expected)
                or report["proposed_test_files"] != tests
                or not set(impacted).issubset(ASSETS)):
            raise PreviewError("affected-only algorithm drift")
        records.append({
            "scenario": scenario,
            "approved_source_id": sid,
            "pinned_original_sha256": pinned,
            "candidate_is_hypothetical_only": changed,
            "changed_in_hypothesis": changed,
            "affected_asset_ids": impacted,
            "unaffected_asset_ids": report["unaffected_assets"],
            "proposed_test_names_not_executed": tests,
            "candidate_pin_independently_authenticated": False,
            "actual_retest_executed": False,
            "automatic_scheduling": False,
        })
    return {
        "schema": "UCIE_V2_LOCAL_B3_FIXED_IMPACT_STUDY_V01",
        "records": records,
        "actual_public_changes_observed": False,
        "source_network_requests": 0,
        "operating_database_writes": 0,
        "customer_release_authorized": False,
    }


def render_fixed_revision_impact_panel() -> str:
    """Explain B3 affected-only review using validated first-party algorithm."""
    study = build_fixed_revision_impact_study()
    if (study["actual_public_changes_observed"] is not False
            or study["source_network_requests"] != 0
            or study["customer_release_authorized"] is not False
            or study["operating_database_writes"] != 0
            or len(study["records"]) != 3):
        raise PreviewError("unreviewed source impact study")
    title = {
        "mcp-change-hypothesis": "MCP SDK 변경을 가정했을 때",
        "git-change-hypothesis": "Git 문서 변경을 가정했을 때",
        "git-original-unchanged": "Git 문서가 그대로일 때",
    }
    e = lambda s: escape(str(s), quote=True)
    panels = []
    for r in study["records"]:
        if (r["scenario"] not in title
                or r["candidate_pin_independently_authenticated"] is not False
                or r["actual_retest_executed"] is not False
                or r["automatic_scheduling"] is not False):
            raise PreviewError("B3 proposal reviewed as executed")
        def li(seq):
            if not seq:
                return "<p>해당 없음</p>"
            return "<ul>" + "".join("<li><code>" + e(x) +
                                     "</code></li>" for x in seq) + "</ul>"
        panels.append(
            '<article class="impact-case">'
            '<h3>' + title[r["scenario"]] + '</h3>'
            '<p>기존 출처: <code>' + e(r["approved_source_id"]) + '</code></p>'
            '<p>영향받는 기술 자산: ' + str(len(r["affected_asset_ids"])) + '개</p>'
            + li(r["affected_asset_ids"]) +
            '<p>재시험을 제안한 파일: ' +
            str(len(r["proposed_test_names_not_executed"])) + '개</p>'
            + li(r["proposed_test_names_not_executed"]) +
            '<p>실제 공식 변경을 확인한 결과가 아니며 재시험을 실행하지 않았습니다.</p>'
            '</article>'
        )
    return (
        '<section class="impact-review" id="source-revision-study" '
        'aria-labelledby="revision-title">'
        '<h2 id="revision-title">공식 자료가 바뀌면 무엇을 다시 확인할까요?</h2>'
        '<p><strong>가정 실험:</strong> UCIE가 승인된 두 기술 출처의 변경을 '
        '가정하여 기존 의존성 그래프로 영향받는 자료와 시험을 추려 봅니다. '
        '원본이 실제 바뀌었는지는 조회하지 않았습니다.</p>'
        + "".join(panels) +
        '<p>범위: UCIE에 연결된 5개 고정 자산만 해당 · '
        '자동 시험/일정 등록 없음 · 고객 배포 미승인</p>'
        '</section>'
    )


def _render_integrated_revision_lifecycle() -> str:
    """One original B1->B3->B4 decision shown in the actual offline Local view.

    Import inside the entrypoint: the lifecycle recomputes the original B4
    evidence through this preview module; no new route or circular import at
    module load.
    """
    from .ucie_v2_revision_lifecycle_workflow_v01 import (
        build_revision_lifecycle, render_revision_lifecycle,
        render_owner_acceptance_checklist,
    )
    return (render_revision_lifecycle(build_revision_lifecycle()) +
            render_owner_acceptance_checklist())


def _render_b5_integrated_first_use() -> str:
    """Actual existing B5 comparator appended to original B1-B4 Local view."""
    from .ucie_v2_b5_first_use_local_evaluation_v01 import (
        build_b5_readonly_evaluation, render_b5_evaluation_panel,
        render_current_b5_trial_packet,
    )
    return (render_current_b5_trial_packet()
            + '<details><summary>이전 MCP 인공 계산기 예제 (실제 연구 아님)</summary>'
            + render_b5_evaluation_panel(build_b5_readonly_evaluation()) + '</details>')


def _as_nested_case_fragment(html: str) -> str:
    """Use a div, not an illegally nested main, for the existing B2 partial."""
    known = (
        '<main data-ucie-v2-isolated-journey="review-only">',
        '<main data-ucie-v2-isolated-question="fixed-example">',
    )
    if (type(html) is not str or
            sum(html.startswith(v) for v in known) != 1 or
            html.count("<main") != 1 or html.count("</main>") != 1 or
            not html.endswith("</main>")):
        raise PreviewError("unexpected bounded beginner view")
    for opening in known:
        if html.startswith(opening):
            return html.replace(opening, opening.replace("<main", "<div"), 1)[:-7] + "</div>"
    raise PreviewError("unknown beginner view")


def _render_heldout_library_research() -> str:
    """Original three-technology bounded review, not autonomous discovery."""
    from .ucie_v2_library_third_technology_transfer_v01 import (
        build_heldout_transfer_review, render_heldout_transfer_review,
    )
    return render_heldout_transfer_review(build_heldout_transfer_review())



def _render_version_asset_shelf() -> str:
    """Expose the real review shelf in the existing isolated V2 walkthrough."""
    from .ucie_v2_transfer_knowledge_evolution_v01 import search_version_review_assets
    result = search_version_review_assets()
    if (result["release_authorized"] is not False
            or result["matched_count"] != 3
            or any(r["export_allowed"] is not False for r in result["assets"])):
        raise PreviewError("version shelf authority or completeness drift")
    e = lambda x: escape(str(x), quote=True)
    cards = []
    for row in result["assets"]:
        payload = row["payload"]
        if row["kind"] == "ENGINE":
            detail = payload["algorithm"] + " / " + ", ".join(payload["output_codes"])
        elif row["kind"] == "SKILLBOOK":
            detail = payload["text"]
        else:
            detail = ("잘못된 일치 판정: V01 " + str(payload["v01_false_matches"])
                      + "건 → V02 " + str(payload["v02_false_matches"]) + "건")
        cards.append(
            '<article data-asset-kind="' + e(row["kind"]) + '"><h3>'
            + e(row["title"]) + '</h3><p>' + e(detail)
            + '</p><details><summary>검토 근거와 개정 계보</summary><p>'
            + e(row["asset_id"]) + '</p><p>검토 SHA: <code>'
            + e(row["review_sha256"]) + '</code></p><p>부모 개정 SHA: <code>'
            + e(row["parent_revision_sha256"]) + '</code></p><p>'
            + e(", ".join(x["source_id"] for x in row["source_lineage"]))
            + '</p><p>원본 출처 인증 및 독립 QA 미완료 · 배포 불가</p>'
            '</details></article>')
    return (
        '<section id="version-asset-shelf"><h2>가상도서관 — 버전 판단 기술 자산</h2>'
        '<p>UCIE 자체 문자열 시험 '
        + e(result["synthetic_correct_count"]) + '/'
        + e(result["synthetic_case_count"])
        + ' · 실제 런타임 호환성 검증 아님</p>'
        '<p>Git은 합성 전이 시험 이름이며 새 출처 검증이 아닙니다.</p>'
        + ''.join(cards) + '</section>')



def _render_compile_transport_asset() -> str:
    from .ucie_v2_b4_falsification_revision_batch_v01 import build_compile_transport_review_asset
    asset = build_compile_transport_review_asset()
    if (asset["customer_release_authorized"] is not False
            or asset["machine_engine"]["export_allowed"] is not False
            or asset["native_tests_run_by_asset_builder"] is not False
            or asset["integrated_revision_graph_member"] is not False):
        raise PreviewError("compile transport asset authority drift")
    e = lambda x: escape(str(x), quote=True)
    return (
        '<section id="compile-transport-asset"><h2>가상도서관 — 실행 경계 기술서</h2>'
        '<p>' + e(asset["skillbook"]["text"]) + '</p>'
        '<p>재사용 검사 엔진 · ' + e(", ".join(asset["machine_engine"]["result_codes"]))
        + '</p><p>운영자 보고 사례에서 도출한 검토 후보. 확장 그래프 연결 · 직접 참조 원본 미고정, '
        '독립 검증 및 고객 배포 미승인.</p><details><summary>공식 문서 참조</summary><ul>'
        + ''.join('<li>' + e(row["owner"]) + ' · ' + e(row["scope"])
                  + ' · ' + e(row["url"]) + '</li>'
                  for row in asset["official_reference_pointers"])
        + '</ul><p>검토 SHA: <code>' + e(asset["content_sha256"])
        + '</code></p></details></section>')


def _render_status_capture_transfer_asset() -> str:
    from .ucie_v2_b4_falsification_revision_batch_v01 import build_status_capture_transfer_asset
    asset = build_status_capture_transfer_asset()
    if (asset["customer_release_authorized"] is not False
            or asset["machine_engine"]["export_allowed"] is not False
            or asset["native_tests_run_by_asset_builder"] is not False):
        raise PreviewError("status capture transfer authority drift")
    e = lambda x: escape(str(x), quote=True)
    return (
        '<section id="status-capture-transfer-asset"><h2>가상도서관 — 실행 결과 해석 기술</h2>'
        '<p>' + e(asset["skillbook"]["text"]) + '</p><p>'
        + e(", ".join(asset["machine_engine"]["result_codes"]))
        + '</p><p>실행 결과 해석 계약 · 실제 저장소 인증 및 고객 배포 미승인</p>'
        '<details><summary>부모 기술 자산과 근거</summary><p>'
        + e(asset["parent_git_skillbook_id"]) + ' · <code>'
        + e(asset["historical_git_document_sha256"]) + '</code></p><p>컴파일 부모 SHA: <code>'
        + e(asset["parent_compile_asset_sha256"]) + '</code></p><p>검토 SHA: <code>'
        + e(asset["content_sha256"]) + '</code></p></details></section>')


def _render_mcp_session_transfer_asset() -> str:
    from .ucie_v2_b4_falsification_revision_batch_v01 import build_mcp_session_transfer_asset
    asset = build_mcp_session_transfer_asset()
    if (asset["sdk_executed"] is not False
            or asset["customer_release_authorized"] is not False
            or asset["machine_engine"]["export_allowed"] is not False):
        raise PreviewError("MCP session transfer authority drift")
    e = lambda x: escape(str(x), quote=True)
    return (
        '<section id="mcp-session-transfer-asset"><h2>가상도서관 — MCP 세션 검증 기술</h2>'
        '<p>' + e(asset["skillbook"]["text"]) + '</p><p>'
        + e(", ".join(asset["machine_engine"]["result_codes"]))
        + '</p><p>자체 시험용 제한 계약 · 실제 SDK 실행 및 고객 배포 미승인</p>'
        '<details><summary>부모 근거</summary><p>' + e(asset["parent_capsule_id"])
        + ' · <code>' + e(asset["historical_mcp_commit"])
        + '</code></p><p>검토 SHA: <code>' + e(asset["content_sha256"])
        + '</code></p></details></section>')


def _render_integrated_asset_impact() -> str:
    """Show one combined impact proposal without new inputs or routes."""
    from .ucie_v2_revision_impact_v01 import (
        build_expanded_review_graph, assess_expanded_revision_impacts,
    )
    graph = build_expanded_review_graph()
    pins = graph["source_pins"]
    cases = (
        ("Python 공식 문서", ("doc:python/cpython",), True),
        ("Python 저장소 개정 후보", ("repo:python/cpython",), True),
        ("Python 문서와 PowerShell 저장소 동시 변경",
         ("doc:python/cpython", "repo:PowerShell/PowerShell"), True),
        ("Git 문서 변경 없음", ("doc:git/git",), False),
    )
    e = lambda x: escape(str(x), quote=True)
    articles = []
    for title, sources, changed in cases:
        report = assess_expanded_revision_impacts(tuple({
            "source_id": sid, "previous_pin": pins[sid],
            "candidate_pin": (("0" if pins[sid][0] != "0" else "1")
                              + pins[sid][1:]) if changed else pins[sid],
        } for sid in sources))
        if (report["graph_sha256"] != graph["graph_sha256"]
                or report["tests_executed"] is not False
                or report["automatic_scheduling"] is not False
                or report["customer_release_authorized"] is not False):
            raise PreviewError("integrated impact evidence drift")
        articles.append(
            '<article class="integrated-impact-case"><h3>' + e(title)
            + '</h3><p>재검토 자산 ' + e(len(report["affected_assets"]))
            + '개 · 제안 시험 파일 ' + e(len(report["proposed_test_files"]))
            + '개</p><details><summary>영향받는 자산과 시험</summary><ul>'
            + ''.join('<li><code>' + e(a) + '</code></li>'
                      for a in report["affected_assets"])
            + '</ul><ul>'
            + ''.join('<li><code>' + e(t) + '</code></li>'
                      for t in report["proposed_test_files"])
            + '</ul></details></article>')
    return (
        '<section id="integrated-asset-impact"><h2>기술 자산 통합 개정 분석</h2>'
        '<p>연결된 자산 ' + e(len(graph["assets"])) + '개 · 출처 '
        + e(len(pins)) + '개. 공식 문서와 저장소 개정은 별개입니다.</p>'
        '<p>변경 가정 실험 · 실제 변경 확인 및 재시험 실행 아님</p>'
        + ''.join(articles) + '</section>')


def render_all_cases_page(*, collection_root=None, collection_offset: int = 0,
                          review_store=None) -> str:
    """One offline accessible page that compares all four fixed cases.

    No search endpoint, dynamic input, client-side code, network request,
    implicit filesystem inspection or changes to the existing owner Local V04.
    Explicit collection_root uses only the existing bounded public ledger reader.
    """
    require_local_work("LOCAL_APP")
    from .ucie_v2_revision_lifecycle_workflow_v01 import render_product_review_overview
    labels = {
        "python-env": "Python 패키지를 찾지 못해요",
        "powershell-command": "PowerShell 명령이 안 돼요",
        "git-repository": "Git 저장소를 찾지 못해요",
        "mcp-prompts": "도구 요청에서 오류가 나요",
    }
    navigation = ''.join(
        '<li><a href="#case-' + escape(case, quote=True) + '">' +
        escape(labels[case], quote=True) + '</a></li>' for case in EXAMPLE_IDS
    )
    panels = []
    for case in EXAMPLE_IDS:
        rendered = build_fixed_demo(case)
        if rendered["customer_distribution_authorized"] is not False:
            raise PreviewError("unexpected approval state")
        panels.append(
            '<section class="case-panel" id="case-' +
            escape(case, quote=True) + '">'
            '<h2>' + escape(labels[case], quote=True) + '</h2>'
            + _as_nested_case_fragment(rendered["preview_html"])
            + '<details class="technical-detail"><summary>시험과 기술 근거 더 보기</summary>'
            + render_evidence_details(case) + '</details></section>'
        )
    return (
        '<!doctype html><html lang="ko"><head>'
        '<meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1">'
        '<title>UCIE V2 — 근거 연결 비교 미리보기</title>'
        '<style>body{font:16px/1.7 system-ui,sans-serif;'
        'max-width:800px;margin:auto;padding:18px;color:#172a43;'
        'background:#f8fafc}header,.case-panel,footer{background:#fff;'
        'padding:18px;margin:14px 0;border-radius:12px}'
        'section{padding:10px 0;border-bottom:1px solid #d8e1e8}'
        'h1{font-size:1.5rem}h2{font-size:1.15rem}'
        'h3{font-size:1rem}nav ul{display:flex;gap:12px;flex-wrap:wrap}'
        'details{padding:12px;background:#f1f5f9;margin:12px 0}'
        'p,code,li,a,td,th,summary{overflow-wrap:anywhere}summary{cursor:pointer}'
        'details{border-radius:8px}table{display:block;max-width:100%;overflow-x:auto}'
        'nav ul{padding-left:1.2rem}a:focus-visible,summary:focus-visible'
        '{outline:3px solid #2563eb;outline-offset:3px}'
        '@media(max-width:400px){body{padding:8px}'
        '.case-panel,header,footer{padding:12px}}</style></head>'
        '<body><header><h1>UCIE V2 — 알려진 문제와 기술 근거</h1>'
        '<p>어떤 일이 있었나요? 아래에서 비슷한 문제를 골라 보세요.</p>'
        '<p>네 가지 고정된 사례입니다. 실제 PC 자동 진단이나'
        ' 자동 수정 기능이 아닙니다.</p>'
        '<nav aria-label="대표 문제 선택"><ul>' + navigation +
        '</ul></nav><p><a href="#technical-review">기술 검토 자료로 이동</a></p>'
        '</header><main>'
        '<details class="technical-detail"><summary>전체 기술 검토 흐름 (검수용)</summary>'
        + render_product_review_overview(collection_root=collection_root,
                                            offset=collection_offset,
                                            review_store=review_store) + '</details>'
        + ''.join(panels) +
        '<section id="technical-review"><h2>기술 자료와 검수 안내</h2>'
        '<p>개발·검수 참고 자료입니다. 일반 문제 안내는 위 네 가지 사례에서 확인하세요.</p>'
        '<details><summary>현재 연결된 11개 자산의 개정 영향</summary>'
        + _render_integrated_asset_impact() + '</details>'
        '<details><summary>이전 5개 자산 기준의 역사적 개정 실험</summary>'
        '<p>이전 기록을 보존한 것입니다. 현재 11개 자산의 결과와 범위가 다릅니다.</p>'
        + render_fixed_revision_impact_panel() + _render_integrated_revision_lifecycle() + '</details>'
        '<details><summary>가상도서관 기술 원리와 재사용 엔진</summary>'
        + _render_heldout_library_research() + _render_version_asset_shelf()
        + _render_compile_transport_asset() + _render_status_capture_transfer_asset()
        + _render_mcp_session_transfer_asset() + '</details>'
        '<details><summary>B5 비교시험 검수자 전용 안내</summary>'
        '<p>참가자에게 이 전체 화면을 보여주지 마세요. 실제 비교시험은 아직 시작하지 않았습니다.</p>'
        + _render_b5_integrated_first_use() + '</details></section></main>'
        '<footer>검토용 실행 화면 · 독립 검증과 권리 검토 전 배포 금지 ·'
        ' 기존 V04 서비스 미변경</footer></body></html>'
    )


def render_fixed_demo_page(case_id: str) -> str:
    """Make a self-contained accessible HTML document; no V04 modifications."""
    preview = build_fixed_demo(case_id)
    if preview["rendered_html_sha256"] != sha256(
            preview["preview_html"].encode("utf-8")).hexdigest():
        raise PreviewError("render receipt mismatch")
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light">'
        '<title>UCIE V2 — 읽기 전용 첫 사용자 검토</title>'
        '<style>body{font:16px/1.7 system-ui,sans-serif;'
        'max-width:760px;margin:0 auto;padding:22px;background:#f8fafc;'
        'color:#172a43}header,main,footer{background:white;'
        'padding:20px;border-radius:14px;margin:12px 0}'
        'section{padding:15px 0;border-bottom:1px solid #d8e1e8}'
        'h1{font-size:1.55rem}h2{font-size:1.16rem}'
        'details{padding:12px;background:#f1f5f9;border-radius:9px}'
        'p{overflow-wrap:anywhere}summary{cursor:pointer}</style>'
        '</head><body><header><h1>UCIE V2 첫 사용자 미리보기</h1>'
        '<p>고정 공개 예제: ' + escape(case_id, quote=True) + '</p>'
        '<p>실제 PC를 분석하거나 코드를 수정하지 않습니다.</p></header>'
        + preview["preview_html"] +
        '<footer><p>개발 검토용 · 실제 수정/버전/권리 검증 미완료 · '
        '배포 불가 · 원본 V04 미변경</p></footer></body></html>'
    )




BEGINNER_CASE_LABELS = {
    "python-env": "Python 패키지를 찾지 못해요",
    "powershell-command": "PowerShell 명령이 안 돼요",
    "git-repository": "Git 저장소를 찾지 못해요",
    "mcp-prompts": "도구 요청에서 오류가 나요",
}


def render_beginner_start_page() -> str:
    """Separate offline first-use journey, not the facilitator/review report.

    Reuse the existing three purpose IDs, four validated question flows,
    fixed workbench comparisons and original library draft assets. Fragment
    navigation only; no live /local routes, forms, scripts or code execution.
    """
    from .local_first_use_plain_v01 import START_TASKS
    from .ucie_v2_transfer_knowledge_evolution_v01 import build_execution_asset_snapshot
    require_local_work("LOCAL_APP")
    if (tuple(row[0] for row in START_TASKS) != ("solve", "try", "learn")
            or tuple(BEGINNER_CASE_LABELS) != EXAMPLE_IDS):
        raise PreviewError("first-use purpose or case drift")
    e = lambda value: escape(str(value), quote=True)
    choices = (
        ("solve", "코드가 잘 안 돼요", "문제 살펴보기", "비슷한 증상과 안전한 확인 방법을 찾아보세요."),
        ("try", "간단한 예제를 보고 싶어요", "예제 체험하기", "UCIE가 만든 고정 예제의 문제와 정상 결과를 비교해 보세요."),
        ("learn", "차근차근 배우고 싶어요", "설명 읽기", "개발 중 오류를 예방하는 기술 원리를 살펴보세요."),
    )
    home = '<a class="back" href="#start">처음으로 돌아가기</a>'
    links = ''.join('<li><a class="choice-link" href="#case-' + e(case) + '">'
                    + e(BEGINNER_CASE_LABELS[case]) + '</a></li>'
                    for case in EXAMPLE_IDS)
    sections = [
        '<section class="journey-panel" id="solve" aria-labelledby="solve-title">'
        '<h2 id="solve-title">어떤 일이 있었나요?</h2>'
        '<p>현재 네 가지 고정 상황만 안내할 수 있어요. 해당하는 문제를 골라 보세요.</p>'
        '<ul class="choices">' + links + '</ul>'
        '<p>맞는 안내가 없다면 원인을 추측하지 마세요. 개인 코드나 로그는 보내지 마세요.</p>'
        + home + '</section>'
    ]
    proofs = {}
    for case in EXAMPLE_IDS:
        demo = build_fixed_demo(case)
        rendered = demo["preview_html"]
        if (demo["case_id"] != case
                or demo["customer_distribution_authorized"] is not False
                or demo["actual_customer_sdk_tested_now"] is not False
                or demo["rendered_html_sha256"] != sha256(rendered.encode("utf-8")).hexdigest()):
            raise PreviewError("beginner case evidence drift")
        proofs[case] = (_render_mcp_evidence_details(demo) if case == "mcp-prompts"
                        else render_evidence_details(case))
        sections.append(
            '<section class="journey-panel" id="case-' + e(case) + '"'
            ' data-case-evidence-sha256="' + e(demo["case_evidence_sha256"]) + '">'
            '<h2>' + e(BEGINNER_CASE_LABELS[case]) + '</h2>'
            + _as_nested_case_fragment(rendered)
            + '<details class="case-evidence"><summary>이 문제의 시험과 근거 보기</summary>'
            + proofs[case] + '</details>'
            + '<p><a class="back" href="#try">다른 고정 예제 비교하기</a></p>'
            '<p><a class="back" href="#learn">관련 기술 원리 배우기</a></p>'
            + '<p><a class="back" href="#solve">다른 문제 선택하기</a></p>'
            + home + '</section>')
    # Compare genuine fixed issue/control outputs, not a pretend "run" button.
    examples = []
    for case in EXAMPLE_IDS:
        if case == "mcp-prompts":
            # The historical SDK capsule is not an interchangeable local fixture.
            examples.append('<article><h3>' + e(BEGINNER_CASE_LABELS[case])
                            + '</h3><p>과거 제한된 도구 요청 시험의 근거를 볼 수 있어요. '
                            '현재 PC에서 시험한 것은 아닙니다.</p>'
                            '<a href="#case-mcp-prompts">확인 범위 보기</a></article>')
        else:
            examples.append('<article><h3>' + e(BEGINNER_CASE_LABELS[case]) + '</h3>'
                            + proofs[case] + '<p><a href="#case-' + e(case) + '">'
                            '이 문제의 확인 순서 보기</a></p></article>')
    sections.append('<section class="journey-panel" id="try" aria-labelledby="try-title">'
                    '<h2 id="try-title">문제 예제와 정상 예제를 비교해 보세요</h2>'
                    '<p>고정된 예제의 계산 결과를 보여드립니다. 내 PC에서 코드를 실행하는 기능은 아닙니다.</p>'
                    + ''.join(examples) + home + '</section>')
    snapshot = build_execution_asset_snapshot()
    if (snapshot["release_authorized"] is not False
            or snapshot["source_coverage_complete"] is not False
            or len(snapshot["assets"]) != 3):
        raise PreviewError("beginner library evidence drift")
    learning = (
        ("UCIE-B4-EXECUTION-BOUNDARY-COMPILE", "명령을 정확하게 전달하기",
         "코드 자체가 잘못된 것인지, 명령을 전달하는 과정에서 문제가 생긴 것인지 구분해요."),
        ("UCIE-B4-EXECUTION-BOUNDARY-GIT-STATUS", "실행 결과를 제대로 확인하기",
         "명령이 정상 종료됐다고 해서 원하는 결과까지 얻었다는 뜻은 아니에요."),
        ("UCIE-B4-EXECUTION-BOUNDARY-MCP-SESSION", "요청과 답변이 맞는지 확인하기",
         "도구의 답변이 내가 보낸 요청에 대한 것인지, 성공인지 오류인지 확인해요."),
    )
    # Related principles are not claims that the example and engine share
    # an identical failure, source proof, or a verified customer fix.
    related_cases = (("python-env", "powershell-command"),
                     ("git-repository",), ("mcp-prompts",))
    lessons = []
    for row, (identity, title, description), cases in zip(
            snapshot["assets"], learning, related_cases):
        if (row["asset_id"] != identity or row["customer_release_authorized"] is not False
                or row["machine_engine"]["export_allowed"] is not False):
            raise PreviewError("beginner library identity or authority drift")
        lessons.append('<article data-learning-asset="' + e(identity) + '"><h3>'
                       + e(title) + '</h3><p>' + e(description) + '</p>'
                       '<details><summary>기술 설명과 확인 범위</summary><p>'
                       + e(row["skillbook"]["text"]) + '</p><p>검토용 기술서입니다. '
                       '독립 검증과 사용권 확인이 끝나지 않았습니다.</p><p>기록: <code>'
                       + e(row["content_sha256"]) + '</code></p></details>'
                       '<p>관련된 확인 순서 (같은 오류나 검증을 의미하지 않아요):</p><ul>'
                       + ''.join('<li><a href="#case-' + e(case) + '">'
                                 + e(BEGINNER_CASE_LABELS[case]) + '</a></li>'
                                 for case in cases)
                       + '</ul></article>')
    sections.append('<section class="journey-panel" id="learn" aria-labelledby="learn-title">'
                    '<h2 id="learn-title">오류를 예방하는 세 가지 기술 원리</h2>'
                    '<p>UCIE가 재구성한 검토용 기술 자료입니다. 배포나 자동 실행을 승인한 것은 아닙니다.</p>'
                    + ''.join(lessons) + home + '</section>')
    cards = ''.join('<article><h3>' + e(title) + '</h3><p>' + e(description)
                    + '</p><a class="choice-link" href="#' + e(key) + '">'
                    + e(label) + '</a></article>' for key, title, label, description in choices)
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>UCIE V2 — 처음 시작하기</title><style>'
        '*{box-sizing:border-box}body{margin:0 auto;max-width:760px;padding:20px;'
        'font:16px/1.65 system-ui,sans-serif;background:#f6f8fb;color:#172a43}'
        'header,main>section{background:#fff;padding:20px;border:1px solid #d8e1e8;'
        'border-radius:12px;margin:12px 0}h1{font-size:1.6rem}h2{font-size:1.25rem}'
        'h3{font-size:1.05rem}article{border:1px solid #d8e1e8;border-radius:10px;'
        'padding:14px;margin:12px 0}article h3{margin-top:0}'
        '.choices{list-style:none;padding:0}.choices li{margin:10px 0}'
        '.choice-link{display:block;padding:12px 14px;min-height:44px;border:1px solid #92a7bd;'
        'border-radius:8px;color:#164a81;background:#f7faff;font-weight:600}'
        'a{color:#164a81}a:focus-visible,summary:focus-visible{outline:3px solid #2563eb;outline-offset:3px}'
        'summary{cursor:pointer;padding:8px 0}details{background:#f1f5f9;padding:10px;border-radius:8px}'
        'p,li,code,a,summary{overflow-wrap:anywhere}'
        '.journey-panel{scroll-margin-top:12px}.journey-panel:not(:target){display:none}'
        '.journey-panel:target{display:block}main:has(.journey-panel:target) #start{display:none}'
        '.back{display:inline-block;min-height:44px;padding:10px 0}'
        '@media(max-width:400px){body{padding:8px}header,main>section{padding:12px}}'
        '</style></head><body><header><h1>UCIE V2</h1>'
        '<p>코딩 문제를 살펴보고 안전한 확인 방법을 알아보세요.</p>'
        '<p>검토용 화면 · 실제 PC 자동 진단이나 자동 수정은 하지 않아요.</p>'
        '<nav aria-label="시작 메뉴"><a href="#start">시작 메뉴</a></nav></header>'
        '<main><section id="start"><h2>지금 어떤 도움이 필요하세요?</h2>'
        + cards + '</section>' + ''.join(sections) +
        '</main><footer><p>개발 검토용 · 실제 고객 환경과 사용권 확인 전 배포 불가 · '
        '기존 V04 미변경</p></footer></body></html>')


def main(argv: list[str] | None = None) -> int:
    """CLI writes only generated HTML to stdout; no automatic file creation."""
    args = sys.argv[1:] if argv is None else argv
    if (type(args) is not list or len(args) != 2
            or args[0] != "--case"
            or args[1] not in (*EXAMPLE_IDS, "all", "beginner")):
        print("UCIE_LOCAL_DEMO_USAGE: --case <predefined-safe-case-id>",
              file=sys.stderr)
        return 2
    try:
        output = (render_all_cases_page() if args[1] == "all"
                  else render_beginner_start_page() if args[1] == "beginner"
                  else render_fixed_demo_page(args[1]))
    except (ValueError, KeyError, TypeError):
        print("UCIE_LOCAL_DEMO_HOLD: source evidence unavailable",
              file=sys.stderr)
        return 2
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
