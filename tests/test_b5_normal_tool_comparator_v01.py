"""B5 normal-tools comparator review: proposal-only negative contract tests."""
from __future__ import annotations

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b5_normal_tool_comparator_v01 as comparator


def proposals():
    gate = comparator.build_b5_pretrial_readiness()
    caps = {r["case_id"]: r["capsule_id"] for r in gate["case_schedules"]}
    return tuple({
        "case_id": case,
        "capsule_id": caps[case],
        "tool_name": "UCIE-Review-Example",
        "exact_version": "1.2.3",
        "task_operation": comparator.OPERATIONS[case],
        "input_class": "UCIE_OWNED_DISPOSABLE_FIXTURE_ONLY",
        "disclosure_class": "COUNT_ONLY",
        "same_task_rubric": True,
        "no_customer_or_private_data": True,
    } for case in sorted(comparator.OPERATIONS))


class B5NormalToolComparatorTests(TestCase):
    def test_empty_requires_actual_tool_selection(self):
        result = comparator.review_normal_tool_baseline_proposals()
        self.assertEqual(result["status"], "NORMAL_TOOLS_COMPARATOR_UNSET_HOLD")
        self.assertEqual(result["proposal_count"], 0)
        self.assertEqual(result["human_observations"], 0)

    def test_two_complete_proposals_are_still_unapproved(self):
        result = comparator.review_normal_tool_baseline_proposals(proposals())
        self.assertEqual(result["proposal_count"], 2)
        self.assertEqual(result["status"],
                         "TWO_COMPARATOR_PROPOSALS_STRUCTURAL_REVIEW_HOLD")
        self.assertFalse(result["comparator_selected_or_approved"])
        self.assertFalse(result["normal_tools_baseline_standardized"])
        self.assertFalse(result["participant_trials_authorized"])

    def test_no_side_effect_or_release_claims(self):
        result = comparator.review_normal_tool_baseline_proposals(proposals())
        for k in ("tool_execution", "independent_qa", "rights_security_clearance",
                  "export_allowed", "product_release_authorized",
                  "exact_binary_or_tool_origin_verified"):
            self.assertIs(result[k], False)
        self.assertEqual(result["files_read"], 0)
        self.assertEqual(result["files_written"], 0)
        self.assertEqual(result["network_requests"], 0)
        self.assertIsNone(result["performance_metrics"])

    def test_missing_extra_or_duplicate_case_rejected(self):
        rows = proposals()
        for value in ((rows[0],), rows + rows, [*rows],
                      (rows[0], rows[0])):
            with self.subTest(count=len(value)), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(value)

    def test_unknown_case_and_capsule_forgery_rejected(self):
        for key, value in (("case_id", "FAKE_CASE"),
                           ("capsule_id", "FAKE_CAPSULE")):
            rows = list(deepcopy(proposals()))
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_untrusted_url_path_and_command_like_tool_name_rejected(self):
        for name in ("https://evil.invalid", "../tool", "tool;rm -rf",
                     "A" * 90, "한글외부도구", "x\nmalicious"):
            rows = list(deepcopy(proposals()))
            rows[0]["tool_name"] = name
            with self.subTest(name=name), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_invalid_or_ambiguous_version_rejected(self):
        for ver in ("latest", "1.x", "v2", "", "3.15;echo SECRET",
                    "2.5/other", "3.15\n", "1" * 50):
            rows = list(deepcopy(proposals()))
            rows[1]["exact_version"] = ver
            with self.subTest(ver=ver), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_missing_required_safe_scopes_rejected(self):
        cases = [
            ("input_class", "CUSTOMER_REPOSITORY"),
            ("disclosure_class", "FULL_PRIVATE_PATH"),
            ("task_operation", "AUTO_FIX_CUSTOMER_CODE"),
            ("same_task_rubric", False),
            ("no_customer_or_private_data", False),
        ]
        for key, value in cases:
            rows = list(deepcopy(proposals()))
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_nonboolean_approval_guards_rejected(self):
        for key in ("same_task_rubric", "no_customer_or_private_data"):
            rows = list(deepcopy(proposals()))
            rows[0][key] = 1
            with self.subTest(key=key), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_additional_approval_or_identifying_fields_rejected(self):
        for key in ("owner_approved", "participant_name", "command", "url"):
            rows = list(deepcopy(proposals()))
            rows[0][key] = True
            with self.subTest(key=key), self.assertRaises(
                comparator.ComparatorProposalError
            ):
                comparator.review_normal_tool_baseline_proposals(tuple(rows))

    def test_wrong_b5_readiness_status_rejected(self):
        baseline = comparator.build_b5_pretrial_readiness()
        modified = deepcopy(baseline)
        modified["study_start_authorized"] = True
        with patch.object(comparator, "build_b5_pretrial_readiness",
                          return_value=modified):
            with self.assertRaises(comparator.ComparatorProposalError):
                comparator.review_normal_tool_baseline_proposals(proposals())

    def test_deterministic_order_and_hash(self):
        x = comparator.review_normal_tool_baseline_proposals(proposals())
        y = comparator.review_normal_tool_baseline_proposals(tuple(reversed(proposals())))
        self.assertEqual(x, y)
        self.assertEqual(len(x["receipt_sha256"]), 64)
