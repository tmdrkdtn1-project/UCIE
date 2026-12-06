"""UCIE-only actual B1-B3-B4 source-impact lifecycle in the B2 local page."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import ucie_v2_revision_lifecycle_workflow_v01 as s
from ucie_miner import ucie_v2_revision_impact_v01 as b3


class LifecycleProductTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = s.build_revision_lifecycle()

    def test_real_pinned_mcp_capsule_used(self):
        self.assertEqual(self.report["capsule_id"], b3.MCP_ASSET)
        self.assertEqual(self.report["skillbook_id"], b3.MCP_SKILLBOOK)
        self.assertEqual(self.report["fixed_source_commit"],
                         b3.PINS["repo:modelcontextprotocol/python-sdk"])

    def test_mcp_hypothesis_holds_only_mcp_assets(self):
        a = self.report["review_workflows"][0]
        changed = [r["asset_id"] for r in a["asset_review_states"]
                   if r["affected_by_hypothesis"]]
        self.assertEqual(set(changed), {b3.MCP_ASSET, b3.MCP_SKILLBOOK})
        self.assertEqual(len(a["proposed_test_files_not_executed"]), 3)
        self.assertNotIn(b3.PRINCIPLE, changed)

    def test_git_hypothesis_holds_git_and_principle_not_mcp(self):
        a = self.report["review_workflows"][1]
        changed = [r["asset_id"] for r in a["asset_review_states"]
                   if r["affected_by_hypothesis"]]
        self.assertEqual(set(changed), {b3.GIT_BOOK, b3.PRINCIPLE})
        self.assertEqual(len(a["proposed_test_files_not_executed"]), 2)

    def test_unchanged_pin_does_not_invent_new_retest(self):
        a = self.report["review_workflows"][2]
        self.assertEqual(a["status"], "UNCHANGED_PIN_NO_RETEST")
        self.assertEqual(a["proposed_test_files_not_executed"], [])
        self.assertFalse(any(r["affected_by_hypothesis"]
                             for r in a["asset_review_states"]))

    def test_two_original_review_packages_linked_not_approved(self):
        for row in self.report["review_workflows"]:
            self.assertEqual(len(row["bounded_library_review_packages"]), 2)
            for p in row["bounded_library_review_packages"]:
                self.assertFalse(p["export_allowed"])
                self.assertFalse(p["independent_sdk_compatibility_proven"])

    def test_changed_mcp_requires_review_of_derived_packages(self):
        a = self.report["review_workflows"][0]
        self.assertTrue(all(p["review_state"] ==
            "HOLD_REASSESS_SOURCE_CHANGE_HYPOTHESIS"
            for p in a["bounded_library_review_packages"]))

    def test_other_change_does_not_fake_mcp_sdk_retest(self):
        for a in self.report["review_workflows"][1:]:
            self.assertTrue(all(p["review_state"] ==
                "HOLD_DRAFT_INDEPENDENT_QA_REQUIRED"
                for p in a["bounded_library_review_packages"]))

    def test_default_view_is_truthful_and_complete(self):
        html=s.render_revision_lifecycle(self.report)
        self.assertIn("기술이 바뀌면 예전 검증을 어떻게 다룰까요?",html)
        self.assertEqual(html.count('class="lifecycle-step"'),3)
        self.assertIn("실제 변경 미조회",html)
        self.assertIn("자동 시험/규칙 승격 없음",html)

    def test_owner_checklist_is_plain_human_not_signoff(self):
        html=s.render_owner_acceptance_checklist()
        self.assertIn("아직 미인수",html)
        self.assertIn("실제 사람의 수행 시간",html)
        self.assertEqual(html.count("<li>"),5)

    def test_source_change_not_authenticated_or_executed(self):
        self.assertFalse(self.report["real_source_changes_observed"])
        self.assertFalse(self.report["source_revision_independently_authenticated"])
        self.assertFalse(self.report["tests_executed_by_this_workflow"])
        self.assertFalse(self.report["customer_distribution_authorized"])
        self.assertEqual(self.report["operating_database_writes"], 0)
        self.assertEqual(self.report["network_requests"], 0)

    def test_deterministic_and_no_test_effects(self):
        self.assertEqual(self.report, s.build_revision_lifecycle())

    def test_forged_qa_with_valid_rehash_denied(self):
        r=deepcopy(self.report)
        r["independent_qa_verified"]=True
        r["content_sha256"]=s._digest({
            k:v for k,v in r.items() if k!="content_sha256"})
        with self.assertRaises(s.RevisionLifecycleError):
            s.render_revision_lifecycle(r)

    def test_forged_asset_release_with_valid_rehash_denied(self):
        r=deepcopy(self.report)
        r["review_workflows"][0]["asset_review_states"][0][
            "customer_release_authorized"]=True
        r["content_sha256"]=s._digest({
            k:v for k,v in r.items() if k!="content_sha256"})
        with self.assertRaises(s.RevisionLifecycleError):
            s.render_revision_lifecycle(r)

    def test_injected_external_case_with_valid_rehash_denied(self):
        r=deepcopy(self.report)
        r["review_workflows"][0]["source_id"]="repo:outside/private"
        r["content_sha256"]=s._digest({
            k:v for k,v in r.items() if k!="content_sha256"})
        with self.assertRaises(s.RevisionLifecycleError):
            s.render_revision_lifecycle(r)

    def test_source_pin_drift_fails_closed(self):
        with patch.dict(b3.PINS, {"doc:git/git":"b"*64}):
            with self.assertRaises(b3.RevisionImpactError):
                s.build_revision_lifecycle()

    def test_no_new_network_or_external_execution(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network")):
            with patch("subprocess.run",
                       side_effect=AssertionError("subprocess")):
                r=s.build_revision_lifecycle()
        self.assertEqual(r["operating_database_writes"],0)

    def test_history_is_not_rewritten_as_current_sdk_pass(self):
        self.assertFalse(self.report["real_customer_environment_tested"])
        self.assertFalse(self.report["real_owner_edge_retested_for_this_revision"])
        self.assertFalse(self.report["rights_approved"])


class UnifiedProductReviewTests(TestCase):
    @staticmethod
    def _handoff(source="modelcontextprotocol/python-sdk", number=3696):
        from ucie_miner.public_discovery import SOURCE_SKILL
        return {
            "schema": "UCIE_PUBLIC_CANDIDATE_VERIFICATION_HANDOFF_V1",
            "status": "LINKED_UNVERIFIED_NO_GO", "source_revisions": 1,
            "linked_revisions": 1, "pending_source_revisions": 0,
            "auto_promoted": False, "production_approved": False,
            "deploy_allowed": False, "tasks": [{
                "source": source, "reference": "pr:" + str(number) + ":" + "a" * 40,
                "skill_id": SOURCE_SKILL[source], "pattern_code": "BOUNDED_VERSION_TEST",
                "evidence_sha256": "b" * 64, "candidate_id_sha256": "c" * 64,
                "status": "UNVERIFIED_CANDIDATE_ONLY", "approval": False,
                "blocking_reasons": ["VERIFICATION_NOT_PERFORMED"], "stage6_candidate": None,
            }],
        }

    @staticmethod
    def _feedback():
        from ucie_miner.ucie_v2_b5_first_use_local_evaluation_v01 import fixed_synthetic_comparison_records
        from ucie_miner.ucie_v2_original_library_assets_v01 import assemble_original_library_assets
        from ucie_miner.ucie_v2_library_revision_ledger_v01 import new_review_history, append_review_bundle
        from ucie_miner.ucie_v2_feedback_registry_v01 import empty_feedback_registry, append_feedback_evidence
        bundle = assemble_original_library_assets(fixed_synthetic_comparison_records(), ())
        history = append_review_bundle(new_review_history(), bundle)
        return history, append_feedback_evidence(history, empty_feedback_registry(history),
                                                 execute_synthetic=True)

    def test_no_input_means_unknown_not_success(self):
        report = s.build_product_review_summary()
        self.assertEqual(report["asset_count"], 11)
        self.assertEqual(report["capsule_id"], b3.MCP_ASSET)
        self.assertIsNone(report["collection_review_row_count"])
        self.assertIsNone(report["history_sha256"])
        self.assertEqual(report["b5_status"], "NO_HUMAN_OBSERVATIONS")
        self.assertEqual(report["review_test_proposals"], [])
        self.assertFalse(report["customer_release_authorized"])

    def test_collection_and_feedback_connected_without_promoting(self):
        history, registry = self._feedback()
        report = s.build_product_review_summary(
            handoff=self._handoff(), history=history, registry=registry)
        self.assertEqual(set(report["affected_assets"]), {b3.MCP_ASSET, b3.MCP_SKILLBOOK, "UCIE-B4-EXECUTION-BOUNDARY-MCP-SESSION"})
        self.assertEqual(len(report["feedback_rows"]), 2)
        self.assertTrue(all(r["source_review_required"] for r in report["feedback_rows"]))
        self.assertTrue(report["negative_lesson"])
        files = [r["test_file"] for r in report["review_test_proposals"]]
        self.assertEqual(files, sorted(set(files)))
        self.assertIn("test_ucie_v2_capsule_v01.py", files)
        self.assertFalse(report["tests_executed"])
        self.assertFalse(report["actual_source_change_authenticated"])

    def test_separate_version_shelf_does_not_hold_mcp_feedback(self):
        history, registry = self._feedback()
        report = s.build_product_review_summary(
            handoff=self._handoff("PowerShell/PowerShell", 28087),
            history=history, registry=registry)
        self.assertEqual(len(report["affected_assets"]), 3)
        self.assertFalse(any(r["source_review_required"] for r in report["feedback_rows"]))
        self.assertNotIn(b3.MCP_ASSET, report["affected_assets"])

    def test_history_and_registry_must_match_and_remain_unmodified(self):
        history, registry = self._feedback()
        before = deepcopy((history, registry))
        report = s.build_product_review_summary(history=history, registry=registry)
        self.assertEqual((history, registry), before)
        self.assertEqual(report, s.build_product_review_summary(history=history, registry=registry))
        self.assertEqual(report["content_sha256"], s._digest({
            k:v for k,v in report.items() if k != "content_sha256"}))
        with self.assertRaises(s.RevisionLifecycleError):
            s.build_product_review_summary(registry=registry)
        bad = deepcopy(registry)
        bad["head_hash"] = "f" * 64
        with self.assertRaises(ValueError):
            s.build_product_review_summary(history=history, registry=bad)

    def test_unlinked_collection_cannot_be_presented_as_reviewed(self):
        batch = self._handoff()
        batch["status"] = "SOURCE_REVISIONS_PENDING_NO_GO"
        report = s.build_product_review_summary(handoff=batch)
        self.assertEqual(report["collection_status"], "HOLD_SOURCE_LINKAGE_INCOMPLETE")
        self.assertEqual(report["review_test_proposals"], [])

    def test_default_view_does_not_dispatch_network_or_tests(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("network")), patch(
                "subprocess.run", side_effect=AssertionError("subprocess")):
            html = s.render_product_review_overview()
        self.assertIn("실사용 비교 미측정", html)
        self.assertIn("불러오지 않았습니다", html)


    def test_conflicting_mcp_revisions_keep_feedback_on_hold(self):
        history, registry = self._feedback()
        batch = self._handoff()
        other = deepcopy(batch["tasks"][0])
        other["reference"] = "pr:3696:" + "e" * 40
        other["candidate_id_sha256"] = "d" * 64
        batch["tasks"].append(other)
        batch["linked_revisions"] = batch["source_revisions"] = 2
        report = s.build_product_review_summary(
            handoff=batch, history=history, registry=registry, limit=1)
        self.assertEqual(set(report["unresolved_parent_asset_ids"]),
                         {b3.MCP_ASSET, b3.MCP_SKILLBOOK, "UCIE-B4-EXECUTION-BOUNDARY-MCP-SESSION"})
        self.assertTrue(all(r["source_review_required"] for r in report["feedback_rows"]))

    def test_actual_sqlite_source_to_product_html_without_mocked_reader(self):
        from contextlib import closing
        from datetime import datetime, timezone
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import sqlite3
        from ucie_miner import public_candidate_staging as stage
        from ucie_miner import public_candidate_learning as learning
        from ucie_miner.public_discovery import SOURCE_SKILL
        from ucie_miner.ucie_v2_local_readonly_preview_v01 import render_all_cases_page
        with TemporaryDirectory(prefix="UCIE_PRODUCT_SQLITE_FIXTURE_") as tmp:
            root = Path(tmp) / "UCIE"
            runtime = root / "runtime"
            runtime.mkdir(parents=True)
            db = runtime / stage.DB_NAME
            # Real Stage10 schema and synthetic metadata, not a live collection.
            with closing(sqlite3.connect(db)) as conn:
                stage._initialize(conn, new=True)
                source = "PowerShell/PowerShell"
                conn.execute("INSERT INTO public_candidate_stage VALUES (?,?,?,?,?,?,?,?,?)",
                             (source, 28087, "d" * 40, "a" * 64, SOURCE_SKILL[source],
                              '["API_CONTRACT"]', '["release"]',
                              datetime.now(timezone.utc).isoformat(),
                              "UNVERIFIED_CANDIDATE_ONLY"))
                conn.commit()
            before = db.read_bytes()
            missing = s.build_product_review_from_library(root)
            self.assertEqual(missing["collection_status"], "HOLD_SOURCE_LINKAGE_INCOMPLETE")
            self.assertFalse((runtime / learning.REVIEW_FILE).exists())
            learning.update_unverified_review_queue(root, allow_write=True)
            snapshots = {p.name: p.read_bytes() for p in runtime.iterdir() if p.is_file()}
            result = s.build_product_review_from_library(root)
            self.assertEqual(result["collection_total_matches"], 1)
            self.assertEqual(len(result["affected_assets"]), 3)
            self.assertEqual(len(result["review_test_proposals"]), 1)
            html = render_all_cases_page(collection_root=root)
            self.assertIn("기존 공개 수집 원장 읽기 전용 조회", html)
            self.assertIn("https://github.com/PowerShell/PowerShell/pull/28087", html)
            self.assertIn("개정 검토 자산 3개", html)
            self.assertIn("재시험 제안 (미실행)", html)
            self.assertEqual(db.read_bytes(), before)
            self.assertEqual({p.name: p.read_bytes() for p in runtime.iterdir() if p.is_file()},
                             snapshots)
            self.assertFalse(result["customer_release_authorized"])

    def test_missing_ledger_view_never_claims_zero_observations(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "UCIE"
            (root / "runtime").mkdir(parents=True)
            html = s.render_product_review_overview(collection_root=root)
            self.assertIn("수집 원장 연결 미완료", html)
            self.assertNotIn("미검증 후보 총 0건", html)
            self.assertEqual(list((root / "runtime").iterdir()), [])
