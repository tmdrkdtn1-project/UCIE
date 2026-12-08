"""Exact default shelf integration and loopback HTTP acceptance.

Read-only UCIE-owned test data. Run in an isolated checkout; no live service.
"""
from http.server import HTTPServer
import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from ucie_miner import skillbook_catalog_union_v01 as catalog
from ucie_miner import skillbook_editorial_production_v01 as editorial
from ucie_miner import skillbook_structured_receipt_review_v01 as asset


class DefaultReceiptShelfTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("/UCIE_SYNTHETIC_NO_EXISTING_OWNER_TREE")
        self.pilot = editorial.compose_curated_two_book_pilot()
        self.new = editorial.compile_review_draft(asset.build_editorial_record())

    def deny_public(self, *args, **kwargs):
        self.fail("default review-only shelf attempted W04/database read")

    def search(self, query=""):
        return catalog.search_federated(
            self.root, filters=catalog.parse_filters(urlencode({"q": query})),
            public_reader=self.deny_public)

    def test_default_contains_both_unapproved_exact_revisions(self):
        report = self.search()
        matches = report["editorial_review_candidates"]
        self.assertEqual({r["draft_sha256"] for r in matches}, {
            self.pilot["draft_sha256"], self.new["draft_sha256"]})
        self.assertEqual(len(matches), 2)
        for row in matches:
            self.assertFalse(row["export_allowed"])
            self.assertFalse(row["human_approved"])
            self.assertFalse(row["independent_qa_verified"])
        self.assertEqual(report["approved_packages"], 0)
        self.assertEqual(report["network_requests"], 0)
        self.assertEqual(report["operating_database_writes"], 0)

    def test_aliases_resolve_new_draft_and_preserve_old_search(self):
        for query in ("STRUCTURED_PROCESS_RECEIPT_REVIEW", "subprocess",
                      "stderr", "cp949", "\uc778\ucf54\ub529", "\ud45c\uc900\uc624\ub958"):
            with self.subTest(query=query):
                report = self.search(query)
                self.assertIn(self.new["draft_sha256"], {
                    row["draft_sha256"] for row in report["editorial_review_candidates"]})
        for query in ("BOUNDED_METADATA", "scandir", "Git"):
            self.assertIn(self.pilot["draft_sha256"], {
                row["draft_sha256"] for row in self.search(query)["editorial_review_candidates"]})

    def test_git_domain_query_excludes_unrelated_prose_not_real_references(self):
        text = catalog._editorial_search_text(
            self.new, {"topic": self.new["topic"],
                       "source_ids": [s["source_id"] for s in self.new["sources"]]})
        # Preserve the source text and demonstrate the original false match.
        self.assertIn("legitimately", text)
        self.assertIn("git", text)
        for query in ("Git", "git", "GIT"):
            with self.subTest(query=query):
                report = self.search(query)
                self.assertEqual({r["draft_sha256"] for r in
                                  report["editorial_review_candidates"]},
                                 {self.pilot["draft_sha256"]})
                self.assertEqual(report["public_shelf_status"], "NOT_REQUESTED")
        self.assertIn(self.new["draft_sha256"], {
            r["draft_sha256"] for r in self.search("PowerShell")["editorial_review_candidates"]})
        self.assertEqual({r["draft_sha256"] for r in
                          self.search("Python")["editorial_review_candidates"]},
                         {self.pilot["draft_sha256"], self.new["draft_sha256"]})

    def test_detail_and_legacy_no_id_and_explicit_only(self):
        self.assertEqual(catalog.inspect_review_candidate()["candidate"], self.pilot)
        view = catalog.inspect_review_candidate(self.new["draft_sha256"])
        self.assertEqual(view["candidate"], self.new)
        self.assertFalse(view["source_content_independently_verified"])
        self.assertFalse(view["export_allowed"])
        self.assertEqual(view["approved_items"], 0)
        self.assertTrue(all(r["status"] == "NOT_AN_OFFICIAL_DOCUMENT_ROUTE"
                            for r in view["source_observation_statuses"]))
        explicit = catalog.search_federated(
            self.root, filters=catalog.parse_filters(""),
            editorial_records=(asset.build_editorial_record(),),
            public_reader=self.deny_public)
        self.assertEqual([r["draft_sha256"] for r in explicit["editorial_review_candidates"]],
                         [self.new["draft_sha256"]])

    def test_loopback_search_detail_and_legacy_bookmark(self):
        handler = catalog.make_handler(self.root, public_reader=self.deny_public)
        with HTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever,
                                      kwargs={"poll_interval": 0.05}, daemon=True)
            thread.start()
            prefix = "http://127.0.0.1:" + str(server.server_port)
            def read(path):
                with urlopen(prefix + path, timeout=8) as response:
                    self.assertEqual(response.status, 200)
                    return response.read().decode("utf-8", errors="strict")
            try:
                html = read("/catalog?" + urlencode({"q": "\uc778\ucf54\ub529"}))
                self.assertIn("/catalog/review?id=" + self.new["draft_sha256"], html)
                data = json.loads(read("/catalog/review.json?id=" + self.new["draft_sha256"]))
                self.assertEqual(data["candidate"]["draft_sha256"], self.new["draft_sha256"])
                self.assertFalse(data["export_allowed"])
                legacy = json.loads(read("/catalog/review.json"))
                self.assertEqual(legacy["candidate"]["draft_sha256"], self.pilot["draft_sha256"])
                with self.assertRaises(HTTPError) as caught:
                    read("/catalog/review.json?id=" + "0" * 64)
                self.assertEqual(caught.exception.code, 400)
                caught.exception.close()
            finally:
                server.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
