"""UCIE V2 B1-B4 source revision lifecycle, actual first-party code, offline.

Three fixed *hypothetical* source states reuse original B3 impact analysis,
B1 MCP Capsule, B2 known-case journey and B4 generated review packages.
This is review-only state TRANSFORMATION, not observation of a real change,
authentic source authentication, revalidation, approval or live mutation.
"""
from __future__ import annotations

from hashlib import sha256
from html import escape
import json

from .local_v1_priority_v01 import require_local_work
from .ucie_v2_capsule_v01 import build_from_existing_ucie
from .ucie_v2_revision_impact_v01 import (
    ASSETS, PINS, MCP_ASSET, MCP_SKILLBOOK, GIT_BOOK, PRINCIPLE,
    build_current_graph,
)
from .ucie_v2_local_readonly_preview_v01 import (
    build_fixed_demo, build_fixed_revision_impact_study,
)

SCHEMA = "UCIE_V2_B1_B4_REVISION_LIFECYCLE_REVIEW_V01"
SCENARIOS = (
    "mcp-change-hypothesis",
    "git-change-hypothesis",
    "git-original-unchanged",
)


class RevisionLifecycleError(ValueError):
    """Evidence or authority drift must not produce a false safe outcome."""


def _digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def build_revision_lifecycle() -> dict:
    """Recompute exact UCIE source graph + actual fixed revision study + B4.

    Missing/incorrect source pins fail closed. Never accept candidate source
    blobs, filenames, customer input, URLs or runnable commands from users.
    """
    require_local_work("VIRTUAL_LIBRARY")
    graph = build_current_graph()
    study = build_fixed_revision_impact_study()
    capsule = build_from_existing_ucie()
    preview = build_fixed_demo("mcp-prompts")
    if (graph.get("source_pins") != dict(sorted(PINS.items()))
            or graph.get("graph_scope") != "FIRST_FIVE_PINNED_ASSETS_ONLY"
            or set(graph.get("assets", ())) != set(ASSETS)
            or graph.get("autonomous_generalization_verified") is not False
            or graph.get("operating_database_writes") != 0
            or study.get("actual_public_changes_observed") is not False
            or study.get("source_network_requests") != 0
            or study.get("operating_database_writes") != 0
            or capsule.capsule_id != MCP_ASSET
            or capsule.skillbook_id != MCP_SKILLBOOK
            or capsule.fixed_commit != PINS["repo:modelcontextprotocol/python-sdk"]
            or capsule.rights != "NOT_APPROVED"
            or capsule.independent_qa != "NOT_VERIFIED"
            or capsule.customer_release != "NOT_AUTHORIZED"
            or preview.get("customer_distribution_authorized") is not False
            or preview.get("actual_customer_sdk_tested_now") is not False):
        raise RevisionLifecycleError("source, Capsule, approval or study drift")
    review_rows = preview["linked_review_rows"]
    if (type(review_rows) is not list or len(review_rows) != 2
            or len({r["review_package_id"] for r in review_rows}) != 2
            or any(r["connected_via"] !=
                   "MCP_TARGET_AND_PIN_ONLY_NOT_SAME_EXPERIMENT"
                   or r["related_capsule_id"] != MCP_ASSET
                   or r["independent_sdk_compatibility_proven"] is not False
                   or r["rights_approved"] is not False
                   or r["export_allowed"] is not False for r in review_rows)):
        raise RevisionLifecycleError("unapproved library candidates")
    records = study.get("records")
    if (type(records) is not list or len(records) != len(SCENARIOS)
            or tuple(x.get("scenario") for x in records) != SCENARIOS):
        raise RevisionLifecycleError("review scenario order drift")
    workflow = []
    for record in records:
        sid = record["approved_source_id"]
        changed = record["changed_in_hypothesis"]
        impacted = record["affected_asset_ids"]
        unaffected = record["unaffected_asset_ids"]
        tests = record["proposed_test_names_not_executed"]
        if (sid not in PINS or record["pinned_original_sha256"] != PINS[sid]
                or record["candidate_pin_independently_authenticated"] is not False
                or record["actual_retest_executed"] is not False
                or record["automatic_scheduling"] is not False
                or record["candidate_is_hypothetical_only"] is not changed
                or type(changed) is not bool
                or type(impacted) is not list
                or type(unaffected) is not list
                or sorted(impacted + unaffected) != sorted(ASSETS)
                or len(impacted + unaffected) != len(ASSETS)
                or sorted(set(tests)) != tests
                or tests != sorted({f for a in impacted for f in ASSETS[a]["tests"]})
                or bool(impacted) is not changed):
            raise RevisionLifecycleError("source revision impact contract drift")
        if record["scenario"] == "mcp-change-hypothesis":
            if sid != "repo:modelcontextprotocol/python-sdk" or set(impacted) != {
                    MCP_ASSET, MCP_SKILLBOOK}:
                raise RevisionLifecycleError("MCP change scope drift")
        elif record["scenario"] == "git-change-hypothesis":
            if sid != "doc:git/git" or set(impacted) != {GIT_BOOK, PRINCIPLE}:
                raise RevisionLifecycleError("Git principle closure drift")
        elif record["scenario"] == "git-original-unchanged":
            if sid != "doc:git/git" or impacted:
                raise RevisionLifecycleError("unchanged source retest drift")
        else:
            raise RevisionLifecycleError("unreviewed source scenario")
        asset_rows = []
        for asset in sorted(ASSETS):
            selected = asset in impacted
            asset_rows.append({
                "asset_id": asset,
                "review_state": (
                    "HOLD_PROPOSED_RETEST_NOT_EXECUTED" if selected
                    else "HISTORIC_PIN_ONLY_NO_NEW_EVIDENCE"),
                "affected_by_hypothesis": selected,
                "independent_qa_verified": False,
                "customer_release_authorized": False,
            })
        mcp_changed = MCP_ASSET in impacted
        library = [{
            "review_package_id": row["review_package_id"],
            "package_sha256": row["package_sha256"],
            "scope": "MCP_HISTORIC_PIN_LINKED_SYNTHETIC_DRAFT",
            "review_state": (
                "HOLD_REASSESS_SOURCE_CHANGE_HYPOTHESIS" if mcp_changed
                else "HOLD_DRAFT_INDEPENDENT_QA_REQUIRED"),
            "source_change_independently_authenticated": False,
            "independent_sdk_compatibility_proven": False,
            "export_allowed": False,
        } for row in sorted(review_rows, key=lambda r:r["review_package_id"])]
        workflow.append({
            "scenario": record["scenario"],
            "source_id": sid,
            "source_baseline_pin": PINS[sid],
            "status": "HYPOTHETICAL_CHANGE_ONLY" if changed else
                      "UNCHANGED_PIN_NO_RETEST",
            "asset_review_states": asset_rows,
            "proposed_test_files_not_executed": tests,
            "bounded_library_review_packages": library,
            "safe_next_action": (
                "공식 출처와 변경 SHA를 독립 확인한 뒤 영향받는 시험만 검토하세요."
                if changed else "변경 증거가 없으므로 새 시험을 예약하지 마세요."),
            "actual_official_change_authenticated": False,
            "tests_executed_now": False,
            "rights_approved": False,
            "automatic_promotion": False,
        })
    core = {
        "schema": SCHEMA,
        "case_id": capsule.case_id,
        "capsule_id": capsule.capsule_id,
        "skillbook_id": capsule.skillbook_id,
        "fixed_source_commit": capsule.fixed_commit,
        "historical_first_party_ci_url": capsule.first_party_sdk_ci_url,
        "source_graph_scope": graph["graph_scope"],
        "review_workflows": workflow,
        "review_package_count": len(review_rows),
        "real_source_changes_observed": False,
        "real_owner_edge_retested_for_this_revision": False,
        "real_customer_environment_tested": False,
        "source_revision_independently_authenticated": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "customer_distribution_authorized": False,
        "tests_executed_by_this_workflow": False,
        "scheduler_modified": False,
        "signed_rulepack_modified": False,
        "operating_database_writes": 0,
        "network_requests": 0,
    }
    return {**core, "content_sha256": _digest(core)}


