"""UCIE B4 full-document digest proof and scoped semantic HOLD tests.

All execution fixtures are original UCIE-authored tiny in-memory strings.
We do not redistribute or execute the upstream full source documents.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b4_full_source_revision_proof_v01 as mod


PY_OLD = (
    "UCIE SYNTHETIC_HEADER\n.. function:: scandir(path='.')\n"
    "   Original UCIE fixture documentation.\n"
    "   An existing sentence about iterator lifecycle.\n\n"
    "   Common undisturbed paragraph.\n"
    ".. class:: DirEntry\nUCIE SYNTHETIC_FOOTER\n"
)
PY_NOTICE = (
    "   Sharing a :func:" + chr(96) + "scandir" + chr(96) +
    " iterator between threads is reviewed here.\n"
    "   iterator, but it is subject to race conditions.\n"
    "   which entries each thread receives is unspecified.\n"
    "   closing the iterator while another thread is iterating ends that iteration early.\n"
    "\n"
)
PY_NEW = PY_OLD.replace(
    "   Common undisturbed paragraph.\n",
    PY_NOTICE + "   Common undisturbed paragraph.\n",
)
GIT_OLD = (
    "UCIE SYNTHETIC_HEADER\nPorcelain Format Version 1\n"
    "The user's color.status does not change fields.\n"
    "An old 'from \\-> to' field ends with NUL.\n"
    "Porcelain Format Version 2\nUCIE SYNTHETIC_FOOTER\n"
)
GIT_NEW = (
    "UCIE SYNTHETIC_HEADER\nPorcelain Format Version 1\n"
    "The user's " + chr(96) + "color.status" + chr(96) +
    " does not change fields.\n"
    "An old " + chr(96) + "from -> to" + chr(96) +
    " field ends with _NUL_.\n"
    "Porcelain Format Version 2\nUCIE SYNTHETIC_FOOTER\n"
)


def _fake_meta(source_id: str, old: bytes, new: bytes):
    pin = deepcopy(mod.PINNED_MATERIAL[source_id])
    for key, payload in (("old", old), ("new", new)):
        pin[key]["byte_count"] = len(payload)
        pin[key]["sha256"] = sha256(payload).hexdigest()
        pin[key]["git_blob_sha1"] = mod._git_blob(payload)
    revisions = deepcopy(mod.PINNED_MATERIAL)
    revisions[source_id] = pin
    deltas = deepcopy(mod.OBSERVED_DELTAS)
    deltas[source_id]["old_blob"] = pin["old"]["git_blob_sha1"]
    deltas[source_id]["new_blob"] = pin["new"]["git_blob_sha1"]
    case = {
        "source_id": source_id,
        "case_id": ("UCIE-SKILLBOOK-PY-SCANDIR-001"
                    if source_id == mod.PY
                    else "UCIE-SKILLBOOK-GIT-PORCELAIN-002"),
        "capsule_id": "UCIE-B1-SYNTHETIC_CAPSULE",
        "baseline_capsule_sha256": "a" * 64,
        "old_tag": pin["old"]["tag"], "new_tag": pin["new"]["tag"],
        "baseline_source_sha256": pin["old"]["sha256"],
        "old_source_git_blob_sha1": pin["old"]["git_blob_sha1"],
        "new_source_git_blob_sha1_provider_observed":
            pin["new"]["git_blob_sha1"],
        "chapter_candidate": {
            "chapter_id": ("UCIE_B4_SCANDIR_THREAD_SHARING_LIMIT_REVIEW_V01"
                           if source_id == mod.PY else
                           "UCIE_B4_GIT_PORCELAIN_V1_Z_VERSION_REVIEW_V01"),
            "claim_type": "UCIE_AUTHORED_REVIEW_ONLY",
            "original_ucie_guidance": "UCIE-authored original safe bounded recipe.",
            "applicability": "Review a bounded synthetic source change only.",
            "counterexample": "Do not infer native upstream behavior from metadata.",
            "actual_source_change_accepted": False,
            "version_change_approved": False,
        },
    }
    parent = {
        "skillbook_id": "UCIE-SKILLBOOK-B4-TRANSFER-BOUNDARY-004",
        "content_sha256": "b"*64, "export_allowed": False,
    }
    return revisions, deltas, case, parent


@contextmanager
def _synthetic(source_id: str, old: bytes, new: bytes):
    revisions, deltas, case, parent = _fake_meta(source_id, old, new)
    with patch.object(mod, "PINNED_MATERIAL", revisions), \
         patch.object(mod, "OBSERVED_DELTAS", deltas), \
         patch.object(mod, "_linked_cases",
                      return_value=((case,), parent)):
        yield


class B4FullSourceRevisionTests(TestCase):
    def test_actual_public_source_digests_are_pinned_without_source_copies(self):
        pairs = {
            mod.PY: (
                "9d78f43c4d521c1adfe339731628feadc834728ff09112c29e63ebc09406c45a",
                "559d2148fcef306996670c2dc2af8b3e5d569f96f472901a81bb50da35ab4075",
            ),
            mod.GIT: (
                "1cdd1c7339dfc64093687b6e072d59feee584b8639c0203ece0a1150ce23d325",
                "3d4ef22e3c74d417c7ba2fce01f6b1905ee8946a88e8e8610700ab09e9d9aa7f",
            ),
        }
        self.assertEqual(set(mod.PINNED_MATERIAL), {mod.PY, mod.GIT})
        for source_id, (old, new) in pairs.items():
            with self.subTest(source=source_id):
                pins = mod.PINNED_MATERIAL[source_id]
                self.assertEqual(pins["old"]["sha256"], old)
                self.assertEqual(pins["new"]["sha256"], new)
                self.assertNotEqual(old, new)
                self.assertEqual(len(pins["old"]["git_blob_sha1"]), 40)
                self.assertEqual(len(pins["new"]["git_blob_sha1"]), 40)

    def test_git_blob_hash_matches_known_git_fixture(self):
        self.assertEqual(mod._git_blob(b"abc"),
                         "f2ba8f84ab5c1bce84a7b441cb1959cfc7093b7f")

    def test_python_exact_scoped_notice_addition_is_not_runtime_proof(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        with _synthetic(mod.PY, old, new):
            report = mod.review_full_source_revision(mod.PY, old, new)
        self.assertEqual(report["status"],
                         "FULL_SOURCE_BYTES_PIN_MATCHED_SCOPED_REVIEW_ONLY_HOLD")
        self.assertEqual(report["document_scope_change_classification"],
                         "SCANDIR_THREAD_SHARING_CAUTION_INSERTION_SCOPED_ONLY")
        self.assertEqual(report["document_scope_details"]["scoped_added_lines"], 5)
        self.assertEqual(report["document_scope_details"]["scoped_removed_lines"], 0)
        self.assertFalse(report["native_new_version_runtime_tested"])
        self.assertFalse(report["source_provider_api_origin_independently_attested"])

    def test_git_scoped_markup_normalizes_without_runtime_approval(self):
        old, new = GIT_OLD.encode(), GIT_NEW.encode()
        with _synthetic(mod.GIT, old, new):
            report = mod.review_full_source_revision(mod.GIT, old, new)
        self.assertEqual(report["document_scope_change_classification"],
                         "PORCELAIN_V1_SCOPED_MARKUP_NORMALIZED_EQUAL_ONLY")
        self.assertTrue(report["document_scope_details"][
            "scoped_normalization_equal"])
        self.assertFalse(report["document_scope_details"][
            "full_git_executable_behavior_equivalent"])
        self.assertFalse(report["customer_release_approved"])

    def test_bytes_tamper_and_truncation_fail_closed_before_diff(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        with _synthetic(mod.PY, old, new):
            for a,b in (
                (old[:-1], new), (old, new[:-1]),
                (old, new + b"!"), (old[:3]+b"x"+old[4:], new),
                (old, new[:3]+b"x"+new[4:]),
            ):
                with self.subTest(old_len=len(a), new_len=len(b)):
                    with self.assertRaisesRegex(mod.FullSourceDeltaError,
                                                "SOURCE_BYTES_DO_NOT_MATCH"):
                        mod.review_full_source_revision(mod.PY, a, b)

    def test_input_type_budget_and_unknown_source_fail_closed(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        with _synthetic(mod.PY, old, new):
            for source, a, b in (
                ("doc:unapproved/private", old, new),
                (mod.PY, "string not bytes", new),
                (mod.PY, old, None),
                (mod.PY, old, b"x"*(mod.MAX_SOURCE_BYTES+1)),
                (mod.PY, bytearray(old), new),
            ):
                with self.subTest(source=source, value=str(type(a))):
                    with self.assertRaises(mod.FullSourceDeltaError):
                        mod.review_full_source_revision(source, a, b)

    def test_actual_live_first_party_pins_link_to_original_b4_chapters(self):
        cases, book = mod._linked_cases()
        self.assertEqual(len(cases), 2)
        self.assertFalse(book["export_allowed"])
        for case in cases:
            with self.subTest(source=case["source_id"]):
                known = mod.PINNED_MATERIAL[case["source_id"]]
                self.assertEqual(case["baseline_source_sha256"],
                                 known["old"]["sha256"])
                self.assertEqual(case["old_source_git_blob_sha1"],
                                 known["old"]["git_blob_sha1"])
                self.assertEqual(case["new_source_git_blob_sha1_provider_observed"],
                                 known["new"]["git_blob_sha1"])
                self.assertEqual(case["chapter_candidate"]["claim_type"],
                                 "UCIE_AUTHORED_REVIEW_ONLY")

    def test_source_document_drift_prevents_execution(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        revisions, deltas, case, parent = _fake_meta(mod.PY, old, new)
        case["old_source_git_blob_sha1"] = "f"*40
        with patch.object(mod, "PINNED_MATERIAL", revisions), \
             patch.object(mod, "OBSERVED_DELTAS", deltas), \
             patch.object(mod, "_linked_cases", return_value=((case,), parent)), \
             patch.object(mod, "_verify_material",
                          side_effect=AssertionError("NO_RAW_REVIEW")):
            with self.assertRaisesRegex(mod.FullSourceDeltaError,
                                        "EXACT_CASE_OR_SOURCE_PIN_DRIFT"):
                mod.review_full_source_revision(mod.PY, old, new)

    def test_wrong_repository_or_path_is_not_approved(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        revisions, deltas, case, parent = _fake_meta(mod.PY, old, new)
        revisions[mod.PY]["repository"] = "unknown/copy"
        with patch.object(mod, "PINNED_MATERIAL", revisions), \
             patch.object(mod, "OBSERVED_DELTAS", deltas), \
             patch.object(mod, "_linked_cases", return_value=((case,), parent)):
            with self.assertRaisesRegex(mod.FullSourceDeltaError,
                                        "SOURCE_ID_PATH_DRIFT"):
                mod.review_full_source_revision(mod.PY, old, new)

    def test_unexpected_semantic_edit_is_unclassified_not_auto_pass(self):
        old = PY_OLD.encode()
        new = PY_OLD.replace(
            "Original UCIE fixture documentation.",
            "Unexpected unsafe semantic change.",
        ).encode()
        with _synthetic(mod.PY, old, new):
            result = mod.review_full_source_revision(mod.PY, old, new)
        self.assertEqual(result["status"],
                         "FULL_SOURCE_BYTES_PIN_MATCHED_SCOPE_UNCLASSIFIED_HOLD")
        self.assertEqual(result["document_scope_change_classification"],
                         "SCANDIR_SCOPE_CHANGE_UNCLASSIFIED_HOLD")
        self.assertFalse(result["human_approved"])

    def test_git_actual_semantic_edit_not_normalized_away(self):
        old = GIT_OLD.encode()
        new = GIT_NEW.replace("ends with _NUL_", "ends with a newline").encode()
        with _synthetic(mod.GIT, old, new):
            out = mod.review_full_source_revision(mod.GIT, old, new)
        self.assertEqual(out["status"],
                         "FULL_SOURCE_BYTES_PIN_MATCHED_SCOPE_UNCLASSIFIED_HOLD")
        self.assertFalse(out["document_scope_details"][
            "scoped_normalization_equal"])

    def test_missing_document_heading_is_review_error(self):
        with self.assertRaisesRegex(mod.FullSourceDeltaError,
                                    "EXPECTED_UNIQUE_DOCUMENT_SECTION"):
            mod._python_scandir_delta("not os docs", "not os docs")

    def test_case_identifier_and_parent_sha_are_deterministic(self):
        old, new = GIT_OLD.encode(), GIT_NEW.encode()
        with _synthetic(mod.GIT, old, new):
            a = mod.review_full_source_revision(mod.GIT, old, new)
            b = mod.review_full_source_revision(mod.GIT, old, new)
        self.assertEqual(a, b)
        self.assertEqual(len(a["receipt_sha256"]), 64)
        self.assertTrue(a["capsule_id"].startswith("UCIE-B1-"))
        self.assertEqual(a["b4_parent_skillbook_id"],
                         "UCIE-SKILLBOOK-B4-TRANSFER-BOUNDARY-004")

    def test_no_source_content_is_echoed_or_executed(self):
        old, new = GIT_OLD.encode(), GIT_NEW.encode()
        with _synthetic(mod.GIT, old, new), \
             patch("subprocess.run",
                   side_effect=AssertionError("NO_SUBPROCESS")), \
             patch("urllib.request.urlopen",
                   side_effect=AssertionError("NO_NETWORK")), \
             patch("sqlite3.connect",
                   side_effect=AssertionError("NO_SQLITE")):
            result = mod.review_full_source_revision(mod.GIT, old, new)
        self.assertNotIn("UCIE SYNTHETIC_HEADER", str(result))
        self.assertFalse(result["source_bytes_executed"])
        self.assertFalse(result["export_allowed"])
        self.assertFalse(result["persistent_journal_written"])
        self.assertEqual(result["operating_database_writes"], 0)

    def test_source_approval_and_qa_flags_remain_closed(self):
        old, new = PY_OLD.encode(), PY_NEW.encode()
        with _synthetic(mod.PY, old, new):
            result = mod.review_full_source_revision(mod.PY, old, new)
        for key in (
            "source_provider_api_origin_independently_attested",
            "annotated_tag_signature_independently_verified",
            "native_new_version_runtime_tested",
            "independent_qa_verified", "rights_approved",
            "human_approved", "skillbook_changed", "export_allowed",
            "customer_release_approved", "source_bytes_executed",
            "persistent_journal_written", "other_project_access",
        ):
            self.assertIs(result[key], False, key)


if __name__ == "__main__":
    import unittest
    unittest.main()
