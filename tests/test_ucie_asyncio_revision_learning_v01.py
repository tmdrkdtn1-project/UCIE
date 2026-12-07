"""Test real fixed asset generation and the explicit P11 reader boundary."""
import copy
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch
import unittest

from ucie_miner import ucie_asyncio_revision_learning_v01 as bridge
from ucie_miner import ucie_asyncio_revision_review_v01 as review


def feedback(related=True, mismatches=0):
    # Synthetic projection only; not a historical or upstream attestation.
    row = dict(origin='P11_AUTOMATIC_FIRST_PARTY_TRIAL',
               selected=dict(family=bridge.FAMILY if related else 'GIT_LEASE_TARGET_FORCE_INTERACTION',
                             matrix_id='1'*64, source_id='repo:python/cpython',
                             public_url=bridge.PUBLIC_URL, public_revision=bridge.PUBLIC_REVISION,
                             contract_source_sha256=review.PINNED_MODULES['static_asyncio_resource']),
               trial=dict(matrix_id='1'*64, case_count=12, matched_cases=12-mismatches,
                          mismatched_cases=mismatches, status='FIRST_PARTY_MATRIX_REGRESSION_HELD' if mismatches
                          else 'FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED'),
               production_adopted=False, auto_promoted=False, upstream_fix_verified=False,
               independent_qa=False, export_allowed=False)
    row['receipt_sha256'] = review.digest(row)
    return dict(status='P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED', recorded_experiments=1,
                receipt_hash_matches=1, receipt_hash_unmatched=0, recommendations_available=True, history_projection_scope=bridge.HISTORY_SCOPE,
                automatic_operation_matrix_history=dict(record_count=1, records=[row], auto_promoted=False,
                                              production_adopted=False, initial_observation_included=False,
                                              full_history_validated=False))


