"""Actual P11 reader + disposable SQLite. No operating DB or private archive.

Stored matrix receipts are authored synthetic *test data*, not a replay or
attestation of the owner's historical execution. All reader/receipt validators
and the fixed asset generator execute normally; only the installation root is
redirected to this test's newly created temporary UCIE directory.
"""
from contextlib import closing, ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ucie_miner import experience_application as exp
from ucie_miner import p11_closed_loop as p11
from ucie_miner import runtime_pipeline as p10
from ucie_miner import ucie_asyncio_p11_readonly_v01 as reader
from ucie_miner import ucie_asyncio_revision_learning_v01 as bridge
from ucie_miner import ucie_asyncio_revision_review_v01 as review

T0 = datetime(2026, 12, 6, 1, 0, tzinfo=timezone.utc)


class RealP11ReaderTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="ucie_real_p11_reader_")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "UCIE"
        self.rt = self.root / "runtime"
        self.rt.mkdir(parents=True)
        package = self.root / "src" / "ucie_miner"
        package.mkdir(parents=True)
        stack = ExitStack()
        self.addCleanup(stack.close)
        for module in (exp, reader, bridge):
            stack.enter_context(patch.object(module, "__file__", str(package / Path(module.__file__).name)))
        stack.enter_context(patch("urllib.request.urlopen", side_effect=AssertionError("NO NETWORK")))
        stack.enter_context(patch("urllib.request.build_opener", side_effect=AssertionError("NO NETWORK")))
        p10.initialize(self.root)
        p11.activate(self.root)
        source = p11.SOURCES[0]
        p11.collect_one(self.root, now=T0, fetch=lambda _: [{
            "number": 1, "title": "fix regression", "merged_at": "2026-12-05T12:00:00Z",
            "html_url": f"https://github.com/{source}/pull/1", "merge_commit_sha": "1".zfill(40),
            "base": {"repo": {"full_name": source}}}])
        learned = p11.learn_one(self.root, now=T0 + timedelta(seconds=1))
        self.assertEqual(learned["status"], "P11_FIRST_PARTY_EXPERIENCE_RECORDED_NO_GO")
        self.db = self.rt / p11.DB_NAME
        original = exp.p11_feedback_preview(self.root, include_records=True)
        self.assertEqual(original["receipt_hash_matches"], 1)

    def insert_matrix(self, *, failure=False, tampered=False, orphan_parent=False):
        family = bridge.FAMILY
        fixtures = exp._operation_matrix(family)
        mid = exp._operation_matrix_identity(family)
        clean = sum(not f["expected_rule_codes"] for f in fixtures)
        failures = []
        if failure:
            i, case = next((i, f) for i, f in enumerate(fixtures, 1) if f["expected_rule_codes"])
            failures.append(dict(case_index=i, factors=case["factors"],
                expected_rule_codes=case["expected_rule_codes"], observed_rule_codes=[],
                expected_status=exp._MATRIX_RISK, observed_status=exp._MATRIX_NO_RISK))
        selected = dict(family=family, matrix_id=mid, source_id="repo:python/cpython",
            public_url=bridge.PUBLIC_URL, public_revision=bridge.PUBLIC_REVISION,
            source_signals=["EXCEPTION_HANDLING"], evidence_sha256s=["a" * 64],
            parent_experience_ids=["b" * 64] if orphan_parent else [],
            contract_source_sha256=review.PINNED_MODULES["static_asyncio_resource"],
            fixture_count=len(fixtures), expected_clean_cases=clean,
            expected_risk_cases=len(fixtures) - clean)
        trial = dict(matrix_id=mid, case_count=len(fixtures), matched_cases=len(fixtures)-len(failures),
            mismatched_cases=len(failures), failure_examples=failures,
            status="FIRST_PARTY_MATRIX_REGRESSION_HELD" if failure else "FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED",
            commands_executed=0, filesystem_paths_accessed=0, runtime_fix_verified=False)
        row = dict(schema=exp.MATRIX_RECEIPT_SCHEMA_V2, origin="P11_AUTOMATIC_FIRST_PARTY_TRIAL",
            observed_utc=p11._stamp(T0+timedelta(seconds=2)), runtime_identity=dict(exp._REVIEWED_MATRIX_RUNTIME),
            selected=selected, trial=trial, history_identity_sha256="c"*64,
            public_snapshot_sha256="d"*64, implementation_sha256="e"*64, history_receipts=1,
            public_evidence_records=1, auto_promoted=False, production_adopted=False,
            upstream_fix_verified=False, independent_qa=False, export_allowed=False, network_requests=0)
        self.assertEqual(exp._validate_matrix_receipt(row), mid)
        digest = exp._r7_digest(row)
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute(exp.MATRIX_DDL)
            conn.execute("INSERT INTO "+exp.MATRIX_TABLE+" VALUES(?,?,?)",
                         (mid,exp._matrix_json(row),"0"*64 if tampered else digest))
            conn.commit()
        return digest

    def read(self, *, trial=False):
        before=sha256(self.db.read_bytes()).hexdigest()
        result=bridge.prepare_review(include_history=True,run_fixed_trial=trial)
        self.assertEqual(sha256(self.db.read_bytes()).hexdigest(),before)
        self.assertIs(result["existing_history_reader_called"],True)
        self.assertIs(result["full_historical_matrix_chain_validated"],False)
        self.assertEqual(result["history_projection_scope"],reader.SCOPE)
        self.assertIs(result["historical_result_is_current_pass"],False)
        self.assertIs(result["production_adopted"],False)
        self.assertIs(result["export_allowed"],False)
        self.assertEqual(result["operating_database_writes"],0)
        return result

    def test_real_reader_positive_to_actual_assets(self):
        digest=self.insert_matrix()
        result=self.read(trial=True)
        self.assertEqual(result["history_context"]["status"],"RELATED_HISTORICAL_OBSERVATION_ONLY")
        self.assertEqual(result["history_context"]["related_matrix"]["receipt_sha256"],digest)
        self.assertEqual(result["status"],"FIRST_PARTY_DRAFT_ASSETS_READY_NOT_ADOPTED")
        self.assertEqual(result["draft_assets"]["receipt"]["totals"],
                         dict(baseline_count=51,v03_count=69,candidate_count=87))

    def test_full_history_gate_unchanged_without_private_archive(self):
        self.insert_matrix()
        full=exp.p11_feedback_preview(self.root,include_operation_matrices=True)
        self.assertIsNone(full["operation_matrix_history"])
        self.assertEqual(full["operation_matrix_history_status"],"MATRIX_RECEIPT_LINKAGE_HELD")
        self.assertEqual(self.read()["history_context"]["status"],"RELATED_HISTORICAL_OBSERVATION_ONLY")

    def test_missing_matrix_is_not_full_history_pass(self):
        result=self.read()
        self.assertEqual(result["history_context"]["status"],"NO_RELATED_MATRIX_IN_VERIFIED_VIEW")
        self.assertFalse(result["fixed_trial_called"])

    def test_valid_historical_failure_blocks_trial(self):
        self.insert_matrix(failure=True)
        result=self.read(trial=True)
        self.assertEqual(result["history_context"]["status"],"HISTORICAL_REGRESSION_REVIEW_REQUIRED")
        self.assertEqual(result["status"],"HISTORICAL_CONTEXT_HOLD")
        self.assertFalse(result["fixed_trial_called"])

    def test_wrong_digest_blocks_trial(self):
        self.insert_matrix(tampered=True)
        result=self.read(trial=True)
        self.assertEqual(result["status"],"HISTORICAL_CONTEXT_HOLD")
        self.assertFalse(result["fixed_trial_called"])

    def test_orphan_parent_blocks_trial(self):
        self.insert_matrix(orphan_parent=True)
        result=self.read(trial=True)
        self.assertEqual(result["status"],"HISTORICAL_CONTEXT_HOLD")
        self.assertFalse(result["fixed_trial_called"])

    def test_nominal_digest_tamper_blocks_trial(self):
        self.insert_matrix()
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("UPDATE experience SET receipt_sha256=?",("0"*64,))
            conn.commit()
        result=self.read(trial=True)
        self.assertEqual(result["status"],"HISTORICAL_CONTEXT_HOLD")
        self.assertFalse(result["fixed_trial_called"])

    def test_disabled_reader_blocks_trial(self):
        (self.rt/p11.OPT_IN).unlink()
        result=self.read(trial=True)
        self.assertEqual(result["history_context"]["status"],"P11_NOT_ENABLED")
        self.assertFalse(result["fixed_trial_called"])

    def test_unrelated_installation_rejected(self):
        with self.assertRaises(exp.ExperienceApplicationError):
            reader.read_automatic_matrix_feedback(self.root.parent / "unrelated")


if __name__ == "__main__":
    unittest.main()
