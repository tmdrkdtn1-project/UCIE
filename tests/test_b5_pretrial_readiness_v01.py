"""B5 readiness regression: synthetic-only, no participant observations."""
from __future__ import annotations

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b5_pretrial_readiness_v01 as audit


class B5PretrialReadinessTests(TestCase):
    def test_ready_contract_but_real_study_holds(self):
        out = audit.build_b5_pretrial_readiness()
        self.assertEqual(out["status"],
                         "INSTRUMENT_CONTRACT_REVIEWED_HUMAN_STUDY_HOLD")
        self.assertEqual(len(out["case_schedules"]), 2)
        self.assertEqual(out["human_observations"], 0)
        self.assertIsNone(out["metric_results"])
        self.assertEqual(len(out["receipt_sha256"]), 64)

    def test_six_orders_twice_per_case_without_real_observations(self):
        out = audit.build_b5_pretrial_readiness()
        for row in out["case_schedules"]:
            self.assertEqual(row["blocks_precommitted"], 12)
            self.assertEqual(row["distinct_arm_orders"], 6)
            self.assertEqual(row["repetitions_per_order"], 2)
            self.assertEqual(row["real_participants_observed"], 0)

    def test_no_baseline_or_release_authority(self):
        result = audit.build_b5_pretrial_readiness()
        for key in ("comparison_baseline_approved", "study_start_authorized",
                    "study_completed", "owner_edge_verified",
                    "independent_qa_verified", "rights_approved",
                    "release_authorized", "original_v04_modified",
                    "customer_data_accessed", "automatic_promotion"):
            self.assertIs(result[key], False, key)
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_db_writes"], 0)

    def test_missing_normal_tools_baseline_cannot_start(self):
        out = audit.build_b5_pretrial_readiness()
        self.assertIn("NORMAL_TOOL_EXACT_NAME_VERSION_UNSET", out["hold_codes"])
        self.assertFalse(out["study_start_authorized"])

    def test_b4_source_or_capsule_forgery_rejected(self):
        original = audit.build_cross_os_skillbook_review()
        fake = deepcopy(original)
        fake["skillbook_revision_candidates"][0]["capsule_id"] = "fake"
        with patch.object(audit, "build_cross_os_skillbook_review",
                          return_value=fake):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()

    def test_human_outcome_forgery_rejected(self):
        original = audit.build_b5_study_plan()
        fake = deepcopy(original)
        fake["actual_human_observations"] = 4
        with patch.object(audit, "build_b5_study_plan", return_value=fake), \
             patch.object(audit, "owner_preview_plan", return_value=fake):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()

    def test_wrong_arm_or_cohort_rejected(self):
        original = audit.build_b5_study_plan()
        for field in ("arms", "cohorts"):
            fake = deepcopy(original)
            fake[field] = fake[field][:-1]
            with self.subTest(field=field), \
                 patch.object(audit, "build_b5_study_plan", return_value=fake), \
                 patch.object(audit, "owner_preview_plan", return_value=fake):
                with self.assertRaises(audit.B5ReadinessError):
                    audit.build_b5_pretrial_readiness()

    def test_missing_or_reordered_arm_rejected(self):
        with patch.object(audit, "b5_arm_order",
                          return_value=tuple(audit.ARMS[:2])):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()
        with patch.object(audit, "b5_arm_order",
                          return_value=tuple(audit.ARMS)):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()

    def test_empty_score_cannot_become_fabricated_success(self):
        original = audit.score_b5_three_arm_study([])
        forged = deepcopy(original)
        forged["status"] = "EVALUATOR_SUPPLIED_UNATTESTED"
        with patch.object(audit, "score_b5_three_arm_study",
                          return_value=forged):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()

    def test_matched_review_fake_blocks_rejected(self):
        original = audit.score_b5_matched_review_v03([])
        forged = deepcopy(original)
        forged["matched_blocks"] = 1
        with patch.object(audit, "score_b5_matched_review_v03",
                          return_value=forged):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()

    def test_owner_preview_plan_divergence_rejected(self):
        fake = deepcopy(audit.build_b5_study_plan())
        fake["source"] = "unknown"
        with patch.object(audit, "owner_preview_plan", return_value=fake):
            with self.assertRaises(audit.B5ReadinessError):
                audit.build_b5_pretrial_readiness()
