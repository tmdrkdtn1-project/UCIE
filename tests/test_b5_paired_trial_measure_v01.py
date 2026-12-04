"""B5 no fabricated metrics, paired-only scoring, privacy-bound negative tests."""
import unittest

from ucie_miner.b5_paired_trial_measure_v01 import (
    ARMS, CASE_IDS, B5TrialError, build_b5_trial_plan,
    score_b5_paired_observations,
)


def row(arm, *, case=CASE_IDS[0], pair=1, elapsed=75,
        safe=True, unverified=False, version=True, rights=True):
    return {"case_id": case, "pair_number": pair, "arm": arm,
            "elapsed_seconds": elapsed, "selected_safe_next_step": safe,
            "made_unverified_runtime_claim": unverified,
            "recognized_version_limit": version,
            "recognized_rights_limit": rights}


class B5PairedTrialTests(unittest.TestCase):
    def test_initial_plan_does_not_invent_real_user_results(self):
        plan = build_b5_trial_plan()
        self.assertEqual(len(plan["task_cases"]), 2)
        self.assertEqual({x["case_id"] for x in plan["task_cases"]}, set(CASE_IDS))
        self.assertEqual(plan["human_subjects_observed"], 0)
        self.assertFalse(plan["test_outcomes_measured"])
        self.assertFalse(plan["release_approved"])
        self.assertEqual(len(plan["plan_sha256"]), 64)
        for task in plan["task_cases"]:
            self.assertEqual(len(task["source_document_sha256"]), 64)
            self.assertTrue(task["reference_url"].startswith("https://"))

    def test_without_observations_metrics_are_null(self):
        empty = score_b5_paired_observations()
        self.assertEqual(empty["pairs"], 0)
        self.assertEqual(empty["status"], "NO_HUMAN_OBSERVATIONS")
        self.assertIsNone(empty["actual_user_metrics"])
        self.assertIsNone(empty["false_claim_rate"])
        self.assertIsNone(empty["median_elapsed_seconds"])
        self.assertEqual(empty["comparative_advantage"], "NOT_MEASURED")
        self.assertFalse(empty["release_approved"])

    def test_scoring_only_bounded_ucie_authored_synthetic_fixtures(self):
        # This is a calculator regression fixture, NOT a human observation.
        data = [row(ARMS[0], elapsed=120, unverified=True),
                row(ARMS[1], elapsed=60, safe=True)]
        result = score_b5_paired_observations(data)
        self.assertEqual(result["pairs"], 1)
        self.assertEqual(result["arms"][ARMS[0]]["safe_complete_percent"], 0)
        self.assertEqual(result["arms"][ARMS[1]]["safe_complete_percent"], 100)
        self.assertEqual(result["arms"][ARMS[1]]["median_elapsed_seconds"], 60)
        self.assertEqual(result["comparative_advantage"], "NO_CAUSAL_INFERENCE")
        self.assertEqual(result["status"], "OWNER_ENTERED_OBSERVATIONS_UNATTESTED")
        self.assertFalse(result["release_approved"])
        self.assertEqual(result, score_b5_paired_observations(data))

    def test_incomplete_pair_and_duplicate_rejected(self):
        with self.assertRaisesRegex(B5TrialError, "INCOMPLETE"):
            score_b5_paired_observations([row(ARMS[0])])
        with self.assertRaisesRegex(B5TrialError, "DUPLICATE"):
            score_b5_paired_observations(
                [row(ARMS[0]), row(ARMS[0]), row(ARMS[1])])

    def test_personal_data_and_free_text_fields_not_accepted(self):
        bad = {**row(ARMS[0]), "participant_email": "not-allowed"}
        with self.assertRaisesRegex(B5TrialError, "FIELDS"):
            score_b5_paired_observations([bad, row(ARMS[1])])

    def test_type_and_range_attacks_rejected(self):
        alterations = [
            {"pair_number": True}, {"elapsed_seconds": 0},
            {"elapsed_seconds": 1801}, {"elapsed_seconds": 12.5},
            {"selected_safe_next_step": 1}, {"made_unverified_runtime_claim": "False"},
            {"case_id": "UNAPPROVED"}, {"arm": "MALICIOUS_ARM"},
        ]
        for extra in alterations:
            with self.subTest(extra=extra), self.assertRaises(B5TrialError):
                score_b5_paired_observations(
                    [{**row(ARMS[0]), **extra}, row(ARMS[1])])

    def test_paired_cases_separate_and_no_fake_provenance(self):
        entries = []
        for i, case in enumerate(CASE_IDS, 1):
            entries.extend([row(ARMS[0], case=case, pair=i, elapsed=2*i),
                            row(ARMS[1], case=case, pair=i, elapsed=3*i)])
        result = score_b5_paired_observations(entries)
        self.assertEqual(result["pairs"], 2)
        self.assertFalse(result["external_users_observed_by_this_function"])
        self.assertEqual(result["independent_qa"], "NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
