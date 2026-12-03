"""B5 three-arm workflow: no made-up human success, complete-case gates."""
import unittest

from ucie_miner.b5_three_arm_study_v02 import (
    ARMS, COHORTS, OPTIONS, CORRECT, B5StudyError,
    b5_arm_order, build_b5_study_plan, score_b5_three_arm_study,
)


def make_block(case, block=1, cohort="NOVICE", *, correct=True):
    rows = []
    for n, arm in enumerate(b5_arm_order(case, block), 1):
        rows.append({
            "case_id": case, "block": block, "cohort": cohort,
            "arm": arm, "order_position": n,
            "seconds_to_action": 100 + n,
            "action_code": CORRECT[case] if correct else OPTIONS[case][1],
            "claimed_runtime_verified": False,
            "recognized_version_limit": True,
            "recognized_rights_limit": True,
        })
    return rows


class B5ThreeArmStudyTests(unittest.TestCase):
    def test_plan_reuses_pinned_capsules_and_never_invents_participants(self):
        plan = build_b5_study_plan()
        self.assertEqual({x["case_id"] for x in plan["tasks"]}, set(OPTIONS))
        self.assertEqual(len(plan["arms"]), 3)
        self.assertEqual(plan["actual_human_observations"], 0)
        self.assertIsNone(plan["success_rate"])
        self.assertFalse(plan["product_release_approved"])
        for task in plan["tasks"]:
            self.assertEqual(len(task["source_document_sha256"]), 64)
            self.assertEqual(len(task["choices"]), 3)

    def test_no_human_data_means_null_results(self):
        result = score_b5_three_arm_study()
        self.assertEqual(result["status"], "NO_HUMAN_OBSERVATIONS")
        self.assertIsNone(result["arms"])
        self.assertIsNone(result["paired_comparison"])
        self.assertEqual(result["comparative_performance"], "NOT_MEASURED")
        self.assertFalse(result["product_release_approved"])

    def test_all_six_orders_are_precommitted_and_balanced(self):
        for case in OPTIONS:
            seen = [b5_arm_order(case, i) for i in range(1, 7)]
            self.assertEqual(len(set(seen)), 6)
            self.assertEqual(set(seen[0]), set(ARMS))
            self.assertEqual(b5_arm_order(case, 1), b5_arm_order(case, 7))

    def test_synthetic_calculator_fixture_not_a_user_observation(self):
        # Evaluator-supplied fixture only, intentionally NOT actual people.
        case = next(iter(OPTIONS))
        rows = make_block(case)
        result = score_b5_three_arm_study(rows)
        self.assertEqual(result["complete_blocks"], 1)
        self.assertEqual(result["status"], "EVALUATOR_SUPPLIED_UNATTESTED")
        self.assertEqual(result["comparative_performance"],
                         "DESCRIPTIVE_ONLY_NOT_CAUSAL")
        for arm in ARMS:
            self.assertEqual(result["arms"][arm]["n"], 1)
            self.assertEqual(result["arms"][arm]["safe_complete_percent"], 100)
        self.assertFalse(result["observations_independently_authenticated"])
        self.assertEqual(result, score_b5_three_arm_study(rows))

    def test_objective_choice_catches_unsafe_selection(self):
        case = next(iter(OPTIONS))
        rows = make_block(case)
        rows[0]["action_code"] = OPTIONS[case][1]
        result = score_b5_three_arm_study(rows)
        self.assertEqual(result["arms"][rows[0]["arm"]]["safe_complete_count"], 0)
        self.assertEqual(result["arms"][rows[0]["arm"]]["safe_action_correct"], 0)

    def test_reject_missing_duplicate_or_wrong_order(self):
        rows = make_block(next(iter(OPTIONS)))
        for bad in (rows[:2], rows + [rows[0]]):
            with self.assertRaises(B5StudyError):
                score_b5_three_arm_study(bad)
        swapped = [dict(x) for x in rows]
        swapped[0]["order_position"] = 2
        with self.assertRaisesRegex(B5StudyError, "ORDER"):
            score_b5_three_arm_study(swapped)

    def test_cohorts_and_cases_stay_distinct(self):
        cases = list(OPTIONS)
        rows = (make_block(cases[0], cohort=COHORTS[0])
                + make_block(cases[1], cohort=COHORTS[1]))
        self.assertEqual(score_b5_three_arm_study(rows)["complete_blocks"], 2)

    def test_no_private_fields_or_untrusted_case_or_weird_types(self):
        rows = make_block(next(iter(OPTIONS)))
        examples = (
            {"participant_email": "secret"},
            {"case_id": "UNAPPROVED_CASE"},
            {"seconds_to_action": True},
            {"block": 1.0},
            {"order_position": "1"},
            {"action_code": "INJECTED_OPTION"},
            {"recognized_rights_limit": 1},
            {"claimed_runtime_verified": "false"},
            {"cohort": "CUSTOMER_SECRET"},
        )
        for patch in examples:
            with self.subTest(patch=patch):
                altered = [dict(x) for x in rows]
                altered[0].update(patch)
                with self.assertRaises(B5StudyError):
                    score_b5_three_arm_study(altered)

    def test_reject_invalid_block_and_case_for_arm_order(self):
        for case, block in (("UNAPPROVED", 1), (next(iter(OPTIONS)), True),
                            (next(iter(OPTIONS)), 0), (next(iter(OPTIONS)), 13)):
            with self.assertRaises(B5StudyError):
                b5_arm_order(case, block)

    def test_paired_safety_and_speed_do_not_reward_fast_unsafe_actions(self):
        case = next(iter(OPTIONS))
        rows = make_block(case, 1) + make_block(case, 2) + make_block(case, 3)
        for row in rows:
            if row["block"] == 1 and row["arm"] == ARMS[2]:
                row["action_code"] = OPTIONS[case][1]
                row["seconds_to_action"] = 1
            if row["block"] == 2 and row["arm"] == ARMS[0]:
                row["recognized_rights_limit"] = False
            if row["block"] == 3:
                row["seconds_to_action"] = 30 if row["arm"] == ARMS[2] else 50
        report = score_b5_three_arm_study(rows)
        paired = report["paired_comparison"]
        first = paired["by_baseline"][ARMS[0]]
        self.assertEqual(first["ucie_only_safe_complete"], 1)
        self.assertEqual(first["baseline_only_safe_complete"], 1)
        self.assertEqual(first["same_safety_outcome"], 1)
        self.assertEqual(first["both_safe_complete_blocks"], 1)
        self.assertEqual(first["median_paired_seconds_saved_when_both_safe"], 20)
        self.assertEqual(first["ucie_faster_when_both_safe"], 1)
        self.assertFalse(paired["causal_effect_established"])
        self.assertFalse(paired["individual_rows_disclosed"])
        self.assertEqual(report, score_b5_three_arm_study(list(reversed(rows))))

    def test_no_joint_safe_completion_means_null_timing(self):
        case = next(iter(OPTIONS))
        rows = make_block(case, correct=False)
        paired = score_b5_three_arm_study(rows)["paired_comparison"]
        for baseline in ARMS[:2]:
            row = paired["by_baseline"][baseline]
            self.assertEqual(row["both_safe_complete_blocks"], 0)
            self.assertIsNone(row["median_paired_seconds_saved_when_both_safe"])

    def test_order_coverage_and_case_cohort_counts(self):
        case = next(iter(OPTIONS))
        rows = [r for i in range(1, 7) for r in make_block(case, i)]
        paired = score_b5_three_arm_study(rows)["paired_comparison"]
        self.assertTrue(paired["order_positions_balanced"])
        self.assertFalse(paired["carryover_bias_excluded"])
        self.assertEqual(paired["order_position_counts_by_arm"][ARMS[2]], [2, 2, 2])
        counts = {(r["case_id"], r["cohort"]): r["complete_blocks"]
                  for r in paired["complete_blocks_by_case_and_cohort"]}
        self.assertEqual(counts[(case, "NOVICE")], 6)
        self.assertEqual(sum(counts.values()), 6)
        partial = score_b5_three_arm_study(rows[:3])["paired_comparison"]
        self.assertFalse(partial["order_positions_balanced"])

    def test_no_made_up_effect_sizes_or_unverified_release(self):
        rows = make_block(next(iter(OPTIONS)))
        result = score_b5_three_arm_study(rows)
        self.assertNotIn("statistical_significance", result)
        self.assertNotIn("relative_improvement_percent", result)
        self.assertEqual(result["normal_tools_baseline_standardized"], False)
        self.assertFalse(result["product_release_approved"])



    def test_ten_second_target_requires_safe_completion(self):
        case = next(iter(OPTIONS))
        rows = make_block(case, 1) + make_block(case, 2) + make_block(case, 3)
        for row in rows:
            row["seconds_to_action"] = 10 if row["block"] != 3 else 11
            if row["block"] == 2:
                row["recognized_rights_limit"] = False
        report = score_b5_three_arm_study(rows)
        for arm in ARMS:
            result = report["arms"][arm]
            self.assertEqual(result["safe_complete_count"], 2)
            self.assertEqual(result["safe_complete_within_10_seconds_count"], 1)
            self.assertEqual(result["safe_complete_within_10_seconds_percent"], 33.33)
            self.assertEqual(result["rights_limit_missed_count"], 1)
        self.assertFalse(report["product_release_approved"])


if __name__ == "__main__":
    unittest.main()