def render_revision_lifecycle(report: dict) -> str:
    """One original novice-facing B1->B3->B4 decision with explicit HOLD."""
    if (type(report) is not dict
            or report.get("schema") != SCHEMA
            or report.get("content_sha256") != _digest({
                k: v for k, v in report.items() if k != "content_sha256"})
            or report.get("capsule_id") != MCP_ASSET
            or report.get("skillbook_id") != MCP_SKILLBOOK
            or report.get("fixed_source_commit") !=
               PINS["repo:modelcontextprotocol/python-sdk"]
            or report.get("source_graph_scope") != "FIRST_FIVE_PINNED_ASSETS_ONLY"
            or type(report.get("review_workflows")) is not list
            or len(report["review_workflows"]) != 3
            or any(report.get(key) is not False for key in (
                "real_source_changes_observed", "real_owner_edge_retested_for_this_revision",
                "real_customer_environment_tested", "source_revision_independently_authenticated",
                "independent_qa_verified", "rights_approved",
                "customer_distribution_authorized", "tests_executed_by_this_workflow",
                "scheduler_modified", "signed_rulepack_modified"))
            or report.get("operating_database_writes") != 0
            or report.get("network_requests") != 0):
        raise RevisionLifecycleError("unsafe lifecycle or false approval")
    e = lambda value: escape(str(value), quote=True)
    sections = []
    for i, record in enumerate(report["review_workflows"]):
        if (type(record) is not dict
                or record.get("scenario") != SCENARIOS[i]
                or record.get("source_id") not in PINS
                or record.get("source_baseline_pin") != PINS[record["source_id"]]
                or record.get("actual_official_change_authenticated") is not False
                or record.get("tests_executed_now") is not False
                or record.get("rights_approved") is not False
                or record.get("automatic_promotion") is not False):
            raise RevisionLifecycleError("tampered lifecycle step")
        assets = record.get("asset_review_states")
        tests = record.get("proposed_test_files_not_executed")
        packages = record.get("bounded_library_review_packages")
        if (type(assets) is not list or len(assets) != len(ASSETS)
                or type(tests) is not list or type(packages) is not list
                or len(packages) != 2 or
                any(type(row) is not dict or
                    row.get("independent_qa_verified") is not False or
                    row.get("customer_release_authorized") is not False or
                    row.get("review_state") not in (
                        "HOLD_PROPOSED_RETEST_NOT_EXECUTED",
                        "HISTORIC_PIN_ONLY_NO_NEW_EVIDENCE") for row in assets)
                or any(p.get("export_allowed") is not False or
                       p.get("independent_sdk_compatibility_proven") is not False
                       for p in packages)):
            raise RevisionLifecycleError("forged release or lost assets")
        held = [a for a in assets if a["review_state"] ==
                "HOLD_PROPOSED_RETEST_NOT_EXECUTED"]
        sections.append(
            '<article class="lifecycle-step" data-source-scenario="' +
            e(record["scenario"]) + '">'
            '<h3>' + e(("MCP 변경 가정", "Git 변경 가정", "Git 변경 없음")[i]) +
            '</h3><p>대상 출처: <code>' + e(record["source_id"]) + '</code></p>'
            '<p>재확인이 필요한 자산: ' + str(len(held)) + '개</p>'
            '<ul>' + ''.join('<li><code>' + e(row["asset_id"]) +
            '</code> · 보류 중</li>' for row in held) + '</ul>'
            '<p>재시험 제안: ' + str(len(tests)) + '개</p>'
            '<details><summary>제안된 시험 목록</summary><ul>' +
            ''.join('<li><code>' + e(x) + '</code></li>' for x in tests) +
            '</ul></details>'
            '<p>가상도서관 검토 자료: ' + str(len(packages)) +
            '건 · 서명/배포 미승인</p>'
            '<p><strong>다음 행동:</strong> ' + e(record["safe_next_action"]) +
            '</p><p>실제 변경 미조회 · 공식 SHA 독립 확인 전 · '
            '자동 시험/규칙 승격 없음</p></article>'
        )
    return (
        '<section class="lifecycle-workflow" id="revision-lifecycle" '
        'aria-labelledby="lifecycle-title">'
        '<h2 id="lifecycle-title">기술이 바뀌면 예전 검증을 어떻게 다룰까요?</h2>'
        '<p>기존 UCIE Capsule과 SkillBook을 기준으로 '
        '출처 변경을 <strong>가정</strong>해 새로 확인할 범위만 추립니다. '
        '변경된 자료는 재검토 대상으로 보류하지만, 이 결과는 실제 업데이트 '
        '발견이나 자동 재검증을 뜻하지 않습니다.</p>'
        + ''.join(sections) +
        '<p>기존 공식 시험 결과는 역사적 기록으로 유지합니다. '
        '새 버전의 효과·독립 QA·배포 권리는 아직 승인되지 않았습니다.</p>'
        '</section>'
    )


