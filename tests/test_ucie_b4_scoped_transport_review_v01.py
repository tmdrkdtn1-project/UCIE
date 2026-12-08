"""Scoped B4 proposal identity and bounded actual decoder transfer controls."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import skillbook_structured_receipt_review_v01 as book
from ucie_miner import ucie_v2_b4_typed_mechanism_annotation_v01 as mod
from ucie_miner.ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence, IntakeGateError
from ucie_miner.structured_process_receipt_v01 import ProcessReceiptError


def records():
    return book.build_editorial_record()["sources"]


def annotations(items):
    return [{
        "library_item_id": r["library_item_id"],
        "evidence_sha256": r["evidence_sha256"],
        "mechanisms": ["OUTPUT_CONTRACT_VALIDATION"],
        "preconditions": ["EXACT_VERSION_REQUIRED", "INPUT_SCHEMA_EXPLICIT"],
        "counterexamples": ["DIFFERENT_OUTPUT_SHAPES"],
        "origin": mod.ORIGIN, "status": "REVIEW_ONLY_UNVERIFIED",
    } for r in triage_w02_evidence(items)["review_queue"]]


def only(items, anns):
    return mod.compare_scoped_draft_annotations(items, anns)["test_proposals"][0]


class ScopedProposalTests(TestCase):
    def test_old_collision_reproduced_and_new_precondition_identity_changes(self):
        items = records()
        a = annotations(items)
        b = deepcopy(a)
        b[0]["preconditions"].append("CALLER_SCOPE_EXPLICIT")
        old_a = mod.compare_draft_annotations(items, a)["test_proposals"][0]
        old_b = mod.compare_draft_annotations(items, b)["test_proposals"][0]
        self.assertEqual(old_a["hypothesis_id"], old_b["hypothesis_id"])
        new_a, new_b = only(items, a), only(items, b)
        self.assertNotEqual(new_a["hypothesis_id"], new_b["hypothesis_id"])
        self.assertIn("CALLER_SCOPE_EXPLICIT", new_b["required_preconditions"])
        self.assertNotIn("CALLER_SCOPE_EXPLICIT", new_b["shared_preconditions"])
        self.assertFalse(new_b["scope_satisfied_by_transfer_target"])
        self.assertEqual(new_b["legacy_hypothesis_id"], old_b["hypothesis_id"])

    def test_version_claim_changes_scope_not_legacy_identity(self):
        a = records()
        b = deepcopy(a)
        b[0]["version_scope"] = "3.16.0"
        old_a = mod.compare_draft_annotations(a, annotations(a))["test_proposals"][0]
        old_b = mod.compare_draft_annotations(b, annotations(b))["test_proposals"][0]
        self.assertEqual(old_a["hypothesis_id"], old_b["hypothesis_id"])
        self.assertNotEqual(only(a, annotations(a))["scope_sha256"], only(b, annotations(b))["scope_sha256"])

    def test_dependency_change_and_conflicting_duplicate(self):
        a = records()
        b = deepcopy(a)
        b[0]["dependencies"] = ["binary-capture"]
        self.assertNotEqual(only(a, annotations(a))["scope_sha256"], only(b, annotations(b))["scope_sha256"])
        duplicate = a + [b[0]]
        with self.assertRaisesRegex(mod.AnnotationError, "conflicting scope"):
            only(duplicate, annotations(duplicate))

    def test_supporter_specific_exclusion_changes_even_with_same_union(self):
        a = records()
        first = annotations(a)
        first[0]["counterexamples"].append("HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY")
        second = deepcopy(first)
        second[0]["counterexamples"] = ["DIFFERENT_OUTPUT_SHAPES"]
        second[1]["counterexamples"].append("HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY")
        self.assertEqual(only(a, first)["explicit_counterexamples"], only(a, second)["explicit_counterexamples"])
        self.assertNotEqual(only(a, first)["scope_sha256"], only(a, second)["scope_sha256"])

    def test_reordering_and_irrelevant_unannotated_record_preserve_scope(self):
        a = records()
        a[0]["dependencies"] = ["capture", "decode"]
        b = deepcopy(a)
        b[0]["dependencies"].reverse()
        b.reverse()
        self.assertEqual(only(a, annotations(a)), only(b, list(reversed(annotations(b)))))
        third = {**a[0], "evidence_reference": "pr:153462:999a046b24cff4ba0e72b574196721f66bd08237", "evidence_sha256": "a"*64}
        self.assertEqual(only(a, annotations(a)), only(a+[third], annotations(a)))

    def test_known_source_revision_changes_scope(self):
        a = records()
        b = deepcopy(a)
        b[0]["evidence_reference"] = "pr:133712:" + "e"*40
        self.assertNotEqual(only(a, annotations(a))["scope_sha256"], only(b, annotations(b))["scope_sha256"])

    def test_single_technology_and_forged_annotation_stay_held(self):
        a = records()[:1]
        self.assertEqual(mod.compare_scoped_draft_annotations(a, annotations(a))["test_proposals"], [])
        a = records()
        b = annotations(a)
        b[0]["evidence_sha256"] = "f"*64
        with self.assertRaises(mod.AnnotationError):
            mod.compare_scoped_draft_annotations(a, b)

    def test_forged_source_and_approval_stay_held(self):
        a = records(); b = annotations(a)
        b[0]["status"] = "APPROVED"
        with self.assertRaises(mod.AnnotationError):
            mod.compare_scoped_draft_annotations(a, b)
        a[0]["source_id"] = "repo:unapproved/private"
        with self.assertRaises(IntakeGateError):
            mod.compare_scoped_draft_annotations(a, [])

    def test_scope_hash_recomputable_and_not_an_approval(self):
        a = records(); p = only(a, annotations(a))
        keys = ("scope_schema", "mechanism", "supporting_scopes", "required_preconditions", "shared_preconditions", "explicit_counterexamples", "test_contract")
        self.assertEqual(p["scope_sha256"], mod._hash({k:p[k] for k in keys}))
        self.assertEqual(p["hypothesis_id"], "UCIE-SCOPED-HYP-" + p["scope_sha256"])
        for key in ("source_revision_authenticated", "independent_qa_verified", "export_allowed", "scope_satisfied_by_transfer_target"):
            self.assertIs(p[key], False)


class ScopedTransportTests(TestCase):
    def test_same_source_and_editorial_record_binding(self):
        out = book.build_scoped_transport_hypothesis()
        self.assertEqual(out["editorial_record_sha256"], book._review_digest(book.build_editorial_record()))
        self.assertEqual(out["scope_review"]["test_proposals"][0]["hypothesis_id"], out["hypothesis_id"])
        self.assertEqual(out["source_digest_kind"], "SELECTED_PR_METADATA_NOT_UPSTREAM_BYTES")
        self.assertEqual(out["machine_contract"], book.build_editorial_record()["machine_contract"])
        self.assertFalse(out["scope_review"]["historical_receipts_rebound"])
        self.assertFalse(out["export_allowed"])

    def test_actual_decoder_falsifies_universal_transfer(self):
        out = book.run_scoped_transport_trials()
        self.assertEqual(out["passed_count"], 5)
        self.assertTrue(out["universal_transfer_rejected"])
        self.assertEqual(out["hypothesis_review_sha256"], book.build_scoped_transport_hypothesis()["content_sha256"])
        outside = [r for r in out["cases"] if r["declared_fixture_profile"] != "STRICT_OBJECT"]
        self.assertEqual(len(outside), 3)
        self.assertTrue(all(r["alternative_fixture_valid"] is True and not r["strict_helper_accepted"] for r in outside))
        self.assertFalse(out["actual_upstream_runtime_verified"])
        self.assertFalse(out["export_allowed"])
        self.assertEqual(out["operating_database_writes"], 0)

    def test_wrong_decoder_never_becomes_gain_or_approval(self):
        with patch("ucie_miner.structured_process_receipt_v01.decode_machine_receipt", return_value={}):
            out = book.run_scoped_transport_trials()
        self.assertEqual(out["status"], "HOLD_TRIAL_MISMATCH")
        self.assertFalse(out["universal_transfer_rejected"])
        self.assertFalse(out["export_allowed"])

    def test_reject_all_decoder_never_becomes_gain(self):
        with patch("ucie_miner.structured_process_receipt_v01.decode_machine_receipt", side_effect=ProcessReceiptError("FORCED")):
            out = book.run_scoped_transport_trials()
        self.assertEqual(out["status"], "HOLD_TRIAL_MISMATCH")
        self.assertFalse(out["universal_transfer_rejected"])
