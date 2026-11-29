"""B3–B5 source material witness and unsigned chain: negative proof tests."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha1, sha256
import json
import unittest
from unittest.mock import patch

from ucie_miner import b3_b5_source_transition_ledger_v01 as mod

PY = "doc:python/cpython"
GIT = "doc:git/git"


def fake_book(raw: bytes):
    meta = {
        "publisher": "python/cpython", "source_tag": "v3.15.0",
        "source_file": "Doc/library/os.rst",
        "source_document_sha256": sha256(raw).hexdigest(),
        "source_document_git_blob_sha1": sha1(
            b"blob " + str(len(raw)).encode("ascii") + b"\x00" + raw
        ).hexdigest(),
    }
    return {"skillbook_id": "UCIE-SKILLBOOK-PY-SCANDIR-001",
            "source_evidence": meta}


class SourceTransitionLedgerTests(unittest.TestCase):
    def test_candidate_bytes_same_material_but_origin_stays_unknown(self):
        raw = b"UCIE-authored synthetic document - not real upstream"
        with patch.object(mod, "_pinned_book", return_value=fake_book(raw)):
            value = mod.witness_candidate_source(PY, "v3.15.0", raw)
        self.assertEqual(value["classification"], mod.SAME)
        self.assertEqual(value["candidate_sha256"], sha256(raw).hexdigest())
        self.assertEqual(len(value["candidate_git_blob_sha1"]), 40)
        self.assertFalse(value["source_origin_authenticated"])
        self.assertFalse(value["official_tag_signature_verified"])
        self.assertFalse(value["release_approved"])
        self.assertNotIn(raw.decode(), str(value))

    def test_candidate_new_tag_same_material_is_not_new_code(self):
        raw = b"UCIE synthetic same source bytes"
        with patch.object(mod, "_pinned_book", return_value=fake_book(raw)):
            value = mod.witness_candidate_source(PY, "v3.15.1", raw)
        self.assertEqual(value["classification"], mod.NEW_TAG_SAME)
        self.assertFalse(value["claimed_commit_authenticated"])

    def test_same_tag_conflict_quarantines_without_executing_recipe(self):
        with patch.object(mod, "review_first_party_retest_cycle",
                          side_effect=AssertionError("should be held")):
            log, receipt = mod.append_transition_review(
                b"", PY, "v3.15.0", b"UCIE fake changed official doc",
                run_synthetic=True)
        self.assertEqual(receipt["status"], "UNSIGNED_IN_MEMORY_REVIEW_EVENT")
        item = mod.inspect_unsigned_ledger(log)["events"][0]
        self.assertEqual(item["classification"], mod.CONFLICT)
        self.assertEqual(item["cycle_status"], "NOT_RUN_SAME_TAG_CONFLICT")
        self.assertIsNone(item["cycle_receipt_sha256"])
        self.assertFalse(item["release_approved"])

    def test_same_bytes_and_tag_do_not_run_and_second_append_is_idempotent(self):
        raw = b"first party synthetic baseline"
        with patch.object(mod, "_pinned_book", return_value=fake_book(raw)), \
             patch.object(mod, "review_first_party_retest_cycle",
                          side_effect=AssertionError("not needed")):
            one, first = mod.append_transition_review(
                b"", PY, "v3.15.0", raw, run_synthetic=True)
            two, next_receipt = mod.append_transition_review(
                one, PY, "v3.15.0", raw, run_synthetic=True)
            checked = mod.inspect_unsigned_ledger(two)
        self.assertEqual(one, two)
        self.assertEqual(first["status"], "UNSIGNED_IN_MEMORY_REVIEW_EVENT")
        self.assertEqual(next_receipt["status"], "DUPLICATE_NOT_APPENDED")
        self.assertEqual(checked["total_events"], 1)
        self.assertEqual(checked["events"][0]["cycle_status"],
                         "NOT_RUN_PIN_UNCHANGED")

    def test_new_tag_python_explicit_opt_in_runs_old_pinned_recipe_only(self):
        log, receipt = mod.append_transition_review(
            b"", PY, "v3.15.1", b"UCIE synthetic proposed next version",
            run_synthetic=True)
        event = mod.inspect_unsigned_ledger(log)["events"][0]
        self.assertEqual(event["classification"], mod.NEW_BYTES)
        self.assertEqual(event["cycle_status"],
                         "FIRST_PARTY_SYNTHETIC_PASS_SOURCE_UNVERIFIED_HOLD")
        self.assertTrue(event["synthetic_probes_requested"])
        self.assertEqual(event["failed_probe_ids"], [])
        self.assertEqual(len(event["cycle_receipt_sha256"]), 64)
        self.assertFalse(receipt["release_approved"])
        self.assertFalse(receipt["disk_written"])

    def test_two_source_events_chain_without_cross_project_or_overwrite(self):
        first, _ = mod.append_transition_review(
            b"", PY, "v3.15.1", b"UCIE authored python candidate")
        second, _ = mod.append_transition_review(
            first, GIT, "v2.51.1", b"UCIE authored git candidate")
        item = mod.inspect_unsigned_ledger(second)
        self.assertEqual(item["total_events"], 2)
        self.assertNotEqual(item["events"][0]["source_id"],
                            item["events"][1]["source_id"])
        self.assertIn(first, second)
        self.assertEqual(item["events"][0]["cycle_status"],
                         "AFFECTED_CASES_RETEST_NOT_RUN_HOLD")
        self.assertEqual(item["integrity_state"],
                         "HASH_CHAIN_INTACT_BUT_UNSIGNED")
        self.assertFalse(item["origin_authenticated"])

    def test_negative_cycle_result_remains_explicit_failure_not_promotion(self):
        changes = b"UCIE own failure fixture"
        from ucie_miner.b3_b5_first_party_retest_cycle_v01 import (
            review_first_party_retest_cycle as original,
        )
        from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis
        old = next(x for x in build_transfer_hypothesis()["parent_source_refs"]
                   if x["source_id"] == PY)
        base = original([{
            "source_id": PY, "expected_sha256": old["sha256"],
            "observed_sha256": sha256(changes).hexdigest(),
            "observed_tag": "v3.15.1", "independently_verified": False,
        }], run_synthetic=False)
        forged_failure = {
            **base, "status": "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD",
            "failed_probe_ids": ["PY_SYNTHETIC_NEGATIVE"],
            "receipt_sha256": "a"*64,
        }
        with patch.object(mod, "review_first_party_retest_cycle",
                          return_value=forged_failure):
            log, receipt = mod.append_transition_review(
                b"", PY, "v3.15.1", changes, run_synthetic=True)
        event = mod.inspect_unsigned_ledger(log)["events"][0]
        self.assertEqual(event["cycle_status"],
                         "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD")
        self.assertEqual(event["failed_probe_ids"], ["PY_SYNTHETIC_NEGATIVE"])
        self.assertTrue(receipt["negative_result_recorded"])
        self.assertFalse(receipt["release_approved"])

    def test_unsafe_source_and_wrong_claimed_commit_rejected(self):
        for source_id, tag, raw, commit in (
            ("doc:unapproved/other", "v1.1.1", b"fake", None),
            (PY, "not-version", b"fake", None),
            (PY, "v3.15.1", b"fake", "NOT_A_REAL_SHA"),
            (PY, "v3.15.1", b"", None),
            (PY, "v3.15.1", "str not bytes", None),
            (PY, "v3.15.1", b"fake", True),
            (PY, "v3.15.1", b"fake", "a"*41),
        ):
            with self.subTest(source_id=source_id, tag=tag, commit=commit):
                with self.assertRaises(ValueError):
                    mod.witness_candidate_source(
                        source_id, tag, raw, claimed_commit=commit)

    def test_claimed_git_commit_remains_self_attested_only(self):
        witness = mod.witness_candidate_source(
            GIT, "v2.51.1", b"fictional",
            claimed_commit="1"*40)
        self.assertEqual(witness["claimed_commit"], "1"*40)
        self.assertFalse(witness["claimed_commit_authenticated"])

    def test_truncated_corrupt_and_duplicate_key_journal_rejected(self):
        good, _ = mod.append_transition_review(
            b"", GIT, "v2.51.1", b"UCIE synthetic")
        for invalid in (
            good[:-1], good[:-10], b"\xff\n",
            b'{"sequence":1,"sequence":2}\n',
            good + good, good + b"\n", b"x"*(mod.MAX_LEDGER_BYTES+1),
        ):
            with self.subTest(length=len(invalid)):
                with self.assertRaises(ValueError):
                    mod.inspect_unsigned_ledger(invalid)

    def test_forged_approval_with_rehashed_links_is_still_refused(self):
        good, _ = mod.append_transition_review(
            b"", GIT, "v2.51.1", b"UCIE synthetic")
        row = json.loads(good)
        row["event"]["release_approved"] = True
        ev = dict(row["event"])
        ev.pop("event_sha256")
        row["event"]["event_sha256"] = sha256(mod._canonical(ev)).hexdigest()
        row["entry_sha256"] = sha256(mod._canonical({
            k: row[k] for k in ("sequence", "previous_sha256", "event")
        })).hexdigest()
        with self.assertRaises(mod.RevisionWitnessError):
            mod.inspect_unsigned_ledger(mod._canonical(row) + b"\n")

    def test_chain_reordering_detected(self):
        a, _ = mod.append_transition_review(
            b"", GIT, "v2.51.1", b"UCIE first synthetic")
        b, _ = mod.append_transition_review(
            a, PY, "v3.15.1", b"UCIE second synthetic")
        first, second = b.splitlines(keepends=True)
        with self.assertRaises(mod.RevisionWitnessError):
            mod.inspect_unsigned_ledger(second + first)

    def test_ledger_inspection_refuses_untrusted_types(self):
        for value in ("not bytes", [], None, b"[]\n", b"NaN\n"):
            with self.subTest(value=str(value)[:20]):
                with self.assertRaises(ValueError):
                    mod.inspect_unsigned_ledger(value)

    def test_journal_is_never_claimed_as_signature_or_customer_approval(self):
        log, receipt = mod.append_transition_review(
            b"", PY, "v3.15.1", b"UCIE synthetic")
        self.assertFalse(receipt["disk_written"])
        self.assertFalse(receipt["release_approved"])
        event = mod.inspect_unsigned_ledger(log)["events"][0]
        self.assertFalse(event["journal_origin_authenticated"])
        self.assertFalse(event["source_origin_authenticated"])
        self.assertFalse(event["independent_qa_verified"])

    def test_duplicate_event_output_is_byte_for_byte_identical(self):
        a, _ = mod.append_transition_review(
            b"", GIT, "v2.51.1", b"UCIE deterministic source")
        b, event = mod.append_transition_review(
            a, GIT, "v2.51.1", b"UCIE deterministic source")
        self.assertEqual(a, b)
        self.assertEqual(event["status"], "DUPLICATE_NOT_APPENDED")


if __name__ == "__main__":
    unittest.main()
