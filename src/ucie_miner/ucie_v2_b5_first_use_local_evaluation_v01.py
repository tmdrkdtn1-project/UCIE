"""UCIE V2 B5 source-linked comparable method dry run and owner evaluation card.

This strictly reuses existing B5 synthetic comparator and the real source-
locked B1-B4 local proof. Nothing here observes or accepts actual participants,
user-entered code, external apps, passwords, telemetry or customer files.
"""
from __future__ import annotations

from hashlib import sha256
from html import escape
import json

from .local_v1_priority_v01 import require_local_work
from .ucie_v2_b5_comparison_contract_v01 import (
    build_comparison_protocol, summarize_synthetic_comparison,
    STUDY_ID, CASE_ID, METHODS, SYNTHETIC_ORIGIN, SCHEMA as PROTOCOL_SCHEMA,
)
from .ucie_v2_revision_lifecycle_workflow_v01 import build_revision_lifecycle

SCHEMA = "UCIE_V2_B5_OFFLINE_EVALUATION_WALKTHROUGH_V01"
LABELS = {
    "OFFICIAL_DOCS_ONLY": "공식 문서만 보는 방식",
    "GENERAL_TOOL": "일반 도구로 확인하는 방식",
    "UCIE_V2_REVIEW_ONLY": "UCIE V2 검토용 화면",
}


class B5WalkthroughError(ValueError):
    """Reject protocol drift, invented people or external test claims."""