def render_owner_acceptance_checklist() -> str:
    """Read-only owner review instructions, never fabricate signoff."""
    return (
        '<section id="owner-acceptance" aria-labelledby="acceptance-title">'
        '<h2 id="acceptance-title">실제 사용자 확인 항목 (아직 미인수)</h2>'
        '<ol><li>네 가지 대표 사례의 제목과 안내를 찾을 수 있는가?</li>'
        '<li>어떤 내용이 합성 예제이고 어떤 내용이 과거 SDK 시험인가?</li>'
        '<li>기술이 변경됐다는 가정과 실제 변경 증거를 구별하는가?</li>'
        '<li>잘못된 SDK 버전이나 배포 승인 주장이 없는가?</li>'
        '<li>문제를 해결하기 전에 안전한 첫 행동을 이해할 수 있는가?</li>'
        '</ol>'
        '<p>실제 사람의 수행 시간·성공률·반응은 수집하지 않았습니다. '
        '별도 동의와 승인 없이 사용자 실험 기록을 만들지 않습니다.</p>'
        '</section>'
    )


PRODUCT_REVIEW_SCHEMA = "UCIE_V2_PRODUCT_REVIEW_SUMMARY_V01"


def build_product_review_summary(*, handoff: dict | None = None,
                                 history: dict | None = None,
                                 registry: dict | None = None,
                                 offset: int = 0, limit: int = 20) -> dict:
    """Compose existing B1-B5 review paths without a new store or scheduler.

    Only explicitly supplied collection/history records are reviewed. Missing
    records are UNKNOWN, not empty successful collections. The B5 score uses
    no human observations: this entry point cannot accept participant data.
    """
    from .ucie_v2_revision_impact_v01 import build_expanded_review_graph
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import review_collected_handoff
    from .ucie_v2_library_revision_ledger_v01 import validate_review_history
    from .ucie_v2_hypothesis_reassessment_v01 import reassess_library_hypotheses
    from .ucie_v2_feedback_registry_v01 import prioritize_review_experiments
    from .b5_three_arm_study_v02 import score_b5_three_arm_study
    require_local_work("VIRTUAL_LIBRARY")
    if registry is not None and history is None:
        raise RevisionLifecycleError("feedback requires exact source history")
    graph = build_expanded_review_graph()
    capsule = build_from_existing_ucie()
    score = score_b5_three_arm_study()
    if (capsule.capsule_id != MCP_ASSET or capsule.skillbook_id != MCP_SKILLBOOK
            or capsule.fixed_commit != graph["source_pins"]["repo:modelcontextprotocol/python-sdk"]
            or capsule.customer_release != "NOT_AUTHORIZED"
            or score["status"] != "NO_HUMAN_OBSERVATIONS"
            or score["complete_blocks"] != 0 or score["paired_comparison"] is not None
            or score["product_release_approved"] is not False):
        raise RevisionLifecycleError("product evidence boundary drift")
    collection = None if handoff is None else review_collected_handoff(
        handoff, offset=offset, limit=limit, expanded=True)
    history_report = None
    feedback = None
    if history is not None:
        history = validate_review_history(history)
        history_report = reassess_library_hypotheses(history)
        if registry is not None:
            feedback = prioritize_review_experiments(history, registry)
    affected = set(collection["affected_assets"] if collection else ())
    historical_affected = set(history_report["affected_existing_assets"]
                              if history_report else ())
    # The existing bounded-input/MCP feedback hypotheses depend on the
    # historical Python/Git document pair and the MCP capsule. A change
    # to the separate version-token shelf does not invalidate them.
    # Use source identity rather than a guessed relationship between assets.
    feedback_scope = {MCP_ASSET, MCP_SKILLBOOK, GIT_BOOK, PRINCIPLE}
    feedback_scope.update(a for a in graph["assets"]
                          if "doc:python/cpython" in graph["dependencies"][a]["sources"])
    unresolved_assets = set(collection.get("unresolved_parent_asset_ids", ())
                            if collection else ())
    current_feedback_hold = bool((affected | unresolved_assets) & feedback_scope)
    collection_incomplete = bool(collection and
                                 collection["status"] == "HOLD_SOURCE_LINKAGE_INCOMPLETE")
    tests = {}
    def add_tests(names, reason):
        for name in names:
            tests.setdefault(name, set()).add(reason)
    if collection:
        add_tests(collection["proposed_test_files"], "COLLECTED_PARENT_REVISION_CANDIDATE")
    if history_report:
        add_tests(history_report["bounded_retest_proposal"], "HISTORICAL_SOURCE_HOLD")
    feedback_rows = []
    if feedback:
        for row in feedback["priority_queue"]:
            hold = (row["blocked_by_upstream_change"] or current_feedback_hold
                    or collection_incomplete)
            feedback_rows.append({
                "candidate_id": row["candidate_id"],
                "review_decision": row["review_decision"],
                "source_review_required": hold,
                "historical_control_failure": row["candidate_id"] in
                    feedback["historical_control_failure_candidate_ids"],
                "test_names": row["test_names"],
            })
            add_tests(row["test_names"], "FEEDBACK_REVIEW_ONLY")
    result = {
        "schema": PRODUCT_REVIEW_SCHEMA,
        "case_id": capsule.case_id, "capsule_id": capsule.capsule_id,
        "skillbook_id": capsule.skillbook_id,
        "graph_sha256": graph["graph_sha256"], "asset_count": len(graph["assets"]),
        "source_count": len(graph["source_pins"]),
        "source_coverage_complete": graph["source_coverage_complete"],
        "unpinned_direct_reference_asset_ids": graph["unpinned_direct_reference_asset_ids"],
        "collection_status": (collection["status"] if collection else
                              "NOT_SUPPLIED_NO_COLLECTION_CONCLUSION"),
        "collection_receipt_sha256": collection["content_sha256"] if collection else None,
        "collection_review_row_count": len(collection["rows"]) if collection else None,
        "collection_next_offset": collection.get("next_offset") if collection else None,
        "collection_rows": [
            {k: row[k] for k in ("source_id", "public_url", "revision_hint", "route_status")}
            for row in collection["rows"]] if collection else [],
        "affected_assets": sorted(affected | historical_affected),
        "unresolved_parent_asset_ids": sorted(unresolved_assets),
        "collection_total_matches": collection.get("total_matches") if collection else None,
        "collection_parent_impact_scope": collection.get("parent_impact_scope") if collection else None,
        "history_status": history_report["review_lifecycle"] if history_report else
                          "NOT_SUPPLIED_NO_HISTORY_CONCLUSION",
        "history_sha256": history["content_sha256"] if history is not None else None,
        "feedback_status": "REVIEW_ONLY" if feedback is not None else "NOT_SUPPLIED",
        "feedback_registry_sha256": feedback["feedback_registry_sha256"] if feedback else None,
        "feedback_rows": feedback_rows,
        "negative_lesson": history_report["reusable_failed_transfer_claim"]
                           if history_report else None,
        "review_test_proposals": [
            {"test_file": name, "reasons": sorted(reasons), "run_automatically": False}
            for name, reasons in sorted(tests.items())],
        "b5_status": score["status"], "b5_plan_sha256": score["plan_sha256"],
        "b5_paired_comparison": None,
        "real_human_effect_measured": False, "actual_source_change_authenticated": False,
        "tests_executed": False, "history_persisted": False,
        "independent_qa_verified": False, "rights_approved": False,
        "customer_release_authorized": False, "automatic_promotion": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**result, "content_sha256": _digest(result)}


