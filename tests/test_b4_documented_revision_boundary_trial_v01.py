"""B4 real documented delta: all execution uses UCIE disposable fixtures."""
from __future__ import annotations

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b4_documented_revision_boundary_trial_v01 as review

PY = "doc:python/cpython"
GIT = "doc:git/git"


class B4DocumentedRevisionTrialTests(TestCase):
    def test_exact_approved_sources_and_real_old_new_blob_pins(self):
        self.assertEqual(set(review.OBSERVED_DELTAS), {PY, GIT})
        for sid, expected_old, expected_new in (
            (PY, "74419ee7f3588f1baec83c85b05716e6388719e3",
             "bb7361d661576fa86aa2f0a968cdfe84da070846"),
            (GIT, "9a376886a5867a63d173d85162c57027f336f915",
             "9acca52bfb1abd7a123d822d3c67474543dbd835"),
        ):
            with self.subTest(source=sid):
                self.assertEqual(review.OBSERVED_DELTAS[sid]["old_blob"],
                                 expected_old)
                self.assertEqual(review.OBSERVED_DELTAS[sid]["new_blob"],
                                 expected_new)
                self.assertNotEqual(expected_old, expected_new)

    def test_default_preview_does_not_run_any_first_party_recipe(self):
        with patch.object(review, "_python_trials",
                          side_effect=AssertionError("NO_PY_TRIAL")), \
             patch.object(review, "_git_trials",
                          side_effect=AssertionError("NO_GIT_TRIAL")):
            result = review.review_b4_documented_revision_deltas()
        self.assertEqual(result["status"], review.REVIEW_STATES[0])
        self.assertEqual(result["synthetic_probe_count"], 0)
        self.assertEqual(result["synthetic_failed_count"], 0)
        self.assertFalse(result["synthetic_opt_in"])
        self.assertEqual(len(result["affected_case_ids"]), 2)

    def test_explicit_opt_in_runs_real_first_party_scoped_probes(self):
        outcome = review.review_b4_documented_revision_deltas(
            run_synthetic=True)
        self.assertEqual(outcome["status"], review.REVIEW_STATES[1])
        self.assertEqual(outcome["synthetic_probe_count"], 6)
        self.assertEqual(outcome["synthetic_passed_count"], 6)
        self.assertEqual(outcome["synthetic_failed_count"], 0)
        self.assertEqual([r["source_id"] for r in outcome["cases"]],
                         [PY, GIT])
        self.assertTrue(all(
            p["status"] == "PASS" for r in outcome["cases"]
            for p in r["synthetic_probes"]))
        self.assertFalse(outcome["new_version_native_tests_passed"])

    def test_interleaving_trial_separates_local_recipe_and_shared_iterator(self):
        probes = review._python_trials()
        self.assertEqual(len(probes), 3)
        self.assertEqual([r["probe_id"] for r in probes], [
            "PY_SCOPED_RECIPE_SORTED_TUPLE_NO_LIVE_ITERATOR",
            "PY_CONTROLLED_CROSS_THREAD_CLOSE_ENDS_ITERATION",
            "PY_FIRST_PARTY_BUDGET_REMAINS_BOUNDED",
        ])
        self.assertTrue(all(p["status"] == "PASS" for p in probes))

    def test_scandir_recipe_exception_fails_closed_without_exposing_paths(self):
        with patch.object(review, "bounded_regular_file_names",
                          side_effect=OSError("UCIE_SECRET_TEST_SENTINEL")):
            outcome = review.review_b4_documented_revision_deltas(
                run_synthetic=True)
        self.assertEqual(outcome["status"], review.REVIEW_STATES[2])
        self.assertEqual(outcome["synthetic_failed_probe_ids"], [
            "PY_SYNTHETIC_TRIAL_EXECUTION_FAIL_CLOSED"])
        self.assertNotIn("UCIE_SECRET_TEST_SENTINEL", str(outcome))
        self.assertTrue(outcome["negative_result_visible_in_receipt"])
        self.assertFalse(outcome["human_approved"])

    def test_first_party_git_demo_breakage_is_preserved_as_negative(self):
        with patch.object(review, "demonstrate_in_memory_consumer",
                          side_effect=RuntimeError("PRIVATE_NOT_FOR_PUBLIC")):
            outcome = review.review_b4_documented_revision_deltas(
                run_synthetic=True)
        self.assertEqual(outcome["status"], review.REVIEW_STATES[2])
        self.assertIn("GIT_SYNTHETIC_TRIAL_EXECUTION_FAIL_CLOSED",
                      outcome["synthetic_failed_probe_ids"])
        self.assertNotIn("PRIVATE_NOT_FOR_PUBLIC", str(outcome))
        self.assertFalse(outcome["customer_release_approved"])

    def test_git_negative_missing_second_path_is_blocked(self):
        git_probes = review._git_trials()
        self.assertEqual(len(git_probes), 3)
        self.assertTrue(all(p["status"] == "PASS" for p in git_probes))
        self.assertIn("GIT_NUL_RENAME_MISSING_SOURCE_REJECTED",
                      [p["probe_id"] for p in git_probes])

    def test_b1_capsule_and_b4_source_pins_preserved(self):
        result = review.review_b4_documented_revision_deltas()
        for r in result["cases"]:
            self.assertTrue(r["capsule_id"].startswith("UCIE-B1-"))
            self.assertEqual(len(r["baseline_capsule_sha256"]), 64)
            self.assertEqual(len(r["baseline_source_sha256"]), 64)
            self.assertFalse(r["new_source_full_sha256_independently_verified"])
            self.assertFalse(r["new_source_full_raw_bytes_revalidated"])
        self.assertEqual(len(result["b4_parent_skillbook_sha256"]), 64)
        self.assertFalse(result["skillbook_files_modified"])

    def test_source_drift_fails_before_synthetic_execution(self):
        original = review.build_git_book
        def forged():
            book = original()
            book["source_evidence"]["source_document_git_blob_sha1"] = "a" * 40
            return book
        with patch.object(review, "build_git_book", side_effect=forged), \
             patch.object(review, "_python_trials",
                          side_effect=AssertionError("SHOULD_NOT_RUN")):
            with self.assertRaises(review.B4DocumentedTrialError):
                review.review_b4_documented_revision_deltas(
                    run_synthetic=True)

    def test_wrong_b4_parent_sha_drift_is_not_a_positive(self):
        original = review.build_b4_skillbook
        def changed():
            book = original()
            book["source_provenance"][0]["sha256"] = "b" * 64
            return book
        with patch.object(review, "build_b4_skillbook", side_effect=changed):
            with self.assertRaises(review.B4DocumentedTrialError):
                review.review_b4_documented_revision_deltas()

    def test_integer_or_string_opt_in_not_accepted(self):
        for value in (1, "true", None, [], {}, 0):
            with self.subTest(value=value):
                with self.assertRaises(review.B4DocumentedTrialError):
                    review.review_b4_documented_revision_deltas(
                        run_synthetic=value)

    def test_machine_contract_and_human_chapters_not_exported(self):
        result = review.review_b4_documented_revision_deltas(
            run_synthetic=True)
        self.assertEqual(result["machine_contract"]["approved_source_ids"],
                         [PY, GIT])
        self.assertFalse(result["machine_contract"][
            "cross_source_generalization_proven"])
        self.assertEqual(len(result["cases"]), 2)
        for case in result["cases"]:
            chapter = case["chapter_candidate"]
            self.assertGreater(len(chapter["original_ucie_guidance"]), 30)
            self.assertGreater(len(chapter["counterexample"]), 20)
            self.assertEqual(chapter["claim_type"], "UCIE_AUTHORED_REVIEW_ONLY")
            self.assertFalse(chapter["version_change_approved"])

    def test_no_network_external_process_or_operating_database(self):
        with patch("subprocess.run",
                   side_effect=AssertionError("SUBPROCESS_DISALLOWED")), \
             patch("urllib.request.urlopen",
                   side_effect=AssertionError("NETWORK_DISALLOWED")), \
             patch("sqlite3.connect",
                   side_effect=AssertionError("SQLITE_DISALLOWED")):
            result = review.review_b4_documented_revision_deltas(
                run_synthetic=True)
        self.assertEqual(result["status"], review.REVIEW_STATES[1])
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_database_writes"], 0)
        self.assertFalse(result["other_project_access"])

    def test_deterministic_receipt_and_release_hold(self):
        a = review.review_b4_documented_revision_deltas()
        b = review.review_b4_documented_revision_deltas()
        self.assertEqual(a, b)
        self.assertEqual(len(a["receipt_sha256"]), 64)
        for name in (
            "actual_new_version_document_sha256_pinned",
            "official_source_origin_independently_attested",
            "new_version_native_tests_passed",
            "independent_qa_verified", "rights_approved", "human_approved",
            "customer_release_approved", "auto_promoted",
            "skillbook_files_modified", "persistent_journal_written",
            "source_code_executed_from_upstream", "customer_directory_scanned",
        ):
            self.assertIs(a[name], False, name)

    def test_unsafe_generalization_counterexample_kept_distinct(self):
        result = review.review_b4_documented_revision_deltas()
        hyp = result["shared_mechanism_hypothesis"]
        self.assertIn("Git bytes parser", hyp["nontransferable_counterexample"])
        self.assertTrue(hyp["human_review_required"])
        self.assertTrue(hyp["original_b4_draft_unmodified"])


if __name__ == "__main__":
    import unittest
    unittest.main()
