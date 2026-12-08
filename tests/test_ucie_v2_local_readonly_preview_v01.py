"""Native UCIE offline HTML preview proves actual existing flow without V04 changes."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import ucie_v2_local_readonly_preview_v01 as subject


class LocalReadOnlyPreviewTests(TestCase):
    def test_exact_mcp_capsule_and_review_flow_is_runnable(self):
        receipt = subject.build_fixed_demo("mcp-prompts")
        self.assertEqual(receipt["case_id"], "mcp-prompts")
        self.assertEqual(receipt["flow_kind"],
                         "HISTORIC_FIRST_PARTY_MCP_CAPSULE_RELATED_LIBRARY_REVIEW")
        self.assertIn("UCIE-CAPSULE-MCP-PROMPTS-GET-20261126-01",
                      receipt["preview_html"])
        self.assertFalse(receipt["independent_qa_verified"])

    def test_all_four_fixed_cases_render_three_steps(self):
        for case in subject.EXAMPLE_IDS:
            with self.subTest(case=case):
                html = subject.render_fixed_demo_page(case)
                self.assertIn('<html lang="ko">', html)
                self.assertIn("1. 어떤 도움이 필요하세요?", html)
                self.assertIn("2. ", html)
                self.assertIn("3. ", html)
                self.assertNotIn("<form", html)
                self.assertIn("배포 불가", html)

    def test_non_mcp_uses_fixed_examples_not_mcp_capsule(self):
        for case in ("python-env", "powershell-command", "git-repository"):
            with self.subTest(case=case):
                receipt = subject.build_fixed_demo(case)
                self.assertEqual(receipt["flow_kind"],
                                 "FIRST_PARTY_SYNTHETIC_EXAMPLE_ONLY")
                self.assertNotIn("UCIE-CAPSULE-MCP-PROMPTS-GET-20261126-01",
                                 receipt["preview_html"])

    def test_cli_prints_safe_static_html_only(self):
        result, error = StringIO(), StringIO()
        with redirect_stdout(result), redirect_stderr(error):
            rc = subject.main(["--case", "git-repository"])
        self.assertEqual(rc, 0)
        self.assertIn("<!doctype html>", result.getvalue())
        self.assertEqual(error.getvalue(), "")

    def test_unknown_case_denied_without_echo(self):
        private = "C:/private/secret/token"
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = subject.main(["--case", private])
        self.assertEqual(rc, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn(private, err.getvalue())

    def test_no_automatic_network_or_subprocess(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network")):
            with patch("subprocess.run",
                       side_effect=AssertionError("subprocess")):
                r = subject.build_fixed_demo("mcp-prompts")
                self.assertEqual(r["network_requests"], 0)
                self.assertEqual(r["persistent_writes"], 0)

    def test_deterministic_and_no_approval(self):
        a, b = subject.build_fixed_demo("mcp-prompts"), subject.build_fixed_demo("mcp-prompts")
        self.assertEqual(a, b)
        self.assertFalse(a["actual_owner_edge_browser_tested"])
        self.assertFalse(a["customer_distribution_authorized"])
        self.assertFalse(a["actual_customer_sdk_tested_now"])

    def test_invalid_case_is_fail_closed(self):
        for invalid in ("external-project", "", "MCP-PROMPTS", None, 1):
            with self.subTest(value=str(type(invalid))):
                with self.assertRaises(subject.PreviewError):
                    subject.build_fixed_demo(invalid)

    def test_no_file_creation_in_product_preview(self):
        from pathlib import Path
        with patch.object(Path, "write_text",
                          side_effect=AssertionError("file write")):
            html = subject.render_fixed_demo_page("python-env")
            self.assertIn("UCIE V2 첫 사용자 미리보기", html)


class EvidenceComparisonPageTests(TestCase):
    def test_all_page_runs_all_four_existing_cases(self):
        html=subject.render_all_cases_page()
        for case in subject.EXAMPLE_IDS:
            self.assertIn('id="case-'+case+'"',html)
            self.assertIn('href="#case-'+case+'"',html)
        self.assertIn('data-review-comparison="review-only"',html)
        self.assertIn("가상도서관에서 검토 중인 개정 후보",html)

    def test_real_mcp_source_links_and_qa_status_exposed(self):
        html=subject.render_evidence_details("mcp-prompts")
        self.assertIn("modelcontextprotocol/python-sdk/pull/3696",html)
        self.assertIn("actions/runs/42585148478",html)
        self.assertIn("754254c08fe1c3eda18b69da3d336106fe8d72d6",html)
        self.assertIn("독립 QA: 미확인",html)
        self.assertEqual(html.count('class="review-card"'),2)

    def test_three_other_cases_keep_synthetic_truth(self):
        for case in ("python-env","powershell-command","git-repository"):
            with self.subTest(case=case):
                html=subject.render_evidence_details(case)
                self.assertIn('data-proof-kind="synthetic-only"',html)
                self.assertIn("정상 통제 예제",html)
                self.assertNotIn("과거 첫-party CI",html)

    def test_all_cli_outputs_full_page_without_new_user_input(self):
        out=StringIO()
        with redirect_stdout(out):
            result=subject.main(["--case","all"])
        self.assertEqual(result,0)
        self.assertEqual(out.getvalue().count('class="case-panel"'),4)
        self.assertNotIn("<form",out.getvalue())
        self.assertNotIn("<script",out.getvalue())

    def test_evidence_panel_forged_rights_rejected(self):
        original=subject.build_fixed_demo
        def fake(case):
            item=original(case)
            if case=="mcp-prompts":
                item["linked_review_rows"][0]["rights_approved"]=True
            return item
        with patch.object(subject,"build_fixed_demo",side_effect=fake):
            with self.assertRaises(subject.PreviewError):
                subject.render_evidence_details("mcp-prompts")

    def test_evidence_panel_wrong_case_rejected(self):
        with self.assertRaises(subject.PreviewError):
            subject.render_evidence_details("unapproved-source")

    def test_offline_html_no_external_active_resources(self):
        html=subject.render_all_cases_page()
        self.assertNotIn("<script",html)
        self.assertNotIn("<iframe",html)
        self.assertNotIn("<form",html)
        self.assertNotIn('src="http',html)
        self.assertIn('rel="noopener noreferrer"',html)

    def test_deterministic_whole_page(self):
        self.assertEqual(subject.render_all_cases_page(),
                         subject.render_all_cases_page())


class B3LocalRevisionImpactReviewTests(TestCase):
    def test_affected_only_real_ucie_graph_used(self):
        result=subject.build_fixed_revision_impact_study()
        rows=result["records"]
        self.assertEqual([len(x["affected_asset_ids"]) for x in rows],[2,2,0])
        self.assertEqual([len(x["proposed_test_names_not_executed"])
                          for x in rows],[3,2,0])
        self.assertFalse(result["actual_public_changes_observed"])

    def test_unaffected_python_book_not_retested_for_mcp(self):
        r=subject.build_fixed_revision_impact_study()["records"][0]
        self.assertNotIn("UCIE-SKILLBOOK-PY-SCANDIR-001",r["affected_asset_ids"])
        self.assertNotIn("test_ucie_skillbook_product_v01.py",
                         r["proposed_test_names_not_executed"])

    def test_git_change_propagates_to_curated_principle(self):
        r=subject.build_fixed_revision_impact_study()["records"][1]
        self.assertIn("UCIE-PRINCIPLE-PYTHON-GIT-BOUNDED-METADATA-001",
                      r["affected_asset_ids"])
        self.assertIn("test_ucie_skillbook_principle_composer_v01.py",
                      r["proposed_test_names_not_executed"])

    def test_same_git_pin_requires_no_tests(self):
        r=subject.build_fixed_revision_impact_study()["records"][2]
        self.assertEqual(r["affected_asset_ids"],[])
        self.assertEqual(r["proposed_test_names_not_executed"],[])

    def test_no_real_change_or_auto_retest_claim(self):
        result=subject.build_fixed_revision_impact_study()
        self.assertEqual(result["source_network_requests"],0)
        self.assertEqual(result["operating_database_writes"],0)
        for record in result["records"]:
            self.assertFalse(record["actual_retest_executed"])
            self.assertFalse(record["candidate_pin_independently_authenticated"])
            self.assertFalse(record["automatic_scheduling"])

    def test_panel_discloses_hypothetical_and_no_execution(self):
        html=subject.render_fixed_revision_impact_panel()
        self.assertIn("가정 실험",html)
        self.assertIn("실제 공식 변경을 확인한 결과가 아니며",html)
        self.assertEqual(html.count('class="impact-case"'),3)

    def test_full_local_page_now_includes_working_b3_panel(self):
        html=subject.render_all_cases_page()
        self.assertIn('id="source-revision-study"',html)
        self.assertEqual(html.count('class="case-panel"'),4)
        self.assertNotIn("<script",html)
        self.assertNotIn("<form",html)

    def test_source_pin_drift_fails_closed(self):
        from ucie_miner import ucie_v2_revision_impact_v01 as b3
        with patch.dict(b3.PINS, {"doc:git/git": "b"*64}):
            with self.assertRaises(b3.RevisionImpactError):
                subject.build_fixed_revision_impact_study()


class IntegratedLifecycleInExistingLocalPageTests(TestCase):
    def test_four_case_owner_preview_now_contains_lifecycle_and_acceptance(self):
        html=subject.render_all_cases_page()
        self.assertEqual(html.count('class="case-panel"'),4)
        self.assertIn('id="revision-lifecycle"',html)
        self.assertIn('id="owner-acceptance"',html)
        self.assertEqual(html.count('class="lifecycle-step"'),3)
        self.assertIn("아직 미인수",html)

    def test_still_one_offline_bounded_static_view(self):
        html=subject.render_all_cases_page()
        self.assertNotIn("<script",html)
        self.assertNotIn("<form",html)
        self.assertNotIn('<iframe',html)
        self.assertNotIn('src="http',html)
        self.assertEqual(html.count("<!doctype html>"),1)

    def test_original_cli_all_includes_integrated_decisions(self):
        output=StringIO()
        with redirect_stdout(output):
            self.assertEqual(subject.main(["--case","all"]),0)
        self.assertIn("기술이 바뀌면 예전 검증을 어떻게 다룰까요?",
                      output.getvalue())
        self.assertIn("가상도서관에서 검토 중인 개정 후보",
                      output.getvalue())

    def test_no_false_release_when_source_graph_drifted(self):
        from ucie_miner import ucie_v2_revision_impact_v01 as b3
        with patch.dict(b3.PINS, {"doc:git/git":"b"*64}):
            with self.assertRaises(b3.RevisionImpactError):
                subject.render_all_cases_page()


class IntegratedB5InOriginalLocalPageTests(TestCase):
    def test_one_page_has_b1_b4_and_b5_same_mcp_case(self):
        html=subject.render_all_cases_page()
        self.assertEqual(html.count('class="case-panel"'),4)
        self.assertIn('id="revision-lifecycle"',html)
        self.assertIn('id="b5-first-use-evaluation"',html)
        self.assertIn("mcp-prompts",html)
        self.assertIn("검토용 인공 데이터",html)

    def test_all_cli_renders_b5_without_external_input(self):
        result=StringIO()
        with redirect_stdout(result):
            rc=subject.main(["--case","all"])
        self.assertEqual(rc,0)
        self.assertIn("실제 비교시험은 아직 수행하지 않았습니다",
                      result.getvalue())
        self.assertNotIn("<form",result.getvalue())
        self.assertNotIn("<script",result.getvalue())

    def test_forged_b5_release_cannot_render_local_page(self):
        from ucie_miner import ucie_v2_b5_first_use_local_evaluation_v01 as b5
        real=b5.build_b5_readonly_evaluation()
        real["customer_distribution_authorized"]=True
        real["content_sha256"]=b5._sha({k:v for k,v in real.items()
                                        if k!="content_sha256"})
        with patch.object(b5,"build_b5_readonly_evaluation",return_value=real):
            with self.assertRaises(b5.B5WalkthroughError):
                subject.render_all_cases_page()

    def test_original_single_case_cli_still_works(self):
        result=StringIO()
        with redirect_stdout(result):
            code=subject.main(["--case","mcp-prompts"])
        self.assertEqual(code,0)
        self.assertIn("UCIE V2 첫 사용자 미리보기",result.getvalue())


class VersionShelfInExistingPreviewTests(TestCase):
    def test_all_page_renders_real_version_assets_and_limits(self):
        html = subject.render_all_cases_page()
        self.assertIn('id="version-asset-shelf"', html)
        for kind in ("ENGINE", "SKILLBOOK", "NEGATIVE_LESSON"):
            self.assertEqual(html.count('data-asset-kind="' + kind + '"'), 1)
        self.assertIn("16/16", html)
        self.assertIn("실제 런타임 호환성 검증 아님", html)
        self.assertIn("Git은 합성 전이 시험 이름", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)

    def test_forged_export_flag_rejected_by_renderer(self):
        from ucie_miner import ucie_v2_transfer_knowledge_evolution_v01 as evolution
        result = evolution.search_version_review_assets()
        result["assets"][0]["export_allowed"] = True
        with patch.object(evolution, "search_version_review_assets", return_value=result):
            with self.assertRaises(subject.PreviewError):
                subject._render_version_asset_shelf()


class IntegratedAssetImpactPreviewTests(TestCase):
    def test_integrated_review_visible_without_changing_original_panels(self):
        html = subject.render_all_cases_page()
        self.assertIn('id="integrated-asset-impact"', html)
        self.assertEqual(html.count('class="integrated-impact-case"'), 4)
        self.assertEqual(html.count('class="impact-case"'), 3)
        self.assertIn("연결된 자산 11개", html)
        self.assertIn("변경 가정 실험", html)
        self.assertIn("재검토 자산 5개", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)


class ProductOverviewNavigationTests(TestCase):
    def test_overview_precedes_cases_and_links_to_existing_sections(self):
        html = subject.render_all_cases_page()
        self.assertLess(html.index('id="product-review-overview"'),
                        html.index('id="case-mcp-prompts"'))
        for name in ("case-mcp-prompts", "version-asset-shelf", "integrated-asset-impact",
                     "b5-first-use-evaluation", "owner-acceptance"):
            self.assertIn('href="#' + name + '"', html)
            self.assertEqual(html.count('id="' + name + '"'), 1)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)


class CompileTransportAssetPreviewTests(TestCase):
    def test_compile_transport_review_asset_has_no_execution_form(self):
        html = subject.render_all_cases_page()
        self.assertEqual(html.count('id="compile-transport-asset"'), 1)
        self.assertIn("TRANSPORT_OR_RECEIPT_UNVERIFIED", html)
        self.assertIn("고객 배포 미승인", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)


class StatusCaptureTransferPreviewTests(TestCase):
    def test_transfer_section_has_lineage_and_no_execution(self):
        html = subject.render_all_cases_page()
        self.assertEqual(html.count('id="status-capture-transfer-asset"'), 1)
        self.assertIn("STATUS_CAPTURE_UNVERIFIED", html)
        self.assertIn("실제 저장소 인증 및 고객 배포 미승인", html)
        self.assertNotIn("<form", html)
        self.assertNotIn("<script", html)


class MCPSessionTransferPreviewTests(TestCase):
    def test_mcp_session_transfer_preserves_parent_and_limits(self):
        from ucie_miner import ucie_v2_b4_falsification_revision_batch_v01 as b
        asset = b.build_mcp_session_transfer_asset()
        self.assertEqual(asset["parent_git_asset_sha256"],
                         b.build_status_capture_transfer_asset()["content_sha256"])
        self.assertFalse(asset["sdk_executed"])
        self.assertFalse(asset["customer_release_authorized"])
        html = subject.render_all_cases_page()
        self.assertEqual(html.count('id="mcp-session-transfer-asset"'), 1)
        self.assertIn("SESSION_CONTROL_ONLY_REVIEW", html)
        self.assertIn("실제 SDK 실행 및 고객 배포 미승인", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)


class BeginnerReviewHierarchyTests(TestCase):
    def test_current_review_is_distinguished_from_historical_scope(self):
        html = subject.render_all_cases_page()
        self.assertLess(html.index('id="case-python-env"'),
                        html.index('id="technical-review"'))
        self.assertLess(html.index('id="integrated-asset-impact"'),
                        html.index('id="source-revision-study"'))
        self.assertIn("이전 5개 자산 기준의 역사적 개정 실험", html)
        self.assertIn("현재 연결된 11개 자산의 개정 영향", html)
        self.assertIn("B5 비교시험 검수자 전용 안내", html)
        self.assertNotIn("<details open", html)

    def test_three_fixed_examples_have_concrete_safe_next_steps(self):
        for case, token in (
            ("python-env", "사용한 Python이 같은지"),
            ("powershell-command", "Get-Command"),
            ("git-repository", "git rev-parse --show-toplevel"),
        ):
            html = subject.render_fixed_demo_page(case)
            self.assertEqual(html.count('data-safe-next-action="fixed"'), 1)
            self.assertIn(token, html)
            self.assertIn("실제 PC를 검사한 결과가 아니라", html)
            self.assertNotIn("<form", html)
            self.assertNotIn("<script", html)

    def test_navigation_is_plain_language_and_evidence_still_available(self):
        html = subject.render_all_cases_page()
        for label in ("Python 패키지를 찾지 못해요", "PowerShell 명령이 안 돼요",
                      "Git 저장소를 찾지 못해요", "도구 요청에서 오류가 나요"):
            self.assertIn(label, html)
        self.assertIn('href="#technical-review"', html)
        self.assertEqual(html.count("시험과 기술 근거 더 보기"), 4)
        self.assertIn("modelcontextprotocol/python-sdk/pull/3696", html)


class SeparateBeginnerStartTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = subject.render_beginner_start_page()

    def test_three_purposes_have_real_static_destinations(self):
        from html.parser import HTMLParser
        class LinkParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids, self.links = [], []
            def handle_starttag(self, tag, attrs):
                fields = dict(attrs)
                if "id" in fields:
                    self.ids.append(fields["id"])
                if tag == "a" and fields.get("href", "").startswith("#"):
                    self.links.append(fields["href"][1:])
        p = LinkParser()
        p.feed(self.html)
        self.assertEqual(len(p.ids), len(set(p.ids)))
        self.assertTrue(set(p.links) <= set(p.ids))
        for key in ("solve", "try", "learn"):
            self.assertIn(key, p.links)
        for case in subject.EXAMPLE_IDS:
            self.assertIn("case-" + case, p.links)

    def test_beginner_view_contains_no_facilitator_answers_or_fake_actions(self):
        for token in ("b5-current-three-arm-study", "technical-review",
                      "미리 정해진 실험 순서", "<script", "<form", "<iframe",
                      'href="/local/', 'src="http'):
            self.assertNotIn(token, self.html)
        self.assertIn("배포 불가", self.html)
        self.assertIn("실제 PC 자동 진단이나 자동 수정은 하지 않아요", self.html)
        self.assertIn("정상 통제 예제", self.html)

    def test_learning_uses_real_asset_identity_not_a_second_catalog(self):
        from ucie_miner.ucie_v2_transfer_knowledge_evolution_v01 import build_execution_asset_snapshot
        for row in build_execution_asset_snapshot()["assets"]:
            self.assertIn('data-learning-asset="' + row["asset_id"] + '"', self.html)
            self.assertIn(row["content_sha256"], self.html)
        self.assertIn("UCIE-CAPSULE-MCP-PROMPTS-GET-20261126-01", self.html)

    def test_same_case_proof_and_related_technology_navigation(self):
        from ucie_miner.ucie_v2_capsule_v01 import build_from_existing_ucie
        capsule = build_from_existing_ucie()
        with patch.object(subject, "build_fixed_demo",
                          wraps=subject.build_fixed_demo) as builds:
            html = subject.render_beginner_start_page()
        self.assertEqual([entry.args for entry in builds.call_args_list],
                         [(case,) for case in subject.EXAMPLE_IDS])
        self.assertEqual(html, self.html)
        for case in subject.EXAMPLE_IDS:
            part = html.split('id="case-' + case + '"', 1)[1].split(
                '<section class="journey-panel"', 1)[0]
            with self.subTest(case=case):
                self.assertRegex(part, 'data-case-evidence-sha256="[0-9a-f]{64}"')
                self.assertEqual(part.count('class="case-evidence"'), 1)
                self.assertIn('href="#try"', part)
                self.assertIn('href="#learn"', part)
                if case == "mcp-prompts":
                    self.assertIn(capsule.official_source_url, part)
                    self.assertIn(capsule.fixed_commit, part)
                    self.assertEqual(part.count('class="review-card"'), 2)
                    self.assertIn('data-proof-kind="historic-sdk"', part)
                else:
                    self.assertIn('data-proof-kind="synthetic-only"', part)
                    self.assertIn("정상 통제 예제", part)
                    self.assertNotIn(capsule.fixed_commit, part)
                    self.assertNotIn('data-proof-kind="historic-sdk"', part)
                self.assertEqual(html.count('href="#case-' + case + '"'), 3)
        self.assertIn("같은 오류나 검증을 의미하지 않아요", html)

    def test_beginner_rejects_forged_mcp_candidate_authority(self):
        original = subject.build_fixed_demo
        def forged(case):
            result = original(case)
            if case == "mcp-prompts":
                result["linked_review_rows"][0]["rights_approved"] = True
            return result
        with patch.object(subject, "build_fixed_demo", side_effect=forged):
            with self.assertRaises(subject.PreviewError):
                subject.render_beginner_start_page()

    def test_beginner_cli_and_no_effects(self):
        out = StringIO()
        with patch("urllib.request.urlopen", side_effect=AssertionError("network")), patch(
                "subprocess.run", side_effect=AssertionError("process")), redirect_stdout(out):
            self.assertEqual(subject.main(["--case", "beginner"]), 0)
        self.assertEqual(out.getvalue(), self.html)
