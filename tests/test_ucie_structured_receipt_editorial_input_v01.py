"""Pure authoring input tests, independent of the editorial compiler runtime."""
from copy import deepcopy
import hashlib
import json
import unittest

from ucie_miner import skillbook_structured_receipt_review_v01 as asset


class StructuredReceiptEditorialInputTests(unittest.TestCase):
    def test_two_distinct_exact_public_pr_references(self):
        record = asset.build_editorial_record()
        self.assertEqual({s['evidence_reference'] for s in record['sources']}, {
            'pr:133712:c89a66feb12110e68e63a6293e3ed9c9fd180412',
            'pr:17857:2424ad83aa4d44fe9e8f507485744e00c66cde58'})
        self.assertEqual({s['source_id'] for s in record['sources']}, {
            'repo:python/cpython', 'repo:PowerShell/PowerShell'})

    def test_metadata_digest_is_reproducible_and_revision_sensitive(self):
        rows = asset.source_metadata()
        for row, source in zip(rows, asset.build_editorial_record()['sources']):
            expected = hashlib.sha256(json.dumps(row, sort_keys=True,
                ensure_ascii=True, separators=(',', ':')).encode('ascii')).hexdigest()
            self.assertEqual(source['evidence_sha256'], expected)
            modified = dict(row, merge_sha='0'*40)
            self.assertNotEqual(asset.metadata_sha256(modified), expected)

    def test_five_chapters_and_no_source_aliasing(self):
        record = asset.build_editorial_record()
        self.assertEqual([c['chapter_id'] for c in record['chapters']], [
            'MECHANISM', 'SAFE_PRECONDITIONS', 'BOUNDED_APPLICATION',
            'COUNTEREXAMPLES', 'VERSION_AND_QA_LIMITATIONS'])
        self.assertEqual({s for c in record['chapters'] for s in c['source_ids']},
                         {s['source_id'] for s in record['sources']})
        record['chapters'][0]['source_ids'].clear()
        self.assertEqual(len(record['chapters'][1]['source_ids']), 2)
        self.assertEqual(len(asset.build_editorial_record()['chapters'][0]['source_ids']), 2)

    def test_stable_draft_and_no_approval_claim(self):
        record = asset.build_editorial_record()
        self.assertEqual(record, asset.build_editorial_record())
        self.assertEqual(record['draft_version'], '0.1.0-draft')
        self.assertIsNone(record['previous_revision'])
        self.assertEqual(set(record), {'topic', 'draft_version', 'sources', 'chapters',
                         'machine_contract', 'previous_revision', 'revision_note'})
        self.assertNotIn('approved', record['machine_contract'])

    def test_scope_counterexamples_and_parse_budget(self):
        record = asset.build_editorial_record()
        chapters = {c['chapter_id']: c['body'] for c in record['chapters']}
        for term in ('progress to stderr', 'JSON array', 'boolean text'):
            self.assertIn(term, chapters['COUNTEREXAMPLES'])
        self.assertIn('not raw source', chapters['VERSION_AND_QA_LIMITATIONS'])
        self.assertIn('Windows PowerShell 5.1', chapters['VERSION_AND_QA_LIMITATIONS'])
        self.assertIn('not a capture-memory bound', record['machine_contract']['limits'])

    def test_editorial_contract_shape_and_budget(self):
        record = asset.build_editorial_record()
        self.assertLess(len(json.dumps(record, ensure_ascii=True).encode('ascii')), 17000)
        self.assertTrue(all(15 <= len(c['body']) <= 1400 for c in record['chapters']))
        self.assertTrue(all(len(x['evidence_sha256']) == 64 for x in record['sources']))
        self.assertEqual(set(record['machine_contract']), {
            'interface_name','input_contract','output_contract','failure_contract','limits'})


if __name__ == '__main__':
    unittest.main()
