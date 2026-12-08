"""UCIE SkillBook 002: real safe Git porcelain parser + first-party product QA.

All data are literal synthetic NUL-delimited bytes. No git subprocess, no
repository enumeration, no DB access, no approval and no external publishing.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import json
import subprocess
import unittest
from unittest.mock import patch

from ucie_miner import skillbook_git_porcelain_recipe_v01 as recipe
from ucie_miner import skillbook_git_porcelain_product_v01 as book


class GitPorcelainSkillBook002Tests(unittest.TestCase):
    def test_official_git_source_and_draft_entry(self):
        item = book.build_skillbook()
        self.assertEqual(item["skillbook_id"], book.SKILLBOOK_ID)
        self.assertEqual(item["schema"], book.SCHEMA)
        self.assertEqual(item["library_entry"]["source_id"], "doc:git/git")
        self.assertEqual(item["library_entry"]["source_kind"],
                         "OFFICIAL_PUBLIC_DOCUMENT")
        self.assertEqual(item["library_entry"]["entry_status"],
                         "UNVERIFIED_CANDIDATE_ONLY")
        self.assertEqual(item["source_evidence"]["source_tag"], "v2.51.0")
        self.assertEqual(item["source_evidence"]["source_document_sha256"],
                         book.SOURCE_DOC_SHA256)
        self.assertEqual(len(book.SOURCE_DOC_SHA256), 64)
        self.assertFalse(item["source_evidence"]["runtime_git_binary_version_verified"])
        self.assertFalse(item["export_allowed"])
        self.assertFalse(item["proof_gates"]["independent_test_verified"])
        self.assertFalse(item["proof_gates"]["license_redistribution_approved"])
        self.assertFalse(item["proof_gates"]["security_review_approved"])
        self.assertFalse(item["proof_gates"]["human_approved"])
        self.assertFalse(item["proof_gates"]["signed"])
        self.assertFalse(item["proof_gates"]["published"])

    def test_actual_synthetic_consumer_invokes_real_recipe(self):
        result = book.demonstrate_in_memory_consumer()
        self.assertEqual(result["status"], book.DEMO_OBSERVED)
        self.assertEqual(result["demo_entries"], 4)
        self.assertEqual(result["safe_summary_counts"],
                         {"tracked_changed": 1, "renamed": 1, "copied": 0,
                          "conflicted": 1, "untracked": 1, "ignored": 0})
        self.assertTrue(result["budget_3_rejected"])
        self.assertTrue(result["real_ucie_recipe_executed"])
        self.assertFalse(result["git_subprocess_invoked"])
        self.assertFalse(result["real_repository_inspected"])
        self.assertFalse(result["filename_or_private_data_returned"])
        self.assertFalse(result["independent_qa_verified"])
        self.assertFalse(result["export_allowed"])
        self.assertEqual(result["operating_database_writes"], 0)
        self.assertEqual(result["network_requests"], 0)

    def test_status_count_without_revealing_filename(self):
        payload = b" M private-example.txt\x00?? another-example.txt\x00"
        r = recipe.summarize_porcelain_v1_z(payload)
        self.assertEqual(r["total_entries"], 2)
        self.assertEqual(r["counts"]["tracked_changed"], 1)
        self.assertEqual(r["counts"]["untracked"], 1)
        self.assertNotIn("private-example", str(r))
        self.assertNotIn("another-example", str(r))
        self.assertFalse(r["filenames_or_content_returned"])
        self.assertTrue(r["untrusted_path_bytes_discarded"])

    def test_git_z_rename_copy_take_two_paths_but_each_count_one(self):
        r = recipe.summarize_porcelain_v1_z(
            b"R  renamed-destination\x00old-source\x00"
            b"C  copy-destination\x00copy-source\x00", max_entries=2)
        self.assertEqual(r["total_entries"], 2)
        self.assertEqual(r["counts"]["renamed"], 1)
        self.assertEqual(r["counts"]["copied"], 1)
        for hidden in ("renamed-destination", "old-source",
                       "copy-destination", "copy-source"):
            self.assertNotIn(hidden, str(r))

    def test_zero_entries_and_ignored_status_explicit(self):
        empty = recipe.summarize_porcelain_v1_z(b"")
        self.assertEqual(empty["total_entries"], 0)
        self.assertTrue(all(value == 0 for value in empty["counts"].values()))
        status = recipe.summarize_porcelain_v1_z(
            b"!! ignored-dir/\x00?? untracked\x00")
        self.assertEqual(status["counts"]["ignored"], 1)
        self.assertEqual(status["counts"]["untracked"], 1)

    def test_64_entries_inclusive_65_fails_closed(self):
        records = b"".join(
            b" M file_" + str(i).encode("ascii") + b"\x00" for i in range(65))
        first = recipe.summarize_porcelain_v1_z(records[:-len(b" M file_64\x00")])
        self.assertEqual(first["total_entries"], 64)
        with self.assertRaises(recipe.PorcelainSummaryError):
            recipe.summarize_porcelain_v1_z(records)
        with self.assertRaises(recipe.PorcelainSummaryError):
            recipe.summarize_porcelain_v1_z(
                records[:-len(b" M file_64\x00")], max_entries=63)

    def test_missing_terminator_or_rename_source_is_denied(self):
        for data in (
            b" M lost.txt",
            b"R  new.txt\x00",
            b"C  new.txt\x00",
            b" M x.txt\x00?? later.txt",
            b" R x.txt\x00",
        ):
            with self.subTest(data=data):
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(data)

    def test_invalid_status_and_non_porcelain_v1_rejected(self):
        for data in (
            b"## main\x00",
            b"XY bad\x00",
            b"   blank\x00",
            b"M changed\x00",
            b"?  path\x00",
            b"\x00",
        ):
            with self.subTest(data=data):
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(data)

    def test_ambiguous_paths_and_traversal_blocked(self):
        for path in (
            b"/root", b"../parent", b"sub/../entry", b"sub//entry",
            b"C:\\windows", b"sub\\different", b".", b"..", b"sub/.",
            b"sub/..", b"verylong" * 180
        ):
            with self.subTest(case=path[:20]):
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(b"?? " + path + b"\x00")

    def test_untrusted_long_or_nonbytes_input_fails_closed(self):
        for value in (b"x" * 8193, bytearray(b" M x\x00"), " M x\x00", None):
            with self.subTest(input_type=type(value).__name__):
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(value)
        for budget in (0, 65, True, 1.2, "4"):
            with self.subTest(budget=budget):
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(b"", max_entries=budget)

    def test_unicode_and_newline_name_bytes_not_returned(self):
        r = recipe.summarize_porcelain_v1_z(
            b" M " + "한글\nline".encode("utf-8") + b"\x00")
        self.assertEqual(r["total_entries"], 1)
        self.assertNotIn("한글", str(r))
        self.assertNotIn("line", str(r))

    def test_default_preview_never_calls_recipe(self):
        with patch.object(book, "demonstrate_in_memory_consumer",
                          side_effect=AssertionError("preview called recipe")):
            text = StringIO()
            with redirect_stdout(text):
                code = book.main([])
        self.assertEqual(code, 0)
        result = json.loads(text.getvalue())
        self.assertEqual(result["status"], book.DEMO_PREVIEW)
        self.assertFalse(result["demo_executed"])
        self.assertFalse(result["export_allowed"])

    def test_manual_cli_no_repository_or_git_execution(self):
        with patch.object(subprocess, "run",
                          side_effect=AssertionError("git subprocess forbidden")):
            capture = StringIO()
            with redirect_stdout(capture):
                code = book.main(["--run-synthetic-demo"])
        self.assertEqual(code, 0)
        result = json.loads(capture.getvalue())
        self.assertEqual(result["status"], book.DEMO_OBSERVED)
        self.assertEqual(result["demo_entries"], 4)
        self.assertEqual(result["network_requests"], 0)
        self.assertFalse(result["git_subprocess_invoked"])
        self.assertFalse(result["export_allowed"])

    def test_cli_unknown_arguments_deny_external_paths(self):
        for args in (
            ["--repository", "D:/UCIE"],
            ["--scan", "C:/private"],
            ["--run-synthetic-demo", "--release"],
        ):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                book.main(args)

    def test_forged_approval_cannot_pass_consumer_contract(self):
        invalid = book.build_skillbook()
        invalid["proof_gates"]["independent_test_verified"] = True
        with patch.object(book, "build_skillbook", return_value=invalid), \
             patch.object(book, "summarize_porcelain_v1_z",
                          side_effect=AssertionError("forged approval reached recipe")):
            with self.assertRaises(book.GitSkillBookError):
                book.demonstrate_in_memory_consumer()

    def test_source_registry_contract_is_reused(self):
        item = book.build_skillbook()
        self.assertEqual(item["machine_skill_contract"]["callable"],
                         "ucie_miner.skillbook_git_porcelain_recipe_v01."
                         "summarize_porcelain_v1_z")
        self.assertEqual(item["library_entry"]["evidence_sha256"],
                         book.SOURCE_DOC_SHA256)
        self.assertFalse(item["machine_skill_contract"]["runtime_execution_by_catalog"])
        self.assertFalse(item["machine_skill_contract"]["external_code_execution"])
        self.assertFalse(item["consumer_pilot"]["accepts_repository_or_path_parameter"])
        self.assertFalse(item["consumer_pilot"]["executes_from_browser"])


    def test_first_and_second_books_share_search_without_cross_approval(self):
        from ucie_miner import skillbook_product_v01 as catalog
        listing = catalog.search_skillbooks(query="")
        self.assertEqual(listing["total"], 2)
        self.assertEqual(
            {x["skillbook_id"] for x in listing["items"]},
            {catalog.SKILLBOOK_ID, book.SKILLBOOK_ID})
        self.assertEqual(
            catalog.search_skillbooks(query="scandir")["total"], 1)
        self.assertEqual(
            catalog.search_skillbooks(query="porcelain")["items"][0][
                "skillbook_id"], book.SKILLBOOK_ID)
        self.assertEqual(catalog.search_skillbooks(query="Git")["total"], 1)
        self.assertEqual(catalog.search_skillbooks(query="Python")["total"], 2)
        self.assertEqual(catalog.get_skillbook(book.SKILLBOOK_ID)["schema"],
                         book.SCHEMA)
        self.assertFalse(catalog.get_skillbook(book.SKILLBOOK_ID)["export_allowed"])
        self.assertFalse(catalog.get_skillbook(catalog.SKILLBOOK_ID)["export_allowed"])

    def test_second_book_reuses_existing_federated_catalog_and_readonly_html(self):
        from pathlib import Path
        from ucie_miner import skillbook_catalog_union_v01 as federated
        from ucie_miner import library_browser_skillbook_v01 as ui
        from ucie_miner import skillbook_product_v01 as catalog

        def no_w04(*_args, **_kwargs):
            self.fail("Git SkillBook-only search must not read operating W04")
        root = Path("/synthetic/ucie")
        opts = federated.parse_filters("q=Git&shelf=skillbooks")
        result = federated.search_federated(
            root, filters=opts, public_reader=no_w04)
        self.assertEqual(result["public_shelf_status"], "NOT_REQUESTED")
        self.assertEqual(len(result["skillbooks"]), 1)
        self.assertEqual(result["skillbooks"][0]["skillbook_id"],
                         book.SKILLBOOK_ID)
        self.assertEqual(result["public_evidence_candidates"], [])
        html = federated.render_federated(result)
        self.assertIn(
            'href="/skillbooks/' + book.SKILLBOOK_ID + '"', html)
        detail = ui.render_chapter(catalog.get_skillbook(book.SKILLBOOK_ID))
        self.assertIn("공식 Git 문서", detail)
        self.assertIn(book.SOURCE_DOC_SHA256, detail)
        self.assertIn("--run-synthetic-demo", detail)
        self.assertIn(
            'href="/skillbooks/' + book.SKILLBOOK_ID + '.json"', detail)
        self.assertIn("외부 패키지 반출 불가", detail)
        self.assertFalse(result["export_allowed"])
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_database_writes"], 0)

    def test_git_domain_filters_do_not_mix_python_book(self):
        from pathlib import Path
        from ucie_miner import skillbook_catalog_union_v01 as federated
        for domain, expected in (("Git", book.SKILLBOOK_ID),
                                 ("Python", "UCIE-SKILLBOOK-PY-SCANDIR-001")):
            with self.subTest(domain=domain):
                filters = federated.parse_filters(
                    "shelf=skillbooks&kind=REUSABLE_SKILL&domain=" + domain)
                result = federated.search_federated(
                    Path("/synthetic/ucie"), filters=filters,
                    public_reader=lambda *_a, **_k:
                        self.fail("read W04 not authorized"))
                self.assertEqual(len(result["skillbooks"]), 1)
                self.assertEqual(result["skillbooks"][0]["skillbook_id"],
                                 expected)

    def test_readonly_browser_does_not_execute_git_pilot(self):
        from ucie_miner import library_browser_skillbook_v01 as ui
        with patch.object(
                book, "demonstrate_in_memory_consumer",
                side_effect=AssertionError("GET must never execute Git demo")):
            detail = ui.render_chapter(book.build_skillbook())
        self.assertIn("기계 판독 계약", detail)
        self.assertIn("Git 기술 자산 초안", detail)
        altered = book.build_skillbook()
        altered["proof_gates"]["published"] = True
        from ucie_miner.skillbook_product_v01 import SkillBookProductError
        with self.assertRaises(SkillBookProductError):
            ui.render_chapter(altered)


class GitFieldBudgetTests(unittest.TestCase):
    def test_field_preflight_preserves_rename_copy_boundary(self):
        for kind, category in ((b"R ", "renamed"), (b"C ", "copied")):
            payload = b"".join(kind + b" dst" + str(i).encode("ascii") + b"\x00src" + str(i).encode("ascii") + b"\x00" for i in range(64))
            with self.subTest(category=category):
                self.assertEqual(payload.count(b"\x00"), 128)
                report = recipe.summarize_porcelain_v1_z(payload)
                self.assertEqual(report["total_entries"], 64)
                self.assertEqual(report["counts"][category], 64)
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(payload + b" M over\x00")
                with self.assertRaises(recipe.PorcelainSummaryError):
                    recipe.summarize_porcelain_v1_z(payload, max_entries=63)

    def test_impossible_field_count_rejected_before_path_parsing(self):
        for payload, budget in ((b" M x\x00" + b"\x00"*8190, 64),
                                (b" M x\x00"*1600, 64),
                                (b" M x\x00\x00\x00", 1)):
            # Keep each sample in the byte budget so the field gate is tested.
            payload = payload[:recipe.MAX_BYTES]
            with self.subTest(budget=budget, size=len(payload)), patch.object(
                    recipe, "_opaque_relative_name", side_effect=AssertionError("field gate too late")):
                with self.assertRaisesRegex(recipe.PorcelainSummaryError, "field budget exceeded"):
                    recipe.summarize_porcelain_v1_z(payload, max_entries=budget)
                if budget == 64:
                    report = recipe.classify_status_capture(
                        0, payload, b"", capture_complete=True, argv_suffix=recipe.STATUS_CAPTURE_ARGS)
                    self.assertEqual(report["result"], "STATUS_FORMAT_OR_BUDGET_REJECTED")
                    self.assertIsNone(report["counts"])

    def test_field_bound_does_not_replace_entry_or_syntax_bound(self):
        with self.assertRaisesRegex(recipe.PorcelainSummaryError, "entry budget exceeded"):
            recipe.summarize_porcelain_v1_z(b" M x\x00 M y\x00", max_entries=1)
        with self.assertRaisesRegex(recipe.PorcelainSummaryError, "missing second"):
            recipe.summarize_porcelain_v1_z(b"R  dst\x00", max_entries=1)
        with self.assertRaises(recipe.PorcelainSummaryError):
            recipe.summarize_porcelain_v1_z(b" M x\x00\x00", max_entries=1)



if __name__ == "__main__":
    unittest.main()
