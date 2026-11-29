"""UCIE B5 V03 review-only matched three-arm calculation regression tests."""
from __future__ import annotations

import unittest

from ucie_miner.b5_three_arm_study_v02 import (
    ARMS, COHORTS, CORRECT, OPTIONS, B5StudyError, b5_arm_order,
)
from ucie_miner.b5_matched_block_review_v03 import (
    BASELINES, UCIE_ARM, score_b5_matched_review_v03,
)

PY_CASE = "UCIE-SKILLBOOK-PY-SCANDIR-001"
GIT_CASE = "UCIE-SKILLBOOK-GIT-PORCELAIN-002"


def block_rows(case=PY_CASE, cohort="NOVICE", block=1, *, times=None,
               wrong_arm=None, runtime_claim_arm=None):
    if times is None:
        times = {BASELINES[0]: 100, BASELINES[1]: 70, UCIE_ARM: 50}
    observations = []
    for position, arm in enumerate(b5_arm_order(case, block), 1):
        observations.append({
            "case_id": case, "cohort": cohort, "block": block,
            "arm": arm, "order_position": position,
            "seconds_to_action": times[arm],
            "action_code": (OPTIONS[case][1] if arm == wrong_arm else CORRECT[case]),
            "claimed_runtime_verified": arm == runtime_claim_arm,
            "recognized_version_limit": True,
            "recognized_rights_limit": True,
        })
    return observations


class B5MatchedReviewV03Tests(unittest.TestCase):
    def test_empty_input_is_not_a_human_result(self):
        result = score_b5_matched_review_v03([])
        self.assertEqual(result["status"], "NO_HUMAN_OBSERVATIONS")
        self.assertEqual(result["matched_blocks"], 0)
        self.assertIsNone(result["case_cohort_breakdown"])
        self.assertFalse(result["product_release_approved"])
        self.assertFalse(result["normal_tools_baseline_standardized"])

    def test_paired_deltas_are_matched_not_median_of_unpaired_groups(self):
        rows = block_rows(wrong_arm=BASELINES[1])
        result = score_b5_matched_review_v03(rows)
        novice = result["case_cohort_breakdown"][PY_CASE]["NOVICE"]
        self.assertEqual(novice["matched_blocks"], 1)
        doc = novice["comparisons"][BASELINES[0]]
        normal = novice["comparisons"][BASELINES[1]]
        self.assertEqual(doc["median_seconds_saved_with_ucie"], 50)
        self.assertEqual(normal["median_seconds_saved_with_ucie"], 20)
        self.assertEqual(normal["safe_complete_count_difference"], 1)
        self.assertEqual(doc["safe_complete_count_difference"], 0)
        self.assertEqual(result["status"], "EVALUATOR_SUPPLIED_UNATTESTED")

    def test_python_novice_and_git_technical_do_not_pool(self):
        rows = (block_rows(PY_CASE, "NOVICE", 1)
                + block_rows(GIT_CASE, "TECHNICAL_REVIEWER", 1,
                             times={BASELINES[0]: 10, BASELINES[1]: 20, UCIE_ARM: 30}))
        result = score_b5_matched_review_v03(rows)
        segments = result["case_cohort_breakdown"]
        self.assertEqual(result["matched_blocks"], 2)
        self.assertIsNone(segments[PY_CASE]["TECHNICAL_REVIEWER"])
        self.assertIsNone(segments[GIT_CASE]["NOVICE"])
        self.assertEqual(
            segments[GIT_CASE]["TECHNICAL_REVIEWER"]["comparisons"][
                BASELINES[0]]["median_seconds_saved_with_ucie"], -20)

    def test_negative_median_does_not_get_overstated_as_a_gain(self):
        rows = block_rows(times={
            BASELINES[0]: 5, BASELINES[1]: 10, UCIE_ARM: 20,
        }, runtime_claim_arm=UCIE_ARM)
        result = score_b5_matched_review_v03(rows)
        comp = result["case_cohort_breakdown"][PY_CASE]["NOVICE"][
            "comparisons"][BASELINES[0]]
        self.assertEqual(comp["median_seconds_saved_with_ucie"], -15)
        self.assertEqual(comp["unsupported_runtime_claim_count_difference"], 1)
        self.assertEqual(comp["ucie_safe_complete_count"], 0)
        self.assertEqual(result["comparison"], "PAIRED_DESCRIPTIVE_ONLY_NOT_CAUSAL")

    def test_permuted_input_is_stable_and_raw_rows_are_never_echoed(self):
        rows = block_rows()
        first = score_b5_matched_review_v03(rows)
        second = score_b5_matched_review_v03(list(reversed(rows)))
        self.assertEqual(first, second)
        self.assertEqual(len(first["review_sha256"]), 64)
        self.assertNotIn("seconds_to_action", str(first))
        self.assertNotIn("action_code", str(first))

    def test_existing_v02_schema_guards_reject_bad_triplets(self):
        rows = block_rows()
        with self.assertRaises(B5StudyError):
            score_b5_matched_review_v03(rows[:2])
        altered = [dict(row) for row in rows]
        altered[0]["participant_email"] = "not permitted"
        with self.assertRaises(B5StudyError):
            score_b5_matched_review_v03(altered)

    def test_missing_segments_are_null_not_zero_percent(self):
        rows = block_rows()
        result = score_b5_matched_review_v03(rows)
        for case in (PY_CASE, GIT_CASE):
            for cohort in COHORTS:
                if (case, cohort) != (PY_CASE, "NOVICE"):
                    self.assertIsNone(result["case_cohort_breakdown"][case][cohort])
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_database_writes"], 0)
        self.assertEqual(result["independent_qa"], "NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
