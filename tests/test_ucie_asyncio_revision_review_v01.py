"""Focused tests of the isolated revision candidate, not release acceptance."""
import hashlib
import inspect
import unittest
from unittest.mock import patch
from ucie_miner import ucie_asyncio_revision_review_v01 as review
from ucie_miner import static_asyncio_resource_review_v04 as candidate
from ucie_miner import ucie_asyncio_revision_fixtures_v01 as fixtures


class RevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = review.build_review_bundle()

    def test_actual_comparison(self):
        r = self.bundle['receipt']
        self.assertEqual(r['cases'], 87)
        self.assertEqual(r['totals'], dict(baseline_count=51, v03_count=69, candidate_count=87))
        self.assertEqual(r['regressions'], 0)
        self.assertEqual(self.bundle['status'], 'FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED')

    def test_receipt_and_bundle_digest(self):
        b = self.bundle
        self.assertEqual(review.digest(b['receipt']), b['receipt_sha256'])
        self.assertEqual(review.digest({k:v for k,v in b.items() if k!='content_sha256'}), b['content_sha256'])
        self.assertEqual(b['chapter']['receipt_sha256'], b['receipt_sha256'])
        self.assertEqual(hashlib.sha256(b['chapter']['text'].encode()).hexdigest(), b['chapter']['text_sha256'])
        self.assertEqual(b['machine']['receipt_sha256'], b['receipt_sha256'])
        self.assertEqual(review.digest(b['machine']['expected_fixtures']), b['receipt']['cohort_sha256'])

    def test_not_release_and_prior_history_not_reused_as_current(self):
        b = self.bundle
        for k in ('production_adopted','rights_approved','independent_qa_verified','automatic_training','auto_promoted','release_authorized','export_allowed'):
            self.assertIs(b[k],False)
        self.assertIs(b['revision']['historical_receipt_valid_for_new_candidate'],False)
        self.assertIs(b['revision']['current_windows_validation'],False)
        self.assertIs(b['revision']['operating_history_mutated'],False)
        self.assertEqual(b['receipt']['network_requests'],0)
        self.assertEqual(b['receipt']['operating_database_writes'],0)

    def test_source_pin_drift_holds(self):
        with patch.dict(review.PINNED_MODULES, static_asyncio_resource_review_v04='0'*64):
            with self.assertRaisesRegex(review.RevisionReviewError,'PINNED_SOURCE_BYTES_HOLD'):
                review.build_review_bundle()

    def test_approval_forgery_rejected(self):
        original=candidate.inspect_asyncio_protocol_factory_source
        def forged(s):
            r=original(s); r['owner_signed']=True; return r
        with patch.object(candidate,'inspect_asyncio_protocol_factory_source',forged):
            with self.assertRaisesRegex(review.RevisionReviewError,'DETECTOR_AUTHORITY_HOLD'):
                review.build_review_bundle()

    def test_wrong_source_hash_rejected(self):
        original=candidate.inspect_asyncio_protocol_factory_source
        def forged(s):
            r=original(s); r['source_sha256']='0'*64; return r
        with patch.object(candidate,'inspect_asyncio_protocol_factory_source',forged):
            with self.assertRaisesRegex(review.RevisionReviewError,'DETECTOR_CONTRACT_HOLD'):
                review.build_review_bundle()

    def test_duplicate_fixture_rejected(self):
        cohort=list(fixtures.fixed_cases())
        group,name,source,want=cohort[1]
        cohort[1]=(group,name,cohort[0][2],want)
        with patch.object(fixtures,'fixed_cases',return_value=tuple(cohort)):
            with self.assertRaisesRegex(review.RevisionReviewError,'COHORT_DUPLICATE_HOLD'):
                review.build_review_bundle()

    def test_regression_is_held_not_promoted(self):
        original=candidate.inspect_asyncio_protocol_factory_source
        def miss(s):
            r=original(s); r['candidates']=[];r['candidate_count']=0
            r['status']='NO_PATTERN_DETECTED_NOT_A_SAFETY_PASS'; return r
        with patch.object(candidate,'inspect_asyncio_protocol_factory_source',miss):
            b=review.build_review_bundle()
        self.assertEqual(b['status'],'REVISION_REGRESSION_HOLD')
        self.assertGreater(b['receipt']['regressions'],0)
        self.assertIs(b['export_allowed'],False)

    def test_no_caller_data_or_override_api(self):
        self.assertEqual(len(inspect.signature(review.build_review_bundle).parameters),0)
        with self.assertRaises(TypeError):
            review.build_review_bundle({'owner_approved':True})

    def test_bad_input_bounds_preserved(self):
        for s in ('',None,'def (:','x'*(candidate.MAX_BYTES+1)):
            with self.assertRaises(candidate.CandidateScanError):
                candidate.inspect_asyncio_protocol_factory_source(s)

    def test_no_fixture_execution(self):
        s='raise RuntimeError("never execute")\nasync def connect_read_pipe(self,protocol_factory,pipe):\n    protocol=protocol_factory()\n    return self._make_read_pipe_transport(pipe,protocol)\n'
        r=candidate.inspect_asyncio_protocol_factory_source(s)
        self.assertEqual(r['candidate_count'],1)
        self.assertIs(r['source_executed'],False)
        self.assertEqual(r['persistent_writes'],0)

    def test_repeatable_identity(self):
        self.assertEqual(review.build_review_bundle(),self.bundle)

if __name__=='__main__':
    unittest.main()