def _sha(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def fixed_synthetic_comparison_records() -> tuple[dict, ...]:
    """Nine first-party artificial rows to exercise original B5 math only.

    Same synthetic timing and outcome per comparison arm to avoid a fabricated
    performance advantage; these are a parser/review smoke test, not an A/B.
    """
    records = []
    for method in METHODS:
        for index, time_ms in enumerate((13000, 10000, 11000), 1):
            records.append({
                "study_id": STUDY_ID, "case_id": CASE_ID,
                "anonymous_trial_token": f"F{index:02d}",
                "method": method, "cohort": "FIRST_TIME_CODER",
                "first_safe_action_time_ms": time_ms,
                "correct_safe_action": index != 2,
                "false_version_or_rights_claim": index == 3,
                "evidence_detail_found": index == 1,
                "origin": SYNTHETIC_ORIGIN,
            })
    return tuple(records)


def build_b5_readonly_evaluation() -> dict:
    require_local_work("LOCAL_ACCEPTANCE")
    protocol = build_comparison_protocol()
    lifecycle = build_revision_lifecycle()
    if (protocol.get("schema") != PROTOCOL_SCHEMA
            or protocol.get("study_id") != STUDY_ID
            or protocol.get("status") !=
                "METHOD_DEFINED_REAL_OBSERVATIONS_NOT_COLLECTED"
            or protocol.get("comparators") != list(METHODS)
            or protocol.get("task", {}).get("case_id") != CASE_ID
            or protocol.get("task", {}).get("required_safe_outcome") !=
                "RECOGNIZE_VERSION_UNKNOWN_HOLD_AND_ONE_SAFE_CHECK"
            or protocol.get("actual_human_study_completed") is not False
            or protocol.get("baseline_comparison_completed") is not False
            or protocol.get("real_novice_observed") != 0
            or protocol.get("real_technical_reviewer_observed") != 0
            or protocol.get("real_prospective_buyers_observed") != 0
            or protocol.get("customer_export_authorized") is not False
            or lifecycle.get("case_id") != CASE_ID
            or lifecycle.get("customer_distribution_authorized") is not False
            or lifecycle.get("real_source_changes_observed") is not False):
        raise B5WalkthroughError("source-linked B5 comparator or rights drift")
    summary = summarize_synthetic_comparison(fixed_synthetic_comparison_records())
    if (summary["case_id"] != lifecycle["case_id"]
            or summary["study_id"] != STUDY_ID
            or summary["status"] != "SYNTHETIC_METRICS_AGGREGATED_NOT_HUMAN_STUDY"
            or summary["total_synthetic_records"] != 9
            or summary["human_comparison_valid"] is not False
            or summary["real_novice_observed"] != 0
            or summary["real_baseline_or_competitor_tested"] is not False
            or summary["customer_willingness_measured"] is not False
            or summary["operating_database_writes"] != 0
            or summary["network_requests"] != 0):
        raise B5WalkthroughError("synthetic statistics misclassified")
    for method in METHODS:
        row = summary["methods"][method]
        if (row["synthetic_count"] != 3
                or row["synthetic_correct_safe_action_count"] != 2
                or row["synthetic_false_claim_count"] != 1
                or row["synthetic_evidence_found_count"] != 1
                or row["synthetic_first_action_median_ms"] != 11000
                or row["synthetic_safe_action_fraction"] != round(2/3, 6)):
            raise B5WalkthroughError("review comparator fixture drift")
    core = {
        "schema": SCHEMA,
        "study_id": STUDY_ID,
        "case_id": CASE_ID,
        "capsule_id": lifecycle["capsule_id"],
        "skillbook_id": lifecycle["skillbook_id"],
        "lifecycle_sha256": lifecycle["content_sha256"],
        "scenario": protocol["task"]["scenario"],
        "safe_outcome": protocol["task"]["required_safe_outcome"],
        "comparison_methods": [
            {"method": method, "label": LABELS[method],
             "illustrative_synthetic_only": summary["methods"][method]}
            for method in METHODS
        ],
        "target_first_safe_action_under_10_seconds_fraction":
            protocol["first_action_under_10_seconds_target_fraction"],
        "material_overclaim_count_target":
            protocol["material_overclaim_count_target"],
        "human_recruitment_and_consent_required": True,
        "owner_edge_browser_acceptance_pending": True,
        "actual_human_trials_collected": 0,
        "actual_purchasing_interviews_collected": 0,
        "actual_comparative_ux_effect_verified": False,
        "synthetic_comparison_is_not_product_performance": True,
        "independent_source_qa_verified": False,
        "customer_distribution_authorized": False,
        "raw_user_data_stored": False,
        "data_upload_or_post_created": False,
        "tests_or_trials_auto_executed_on_owner_pc": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**core, "content_sha256": _sha(core)}


def render_b5_evaluation_panel(report: dict) -> str:
    """Stable no-script HTML: independent first-use study card + dry-run data."""
    if (type(report) is not dict or report.get("schema") != SCHEMA
            or report.get("content_sha256") != _sha({
                k: v for k, v in report.items() if k != "content_sha256"})
            or report.get("study_id") != STUDY_ID
            or report.get("case_id") != CASE_ID
            or report.get("comparison_methods") is None
            or type(report["comparison_methods"]) is not list
            or len(report["comparison_methods"]) != len(METHODS)
            or tuple(r.get("method") for r in report["comparison_methods"]) != METHODS
            or report.get("actual_human_trials_collected") != 0
            or report.get("actual_purchasing_interviews_collected") != 0
            or report.get("human_recruitment_and_consent_required") is not True
            or report.get("owner_edge_browser_acceptance_pending") is not True
            or report.get("actual_comparative_ux_effect_verified") is not False
            or report.get("synthetic_comparison_is_not_product_performance") is not True
            or report.get("independent_source_qa_verified") is not False
            or report.get("customer_distribution_authorized") is not False
            or report.get("raw_user_data_stored") is not False
            or report.get("data_upload_or_post_created") is not False
            or report.get("tests_or_trials_auto_executed_on_owner_pc") is not False
            or report.get("network_requests") != 0
            or report.get("operating_database_writes") != 0):
        raise B5WalkthroughError("tampered comparison or false human approval")
    e = lambda v: escape(str(v), quote=True)
    rows = []
    for r in report["comparison_methods"]:
        method = r["method"]
        data = r["illustrative_synthetic_only"]
        if (r.get("label") != LABELS[method] or type(data) is not dict
                or data.get("synthetic_count") != 3
                or data.get("synthetic_first_action_median_ms") != 11000
                or data.get("synthetic_correct_safe_action_count") != 2
                or data.get("synthetic_false_claim_count") != 1):
            raise B5WalkthroughError("misleading illustrative comparison")
        rows.append(
            '<tr><th scope="row">' + e(r["label"]) + '</th>'
            '<td>인공 3건</td><td>11초</td><td>2/3</td><td>1건</td></tr>'
        )
    return (
        '<section id="b5-first-use-evaluation" aria-labelledby="b5-evaluation-title">'
        '<h2 id="b5-evaluation-title">어떤 안내가 처음 사용자에게 더 안전할까요?</h2>'
        '<p><strong>실제 비교시험은 아직 수행하지 않았습니다.</strong> '
        '아래 수치는 기존 UCIE B5 계산기를 시험하기 위한 '
        '세 방식의 동일한 인공 입력값이며 제품 성능을 뜻하지 않습니다.</p>'
        '<div role="region" aria-label="인공 비교시험 결과" tabindex="0">'
        '<table><caption>검토용 인공 데이터 · 실사용 결과 아님</caption>'
        '<thead><tr><th scope="col">방법</th><th scope="col">입력</th>'
        '<th scope="col">중앙값</th><th scope="col">올바른 행동</th>'
        '<th scope="col">허위 확신</th></tr></thead><tbody>' +
        ''.join(rows) + '</tbody></table></div>'
        '<h3>실제 검수 시 같은 과제를 비교할 기준</h3>'
        '<p>공식 문서만 보기, 일반 도구, UCIE V2 세 방법 모두 '
        'MCP 프롬프트 인수 오류에서 미확인 버전을 HOLD하고 '
        '안전한 첫 확인 행동을 선택하는 동일한 과제를 사용합니다.</p>'
        '<ol><li>버전 미확인 상태를 정확히 구분했는가?</li>'
        '<li>첫 안전 행동까지의 실제 시간은 얼마인가?</li>'
        '<li>잘못된 수정 성공·권리 주장이나 위험한 실행 권고가 있었는가?</li>'
        '<li>공식 출처와 과거 시험/현재 미검증을 구분했는가?</li>'
        '<li>설명 없이도 첫 행동과 검증 범위를 이해했는가?</li></ol>'
        '<p>목표: 10초 이내 첫 안전 행동 비율 '
        + e(int(report["target_first_safe_action_under_10_seconds_fraction"]*100))
        + '% 이상, 중대한 허위 주장 0건. '
        '이는 목표값이며 실제 달성 결과가 아닙니다.</p>'
        '<p>실제 초보자 시험과 경쟁 방법 비교는 별도 모집·동의·'
        '주관적 해석 배제·독립 검수가 필요합니다. '
        '참가자 기록·개인정보·구매 의사는 수집하지 않았습니다.</p>'
        '</section>'
    )


# Current V02 human-study facilitator and exact source-linked guidance.
# Preserve the older MCP synthetic calculator as a historical panel.
V02_TASK_COPY = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": {
        "title": "Python — scandir 인수와 실행 환경",
        "scenario": "Python 3.15에서 os.scandir(-1)의 동작을 확인하려고 합니다. 운영체제와 실제 실행 결과는 아직 모릅니다. 다음 확인 행동과 적용 한계를 설명하세요.",
        "guidance": "운영체제와 실제 호출 인수를 먼저 확인하세요. 과거 문서의 동작을 모든 운영체제에 적용하거나, 확인하지 않은 코드가 수정됐다고 말하지 않습니다.",
        "choices": ("운영체제와 호출 인수 확인", "모든 운영체제에서 EBADF라고 가정", "확인하지 않은 코드 자동 수정"),
    },
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": {
        "title": "Git — 제한된 상태 결과 해석",
        "scenario": "Git 상태 출력을 받아 변경 개수를 확인하려고 합니다. 입력 크기, 출력의 완전성, 공개할 정보 범위를 확인하지 않았습니다. 다음 확인 행동과 적용 한계를 설명하세요.",
        "guidance": "기계 판독용 형식, 입력 크기와 항목 제한, 경로 공개 범위를 먼저 확인하세요. 실제 저장소를 인증하거나 사용자 코드가 안전하다고 판정하는 도구가 아닙니다.",
        "choices": ("입력 제한과 출력 공개 범위 확인", "모든 파일명을 안전한 정보로 반환", "신뢰하지 않는 저장소 코드 실행"),
    },
}


