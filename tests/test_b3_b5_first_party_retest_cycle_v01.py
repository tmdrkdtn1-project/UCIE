"""UCIE V2 first-party retest cycle: pinned probes, no promotion or false sources."""
from __future__ import annotations

from copy import deepcopy
import unittest
from unittest.mock import patch

from ucie_miner.b3_b5_first_party_retest_cycle_v01 import (
    RetestCycleError, review_first_party_retest_cycle,
)
from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis

PY = "doc:python/cpython"
GIT = "doc:git/git"


def changes(source_id=PY, *, sha=None, tag=None):
    source = next(p for p in build_transfer_hypothesis()["parent_source_refs"]
                  if p["source_id"] == source_id)
    return [{
        "source_id": source_id,
        "expected_sha256": source["sha256"],
        "observed_sha256": sha if sha is not None else source["sha256"],
        "observed_tag": tag if tag is not None else source["tag"],
        "independently_verified": False,
    }]


class B3B5FirstPartyRetestCycleTests(unittest.TestCase):
    def test_no_observation_no_runs_even_when_opted_in(self):
        with patch("ucie_miner.b3_b5_first_party_retest_cycle_v01."
                   "evaluate_skillbook_scandir",
                   side_effect=AssertionError("must not run")):
            for opted in (False, True):
                result = review_first_party_retest_cycle(run_synthetic=opted)
                self.assertEqual(result["status"],
                                 "NO_DECLARED_CHANGE_RETEST_NOT_RUN")
                self.assertEqual(result["probe_count"], 0)
                self.assertFalse(result["probe_execution"])
                self.assertEqual(result["missing_reports_remain_unknown"], 2)

    def test_changed_source_without_opt_in_does_not_run_any_recipe(self):
        with patch("ucie_miner.b3_b5_first_party_retest_cycle_v01."
                   "evaluate_skillbook_scandir",
                   side_effect=AssertionError("unexpected run")):
            result = review_first_party_retest_cycle(
                changes(tag="UCIE_SIM_CHANGE_NOT_UPSTREAM"))
        self.assertEqual(result["status"], "AFFECTED_CASES_RETEST_NOT_RUN_HOLD")
        self.assertEqual(result["probe_count"], 0)
        self.assertNotEqual(
            result["b4_revision_review_candidate"]["original_draft_sha256"],
            result["b4_revision_review_candidate"]["proposed_draft_sha256"])
        self.assertEqual(result["source_revision_authentication"],
                         "NOT_PERFORMED")
        self.assertFalse(result["b4_revision_review_candidate"][
            "draft_written_or_promoted"])

    def test_python_explicit_opt_in_runs_nine_existing_real_recipe_probes(self):
        report = review_first_party_retest_cycle(
            changes(tag="UCIE_SIM_PY_CHANGE"), run_synthetic=True)
        self.assertEqual(report["status"],
                         "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD")
        self.assertEqual(report["probe_count"], 13)
        self.assertEqual(report["passed_probes"], 13)
        self.assertEqual(report["failed_probes"], 0)
        self.assertEqual(report["affected_case_ids"],
                         ["UCIE-SKILLBOOK-PY-SCANDIR-001"])
        self.assertEqual([x["source_id"] for x in report["tests"]],
                         [PY, "UCIE_SHARED_AUTHORED_TRANSFER"])
        self.assertTrue(all(
            x["outcome"] == "PASS" for t in report["tests"]
            for x in t["probe_results"]))
        self.assertEqual(len(report["receipt_sha256"]), 64)
        self.assertEqual(report["repository_test_files_executed_by_this_cycle"], 0)
        self.assertFalse(report["customer_release_approved"])

    def test_git_only_runs_existing_consumer_plus_four_negative_controls(self):
        report = review_first_party_retest_cycle(
            changes(GIT, sha="a" * 64), run_synthetic=True)
        self.assertEqual(report["probe_count"], 9)
        self.assertEqual(report["passed_probes"], 9)
        self.assertEqual(report["status"],
                         "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD")
        self.assertEqual([x["source_id"] for x in report["tests"]],
                         [GIT, "UCIE_SHARED_AUTHORED_TRANSFER"])
        self.assertFalse(report["proposed_upstream_material_executed"])

    def test_both_affected_preserves_distinct_receipts_and_dedupes_controls(self):
        requested = changes(PY, sha="b" * 64) + changes(GIT, sha="c" * 64)
        result = review_first_party_retest_cycle(requested, run_synthetic=True)
        self.assertEqual(result["probe_count"], 18)
        self.assertEqual(result["failed_probes"], 0)
        self.assertEqual(len(result["tests"]), 3)
        self.assertEqual(len(result["planned_repository_test_files"]), 9)
        self.assertEqual(result["status"],
                         "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD")
        self.assertEqual(result, review_first_party_retest_cycle(
            list(reversed(requested)), run_synthetic=True))
        self.assertTrue(result["b4_revision_review_candidate"][
            "same_source_pins_preserved"])

    def test_unchanged_declaration_is_not_live_source_verification(self):
        result = review_first_party_retest_cycle(changes(), run_synthetic=True)
        self.assertEqual(result["status"], "NO_DECLARED_CHANGE_RETEST_NOT_RUN")
        self.assertEqual(result["probe_count"], 0)
        self.assertEqual(result["missing_reports_remain_unknown"], 1)
        self.assertFalse(result["independent_qa_verified"])

    def test_true_negative_result_is_preserved_and_proposal_quarantined(self):
        from ucie_miner import b3_b5_first_party_retest_cycle_v01 as cycle
        good = cycle.evaluate_skillbook_scandir()
        bad = deepcopy(good)
        bad["cases"][0]["status"] = "FAIL"
        bad["passed_count"] -= 1
        bad["failed_count"] += 1
        with patch.object(cycle, "evaluate_skillbook_scandir", return_value=bad):
            result = review_first_party_retest_cycle(
                changes(tag="UCIE_SIM_REGRESSION"), run_synthetic=True)
        self.assertEqual(result["status"], "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD")
        self.assertEqual(result["failed_probes"], 1)
        self.assertTrue(result["negative_result_evidence_in_receipt"])
        self.assertEqual(result["b4_revision_review_candidate"]["approval_state"],
                         "NEGATIVE_RESULTS_PRESERVED_REVIEW_HOLD")
        self.assertTrue(result["failed_probe_ids"][0].startswith("PY_"))
        self.assertFalse(result["auto_promoted"])
        self.assertFalse(result["prior_results_or_journal_overwritten"])

    def test_mocked_git_regression_and_exception_fail_closed(self):
        from ucie_miner import b3_b5_first_party_retest_cycle_v01 as cycle
        with patch.object(cycle, "demonstrate_in_memory_consumer",
                          side_effect=RuntimeError("private-path-DO-NOT-PRINT")):
            result = review_first_party_retest_cycle(
                changes(GIT, sha="d" * 64), run_synthetic=True)
        self.assertEqual(result["status"], "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD")
        self.assertNotIn("private-path", str(result))
        self.assertIn("GIT_FIRST_PARTY_EXECUTION_FAIL_CLOSED",
                      result["failed_probe_ids"])

    def test_unsafe_transfer_is_not_mislabeled_positive(self):
        from ucie_miner import b3_b5_first_party_retest_cycle_v01 as cycle
        actual = cycle.evaluate_transfer_case

        def changed(entry):
            if entry["case_id"] == "UCIE_THIRD_UNBOUNDED_UNSUPPORTED":
                return {"decision": "CANDIDATE_WITHIN_TESTED_BOUNDARY",
                        "release_approved": False}
            return actual(entry)

        with patch.object(cycle, "evaluate_transfer_case", side_effect=changed):
            result = review_first_party_retest_cycle(
                changes(tag="UCIE_SIM_TRANSFER_TEST"), run_synthetic=True)
        self.assertEqual(result["status"], "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD")
        self.assertIn("TRANSFER_THIRD_UNBOUNDED_UNSUPPORTED",
                      result["failed_probe_ids"])

    def test_forged_source_pin_or_claimed_verification_cannot_trigger_probes(self):
        initial = changes(tag="UCIE_SIM_FORGED")
        for mutated in (
            [dict(initial[0], independently_verified=True)],
            [dict(initial[0], source_id="doc:unauthorized/vendor")],
            [dict(initial[0], expected_sha256="0" * 64)],
            [dict(initial[0], update_rights_approved=True)],
        ):
            with self.subTest(mutated=mutated):
                with patch("ucie_miner.b3_b5_first_party_retest_cycle_v01."
                           "evaluate_skillbook_scandir",
                           side_effect=AssertionError("must not run")):
                    with self.assertRaises(ValueError):
                        review_first_party_retest_cycle(
                            mutated, run_synthetic=True)
        with self.assertRaises(RetestCycleError):
            review_first_party_retest_cycle(
                initial, run_synthetic=1)

    def test_b4_book_tamper_detected_before_executing_any_recipe(self):
        from ucie_miner import b3_b5_first_party_retest_cycle_v01 as cycle
        original = cycle.build_b4_skillbook
        calls = [0]

        def forged(change_set=None):
            calls[0] += 1
            draft = original(change_set)
            draft["released"] = True
            return draft

        with patch.object(cycle, "build_b4_skillbook", side_effect=forged):
            with self.assertRaisesRegex(RetestCycleError, "B4_ORIGINAL_DRAFT_DRIFT"):
                review_first_party_retest_cycle(
                    changes(tag="UCIE_SIM_TAMPER"), run_synthetic=True)
        self.assertEqual(calls[0], 1)

    def test_no_private_or_commercial_output_in_fresh_result(self):
        result = review_first_party_retest_cycle(
            changes(GIT, tag="UCIE_SIM_SOURCE_HOLD"), run_synthetic=True)
        for forbidden in ("participant_email", "api_key", "customer_code",
                          "private_directory", "real_customer_performance"):
            self.assertNotIn(forbidden, str(result))
        for flag in ("independent_qa_verified", "owner_approved",
                     "rights_approved", "customer_release_approved",
                     "export_allowed", "auto_promoted", "new_source_added",
                     "other_project_access", "proposed_upstream_material_executed"):
            self.assertIs(result[flag], False)
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_database_writes"], 0)
        self.assertFalse(result["scheduler_changed"])


if __name__ == "__main__":
    unittest.main()
