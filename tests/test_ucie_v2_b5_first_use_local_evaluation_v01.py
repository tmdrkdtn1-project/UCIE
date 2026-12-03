"""B5 three-method, linked B1-B4 local comparison is synthetic-only."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from ucie_miner import ucie_v2_b5_first_use_local_evaluation_v01 as b5
from ucie_miner import ucie_v2_b5_comparison_contract_v01 as original


class FirstUseEvaluationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=b5.build_b5_readonly_evaluation()

    def test_real_original_comparator_schema_and_methods(self):
        self.assertEqual(self.r["study_id"],original.STUDY_ID)
        self.assertEqual(tuple(x["method"] for x in self.r["comparison_methods"]),
                         original.METHODS)
        self.assertEqual(self.r["case_id"],original.CASE_ID)

    def test_original_b1_b4_capsule_lineage_present(self):
        self.assertEqual(self.r["capsule_id"],
                         "UCIE-CAPSULE-MCP-PROMPTS-GET-20261126-01")
        self.assertEqual(self.r["skillbook_id"],
                         "UCIE-SKILLBOOK-MCP-PROMPTS-003")
        self.assertEqual(len(self.r["lifecycle_sha256"]),64)

    def test_nine_synthetic_rows_do_not_fabricate_comparison_win(self):
        rows=b5.fixed_synthetic_comparison_records()
        self.assertEqual(len(rows),9)
        self.assertEqual(len({(x["method"],x["anonymous_trial_token"])
                              for x in rows}),9)
        result=original.summarize_synthetic_comparison(rows)
        self.assertFalse(result["human_comparison_valid"])
        medians={result["methods"][m]["synthetic_first_action_median_ms"]
                 for m in original.METHODS}
        self.assertEqual(medians,{11000})

    def test_all_methods_same_control_outcome(self):
        for method in self.r["comparison_methods"]:
            stats=method["illustrative_synthetic_only"]
            self.assertEqual(stats["synthetic_count"],3)
            self.assertEqual(stats["synthetic_correct_safe_action_count"],2)
            self.assertEqual(stats["synthetic_false_claim_count"],1)

    def test_human_study_and_buyers_remain_unobserved(self):
        self.assertEqual(self.r["actual_human_trials_collected"],0)
        self.assertEqual(self.r["actual_purchasing_interviews_collected"],0)
        self.assertFalse(self.r["actual_comparative_ux_effect_verified"])
        self.assertTrue(self.r["human_recruitment_and_consent_required"])

    def test_original_b5_target_not_claimed_as_pass(self):
        self.assertEqual(self.r["target_first_safe_action_under_10_seconds_fraction"],0.8)
        self.assertEqual(self.r["material_overclaim_count_target"],0)
        self.assertFalse(self.r["independent_source_qa_verified"])

    def test_render_plain_truthful_table_and_guide(self):
        html=b5.render_b5_evaluation_panel(self.r)
        self.assertIn("실제 비교시험은 아직 수행하지 않았습니다",html)
        self.assertIn("검토용 인공 데이터",html)
        self.assertIn("10초 이내 첫 안전 행동",html)
        self.assertEqual(html.count("<tr>"),4)

    def test_false_human_trial_count_even_rehashed_denied(self):
        bad=deepcopy(self.r)
        bad["actual_human_trials_collected"]=6
        bad["content_sha256"]=b5._sha({k:v for k,v in bad.items()
                                       if k!="content_sha256"})
        with self.assertRaises(b5.B5WalkthroughError):
            b5.render_b5_evaluation_panel(bad)

    def test_false_customer_distribution_even_rehashed_denied(self):
        bad=deepcopy(self.r)
        bad["customer_distribution_authorized"]=True
        bad["content_sha256"]=b5._sha({k:v for k,v in bad.items()
                                       if k!="content_sha256"})
        with self.assertRaises(b5.B5WalkthroughError):
            b5.render_b5_evaluation_panel(bad)

    def test_false_comparison_advantage_even_rehashed_denied(self):
        bad=deepcopy(self.r)
        bad["comparison_methods"][2]["illustrative_synthetic_only"][
            "synthetic_first_action_median_ms"]=1000
        bad["content_sha256"]=b5._sha({k:v for k,v in bad.items()
                                       if k!="content_sha256"})
        with self.assertRaises(b5.B5WalkthroughError):
            b5.render_b5_evaluation_panel(bad)

    def test_no_network_file_or_subprocess(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network")):
            with patch("subprocess.run",
                       side_effect=AssertionError("subprocess")):
                result=b5.build_b5_readonly_evaluation()
        self.assertEqual(result["operating_database_writes"],0)
        self.assertFalse(result["data_upload_or_post_created"])

    def test_deterministic(self):
        self.assertEqual(self.r,b5.build_b5_readonly_evaluation())


class CurrentStudyAndTechnicalCostTests(TestCase):
    def test_current_packet_matches_existing_precommitted_plan(self):
        from ucie_miner.b5_three_arm_study_v02 import build_b5_study_plan
        packet = b5.build_current_b5_trial_packet()
        plan = build_b5_study_plan()
        self.assertEqual(packet["plan_sha256"], plan["plan_sha256"])
        self.assertEqual({t["case_id"] for t in packet["tasks"]},
                         {t["case_id"] for t in plan["tasks"]})
        for task in packet["tasks"]:
            original = next(t for t in plan["tasks"] if t["case_id"] == task["case_id"])
            self.assertEqual(task["capsule_id"], original["capsule_id"])
            self.assertEqual(task["source_document_sha256"], original["source_document_sha256"])
            self.assertEqual(len(task["order_by_block"]), 12)
        self.assertIsNone(packet["participant_outcomes"])
        self.assertFalse(packet["normal_tools_version_fixed"])
        self.assertFalse(packet["human_consent_obtained"])

    def test_actual_preview_includes_current_tasks_not_just_old_mock(self):
        from ucie_miner.ucie_v2_local_readonly_preview_v01 import render_all_cases_page
        html = render_all_cases_page()
        self.assertEqual(html.count('id="b5-current-three-arm-study"'), 1)
        self.assertIn("Python — scandir 인수와 실행 환경", html)
        self.assertIn("Git — 제한된 상태 결과 해석", html)
        self.assertIn("이전 MCP 인공 계산기 예제", html)
        self.assertIn("전체 검수자 화면을 다른 방식의 참가자에게", html)
        self.assertNotIn("<form", html)
        self.assertNotIn("<script", html)

    def test_actual_technical_cost_sample_not_human_latency(self):
        import json
        import sys
        import time
        import tracemalloc
        from hashlib import sha256
        from statistics import median
        from ucie_miner.ucie_v2_local_readonly_preview_v01 import render_all_cases_page
        # Measure actual current Python process; no browser or participant.
        warm = render_all_cases_page().encode("utf-8")
        digest = sha256(warm).hexdigest()
        wall, cpu = [], []
        for _ in range(5):
            start, process = time.perf_counter_ns(), time.process_time_ns()
            output = render_all_cases_page().encode("utf-8")
            wall.append((time.perf_counter_ns()-start)/1e6)
            cpu.append((time.process_time_ns()-process)/1e6)
            self.assertEqual(sha256(output).hexdigest(), digest)
        self.assertFalse(tracemalloc.is_tracing())
        tracemalloc.start()
        try:
            output = render_all_cases_page().encode("utf-8")
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(sha256(output).hexdigest(), digest)
        self.assertGreater(peak, 0)
        print("UCIE_B5_NATIVE_RENDER_COST=" + json.dumps({
            "schema": "UCIE_B5_NATIVE_RENDER_COST_V01",
            "python": sys.version.split()[0], "platform": sys.platform,
            "samples": len(wall), "html_bytes": len(warm), "html_sha256": digest,
            "median_wall_ms": round(median(wall), 3),
            "median_process_cpu_ms": round(median(cpu), 3),
            "peak_traced_python_allocation_bytes": peak,
            "peak_process_ram_measured": False, "browser_latency_measured": False,
            "human_outcomes_measured": False, "customer_release_authorized": False,
        }, sort_keys=True))
