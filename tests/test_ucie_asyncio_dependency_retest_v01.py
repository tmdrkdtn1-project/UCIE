"""Bounded source-drift proposal: no production execution or ledger changes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import inspect
import shutil
import unittest
from ucie_miner import ucie_asyncio_revision_review_v01 as review


class DependencyRetestTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix='ucie_retest_fixture_')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        original = Path(review.__file__).parent
        for name in review.PINNED_MODULES:
            shutil.copyfile(original / (name + '.py'), self.root / (name + '.py'))
        fake = patch.object(review, '__file__', str(self.root / 'review.py'))
        fake.start()
        self.addCleanup(fake.stop)

    def plan(self):
        with patch.object(review, 'import_module', side_effect=AssertionError('detector import')), \
             patch.object(review, 'build_review_bundle', side_effect=AssertionError('trial execution')):
            r = review.preview_dependency_retest()
        self.assertEqual(r['content_sha256'], review.digest({k:v for k,v in r.items() if k != 'content_sha256'}))
        for key in ('runtime_applicability_assessed','test_file_identity_assessed',
                    'historical_result_is_current_pass','global_coverage_verified',
                    'automatic_scheduling','auto_promoted','production_adopted',
                    'independent_qa_verified','release_authorized','rights_approved','export_allowed'):
            self.assertIs(r[key], False)
        for key in ('tests_executed','network_requests','operating_database_writes'):
            self.assertEqual(r[key],0)
        self.assertIs(r['owner_approval_required'],True)
        return r

    def alter(self, name):
        with (self.root / (name+'.py')).open('ab') as f:
            f.write(b'\n# changed dependency\n')

    def test_unchanged_does_not_request_duplicate_trials(self):
        r = self.plan()
        self.assertEqual(r['status'],'NO_LINKED_DEPENDENCY_BYTE_CHANGE')
        self.assertEqual(r['proposed_test_files'],[])
        self.assertEqual(len(r['matching_dependencies']),4)

    def test_candidate_change_includes_compatibility_test(self):
        self.alter('static_asyncio_resource_review_v04')
        r = self.plan()
        self.assertEqual(r['changed_dependencies'],['static_asyncio_resource_review_v04'])
        self.assertEqual(r['proposed_test_files'],sorted((review._COMPAT_TEST,review._REVIEW_TEST,review._RETEST_TEST,review._LEARNING_TEST,review._REAL_P11_TEST)))
        self.assertEqual(r['status'],'DEPENDENCY_DRIFT_REVIEW_REQUIRED')

    def test_fixture_and_v03_changes_deduplicate_review(self):
        self.alter('ucie_asyncio_revision_fixtures_v01')
        self.alter('static_asyncio_resource_review_v03')
        r = self.plan()
        self.assertEqual(len(r['changed_dependencies']),2)
        self.assertEqual(r['proposed_test_files'],sorted((review._REVIEW_TEST,review._RETEST_TEST,review._LEARNING_TEST,review._REAL_P11_TEST)))

    def test_baseline_change_includes_original_and_compatibility(self):
        self.alter('static_asyncio_resource')
        r = self.plan()
        self.assertEqual(r['proposed_test_files'],sorted((review._BASE_TEST,review._COMPAT_TEST,review._REVIEW_TEST,review._RETEST_TEST,review._LEARNING_TEST,review._REAL_P11_TEST)))

    def test_missing_and_oversized_sources_hold(self):
        (self.root/'static_asyncio_resource.py').unlink()
        (self.root/'static_asyncio_resource_review_v03.py').write_bytes(b'x'*128001)
        r = self.plan()
        self.assertEqual(r['unavailable_dependencies'],['static_asyncio_resource','static_asyncio_resource_review_v03'])
        self.assertEqual(r['proposed_test_files'],sorted((review._BASE_TEST,review._COMPAT_TEST,review._REVIEW_TEST,review._RETEST_TEST,review._LEARNING_TEST,review._REAL_P11_TEST)))

    def test_symlink_source_not_followed(self):
        p = self.root/'static_asyncio_resource_review_v04.py'
        q = self.root/'other.py'
        p.rename(q)
        try:
            p.symlink_to(q)
        except OSError:
            self.skipTest('symlink creation unavailable in this test environment')
        r = self.plan()
        self.assertEqual(r['unavailable_dependencies'],['static_asyncio_resource_review_v04'])
        self.assertNotIn('static_asyncio_resource_review_v04',r['matching_dependencies'])

    def test_no_caller_paths_or_approval(self):
        self.assertEqual(len(inspect.signature(review.preview_dependency_retest).parameters),0)
        with self.assertRaises(TypeError):
            review.preview_dependency_retest({'owner_approved':True})

    def test_unmapped_dependency_holds(self):
        with patch.dict(review.PINNED_MODULES, unrelated='0'*64):
            with self.assertRaisesRegex(review.RevisionReviewError,'DEPENDENCY_MAP_HOLD'):
                self.plan()


class BundleRetestCoverageTests(unittest.TestCase):
    def test_bundle_includes_all_existing_relevant_test_paths(self):
        b=review.build_review_bundle()
        self.assertEqual(b['revision']['proposed_affected_only_tests'],sorted((review._BASE_TEST,review._COMPAT_TEST,review._REVIEW_TEST,review._RETEST_TEST,review._LEARNING_TEST,review._REAL_P11_TEST)))
        self.assertEqual(b['receipt']['totals'],dict(baseline_count=51,v03_count=69,candidate_count=87))
        self.assertEqual(b['receipt']['regressions'],0)
        self.assertIs(b['production_adopted'],False)


if __name__=='__main__':
    unittest.main()
