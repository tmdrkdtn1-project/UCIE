"""Real existing W01/W02 compiler and federated review-shelf acceptance.

Run only in an isolated exact-head UCIE checkout; no live service or DB.
"""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from ucie_miner import skillbook_structured_receipt_review_v01 as asset
from ucie_miner import skillbook_editorial_production_v01 as editorial
from ucie_miner import skillbook_catalog_union_v01 as catalog

ROOT = Path(__file__).resolve().parents[1]


class StructuredReceiptEditorialIntegrationTests(unittest.TestCase):
    def test_existing_compiler_produces_stable_human_machine_assets(self):
        first = asset.build_review_handoff()
        self.assertEqual(first, asset.build_review_handoff())
        draft = json.loads(first["machine_json"])
        self.assertEqual(draft["status"], "EDITORIAL_CANDIDATE_REVIEW_PENDING_NO_GO")
        self.assertEqual(len(draft["chapters"]), 5)
        self.assertEqual(len(draft["sources"]), 2)
        self.assertEqual(sha256(first["human_markdown"]).hexdigest(),
                         first["receipt"]["human_markdown_sha256"])
        self.assertEqual(sha256(first["machine_json"]).hexdigest(),
                         first["receipt"]["machine_json_sha256"])
        for key in ("human_approved", "independent_qa_verified", "export_allowed",
                    "source_content_verified", "rights_approved"):
            self.assertIs(first["receipt"][key], False)
        self.assertEqual(first["receipt"]["operating_database_writes"], 0)

    def test_existing_catalog_search_and_detail_share_same_draft(self):
        record = asset.build_editorial_record()
        draft = editorial.compile_review_draft(record)
        def deny_public(*args, **kwargs):
            self.fail("review-only shelf must not read the public database")
        result = catalog.search_federated(
            ROOT, filters=catalog.parse_filters("q=STRUCTURED_PROCESS_RECEIPT_REVIEW"),
            editorial_records=(record,), public_reader=deny_public)
        matches = result["editorial_review_candidates"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["draft_sha256"], draft["draft_sha256"])
        self.assertFalse(matches[0]["source_content_verified"])
        self.assertFalse(matches[0]["export_allowed"])
        detail = catalog.inspect_review_candidate(
            draft["draft_sha256"], editorial_records=(record,))
        self.assertEqual(detail["candidate"], draft)
        self.assertEqual(detail["approved_items"], 0)
        self.assertEqual(detail["network_requests"], 0)
        self.assertEqual(detail["operating_database_writes"], 0)
        self.assertFalse(detail["machine_contract_executed"])

    def test_wrong_source_and_forged_approval_rejected(self):
        record = asset.build_editorial_record()
        record["sources"][0]["source_id"] = "repo:unknown/not-approved"
        with self.assertRaises(editorial.EditorialDraftError):
            editorial.compile_review_draft(record)
        record = asset.build_editorial_record()
        record["export_allowed"] = True
        with self.assertRaises(editorial.EditorialDraftError):
            editorial.compile_review_draft(record)