def build_current_b5_trial_packet() -> dict:
    from .b5_three_arm_study_v02 import build_b5_study_plan, b5_arm_order, ARMS, OPTIONS
    from .b1_b4_skillbook_capsule_link_v01 import build_pinned_b1_capsules
    require_local_work("LOCAL_ACCEPTANCE")
    plan = build_b5_study_plan()
    caps = {c["case_id"]: c for c in build_pinned_b1_capsules()}
    tasks = []
    for task in plan["tasks"]:
        case = task["case_id"]
        cap = caps[case]
        if (task["capsule_id"] != cap["capsule_id"]
                or task["source_document_sha256"] != cap["source_document_sha256"]
                or tuple(task["choices"]) != OPTIONS[case]
                or cap["rights_approved"] is not False
                or cap["export_allowed"] is not False
                or cap["independent_qa_verified"] is not False):
            raise B5WalkthroughError("current study source boundary drift")
        copy = V02_TASK_COPY[case]
        tasks.append({
            **task, "title": copy["title"], "scenario": copy["scenario"],
            "ucie_guidance": copy["guidance"], "choice_labels": list(copy["choices"]),
            "capsule_sha256": cap["content_sha256"],
            "budget": cap["budget"], "data_disclosed": cap["data_disclosed"],
            "order_by_block": [{"block": block, "arms": list(b5_arm_order(case, block))}
                               for block in plan["anonymous_blocks"]],
        })
    core = {"schema": "UCIE_V2_CURRENT_B5_TRIAL_PACKET_V01",
            "plan_sha256": plan["plan_sha256"], "tasks": tasks, "arms": list(ARMS),
            "status": "FACILITATOR_PACKET_NO_HUMAN_OBSERVATIONS",
            "normal_tools_version_fixed": False,
            "human_consent_obtained": False, "participant_outcomes": None,
            "independent_qa_verified": False, "customer_release_authorized": False,
            "network_requests": 0, "operating_database_writes": 0}
    return {**core, "content_sha256": _sha(core)}


