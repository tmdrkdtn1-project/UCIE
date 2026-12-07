"""Real temporary-file journal tests with inert probe/validator fixtures."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import importlib.util
import tempfile
import threading
import types
import unittest

P = Path(__file__).resolve().parents[1] / 'scripts' / 'ucie_revision_receipt_journal_v01.py'
spec = importlib.util.spec_from_file_location('journal', P)
j = importlib.util.module_from_spec(spec)
spec.loader.exec_module(j)


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'journal'
        self.profile = j.PROFILES[0]
        self.calls = []

    def raw(self, profile, status='PROBE_PASS'):
        value = dict(schema='UCIE_LOCAL_REVISION_ACCEPTANCE_V01', commit=j.COMMIT,
            tree=j.TREE, profile=profile, operating_database_writes=0,
            production_adopted=False, automatic_scheduling=False, status=status)
        if status == 'PROBE_HOLD':
            value.update(stage='CHILD_CHECK', reason='CHILD_SCHEMA_HOLD')
        return j.encoded(value)

    def validate(self, raw, pin, profile):
        j.need(raw == self.raw(profile) and pin == j.digest(raw))

    def probe(self, profile):
        self.calls.append(profile)
        return self.raw(profile)

    def run_one(self, probe=None, approved=True):
        return j.recover(self.root, self.profile, self.validate, probe or self.probe, approved=approved)

    def slot(self):
        return j.location(self.root, self.profile)

    def test_no_approval_and_read_only_missing(self):
        self.assertEqual(self.run_one(approved=False)['state'], 'NOT_STARTED')
        self.assertFalse(self.root.exists())
        self.assertEqual(self.calls, [])

    def test_success_exact_bytes_and_repeat_no_probe(self):
        first = self.run_one()
        self.assertEqual(first['state'], 'RETAINED_PROBE_PASS')
        self.assertEqual(first['probe_invocations_this_call'], 1)
        self.assertEqual((self.slot() / 'receipt.json').read_bytes(), self.raw(self.profile))
        self.assertEqual(first['receipt_sha256'], j.digest(self.raw(self.profile)))
        again = self.run_one()
        self.assertEqual(again['state'], first['state'])
        self.assertEqual(again['probe_invocations_this_call'], 0)
        self.assertEqual(self.calls, [self.profile])
        self.assertFalse(again['current_runtime_verified'])
        self.assertFalse(again['independent_provenance_verified'])

    def test_negative_result_retained_without_retest(self):
        result = self.run_one(lambda p: self.raw(p, 'PROBE_HOLD'))
        self.assertEqual(result['state'], 'RETAINED_PROBE_HOLD')
        self.assertEqual(self.run_one()['state'], 'RETAINED_PROBE_HOLD')
        self.assertEqual(self.calls, [])

    def test_crash_or_partial_reservation_never_replayed(self):
        self.root.mkdir(); self.slot().mkdir()
        self.assertEqual(self.run_one()['state'], 'RESERVED_OR_INVALID_HOLD')
        self.assertEqual(self.calls, [])

    def test_lost_seal_does_not_replay(self):
        self.run_one()
        (self.slot() / 'seal.json').unlink()
        self.assertEqual(self.run_one()['state'], 'RESERVED_OR_INVALID_HOLD')
        self.assertEqual(len(self.calls), 1)

    def test_corrupted_receipt_does_not_replay(self):
        self.run_one()
        (self.slot() / 'receipt.json').write_bytes(b'{}')
        self.assertEqual(self.run_one()['state'], 'RESERVED_OR_INVALID_HOLD')
        self.assertEqual(len(self.calls), 1)

    def test_wrong_identity_or_false_pass_held(self):
        self.assertEqual(self.run_one(lambda p: self.raw(j.PROFILES[1]))['state'], 'RESERVED_OR_INVALID_HOLD')
        self.assertEqual(self.run_one()['probe_invocations_this_call'], 0)
        self.assertEqual(self.calls, [])

    def test_concurrent_reservation_only_one_probe(self):
        entered, release = threading.Event(), threading.Event()
        def slow(profile):
            self.calls.append(profile)
            entered.set()
            j.need(release.wait(5))
            return self.raw(profile)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.run_one, slow)
            try:
                self.assertTrue(entered.wait(5))
                second = pool.submit(self.run_one).result(5)
                self.assertEqual(second['probe_invocations_this_call'], 0)
                self.assertEqual(second['state'], 'RESERVED_OR_INVALID_HOLD')
            finally:
                release.set()
            self.assertEqual(first.result(5)['state'], 'RETAINED_PROBE_PASS')
        self.assertEqual(self.calls, [self.profile])

    def test_separate_profiles(self):
        self.run_one()
        self.profile = j.PROFILES[1]
        self.assertEqual(self.run_one()['state'], 'RETAINED_PROBE_PASS')
        self.assertEqual(self.calls, list(j.PROFILES))

    def test_existing_pinned_reader_consumes_exact_saved_receipts(self):
        reader = types.ModuleType('pinned_reader')
        exec(compile(j.pinned(P.parent, j.READER), j.READER[0], 'exec'), reader.__dict__)
        raw, pins = {}, {}
        for profile in j.PROFILES:
            value = j.decode(self.raw(profile))
            value.update(runtime='3.15.0', source_files=308)
            value['result'] = (dict(status='SYNTHETIC_REVISION_PASS', tests=14, failures=0, errors=0,
                skipped=0, failed_tests=[], log_sha256='a'*64) if profile == j.PROFILES[0] else
                dict(status='OWNER_SNAPSHOT_REVISION_PASS', first_trials=1, duplicate_trials=0,
                existing_tables_unchanged=True, totals=dict(baseline_count=51, v03_count=69, candidate_count=87),
                regressions=0, history_scope='P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY',
                full_history_validated=False))
            result = j.recover(self.root, profile, reader._validate, lambda p: j.encoded(value), approved=True)
            self.assertEqual(result['state'], 'RETAINED_PROBE_PASS')
            raw[profile] = (j.location(self.root, profile) / 'receipt.json').read_bytes()
            pins[profile] = result['receipt_sha256']
        report = reader.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)()
        self.assertEqual(report['status'], 'RETAINED_RECEIPTS_MATCHED_REVIEW_ONLY')
        self.assertFalse(report['current_runtime_verified'])
        self.assertFalse(report['mcp_registration_verified'])

    def test_pinned_source_tamper_held(self):
        self.root.mkdir()
        (self.root / j.READER[0]).write_bytes(b'not pinned')
        with self.assertRaises(ValueError):
            j.pinned(self.root, j.READER)

    def test_non_directory_root_held(self):
        self.root.write_bytes(b'not directory')
        self.assertEqual(self.run_one()['state'], 'RESERVED_OR_INVALID_HOLD')
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