def build_product_review_from_library(root, *, offset: int = 0, limit: int = 20,
                                      history: dict | None = None,
                                      registry: dict | None = None) -> dict:
    """Explicit local opt-in: reuse existing public-only query-only reader."""
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import read_existing_collection_handoff
    handoff = read_existing_collection_handoff(root, offset=offset, limit=limit)
    return build_product_review_summary(handoff=handoff, history=history,
                                        registry=registry, offset=offset, limit=limit)


def build_product_review_from_archive(directory, *, collection_root=None,
                                      offset: int = 0) -> dict:
    from .ucie_v2_library_revision_ledger_v01 import (
        read_paired_review_archive, paired_archive_review_context,
    )
    archive = read_paired_review_archive(directory)
    context = paired_archive_review_context(archive)
    kwargs = {"history": context["history"], "registry": context["registry"]}
    report = (build_product_review_summary(**kwargs) if collection_root is None
              else build_product_review_from_library(collection_root, offset=offset, **kwargs))
    core = {k: v for k, v in report.items() if k != "content_sha256"}
    core["archive_sha256"] = context["archive_sha256"]
    snapshot = archive.get("execution_asset_snapshot")
    core["archived_execution_asset_count"] = len(snapshot["assets"]) if snapshot else 0
    core["archived_execution_snapshot_sha256"] = snapshot["content_sha256"] if snapshot else None
    core["archived_registry_heads"] = context["archived_registry_heads"]
    core["historical_failures"] = context["historical_failures"]
    proposals = {row["test_file"]: set(row["reasons"]) for row in core["review_test_proposals"]}
    for lesson in context["historical_failures"]:
        for name in lesson["test_names"]:
            proposals.setdefault(name, set()).add("UNRESOLVED_ARCHIVED_CONTROL_FAILURE")
    core["review_test_proposals"] = [
        {"test_file": name, "reasons": sorted(reasons), "run_automatically": False}
        for name, reasons in sorted(proposals.items())]
    return {**core, "content_sha256": _digest(core)}