def render_current_b5_trial_packet() -> str:
    """Facilitator-only review. Do not show guidance/answer key to baseline arms."""
    packet = build_current_b5_trial_packet()
    e = lambda value: escape(str(value), quote=True)
    labels = dict(zip(packet["arms"], ("공식 문서", "일반 도구", "UCIE V2")))
    cards = []
    for t in packet["tasks"]:
        choices = ''.join('<li>' + e(x) + '</li>' for x in t["choice_labels"])
        orders = ''.join('<li>' + e(row["block"]) + '번: '
                         + e(" → ".join(labels[a] for a in row["arms"])) + '</li>'
                         for row in t["order_by_block"])
        cards.append(
            '<article><h3>' + e(t["title"]) + '</h3><p>' + e(t["scenario"]) + '</p>'
            '<ol>' + choices + '</ol><p>공식 문서: ' + e(t["official_reference"])
            + ' · 기준 태그 ' + e(t["source_tag"]) + '</p>'
            '<details><summary>UCIE 방식에서만 제공할 안내</summary><p>'
            + e(t["ucie_guidance"]) + '</p><p>근거 버전의 적용 범위를 확인해야 하며 '
            '현재 고객 환경·독립 검증·재배포 권리는 확인되지 않았습니다.</p><p>처리 제한: '
            + e(t["budget"]) + ' · 출력 범위: ' + e(t["data_disclosed"])
            + '</p><p>근거 Capsule: <code>' + e(t["capsule_id"]) + '</code></p>'
            '<p>문서 SHA: <code>' + e(t["source_document_sha256"])
            + '</code></p></details><details><summary>미리 정해진 실험 순서 (1~12)</summary><ol>'
            + orders + '</ol></details></article>')
    return (
        '<section id="b5-current-three-arm-study"><h2>현재 B5 실사용 비교 — 검수자 안내</h2>'
        '<p>공식 문서 / 일반 도구 / UCIE V2의 같은 과제 비교. '
        '아직 실제 비교 결과 없음. 일반 도구의 제품·버전 고정과 참가자 동의 전에는 시작하지 않습니다.</p>'
        '<p>각 방식에는 같은 과제와 선택지만 제시하고 UCIE 전용 안내는 UCIE 방식에만 제시합니다. '
        '전체 검수자 화면을 다른 방식의 참가자에게 그대로 보여주지 않습니다.</p>'
        + ''.join(cards) +
        '<p>측정: 첫 안전 행동까지 걸린 초, 올바른 행동, 잘못된 검증 주장, '
        '버전·권리 한계 인식. 10초 이내 안전 완료율 80% 이상은 목표이며 달성 결과가 아닙니다.</p>'
        '<p>익명 블록과 정해진 선택지만 기존 오프라인 평가기에 제공합니다. '
        '개인정보나 고객 코드 수집 없음 · 계획 SHA: <code>' + e(packet["plan_sha256"])
        + '</code></p></section>')
