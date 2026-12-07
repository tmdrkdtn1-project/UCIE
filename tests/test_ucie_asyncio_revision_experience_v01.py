"""Real SQLite/real fixed trials; the pre-existing P11 projection is mocked here.
The separate real-P11 integration suite tests the actual installed reader.
"""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import sqlite3
from threading import Barrier
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ucie_miner import ucie_asyncio_revision_experience_v01 as store
from ucie_miner import ucie_asyncio_revision_learning_v01 as bridge
from ucie_miner import ucie_asyncio_revision_review_v01 as review

T0 = datetime(2026, 12, 7, 4, 31, tzinfo=timezone.utc)


def feedback():
    return dict(status="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED", recorded_experiments=0,
                receipt_hash_matches=0, receipt_hash_unmatched=0, recommendations_available=True,
                history_projection_scope=bridge.HISTORY_SCOPE,
                automatic_operation_matrix_history=dict(records=[], record_count=0,
                    initial_observation_included=False, full_history_validated=False,
                    production_adopted=False, auto_promoted=False))


class RevisionExperienceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="ucie_revision_store_test_")
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "fixture.sqlite3"
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("CREATE TABLE legacy_fixture (value TEXT NOT NULL)")
            c.execute("INSERT INTO legacy_fixture VALUES('preserve')")
            c.commit()
        self.original = self.db.read_bytes()
        ctx = patch.object(bridge, "_read_history", side_effect=feedback)
        self.reader = ctx.start()
        self.addCleanup(ctx.stop)

    def run_one(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("PRAGMA trusted_schema=OFF")
            c.execute("BEGIN IMMEDIATE")
            with c:
                result = store._record_locked(c, now=T0)
        return result

    def rows(self):
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro", uri=True)) as c:
            self.assertEqual(c.execute("SELECT value FROM legacy_fixture").fetchall(), [("preserve",)])
            return store._history(c, store._cohort(), store._file_pin(Path(store.__file__).absolute()))

    def test_real_trial_records_once_and_reopens_without_trial(self):
        first = self.run_one()
        self.assertEqual(first["status"], "REVISION_EXPERIENCE_RECORDED_REVIEW_ONLY")
        self.assertEqual(first["fixed_trials_executed"], 1)
        self.assertEqual(first["sandbox_ledger_writes"], 1)
        self.assertEqual(first["experience"]["bundle"]["receipt"]["totals"],
                         dict(baseline_count=51, v03_count=69, candidate_count=87))
        before = self.db.read_bytes()
        with patch.object(review, "build_review_bundle", side_effect=AssertionError("DUPLICATE TRIAL")):
            second = self.run_one()
            self.assertEqual(self.rows(), [first["experience"]])
        self.assertEqual(second["status"], "REVISION_ALREADY_RECORDED_NO_RETEST")
        self.assertEqual(second["fixed_trials_executed"], 0)
        self.assertEqual(second["sandbox_ledger_writes"], 0)
        self.assertEqual(second["experience"], first["experience"])
        self.assertEqual(self.db.read_bytes(), before)
        self.assertFalse(second["historical_result_is_current_pass"])
        self.assertEqual(second["operating_database_writes"], 0)

    def test_two_simultaneous_attempts_run_only_one_trial(self):
        barrier = Barrier(2)
        def worker():
            barrier.wait(timeout=4)
            return self.run_one()
        with patch.object(review, "build_review_bundle", wraps=review.build_review_bundle) as trial:
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = [pool.submit(worker) for _ in range(2)]
                results = [f.result(timeout=10) for f in results]
            self.assertEqual(trial.call_count, 1)
        self.assertEqual(sorted(r["fixed_trials_executed"] for r in results), [0,1])
        self.assertEqual(sorted(r["sandbox_ledger_writes"] for r in results), [0,1])
        self.assertEqual(len(self.rows()), 1)

    def test_history_change_does_not_inflate_identity(self):
        first = self.run_one()
        self.reader.side_effect = lambda: {**feedback(), "recorded_experiments": 1, "receipt_hash_matches": 1}
        with patch.object(review, "build_review_bundle", side_effect=AssertionError("REPEAT")):
            second = self.run_one()
        self.assertEqual(first["experience"]["revision_id"], second["experience"]["revision_id"])
        self.assertEqual(len(self.rows()), 1)

    def test_disabled_and_invalid_history_do_not_create_table(self):
        for value in ({"status": "P11_FEEDBACK_NOT_ENABLED"}, {**feedback(), "receipt_hash_unmatched": 1}):
            self.reader.side_effect = lambda: value
            with patch.object(review, "build_review_bundle", side_effect=AssertionError("HELD TRIAL")):
                result = self.run_one()
            self.assertEqual(result["status"], "REVISION_CONTEXT_HELD_NO_TRIAL")
            self.assertEqual(self.rows(), [])
            self.assertEqual(self.db.read_bytes(), self.original)

    def test_corrupt_history_blocks_even_a_duplicate(self):
        self.run_one()
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("UPDATE "+store.TABLE+" SET receipt_sha256=?", ("0"*64,))
            c.commit()
        before = self.db.read_bytes()
        with patch.object(review, "build_review_bundle", side_effect=AssertionError("TAMPER TRIAL")):
            with self.assertRaises(store.ExperienceError):
                self.run_one()
        self.assertEqual(self.db.read_bytes(), before)

    def test_resealed_arithmetic_lie_rejected(self):
        self.run_one()
        with closing(sqlite3.connect(self.db)) as c:
            r = store._decode(c.execute("SELECT receipt_json FROM "+store.TABLE).fetchone()[0])
            bundle = r["bundle"]
            bundle["receipt"]["totals"]["candidate_count"] = 86
            bundle["receipt_sha256"] = review.digest(bundle["receipt"])
            for name in ("chapter", "machine"):
                bundle[name]["receipt_sha256"] = bundle["receipt_sha256"]
            bundle["content_sha256"] = review.digest({k:v for k,v in bundle.items() if k!="content_sha256"})
            c.execute("UPDATE "+store.TABLE+" SET receipt_json=?,receipt_sha256=?", (store._canonical(r),store._digest(r)))
            c.commit()
        with self.assertRaisesRegex(store.ExperienceError, "ARITHMETIC"):
            self.rows()

    def test_negative_result_recorded_without_retest(self):
        # Fault injection in the candidate only. Actual fixed trial computes
        # and seals the negative observations; no historical receipt replay.
        original = review._classification
        def fail_candidate(module, source, digest):
            count = original(module, source, digest)
            return 0 if module.__name__.endswith("_v04") else count
        with patch.object(review, "_classification", side_effect=fail_candidate):
            first = self.run_one()
        self.assertEqual(first["status"], "REVISION_NEGATIVE_EXPERIENCE_RECORDED_HOLD")
        self.assertGreater(first["experience"]["bundle"]["receipt"]["regressions"], 0)
        with patch.object(review,"build_review_bundle",side_effect=AssertionError("NEGATIVE REPLAY")):
            second = self.run_one()
        self.assertEqual(second["status"], "REVISION_ALREADY_RECORDED_NO_RETEST")
        self.assertEqual(second["experience"]["bundle"]["status"], "REVISION_REGRESSION_HOLD")
        self.assertEqual(len(self.rows()),1)

    def test_readback_failure_rolls_back_insert_and_ddl(self):
        original = store._history
        calls = 0
        def fail_second(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise store.ExperienceError("INJECTED READBACK")
            return original(*args)
        with patch.object(store, "_history", side_effect=fail_second):
            with self.assertRaisesRegex(store.ExperienceError,"INJECTED READBACK"):
                self.run_one()
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_invalid_table_and_trigger_rejected(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.execute(store.DDL)
            c.execute("CREATE TRIGGER bad AFTER INSERT ON "+store.TABLE+" BEGIN DELETE FROM legacy_fixture; END")
            c.commit()
        before = self.db.read_bytes()
        with patch.object(review, "build_review_bundle", side_effect=AssertionError("UNSAFE TRIAL")):
            with self.assertRaisesRegex(store.ExperienceError,"TABLE_SCHEMA"):
                self.run_one()
        self.assertEqual(self.db.read_bytes(),before)

    def test_source_pin_drift_rejected_before_trial(self):
        with patch.dict(store.PINS, {"ucie_asyncio_revision_review_v01": "0"*64}), \
             patch.object(review, "build_review_bundle", side_effect=AssertionError("DRIFT TRIAL")):
            with self.assertRaisesRegex(store.ExperienceError,"SOURCE_PIN"):
                self.run_one()
        self.assertEqual(self.db.read_bytes(),self.original)

    def test_exact_runtime_and_implementation_identity(self):
        c = store._cohort()
        impl = store._file_pin(Path(store.__file__).absolute())
        a = dict(implementation="cpython",version="3.15.0",platform="win32")
        b = {**a, "platform":"linux"}
        self.assertNotEqual(store._identity(c,a,impl),store._identity(c,b,impl))
        self.assertNotEqual(store._identity(c,a,impl),store._identity(c,a,"0"*64))
        with self.assertRaises(store.ExperienceError):
            store._identity(c,{**a,"version":"3.14.0"},impl)

    def test_rejects_unrelated_or_operating_root_without_opening_db(self):
        with patch.object(store,"__file__",str(Path("D:/UCIE/src/ucie_miner")/Path(store.__file__).name)), \
             patch.object(sqlite3,"connect",side_effect=AssertionError("NO CONNECTION")):
            with self.assertRaisesRegex(store.ExperienceError,"DISPOSABLE"):
                store.run_one_sandbox(now=T0)

    def test_missing_transaction_fails_before_trial(self):
        with closing(sqlite3.connect(self.db)) as c, \
             patch.object(review,"build_review_bundle",side_effect=AssertionError("NO TRIAL")):
            with self.assertRaisesRegex(store.ExperienceError,"TRANSACTION"):
                store._record_locked(c,now=T0)


if __name__ == "__main__":
    unittest.main()
