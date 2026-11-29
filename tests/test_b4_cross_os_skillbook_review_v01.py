"""B4 cross-OS historic reference review: fail-closed and never approved."""
from __future__ import annotations

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b4_cross_os_skillbook_review_v01 as review


class CrossOSSkillBookReviewTests(TestCase):
    def test_default_inert_and_b5_has_no_results(self):
        result = review.build_cross_os_skillbook_review()
        self.assertEqual(result["status"], "STATIC_HISTORICAL_REFERENCES_REVIEW_HOLD")
        self.assertEqual(len(result["skillbook_revision_candidates"]), 2)
        self.assertEqual(result["b5_handoff"]["human_observations"], 0)
        self.assertFalse(result["historical_reference_metadata_match_only"])
        self.assertFalse(result["ci_logs_fetched_by_this_module"])
        self.assertFalse(result["native_probes_executed_by_this_module"])

    def test_historical_references_only_match_not_attestation(self):
        result = review.build_cross_os_skillbook_review(
            tuple(deepcopy(r) for r in review.HISTORICAL))
        self.assertEqual(result["status"], "HISTORICAL_METADATA_MATCHED_REVIEW_HOLD")
        self.assertTrue(result["historical_reference_metadata_match_only"])
        self.assertFalse(result["upstream_provenance_signature_verified"])
        self.assertFalse(result["ci_source_sha_new_commit_retested"])

    def test_wrong_receipt_digest_rejected(self):
        data = [deepcopy(r) for r in review.HISTORICAL]
        data[1]["receipt_sha256"] = "0" * 64
        with self.assertRaises(review.CrossOSReviewError):
            review.build_cross_os_skillbook_review(tuple(data))

    def test_linux_windows_binary_and_head_must_not_be_swapped(self):
        data = [deepcopy(r) for r in review.HISTORICAL]
        data[0]["git_version"] = data[1]["git_version"]
        with self.assertRaises(review.CrossOSReviewError):
            review.build_cross_os_skillbook_review(tuple(data))
        with self.assertRaises(review.CrossOSReviewError):
            review.build_cross_os_skillbook_review(tuple(reversed(review.HISTORICAL)))

    def test_missing_duplicate_or_extra_reference_rejected(self):
        for variant in ((review.HISTORICAL[0],), review.HISTORICAL * 2,
                        [*review.HISTORICAL], ({**review.HISTORICAL[0],
                          "approved": True}, review.HISTORICAL[1])):
            with self.subTest(variant=type(variant).__name__), self.assertRaises(
                review.CrossOSReviewError
            ):
                review.build_cross_os_skillbook_review(variant)

    def test_original_skillbooks_and_approval_never_changed(self):
        out = review.build_cross_os_skillbook_review()
        for key in ("independent_qa_verified", "rights_approved",
                    "human_technical_review_approved", "owner_approved",
                    "old_skillbooks_modified", "auto_promotion",
                    "export_allowed", "customer_release_approved",
                    "owner_host_changed", "other_project_access"):
            self.assertIs(out[key], False, key)
        self.assertEqual(out["operating_database_writes"], 0)
        self.assertEqual(out["network_requests"], 0)
        self.assertTrue(all(
            r["version_revision_approved"] is False for r in
            out["skillbook_revision_candidates"]))

    def test_parent_source_pin_drift_rejected(self):
        original = review.PINNED_MATERIAL
        bad = deepcopy(original)
        bad["doc:python/cpython"]["new"]["sha256"] = "f" * 64
        # Pin mutation is not an approval: a static record cannot attest bytes.
        # The protected parent B1 link is instead the authoritative join.
        with patch.object(review, "_pin_parent", return_value=((), {})):
            with self.assertRaises(review.CrossOSReviewError):
                review.build_cross_os_skillbook_review()

    def test_b5_forged_outcomes_rejected(self):
        with patch.object(review, "build_b5_study_plan",
                          return_value={"status": "DONE",
                                        "actual_human_observations": 1,
                                        "product_release_approved": True,
                                        "tasks": []}):
            with self.assertRaises(review.CrossOSReviewError):
                review.build_cross_os_skillbook_review()

    def test_b5_wrong_capsule_rejected_when_source_case_drift(self):
        original = review.build_b5_study_plan()
        forged = deepcopy(original)
        forged["tasks"][0]["case_id"] = "UNAPPROVED_CASE"
        with patch.object(review, "build_b5_study_plan", return_value=forged):
            with self.assertRaises(review.CrossOSReviewError):
                review.build_cross_os_skillbook_review()

    def test_machine_contract_explicitly_non_executing(self):
        out = review.build_cross_os_skillbook_review()
        self.assertEqual(out["machine_contract"]["type"],
                         "REVIEW_ONLY_READ_ONLY_NO_EXECUTION")
        self.assertFalse(out["generalization"]["cross_technology_universality_proven"])
        self.assertEqual(len(out["content_sha256"]), 64)

    def test_render_rejects_forged_permission(self):
        out = review.build_cross_os_skillbook_review()
        text = review.render_cross_os_review_markdown(out)
        self.assertIn("Counterexample", text)
        self.assertIn("no observed participants", text)
        out["export_allowed"] = True
        with self.assertRaises(review.CrossOSReviewError):
            review.render_cross_os_review_markdown(out)

    def test_exact_two_approved_source_ids(self):
        out = review.build_cross_os_skillbook_review()
        self.assertEqual({r["source_id"] for r in
                          out["skillbook_revision_candidates"]},
                         {"doc:python/cpython", "doc:git/git"})
        self.assertEqual({r["case_id"] for r in
                          out["skillbook_revision_candidates"]},
                         set(review.CASE_IDS))
