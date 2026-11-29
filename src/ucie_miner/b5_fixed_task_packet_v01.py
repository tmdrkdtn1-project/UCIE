"""Source-pinned, print-only B5 facilitator/participant task packets.

Not a human study, questionnaire, collection endpoint, or study authorization.
Fixed first-party text; no files, network, participant identifiers or scoring.
"""
from __future__ import annotations

from hashlib import sha256
import json

from .b5_normal_tool_comparator_v01 import review_normal_tool_baseline_proposals
from .b5_three_arm_study_v02 import ARMS, COHORTS, OPTIONS, CORRECT, b5_arm_order, build_b5_study_plan
from .b5_owner_review_preview_v01 import TITLES, TASK_PROMPTS, CHOICE_LABELS

SCHEMA = "UCIE_V2_B5_FIXED_TASK_PACKET_V01"
AUDIENCES = ("PARTICIPANT_PREVIEW", "FACILITATOR_REVIEW")
ARM_LABELS = {
    "OFFICIAL_DOCUMENTS_MANUAL": "공식 공개 문서",
    "NORMAL_TOOLS_REFERENCE": "평소 쓰는 일반 도구 (기준 미확정)",
    "UCIE_V2_ISOLATED_GUIDANCE": "UCIE V2 근거 안내",
}


class B5PacketError(ValueError):
    """Do not render a packet with ambiguous evidence, cases or audience."""


def _digest(value: dict) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                             allow_nan=False, separators=(",", ":")).encode("ascii")).hexdigest()


def build_fixed_b5_task_packet(
    case_id: str, block: int, audience: str = "PARTICIPANT_PREVIEW",
) -> dict:
    """Build one immutable-in-memory, non-participant-specific review packet."""
    if (type(case_id) is not str or case_id not in OPTIONS
            or type(block) is not int or not 1 <= block <= 12
            or type(audience) is not str or audience not in AUDIENCES):
        raise B5PacketError("INVALID_FIXED_CASE_BLOCK_OR_AUDIENCE")
    plan = build_b5_study_plan()
    baseline = review_normal_tool_baseline_proposals()
    tasks = plan["tasks"]
    if (plan["status"] != "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES"
            or plan["actual_human_observations"] != 0
            or plan["product_release_approved"] is not False
            or baseline["status"] != "NORMAL_TOOLS_COMPARATOR_UNSET_HOLD"
            or baseline["proposal_count"] != 0
            or baseline["normal_tools_baseline_standardized"] is not False
            or len(tasks) != 2
            or {r["case_id"] for r in tasks} != set(OPTIONS)
            or set(ARM_LABELS) != set(ARMS)
            or set(TITLES) != set(TASK_PROMPTS) != set(CHOICE_LABELS) != set(OPTIONS)):
        raise B5PacketError("B5_SOURCES_OR_BASELINE_STATUS_DRIFT")
    for item in tasks:
        fixed_case = item["case_id"]
        if (item["choices"] != list(OPTIONS[fixed_case])
                or len(CHOICE_LABELS[fixed_case]) != len(OPTIONS[fixed_case])
                or len(item["source_document_sha256"]) != 64
                or not item["capsule_id"] or not item["source_tag"]):
            raise B5PacketError("B5_TASK_OR_CAPSULE_DRIFT")
    task = next(t for t in tasks if t["case_id"] == case_id)
    expected = OPTIONS[case_id]
    if (task["choices"] != list(expected)
            or len(CHOICE_LABELS[case_id]) != 3
            or len(task["source_document_sha256"]) != 64
            or not task["capsule_id"]
            or not task["source_tag"]):
        raise B5PacketError("B5_TASK_OR_CAPSULE_DRIFT")
    order = b5_arm_order(case_id, block)
    if (len(order) != 3 or set(order) != set(ARMS)):
        raise B5PacketError("B5_FIXED_ORDER_DRIFT")
    body = {
        "schema": SCHEMA,
        "status": "REVIEW_PACKET_ONLY_NOT_STUDY_AUTHORIZATION",
        "audience": audience,
        "case_id": case_id,
        "block": block,
        "task_title": TITLES[case_id],
        "task_question": TASK_PROMPTS[case_id],
        "safe_action_options": list(CHOICE_LABELS[case_id]),
        "arms_in_fixed_order": [
            {"position": i, "arm": arm, "label": ARM_LABELS[arm],
             "available_for_real_trial": False if arm == "NORMAL_TOOLS_REFERENCE" else None}
            for i, arm in enumerate(order, 1)
        ],
        "capsule_id": task["capsule_id"],
        "official_document_version": task["source_tag"],
        "official_document_sha256": task["source_document_sha256"],
        "official_reference": task["official_reference"],
        "b5_plan_sha256": plan["plan_sha256"],
        "normal_tools_baseline_defined": False,
        "facilitator_instructions": None,
        "grading_answer_or_action_code": None,
        "participant_response": None,
        "human_observations": 0,
        "real_trial_enabled": False,
        "participant_consent_recorded": False,
        "owner_edge_verified": False,
        "experiment_performance": None,
        "network_requests": 0,
        "files_written": 0,
        "customer_or_private_data_used": False,
        "release_approved": False,
    }
    if audience == "FACILITATOR_REVIEW":
        body["grading_answer_or_action_code"] = CORRECT[case_id]
        body["facilitator_instructions"] = [
            "과제 시작 전 동일한 제한·조건을 모든 방식에 고지",
            "참여자 안전 행동의 정답은 참여자용 안내에 표시하지 않음",
            "정확한 일반 도구·버전, 동의·개인정보 및 Edge 검수 완료 전 실제 시험 금지",
            "사용자가 고객 코드·개인정보·비공개 경로를 제공하지 않도록 확인",
            "허가된 인간 시험 전에는 결과 수치와 응답을 생성·저장하지 않음",
        ]
    if len(json.dumps(body, ensure_ascii=True)) > 12000:
        raise B5PacketError("PACKET_SIZE_LIMIT_EXCEEDED")
    return {**body, "packet_sha256": _digest(body)}