class LearningBridgeTests(unittest.TestCase):
    def verify(self, result):
        self.assertEqual(result['content_sha256'], review.digest({k:v for k,v in result.items() if k!='content_sha256'}))
        for k in ('historical_result_is_current_pass','worker_policy_changed','automatic_scheduling',
                  'production_adopted','auto_promoted','independent_qa_verified','rights_approved',
                  'release_authorized','export_allowed'):
            self.assertIs(result[k], False)
        for k in ('operating_database_writes','experience_ledger_writes','network_requests'):
            self.assertEqual(result[k], 0)
        return result

    def test_default_no_history_no_trial_and_reproducible(self):
        with patch.object(bridge, '_read_history', side_effect=AssertionError('history')) as h, \
             patch.object(review, 'build_review_bundle', side_effect=AssertionError('trial')) as t:
            a = self.verify(bridge.prepare_review())
            b = bridge.prepare_review()
        h.assert_not_called(); t.assert_not_called()
        self.assertEqual(a,b)
        self.assertEqual(a['status'],'REVIEW_PLAN_ONLY_NO_TRIAL')
        self.assertIsNone(a['draft_assets'])

    def test_actual_fixed_trial_builds_linked_draft_assets(self):
        with patch.object(bridge, '_read_history', side_effect=AssertionError('history')):
            result = self.verify(bridge.prepare_review(run_fixed_trial=True))
        self.assertEqual(result['status'],'FIRST_PARTY_DRAFT_ASSETS_READY_NOT_ADOPTED')
        b=result['draft_assets']
        self.assertEqual(b['receipt']['totals'],dict(baseline_count=51,v03_count=69,candidate_count=87))
        self.assertEqual(b['receipt']['regressions'],0)
        self.assertEqual(b['chapter']['receipt_sha256'],b['machine']['receipt_sha256'])
        self.assertTrue(result['fixed_trial_called'])
        self.assertFalse(result['existing_history_reader_called'])

    def test_related_history_is_context_not_approval(self):
        with patch.object(bridge,'_read_history',return_value=feedback()) as h, \
             patch.object(review,'build_review_bundle',side_effect=AssertionError('trial')):
            r=self.verify(bridge.prepare_review(include_history=True))
        h.assert_called_once_with()
        self.assertEqual(r['history_context']['status'],'RELATED_HISTORICAL_OBSERVATION_ONLY')
        self.assertEqual(r['status'],'REVIEW_PLAN_ONLY_NO_TRIAL')
        self.assertIsNone(r['draft_assets'])

    def test_no_related_is_distinct_from_held(self):
        with patch.object(bridge,'_read_history',return_value=feedback(False)):
            r=self.verify(bridge.prepare_review(include_history=True))
        self.assertEqual(r['history_context']['status'],'NO_RELATED_MATRIX_IN_VERIFIED_VIEW')

    def test_unavailable_and_disabled_history_prevent_trial(self):
        for value in ({}, {'status':'P11_FEEDBACK_NOT_ENABLED'},
                      {**feedback(), 'automatic_operation_matrix_history':None}):
            with self.subTest(value=value), patch.object(bridge,'_read_history',return_value=value), \
                 patch.object(review,'build_review_bundle',side_effect=AssertionError('trial')):
                r=self.verify(bridge.prepare_review(include_history=True,run_fixed_trial=True))
                self.assertEqual(r['status'],'HISTORICAL_CONTEXT_HOLD')
                self.assertFalse(r['fixed_trial_called'])

    def test_failed_related_trial_preserves_hold(self):
        with patch.object(bridge,'_read_history',return_value=feedback(mismatches=1)), \
             patch.object(review,'build_review_bundle',side_effect=AssertionError('trial')):
            r=self.verify(bridge.prepare_review(include_history=True,run_fixed_trial=True))
        self.assertEqual(r['history_context']['status'],'HISTORICAL_REGRESSION_REVIEW_REQUIRED')
        self.assertEqual(r['status'],'HISTORICAL_CONTEXT_HOLD')

    def test_tampered_related_digest_holds(self):
        v=feedback();v['automatic_operation_matrix_history']['records'][0]['receipt_sha256']='0'*64
        with patch.object(bridge,'_read_history',return_value=v):
            r=self.verify(bridge.prepare_review(include_history=True))
        self.assertEqual(r['status'],'HISTORICAL_CONTEXT_HOLD')

    def test_duplicate_matrix_hold(self):
        v=feedback();history=v['automatic_operation_matrix_history'];history['records'].append(copy.deepcopy(history['records'][0]));history['record_count']=2
        with patch.object(bridge,'_read_history',return_value=v):
            r=self.verify(bridge.prepare_review(include_history=True))
        self.assertEqual(r['status'],'HISTORICAL_CONTEXT_HOLD')

    def test_actual_dependency_drift_prevents_any_history_or_trial(self):
        with TemporaryDirectory() as d:
            root=Path(d);original=Path(review.__file__).parent
            for name in review.PINNED_MODULES:
                (root/(name+'.py')).write_bytes((original/(name+'.py')).read_bytes())
            p=root/'static_asyncio_resource_review_v04.py';p.write_bytes(p.read_bytes()+b'\n# drift\n')
            with patch.object(review,'__file__',str(root/'review.py')), \
                 patch.object(bridge,'_read_history',side_effect=AssertionError('history')), \
                 patch.object(review,'build_review_bundle',side_effect=AssertionError('trial')):
                r=self.verify(bridge.prepare_review(include_history=True,run_fixed_trial=True))
        self.assertEqual(r['status'],'DEPENDENCY_DRIFT_HOLD')
        self.assertFalse(r['existing_history_reader_called']);self.assertFalse(r['fixed_trial_called'])

    def test_reader_uses_existing_signature_and_fixed_root(self):
        # The P11 reader's runtime dependencies are not in the isolated subset.
        # Substitute only that boundary, not the detector or asset builder.
        name='ucie_miner.ucie_asyncio_p11_readonly_v01';m=ModuleType(name);calls=[]
        def reader(root):
            calls.append(root);return feedback()
        m.read_automatic_matrix_feedback=reader
        with patch.dict(sys.modules,{name:m}):
            result=bridge._read_history()
        self.assertEqual(calls,[Path(bridge.__file__).absolute().parents[2]])
        self.assertEqual(result['status'],'P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED')

    def test_invalid_flags_and_arbitrary_roots_rejected(self):
        with self.assertRaises(bridge.LearningHandoffError):bridge.prepare_review(include_history=1)
        with self.assertRaises(TypeError):bridge.prepare_review(root=Path('D:/unrelated'))

    def test_forged_approval_in_asset_rejected(self):
        bundle=review.build_review_bundle();bundle['release_authorized']=True
        bundle['content_sha256']=review.digest({k:v for k,v in bundle.items() if k!='content_sha256'})
        with patch.object(review,'build_review_bundle',return_value=bundle):
            with self.assertRaises(bridge.LearningHandoffError):bridge.prepare_review(run_fixed_trial=True)


    def test_nested_forged_receipt_approval_rejected(self):
        bundle=review.build_review_bundle();bundle['receipt']['production_adopted']=True
        bundle['receipt_sha256']=review.digest(bundle['receipt'])
        for k in ('chapter','machine'): bundle[k]['receipt_sha256']=bundle['receipt_sha256']
        bundle['content_sha256']=review.digest({k:v for k,v in bundle.items() if k!='content_sha256'})
        with patch.object(review,'build_review_bundle',return_value=bundle):
            with self.assertRaises(bridge.LearningHandoffError):bridge.prepare_review(run_fixed_trial=True)

    def test_mismatched_chapter_digest_rejected(self):
        bundle=review.build_review_bundle();bundle['chapter']['text']+='changed'
        bundle['content_sha256']=review.digest({k:v for k,v in bundle.items() if k!='content_sha256'})
        with patch.object(review,'build_review_bundle',return_value=bundle):
            with self.assertRaises(bridge.LearningHandoffError):bridge.prepare_review(run_fixed_trial=True)

if __name__=='__main__':
    unittest.main()
