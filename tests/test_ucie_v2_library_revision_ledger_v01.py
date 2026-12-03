"""Isolated first-party UCIE review history: tamper, revision, persistence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from unittest import TestCase

from ucie_miner import ucie_v2_library_revision_ledger_v01 as ledger
from ucie_miner import ucie_v2_original_library_assets_v01 as asset
from ucie_miner import ucie_v2_revision_impact_v01 as b3
from ucie_miner import ucie_v2_b5_comparison_contract_v01 as b5


def row(method):
    return {"study_id": b5.STUDY_ID, "case_id": b5.CASE_ID,
            "anonymous_trial_token": "F01", "method": method,
            "cohort": "FIRST_TIME_CODER", "first_safe_action_time_ms": 900,
            "correct_safe_action": True, "false_version_or_rights_claim": False,
            "evidence_detail_found": False, "origin": b5.SYNTHETIC_ORIGIN}


def changed(source):
    return {"source_id": source, "previous_pin": b3.PINS[source],
            "candidate_pin": "f"*len(b3.PINS[source])}


class ReviewHistoryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = tuple(row(m) for m in b5.METHODS)
        cls.clean = asset.assemble_original_library_assets(cls.records, ())
        cls.changed = asset.assemble_original_library_assets(
            cls.records, (changed("doc:git/git"),))
        cls.incomplete = asset.assemble_original_library_assets(
            (row(b5.METHODS[0]),), ())

    def test_empty_initial_history(self):
        h = ledger.new_review_history()
        self.assertEqual(ledger.validate_review_history(h)["record_count"], 0)

    def test_append_digest_and_idempotent_replay(self):
        h = ledger.append_review_bundle(ledger.new_review_history(), self.clean)
        self.assertEqual(h["record_count"], 1)
        self.assertEqual(ledger.append_review_bundle(h, self.clean), h)
        self.assertFalse(h["history_persisted"])

    def test_version_chain_records_holds_and_preserves_old(self):
        h = ledger.new_review_history()
        for b in (self.clean, self.changed, self.incomplete):
            h = ledger.append_review_bundle(h, b)
        self.assertEqual(h["record_count"], 3)
        states = [r["bundle"]["revision"]["review_status"] for r in h["events"]]
        self.assertEqual(states, ["REVIEW_ACTIVE_UNVERIFIED",
                                  "REVIEW_HOLD_CANDIDATE_SOURCE_CHANGE",
                                  "REVIEW_HOLD_INCOMPLETE_PAIRED_FIXTURE"])
        lessons = ledger.review_negative_lessons(h)
        self.assertEqual(lessons["negative_lessons_preserved"], 3)
        self.assertFalse(lessons["automatic_promotion"])
        self.assertTrue(all(not r["usable_as_proven_rule"]
                            for r in lessons["reusable_review_only_lessons"]))

    def test_old_history_unchanged_after_append(self):
        h = ledger.append_review_bundle(ledger.new_review_history(), self.clean)
        digest = h["content_sha256"]
        ledger.append_review_bundle(h, self.changed)
        self.assertEqual(h["content_sha256"], digest)
        self.assertEqual(h["record_count"], 1)

    def test_tampered_original_chapter_denied(self):
        h = ledger.append_review_bundle(ledger.new_review_history(), self.clean)
        h["events"][0]["bundle"]["chapter"]["text"] += "INJECTED"
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.validate_review_history(h)

    def test_forged_rights_even_with_recomputed_bundle_hash_denied(self):
        forged = deepcopy(self.clean)
        forged["rights_approved"] = True
        forged["content_sha256"] = asset._digest({k:v for k,v in forged.items()
                                                  if k != "content_sha256"})
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), forged)

    def test_reordered_or_deleted_history_denied(self):
        h = ledger.append_review_bundle(ledger.new_review_history(), self.clean)
        h = ledger.append_review_bundle(h, self.changed)
        h["events"].pop(0)
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.validate_review_history(h)

    def test_max_capacity_fail_closed(self):
        h = ledger.new_review_history()
        # Bound is checked before adding 33rd record; synthetic snapshots below
        # are hypothetical code-review copies, each digest is distinct.
        for n in range(ledger.MAX_ENTRIES):
            b = deepcopy(self.clean)
            b["revision"]["revision_candidate_signal_sha256"] = f"{n:064x}"
            b["content_sha256"] = asset._digest({k:v for k,v in b.items()
                                                  if k != "content_sha256"})
            h = ledger.append_review_bundle(h, b)
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(h, self.changed)

    def test_private_field_rejected_even_if_rehashed(self):
        b = deepcopy(self.clean)
        b["customer_email"] = "private@example.invalid"
        b["content_sha256"] = asset._digest({k:v for k,v in b.items()
                                              if k != "content_sha256"})
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), b)

    def test_wrong_repository_lineage_rejected(self):
        b = deepcopy(self.clean)
        b["chapter"]["source_lineage"][0]["source_id"] = "repo:unapproved"
        b["content_sha256"] = asset._digest({k:v for k,v in b.items()
                                              if k != "content_sha256"})
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), b)

    def test_forged_approved_source_pin_denied_even_after_rehash(self):
        forged = deepcopy(self.clean)
        forged["chapter"]["source_lineage"][0]["document_sha256"] = "f"*64
        forged["content_sha256"] = asset._digest({
            k:v for k,v in forged.items() if k != "content_sha256"
        })
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), forged)

    def test_forged_mcp_target_denied_even_after_rehash(self):
        forged = deepcopy(self.clean)
        forged["machine"]["target_upstream_commit"] = "f"*40
        forged["content_sha256"] = asset._digest({
            k:v for k,v in forged.items() if k != "content_sha256"
        })
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), forged)

    def test_counterexample_removed_denied_even_after_rehash(self):
        forged = deepcopy(self.clean)
        forged["machine"]["counterexample"]["different_output_contracts"] = []
        forged["content_sha256"] = asset._digest({
            k:v for k,v in forged.items() if k != "content_sha256"
        })
        with self.assertRaises(ledger.ReviewHistoryError):
            ledger.append_review_bundle(ledger.new_review_history(), forged)

    def test_no_unmarked_directory_writes(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "ucie_v2_review_store"
            root.mkdir()
            h = ledger.append_review_bundle(ledger.new_review_history(), self.clean)
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_review_store(root, h, expected_previous_sha256=
                                          ledger.new_review_history()["content_sha256"],
                                          approve_write=True)
            self.assertFalse((root/ledger.STORE_FILENAME).exists())

    def test_preview_then_explicit_persistent_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "ucie_v2_review_store"
            root.mkdir()
            (root / ledger.STORE_MARKER).write_text(ledger.STORE_MARKER_VALUE,
                                                    encoding="utf-8")
            original = ledger.read_review_store(root)
            newer = ledger.append_review_bundle(original, self.clean)
            preview = ledger.write_review_store(
                root, newer, expected_previous_sha256=original["content_sha256"])
            self.assertEqual(preview["status"], "PREVIEW_ONLY_NO_WRITE")
            self.assertFalse((root / ledger.STORE_FILENAME).exists())
            report = ledger.write_review_store(
                root, newer, expected_previous_sha256=original["content_sha256"],
                approve_write=True)
            self.assertEqual(report["status"], "REVIEW_STORE_WRITTEN_NOT_PRODUCTION")
            self.assertEqual(ledger.read_review_store(root), newer)
            second = ledger.append_review_bundle(newer, self.changed)
            ledger.write_review_store(root, second,
                                      expected_previous_sha256=newer["content_sha256"],
                                      approve_write=True)
            self.assertEqual(ledger.read_review_store(root)["record_count"], 2)

    def test_stale_writer_and_rewrite_denied(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "ucie_v2_review_store"
            root.mkdir()
            (root / ledger.STORE_MARKER).write_text(ledger.STORE_MARKER_VALUE,
                                                    encoding="utf-8")
            empty = ledger.new_review_history()
            first = ledger.append_review_bundle(empty, self.clean)
            ledger.write_review_store(root, first,
                                      expected_previous_sha256=empty["content_sha256"],
                                      approve_write=True)
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_review_store(root, empty,
                                          expected_previous_sha256=empty["content_sha256"],
                                          approve_write=True)
            unrelated = ledger.append_review_bundle(empty, self.changed)
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_review_store(root, unrelated,
                                          expected_previous_sha256=first["content_sha256"],
                                          approve_write=True)

    def test_symlinked_store_denied(self):
        with tempfile.TemporaryDirectory() as t:
            target = Path(t) / "real"
            target.mkdir()
            root = Path(t) / "ucie_v2_review_store"
            try:
                root.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.read_review_store(root)


class PairedReviewArchiveTests(TestCase):
    @classmethod
    def setUpClass(cls):
        ReviewHistoryTests.setUpClass()
        cls.clean = ReviewHistoryTests.clean
        cls.changed = ReviewHistoryTests.changed

    def _root(self, tmp):
        root = Path(tmp) / "ucie_v2_review_store"
        root.mkdir()
        (root / ledger.STORE_MARKER).write_text(ledger.STORE_MARKER_VALUE, encoding="utf-8")
        return root

    def _failure(self, h):
        from ucie_miner import ucie_v2_feedback_registry_v01 as feedback
        from ucie_miner import ucie_v2_first_party_feedback_cycle_v01 as cycle
        from ucie_miner import ucie_v2_feedback_iteration_v01 as iteration
        observed = cycle.execute_first_party_feedback_cycle(h)
        observed["feedback_results"][0]["controls_observed"] = ["CONTRACT_MATCH"] * 3
        observed["feedback_results"][0]["verdict"] = "REJECTED_FIRST_PARTY_CONTROL_DRIFT"
        observed["content_sha256"] = cycle._digest({
            k:v for k,v in observed.items() if k != "content_sha256"})
        return feedback.append_feedback_evidence(
            h, feedback.empty_feedback_registry(h), cycle=observed,
            iteration=iteration._compose_from_cycle(h, observed, preview_only=False))

    def test_persistent_revision_and_failure_reuse_in_product(self):
        from ucie_miner import ucie_v2_feedback_registry_v01 as feedback
        from ucie_miner import ucie_v2_revision_lifecycle_workflow_v01 as workflow
        from ucie_miner.ucie_v2_local_readonly_preview_v01 import render_all_cases_page
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            initial = ledger.read_paired_review_archive(root)
            h = ledger.append_review_bundle(initial["history"], self.clean)
            failed = self._failure(h)
            first = ledger.extend_paired_review_archive(initial, h, failed)
            kwargs = {"expected_previous_sha256": initial["content_sha256"]}
            self.assertEqual(ledger.write_paired_review_archive(root, first, **kwargs)
                             ["status"], "PREVIEW_ONLY_NO_WRITE")
            self.assertFalse((root / ledger.PAIRED_FILENAME).exists())
            ledger.write_paired_review_archive(root, first, approve_write=True, **kwargs)
            self.assertEqual(ledger.read_paired_review_archive(root), first)
            h2 = ledger.append_review_bundle(h, self.changed)
            latest = feedback.append_feedback_evidence(
                h2, feedback.empty_feedback_registry(h2), execute_synthetic=True)
            second = ledger.extend_paired_review_archive(first, h2, latest)
            ledger.write_paired_review_archive(root, second, approve_write=True,
                                             expected_previous_sha256=first["content_sha256"])
            recovered = ledger.read_paired_review_archive(root)
            self.assertEqual(recovered, second)
            self.assertEqual(recovered["registries"][0]["registry"], failed)
            context = ledger.paired_archive_review_context(recovered)
            self.assertEqual(len(context["historical_failures"]), 1)
            self.assertEqual(context["registry"], latest)
            before = (root / ledger.PAIRED_FILENAME).read_bytes()
            report = workflow.build_product_review_from_archive(root)
            self.assertEqual(len(report["historical_failures"]), 1)
            self.assertTrue(any("UNRESOLVED_ARCHIVED_CONTROL_FAILURE" in r["reasons"]
                                for r in report["review_test_proposals"]))
            html = render_all_cases_page(review_store=root)
            self.assertIn("미해결 과거 실패 1건", html)
            self.assertIn("해결 미확인", html)
            self.assertEqual((root / ledger.PAIRED_FILENAME).read_bytes(), before)
            self.assertFalse(report["customer_release_authorized"])

    def test_rollback_stale_lock_and_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            initial = ledger.read_paired_review_archive(root)
            h = ledger.append_review_bundle(initial["history"], self.clean)
            first = ledger.extend_paired_review_archive(initial, h, self._failure(h))
            key = initial["content_sha256"]
            lock = root / ledger.PAIRED_LOCK
            lock.write_text("active", encoding="utf-8")
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_paired_review_archive(root, first, expected_previous_sha256=key,
                                                 approve_write=True)
            self.assertEqual(lock.read_text(), "active")
            lock.unlink()
            ledger.write_paired_review_archive(root, first, expected_previous_sha256=key,
                                             approve_write=True)
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_paired_review_archive(root, first, expected_previous_sha256=key)
            key = first["content_sha256"]
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_paired_review_archive(root, initial, expected_previous_sha256=key)
            self.assertEqual(ledger.write_paired_review_archive(
                root, first, expected_previous_sha256=key, approve_write=True)["status"],
                "UNCHANGED_NO_WRITE")

    def test_legacy_import_and_divergence_without_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            empty = ledger.new_review_history()
            h = ledger.append_review_bundle(empty, self.clean)
            ledger.write_review_store(root, h, expected_previous_sha256=empty["content_sha256"],
                                      approve_write=True)
            legacy = (root / ledger.STORE_FILENAME).read_bytes()
            initial = ledger.read_paired_review_archive(root)
            self.assertEqual(initial["history"], h)
            first = ledger.extend_paired_review_archive(initial, h, self._failure(h))
            ledger.write_paired_review_archive(root, first,
                expected_previous_sha256=initial["content_sha256"], approve_write=True)
            self.assertEqual((root / ledger.STORE_FILENAME).read_bytes(), legacy)
            h2 = ledger.append_review_bundle(h, self.changed)
            ledger.write_review_store(root, h2, expected_previous_sha256=h["content_sha256"],
                                      approve_write=True)
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.read_paired_review_archive(root)

    def test_corrupt_archive_and_forged_rights_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            initial = ledger.read_paired_review_archive(root)
            h = ledger.append_review_bundle(initial["history"], self.clean)
            first = ledger.extend_paired_review_archive(initial, h, self._failure(h))
            forged = deepcopy(first)
            forged["customer_release_authorized"] = True
            forged["content_sha256"] = ledger._hash({
                k:v for k,v in forged.items() if k != "content_sha256"})
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_paired_review_archive(root, forged,
                    expected_previous_sha256=initial["content_sha256"], approve_write=True)
            target = root / ledger.PAIRED_FILENAME
            target.write_text('{"schema":1,"schema":2}', encoding="utf-8")
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.read_paired_review_archive(root)
            self.assertEqual(target.read_text(), '{"schema":1,"schema":2}')

    def test_atomic_failure_keeps_previous_bytes(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            initial = ledger.read_paired_review_archive(root)
            h = ledger.append_review_bundle(initial["history"], self.clean)
            first = ledger.extend_paired_review_archive(initial, h, self._failure(h))
            ledger.write_paired_review_archive(root, first,
                expected_previous_sha256=initial["content_sha256"], approve_write=True)
            before = (root / ledger.PAIRED_FILENAME).read_bytes()
            h2 = ledger.append_review_bundle(h, self.changed)
            second = ledger.extend_paired_review_archive(first, h2, self._failure(h2))
            with patch.object(ledger.os, "replace", side_effect=OSError("synthetic fault")):
                with self.assertRaises(OSError):
                    ledger.write_paired_review_archive(root, second,
                        expected_previous_sha256=first["content_sha256"], approve_write=True)
            self.assertEqual((root / ledger.PAIRED_FILENAME).read_bytes(), before)
            self.assertFalse((root / ledger.PAIRED_LOCK).exists())
            self.assertEqual(list(root.glob("*.tmp")), [])


    def test_execution_snapshot_uses_existing_paired_archive(self):
        from ucie_miner import ucie_v2_transfer_knowledge_evolution_v01 as e
        from ucie_miner import ucie_v2_feedback_registry_v01 as feedback
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp)
            initial = ledger.read_paired_review_archive(root)
            attached = ledger.attach_execution_asset_snapshot(initial)
            self.assertEqual(attached["execution_asset_snapshot"], e.build_execution_asset_snapshot())
            kwargs = {"expected_previous_sha256": initial["content_sha256"]}
            self.assertEqual(ledger.write_paired_review_archive(root, attached, **kwargs)["status"],
                             "PREVIEW_ONLY_NO_WRITE")
            self.assertFalse((root / ledger.PAIRED_FILENAME).exists())
            ledger.write_paired_review_archive(root, attached, approve_write=True, **kwargs)
            recovered = ledger.read_paired_review_archive(root)
            self.assertEqual(recovered, attached)
            h = ledger.append_review_bundle(recovered["history"], self.clean)
            extended = ledger.extend_paired_review_archive(recovered, h, feedback.empty_feedback_registry(h))
            self.assertEqual(extended["execution_asset_snapshot"], attached["execution_asset_snapshot"])
            ledger.write_paired_review_archive(root, extended, approve_write=True,
                expected_previous_sha256=recovered["content_sha256"])
            without = ledger._paired_value(extended["history"], extended["registries"])
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.write_paired_review_archive(root, without, approve_write=True,
                    expected_previous_sha256=extended["content_sha256"])
            forged = deepcopy(extended)
            forged["execution_asset_snapshot"]["assets"][0]["customer_release_authorized"] = True
            forged["content_sha256"] = ledger._hash({k:v for k,v in forged.items() if k != "content_sha256"})
            with self.assertRaises(ledger.ReviewHistoryError):
                ledger.validate_paired_review_archive(forged)
            self.assertEqual(ledger.read_paired_review_archive(root), extended)


class CustomerReviewRecoveryTests(TestCase):
    def test_real_disposable_old_new_format_backup_restore(self):
        from ucie_miner.customer_component_lifecycle_v01 import exercise_v2_review_store_recovery
        result = exercise_v2_review_store_recovery()
        self.assertEqual(result["status"],
                         "DISPOSABLE_REVIEW_FORMAT_RECOVERY_VERIFIED_CUSTOMER_NO_GO")
        self.assertEqual(result["old_history_entries"], 1)
        self.assertEqual(result["restored_history_entries"], 2)
        self.assertEqual(result["restored_registry_heads"], 2)
        self.assertEqual(result["restored_execution_assets"], 3)
        self.assertEqual(result["latest_backup_sha256"], result["restored_backup_sha256"])
        self.assertNotEqual(result["old_backup_sha256"], result["latest_backup_sha256"])
        for name in ("old_reader_stale_detected", "destructive_rollback_rejected",
                     "corrupt_archive_rejected", "latest_backup_byte_and_semantic_restore_verified",
                     "original_and_legacy_backup_unchanged", "disposable_tree_removed"):
            self.assertIs(result[name], True)
        self.assertFalse(result["customer_distribution_authorized"])
        self.assertFalse(result["source_distinct_customer_installers_executed"])
        self.assertFalse(result["power_loss_recovery_verified"])
