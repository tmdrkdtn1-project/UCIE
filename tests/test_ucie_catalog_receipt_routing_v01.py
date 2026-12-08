"""Unit-test editorial routing without external I/O or approved-status claims.

Compiler inputs/outputs here are synthetic stubs, not real source evidence.
Real compiler, shelf and HTTP acceptance is a separate integration test.
"""
from copy import deepcopy
import unittest
from unittest.mock import patch

from ucie_miner import skillbook_catalog_union_v01 as catalog
from ucie_miner import skillbook_structured_receipt_review_v01 as asset


class ReceiptCatalogRoutingTests(unittest.TestCase):
    def setUp(self):
        self.pilot = self.draft(catalog.DEFAULT_REVIEW_TOPIC, 'f' * 64)
        self.receipt = self.draft(catalog.STRUCTURED_RECEIPT_TOPIC, '1' * 64)
        self.input = {'synthetic': 'receipt-authoring-input'}
        for module, key, value in (
                (catalog.editorial, 'compose_curated_two_book_pilot', self.pilot),
                (catalog.editorial, 'compile_review_draft', self.receipt),
                (asset, 'build_editorial_record', self.input)):
            patcher = patch.object(module, key, return_value=value)
            mocked = patcher.start()
            setattr(self, key, mocked)
            self.addCleanup(patcher.stop)

    @staticmethod
    def draft(topic, digest):
        return {'topic': topic, 'draft_sha256': digest,
                'status': 'EDITORIAL_CANDIDATE_REVIEW_PENDING_NO_GO',
                'export_allowed': False, 'human_approved': False,
                'source_digest_independently_verified': False,
                'chapters': [{'text': 'Synthetic chapter only'}]}

    def test_default_adds_both_drafts_sorted_and_compiled_once(self):
        drafts = catalog._editorial_drafts()
        self.assertEqual(drafts, [self.receipt, self.pilot])
        self.compose_curated_two_book_pilot.assert_called_once_with()
        self.build_editorial_record.assert_called_once_with()
        self.compile_review_draft.assert_called_once_with(self.input)

    def test_explicit_inputs_do_not_append_defaults(self):
        own = {'synthetic': 'explicit'}
        self.assertEqual(catalog._editorial_drafts((own,)), [self.receipt])
        self.compose_curated_two_book_pilot.assert_not_called()
        self.build_editorial_record.assert_not_called()
        self.compile_review_draft.assert_called_once_with(own)

    def test_explicit_input_bounds_retained(self):
        for invalid in ([], (), (1, 2, 3, 4, 5), {'record': self.input}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(catalog.FederationError):
                    catalog._editorial_drafts(invalid)
        self.compile_review_draft.assert_not_called()

    def test_invalid_default_compile_fails_closed(self):
        self.compile_review_draft.side_effect = catalog.editorial.EditorialDraftError('fixture')
        with self.assertRaisesRegex(catalog.FederationError, 'unverified editorial record'):
            catalog._editorial_drafts()

    def test_approval_and_duplicate_gates_retained(self):
        for field, value in (('export_allowed', True), ('human_approved', True),
                             ('source_digest_independently_verified', True),
                             ('status', 'APPROVED')):
            draft = deepcopy(self.receipt)
            draft[field] = value
            self.compile_review_draft.return_value = draft
            with self.subTest(field=field):
                with self.assertRaisesRegex(catalog.FederationError, 'approval state drift'):
                    catalog._editorial_drafts()
        self.compile_review_draft.return_value = dict(self.receipt, draft_sha256=self.pilot['draft_sha256'])
        with self.assertRaisesRegex(catalog.FederationError, 'duplicate editorial candidate'):
            catalog._editorial_drafts()

    def test_legacy_no_id_preserves_pilot_even_when_sorted_second(self):
        self.assertEqual(catalog._choose_editorial_draft(
            [self.receipt, self.pilot], None, default_catalog=True), self.pilot)

    def test_exact_id_selects_new_candidate(self):
        self.assertEqual(catalog._choose_editorial_draft(
            [self.receipt, self.pilot], self.receipt['draft_sha256'],
            default_catalog=True), self.receipt)

    def test_explicit_no_id_still_requires_one_record(self):
        self.assertEqual(catalog._choose_editorial_draft(
            [self.receipt], None, default_catalog=False), self.receipt)
        for drafts in ([], [self.receipt, self.pilot]):
            with self.assertRaises(catalog.FederationError):
                catalog._choose_editorial_draft(drafts, None, default_catalog=False)

    def test_missing_and_ambiguous_default_do_not_choose_arbitrarily(self):
        for drafts in ([self.receipt], [self.pilot, dict(self.pilot, draft_sha256='2'*64)]):
            with self.assertRaises(catalog.FederationError):
                catalog._choose_editorial_draft(drafts, None, default_catalog=True)
        with self.assertRaises(catalog.FederationError):
            catalog._choose_editorial_draft([self.receipt, self.pilot], '0'*64, default_catalog=True)

    def test_korean_and_english_search_aliases_are_candidate_specific(self):
        for draft in (self.receipt, self.pilot):
            summary = {'topic': draft['topic'], 'source_ids': ['repo:python/cpython']}
            terms = catalog._editorial_search_text(draft, summary)
            for term in ('인코딩', '표준오류', 'subprocess', 'stderr', 'cp949'):
                self.assertEqual(term in terms, draft is self.receipt)
            self.assertIn('synthetic chapter only', terms)
            self.assertIn('repo:python/cpython', terms)


    def test_registered_domain_tokens_do_not_match_prose_fragments(self):
        cases = (
            ("Git", "legitimately digit digital", False),
            ("GIT", "doc:git/git", True),
            ("Git", "GitHub", False),
            ("Git", "git_status", True),
            ("Git", "Git\uC758", True),
            ("Git", "a real Git reference in another topic", True),
            ("Python", "pythonista", False),
            ("Python", "repo:python/cpython", True),
            ("PowerShell", "powershellish", False),
            ("PowerShell", "repo:PowerShell/PowerShell", True),
            ("MCP/API", "MCP/API integration", True),
            ("GitHub Actions Runner", "GitHub Actions Runner image", True),
            ("", "anything", True),
            ("BOUNDED_METADATA", "BOUNDED_METADATA_COMPARISON_REVIEW", True),
            ("scand", "scandir", True),
            ("\uc778\ucf54\ub529", "\uc778\ucf54\ub529\uc624\ub958", True),
            ("stderr", "capture stdout and stderr", True),
            ("cp949", "subprocess stdout stderr utf-8 cp949", True),
            ("utf-8", "strict UTF-8 JSON", True),
            ("missing", "unrelated text", False),
        )
        for query, body, expected in cases:
            with self.subTest(query=query, body=body):
                self.assertEqual(
                    catalog._editorial_query_matches(query, body.casefold()), expected)

if __name__ == '__main__':
    unittest.main()