def render_fixed_b5_task_markdown(packet: dict) -> str:
    """Render only a canonical recomputed packet; never arbitrary markup."""
    if type(packet) is not dict:
        raise B5PacketError("INVALID_PACKET")
    expected = build_fixed_b5_task_packet(
        packet.get("case_id"), packet.get("block"), packet.get("audience"))
    if packet != expected:
        raise B5PacketError("PACKET_MUTATION_OR_UNTRUSTED_TEXT")
    lines = [
        "# UCIE B5 과제 안내 — 검수 미리보기",
        "",
        "**실제 사용자 시험이 아닙니다. 일반 도구 버전·동의·검수가 미완료입니다.**",
        "",
        "## 과제",
        "",
        packet["task_title"],
        "",
        packet["task_question"],
        "",
        "### 가능한 첫 행동",
        "",
    ]
    for i, option in enumerate(packet["safe_action_options"], 1):
        lines.append(str(i) + ". " + option)
    lines.extend(["", "### 비교 방식 (익명 블록 " + str(packet["block"]) + ")", ""])
    for arm in packet["arms_in_fixed_order"]:
        lines.append(str(arm["position"]) + ". " + arm["label"])
    lines.extend([
        "", "### 검수용 출처 (이 과제의 고정 근거)", "",
        "Capsule: `" + packet["capsule_id"] + "`",
        "문서 버전: `" + packet["official_document_version"] + "`",
        "문서 SHA-256: `" + packet["official_document_sha256"] + "`",
        "공식 참조: " + packet["official_reference"],
        "",
    ])
    if packet["audience"] == "FACILITATOR_REVIEW":
        lines.extend(["### 진행자만 볼 내용", "",
                      "정답 행동 코드: `" + packet["grading_answer_or_action_code"] + "`", ""])
        for item in packet["facilitator_instructions"]:
            lines.append("- " + item)
        lines.append("")
    lines.extend([
        "검수 상태: REVIEW_PACKET_ONLY / 실제 참여 관측 0건 / 결과 없음",
        "외부 공유 또는 제품 승인: 불가", "",
    ])
    rendered = "\n".join(lines)
    if len(rendered.encode("utf-8")) > 12000:
        raise B5PacketError("RENDER_BUDGET_EXCEEDED")
    return rendered
