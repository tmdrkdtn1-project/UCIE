"""UCIE B3 annotated-tag, commit/tree and source blob exact-chain tests.

All fake version changes are authored synthetic bytes. No GitHub API,
network, subprocess, local source tree or external document execution.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha1, sha256
import unittest
from unittest.mock import patch

from ucie_miner import b3_tag_document_chain_review_v01 as chain
from ucie_miner.skillbook_pinned_source_review_v01 import _pinned_book

PY = "doc:python/cpython"
GIT = "doc:git/git"


def blob_digest(raw: bytes) -> str:
    return sha1(b"blob " + str(len(raw)).encode("ascii")
                + b"\x00" + raw).hexdigest()


def sample(source_id: str, raw: bytes, *, tag: str | None = None):
    book = _pinned_book(source_id)
    source = book["source_evidence"]
    anchor = chain.BASELINE_ANCHORS[source_id]
    tag = tag or source["source_tag"]
    obj_sha = (anchor["tag_object_sha1"]
               if tag == source["source_tag"] else "f" * 40)
    return {
        "repository": source["publisher"],
        "tag": tag,
        "tag_ref": {
            "ref": "refs/tags/" + tag,
            "object_type": "tag",
            "object_sha1": obj_sha,
        },
        "annotated_tag": {
            "sha1": obj_sha,
            "tag": tag,
            "target_type": "commit",
            "target_sha1": anchor["commit_sha1"],
            "verification_verified": source_id == GIT,
            "verification_reason": "valid" if source_id == GIT else "unsigned",
        },
        "commit": {
            "sha1": anchor["commit_sha1"],
            "tree_sha1": anchor["tree_sha1"],
        },
        "document": {
            "path": source["source_file"], "blob_sha1": blob_digest(raw),
        },
    }


class B3TagChainTests(unittest.TestCase):
    def test_both_existing_source_allowlists_match_exact_public_api_pins(self):
        self.assertEqual(set(chain.BASELINE_ANCHORS), {PY, GIT})
        for sid in (PY, GIT):
            with self.subTest(source=sid):
                book = _pinned_book(sid)
                src = book["source_evidence"]
                self.assertEqual(src["publisher"], sid[4:])
                self.assertEqual(len(src["source_document_sha256"]), 64)
                self.assertEqual(len(src["source_document_git_blob_sha1"]), 40)
                self.assertTrue(all(len(val) == 40
                    for val in chain.BASELINE_ANCHORS[sid].values()))

    def test_python_matched_fake_bytes_under_patched_book_remain_unattested(self):
        raw = b"UCIE_FIRST_PARTY_SYNTHETIC_PINNED_FILE\n"
        packet = sample(PY, raw)
        book = deepcopy(_pinned_book(PY))
        source = book["source_evidence"]
        source["source_document_sha256"] = sha256(raw).hexdigest()
        source["source_document_git_blob_sha1"] = blob_digest(raw)
        with patch.object(chain, "_pinned_book", return_value=book):
            out = chain.reconcile_tagged_source_chain(PY, packet, raw)
        self.assertEqual(out["status"],
                         "EXACT_OLD_TAG_CHAIN_AND_SOURCE_BYTES_MATCH_UNATTESTED")
        self.assertTrue(out["old_baseline_pins_match"])
        self.assertFalse(out["provider_signature_check_reported_valid"])
        self.assertEqual(out["provider_signature_check_reason"], "unsigned")
        self.assertEqual(out["network_requests"], 0)
        self.assertFalse(out["official_source_origin_independently_authenticated"])
        self.assertFalse(out["customer_release_approved"])

    def test_git_valid_provider_signature_does_not_become_independent_qa(self):
        raw = b"UCIE_AUTHORED_ONLY_GIT_FILE_BYTES"
        packet = sample(GIT, raw)
        book = deepcopy(_pinned_book(GIT))
        book["source_evidence"]["source_document_sha256"] = sha256(raw).hexdigest()
        book["source_evidence"]["source_document_git_blob_sha1"] = blob_digest(raw)
        with patch.object(chain, "_pinned_book", return_value=book):
            result = chain.reconcile_tagged_source_chain(GIT, packet, raw)
        self.assertTrue(result["provider_signature_check_reported_valid"])
        self.assertFalse(result["tag_signature_independently_verified"])
        self.assertFalse(result["rights_approved"])
        self.assertFalse(result["independent_qa_verified"])

    def test_real_baseline_with_different_bytes_is_pin_conflict_no_retest(self):
        raw = b"UCIE different input bytes cannot replace signed baseline"
        snapshot = sample(GIT, raw)
        with patch.object(chain, "plan_pinned_impact_chain",
                          side_effect=AssertionError("no retest on conflict")):
            result = chain.reconcile_tagged_source_chain(GIT, snapshot, raw)
        self.assertEqual(result["status"], "EXISTING_TAG_PIN_CONFLICT_HOLD")
        self.assertTrue(result["revalidation_required"])
        self.assertEqual(result["affected_case_ids"], [])
        self.assertEqual(result["first_party_retests_executed"], 0)

    def test_new_tag_changed_bytes_creates_real_b3_b5_hold_not_retest(self):
        raw = b"UCIE fictional NEW tag code is never executed"
        packet = sample(PY, raw, tag="v3.15.1")
        result = chain.reconcile_tagged_source_chain(PY, packet, raw)
        self.assertEqual(
            result["status"],
            "NEW_TAG_CHAIN_COHERENT_BUT_SOURCE_NOT_ATTESTED_HOLD")
        self.assertEqual(
            result["affected_case_ids"], ["UCIE-SKILLBOOK-PY-SCANDIR-001"])
        self.assertEqual(len(result["b3_b5_impact_receipt_sha256"]), 64)
        self.assertEqual(result["first_party_retests_executed"], 0)
        self.assertFalse(result["upstream_new_version_tested"])
        self.assertFalse(result["source_bytes_executed"])
        self.assertFalse(result["owner_approved"])

    def test_git_new_tag_source_isolated_from_python_case(self):
        raw = b"UCIE synthetic git version"
        packet = sample(GIT, raw, tag="v2.52.0")
        result = chain.reconcile_tagged_source_chain(GIT, packet, raw)
        self.assertEqual(result["affected_case_ids"],
                         ["UCIE-SKILLBOOK-GIT-PORCELAIN-002"])
        self.assertEqual(result["approved_repository"], "git/git")
        self.assertFalse(result["customer_release_approved"])

    def test_false_document_blob_from_other_bytes_is_rejected(self):
        raw = b"UCIE synthetic actual bytes"
        packet = sample(PY, raw)
        packet["document"]["blob_sha1"] = "a" * 40
        with self.assertRaisesRegex(chain.TagChainError,
                                    "DOCUMENT_BYTES_DO_NOT_MATCH"):
            chain.reconcile_tagged_source_chain(PY, packet, raw)

    def test_metadata_extra_fields_unknown_repo_and_wrong_path_denied(self):
        raw = b"UCIE isolated sample"
        normal = sample(PY, raw)
        mutations = []
        item = deepcopy(normal)
        item["script"] = "rm -rf no"
        mutations.append(item)
        item = deepcopy(normal)
        item["repository"] = "unapproved/private"
        mutations.append(item)
        item = deepcopy(normal)
        item["document"]["path"] = "../private"
        mutations.append(item)
        item = deepcopy(normal)
        item["annotated_tag"]["run"] = "malicious"
        mutations.append(item)
        for item in mutations:
            with self.subTest(item=str(item)[:64]):
                with self.assertRaises(chain.TagChainError):
                    chain.reconcile_tagged_source_chain(PY, item, raw)

    def test_cross_object_sha_and_commit_tree_formats_must_be_consistent(self):
        raw = b"UCIE fake material"
        normal = sample(PY, raw)
        for path, value in (
            (("tag_ref", "object_sha1"), "c"*40),
            (("annotated_tag", "target_sha1"), "d"*40),
            (("commit", "tree_sha1"), "NON_HEX"),
            (("tag_ref", "object_type"), "commit"),
            (("annotated_tag", "target_type"), "tree"),
            (("tag_ref", "ref"), "refs/tags/../../bad"),
            (("annotated_tag", "tag"), "v9.9.9"),
        ):
            forged = deepcopy(normal)
            forged[path[0]][path[1]] = value
            with self.subTest(path=path), self.assertRaises(chain.TagChainError):
                chain.reconcile_tagged_source_chain(PY, forged, raw)

    def test_new_tag_cannot_reuse_old_immutable_annotated_tag(self):
        raw = b"UCIE authored no new tag"
        packet = sample(PY, raw, tag="v3.15.1")
        original_sha = chain.BASELINE_ANCHORS[PY]["tag_object_sha1"]
        packet["tag_ref"]["object_sha1"] = original_sha
        packet["annotated_tag"]["sha1"] = original_sha
        with self.assertRaisesRegex(chain.TagChainError,
                                    "NEW_TAG_REUSED_OLD"):
            chain.reconcile_tagged_source_chain(PY, packet, raw)

    def test_tag_signature_claim_cannot_be_internally_self_contradictory(self):
        raw = b"UCIE fake"
        original = sample(GIT, raw)
        for verified, reason in ((True, "unsigned"), (False, "valid"),
                                 ("true", "valid"), (True, "injected_run")):
            row = deepcopy(original)
            row["annotated_tag"]["verification_verified"] = verified
            row["annotated_tag"]["verification_reason"] = reason
            with self.subTest(row=(verified, reason)):
                with self.assertRaises(chain.TagChainError):
                    chain.reconcile_tagged_source_chain(GIT, row, raw)

    def test_bounded_source_bytes_and_unknown_source_fail_closed(self):
        raw = b"UCIE bytes"
        packet = sample(PY, raw)
        for source, body in ((PY, b""), (PY, "str not bytes"),
                             (PY, b"x"*(chain.MAX_SOURCE_BYTES+1)),
                             ("doc:not-approved/test", raw)):
            with self.subTest(source=source, size=len(body)):
                with self.assertRaises(chain.TagChainError):
                    chain.reconcile_tagged_source_chain(source, packet, body)

    def test_raw_source_content_is_not_returned_and_receipt_is_deterministic(self):
        raw = b"UCIE_PRIVATE_LOOKING_SYNTHETIC_SENTINEL_NOT_PERSONAL_DATA"
        packet = sample(GIT, raw, tag="v2.52.0")
        first = chain.reconcile_tagged_source_chain(GIT, packet, raw)
        second = chain.reconcile_tagged_source_chain(GIT, deepcopy(packet), raw)
        self.assertEqual(first, second)
        self.assertEqual(len(first["receipt_sha256"]), 64)
        self.assertNotIn(raw.decode(), str(first))
        self.assertTrue(first["provider_payload_from_caller_unattested"])
        self.assertEqual(first["network_requests"], 0)
        self.assertEqual(first["operating_database_writes"], 0)

    def test_no_network_or_external_execution_even_new_tag(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("NO_NETWORK")), \
             patch("subprocess.run",
                   side_effect=AssertionError("NO_SUBPROCESS")):
            raw = b"UCIE synthetic"
            out = chain.reconcile_tagged_source_chain(
                PY, sample(PY, raw, tag="v3.15.1"), raw)
        self.assertFalse(out["source_bytes_executed"])
        self.assertFalse(out["other_project_access"])


if __name__ == "__main__":
    unittest.main()