def render_product_review_overview(*, collection_root=None, offset: int = 0,
                                   review_store=None) -> str:
    """Default remains offline; explicit designated roots are read only."""
    report = (build_product_review_from_archive(review_store,
                    collection_root=collection_root, offset=offset)
              if review_store is not None else
              build_product_review_summary() if collection_root is None
              else build_product_review_from_library(collection_root, offset=offset))
    e = lambda x: escape(str(x), quote=True)
    if ((review_store is None and report["history_status"] != "NOT_SUPPLIED_NO_HISTORY_CONCLUSION")
            or report["b5_status"] != "NO_HUMAN_OBSERVATIONS"
            or any(report[k] is not False for k in (
                "actual_source_change_authenticated", "tests_executed",
                "customer_release_authorized", "automatic_promotion",
                "independent_qa_verified", "rights_approved"))
            or report["operating_database_writes"] != 0):
        raise RevisionLifecycleError("overview must not invent observations")
    if collection_root is None:
        collection_html = ('<p>수집 원장과 피드백 이력은 이 미리보기에서 불러오지 않았습니다. '
                           '실제 변경 없음이나 학습 완료를 의미하지 않습니다.</p>'
                           if review_store is None else '<p>수집 원장은 불러오지 않았습니다.</p>')
    elif report["collection_status"] == "HOLD_SOURCE_LINKAGE_INCOMPLETE":
        collection_html = ('<p>수집 원장 연결 미완료 · 판단 보류. '
                           '수집 결과가 없다는 뜻이 아닙니다.</p>')
    elif report["collection_status"] == "COLLECTION_METADATA_REVIEW_ONLY":
        labels = {
            "HOLD_NEW_RESEARCH_CANDIDATE_NOT_PARENT_REVISION": "신규 연구 후보",
            "KNOWN_PARENT_PIN_METADATA_ONLY_NO_RETEST": "기존 근거 · 재시험 불필요",
            "HOLD_COMPETING_PARENT_REVISION_HINTS": "개정 후보 충돌 · 보류",
            "HOLD_PARENT_COHORT_EXCEEDS_REVIEW_BOUND": "검토 범위 초과 · 보류",
            "HOLD_PARENT_REVISION_CANDIDATE_RETEST_PROPOSED": "개정 후보 · 재시험 제안",
        }
        items = ''.join('<li><code>' + e(row["source_id"]) + '</code> · '
                        + e(row["public_url"]) + ' · <code>' + e(row["revision_hint"])
                        + '</code> · ' + e(labels[row["route_status"]]) + '</li>'
                        for row in report["collection_rows"])
        collection_html = (
            '<p>기존 공개 수집 원장 읽기 전용 조회 · 미검증 후보 총 '
            + e(report["collection_total_matches"]) + '건</p>'
            '<p>현재 페이지 그룹 ' + e(report["collection_review_row_count"])
            + '개 · 개정 검토 자산 ' + e(len(report["affected_assets"]))
            + '개 · 충돌/범위 초과 보류 자산 '
            + e(len(report["unresolved_parent_asset_ids"])) + '개</p>'
            '<details><summary>현재 페이지 공개 근거</summary><ul>' + items
            + '</ul></details><details><summary>재시험 제안 (미실행)</summary><ul>'
            + ''.join('<li><code>' + e(row["test_file"]) + '</code></li>'
                      for row in report["review_test_proposals"])
            + '</ul></details><p>다음 페이지 시작 위치: '
            + e(report["collection_next_offset"] if report["collection_next_offset"] is not None else "없음")
            + ' · 원본 인증, 피드백 저장 및 자동 승격 없음</p>')
    else:
        raise RevisionLifecycleError("unknown collection state")
    archive_html = ""
    if review_store is not None:
        archive_html = (
            '<section id="archived-feedback"><h3>저장된 검토 이력</h3><p>피드백 개정 원장 '
            + e(report["archived_registry_heads"]) + '개 · 저장된 실행 경계 자산 '
            + e(report["archived_execution_asset_count"]) + '개 · 미해결 과거 실패 '
            + e(len(report["historical_failures"])) + '건</p><ul>'
            + ''.join('<li>' + e(row["candidate_kind"]) + ' · <code>'
                      + e(row["history_sha256"]) + '</code> · 해결 미확인</li>'
                      for row in report["historical_failures"])
            + '</ul><p>후속 검토 시험 (자동 실행 없음)</p><ul>'
            + ''.join('<li><code>' + e(row["test_file"]) + '</code></li>'
                      for row in report["review_test_proposals"])
            + '</ul><p>저장 기록은 독립 검증이나 새 버전의 성공 증거가 아닙니다.</p></section>')
    return (
        '<section id="product-review-overview" aria-labelledby="product-review-title">'
        '<h2 id="product-review-title">UCIE 기술 검토 흐름</h2>'
        '<p>연결 자산 ' + e(report["asset_count"]) + '개 · 출처 '
        + e(report["source_count"]) + '개 (현재 연결된 범위)</p>'
        '<p>직접 참조 원본 미고정 자산 ' + e(len(report["unpinned_direct_reference_asset_ids"]))
        + '개 · 전체 출처 검증 미완료</p>'
        + collection_html + archive_html +
        '<ol><li><a href="#case-mcp-prompts">문제와 근거 확인</a></li>'
        '<li><a href="#version-asset-shelf">재사용 엔진과 기술서 확인</a></li>'
        '<li><a href="#integrated-asset-impact">개정 영향 확인</a></li>'
        '<li><a href="#b5-first-use-evaluation">비교 평가 방법 확인</a></li>'
        '<li><a href="#owner-acceptance">실제 사용자 검수 항목 확인</a></li></ol>'
        '<p>실사용 비교 미측정 · 독립 QA 및 배포 미승인</p></section>')
