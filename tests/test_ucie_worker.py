"""Synthetic offline checks for local worker locking, safe receipts, and failure handling."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
import urllib.error
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ucie_miner.worker import _single_instance, _runtime, run_cycle
from ucie_miner.public_discovery import DiscoveryError, classify_stage10_discovery_error


def valid_collection(root: Path) -> dict:
    return {
        "status": "COLLECTED_UNVERIFIED",
        "new_candidates": 2,
        "sources_checked": 1,
        "verification_pass": 0,
        "production_approved": False,
    }


def local_report(root: Path) -> Path:
    dest = root / "runtime" / "reports"
    dest.mkdir(exist_ok=True)
    path = dest / "sample.md"
    path.write_text("# UNVERIFIED candidates only\n", encoding="utf-8")
    return path


class MinerWorkerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)

    def test_success_writes_local_receipt(self):
        result = run_cycle(self.repo, collect=valid_collection, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTED_UNVERIFIED")
        self.assertEqual(result["new_candidates"], 2)
        self.assertFalse(result["production_approved"])
        last = json.loads((self.repo / "runtime" / "last_run.json").read_text("utf-8"))
        self.assertEqual(last, result)
        history = (self.repo / "runtime" / "run_history.jsonl").read_text("utf-8").splitlines()
        self.assertEqual(len(history), 1)

    def test_failure_stores_error_type_not_sensitive_exception(self):
        def unsafe_error(root):
            raise RuntimeError("github_pat_SENSITIVE_DO_NOT_RECORD")
        result = run_cycle(self.repo, collect=unsafe_error, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTION_FAILED")
        record = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
        self.assertNotIn("SENSITIVE_DO_NOT_RECORD", record)
        self.assertIn('"error_type": "RuntimeError"', record)

    def test_stage10_discovery_failure_safe_categories(self):
        # Fully offline exception objects, NEVER a real network call.
        cases = (
            (urllib.error.HTTPError("https://invalid.example/", 429,
                                    "secret remote content", {}, None),
             "UPSTREAM_HTTP_429"),
            (urllib.error.HTTPError("https://invalid.example/", 403,
                                    "private forbidden details", {}, None),
             "UPSTREAM_HTTP_403"),
            (urllib.error.HTTPError("https://invalid.example/", 503,
                                    "secret upstream", {}, None),
             "UPSTREAM_HTTP_OTHER"),
            (urllib.error.URLError("secret token in URL"),
             "UPSTREAM_NETWORK_FAILURE"),
            (OSError("private local path"),
             "UPSTREAM_IO_OR_TIMEOUT"),
            (json.JSONDecodeError("sensitive content", "}", 0),
             "PUBLIC_JSON_INVALID"),
        )
        for upstream, expected in cases:
            try:
                with self.subTest(category=expected):
                    try:
                        raise DiscoveryError("approved public feed unavailable") from upstream
                    except DiscoveryError as exc:
                        self.assertEqual(classify_stage10_discovery_error(exc), expected)
            finally:
                # HTTPError is a response-like object in Python 3.15;
                # close even synthetic objects to avoid ResourceWarning.
                if isinstance(upstream, urllib.error.HTTPError):
                    upstream.close()
        self.assertEqual(classify_stage10_discovery_error(
            DiscoveryError("a hostile payload: do not store")),
            "DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED")
        self.assertEqual(classify_stage10_discovery_error(
            ValueError("private token")), "OTHER_FAILURE")

    def test_stage10_failure_category_receipt_is_bounded_without_messages(self):
        def optional_stage_failure(root):
            result = valid_collection(root)
            result["stage10"] = {
                "status": "STAGE10_HOURLY_FAILED_NO_GO",
                "error_type": "DiscoveryError",
                "error_category": "UPSTREAM_HTTP_429",
                "error_phase": "STAGE14_OFFICIAL",
            }
            return result
        result = run_cycle(
            self.repo, collect=optional_stage_failure, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTED_UNVERIFIED")
        self.assertEqual(result["stage10_status"], "STAGE10_HOURLY_FAILED_NO_GO")
        self.assertEqual(result["stage10_error_type"], "DiscoveryError")
        self.assertEqual(result["stage10_error_category"], "UPSTREAM_HTTP_429")
        self.assertEqual(result["stage10_error_phase"], "STAGE14_OFFICIAL")
        receipt = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
        self.assertNotIn("secret", receipt)
        self.assertEqual(
            json.loads((self.repo / "runtime" / "run_history.jsonl")
                       .read_text("utf-8").strip()),
            result)

    def test_stage10_failure_rejects_untrusted_category_fail_closed(self):
        def invalid_category(root):
            result = valid_collection(root)
            result["stage10"] = {
                "status": "STAGE10_HOURLY_FAILED_NO_GO",
                "error_type": "DiscoveryError",
                "error_category": "UPSTREAM_HTTP_429; secret_token",
            }
            return result
        out = run_cycle(
            self.repo, collect=invalid_category, write_report=local_report)
        self.assertEqual(out["status"], "COLLECTION_FAILED")
        receipt = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
        self.assertNotIn("secret_token", receipt)
        self.assertNotIn("stage10_error_category", receipt)

    def test_stage10_phase_code_must_be_static_allowlisted(self):
        def forged_phase(root):
            result = valid_collection(root)
            result["stage10"] = {
                "status": "STAGE10_HOURLY_FAILED_NO_GO",
                "error_type": "DiscoveryError",
                "error_category": "DISCOVERY_VALIDATION_OR_RESPONSE_REJECTED",
                "error_phase": "STAGE15_FIX_EVIDENCE:SECRET_PATH",
            }
            return result
        result = run_cycle(
            self.repo, collect=forged_phase, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTION_FAILED")
        receipt = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
        self.assertNotIn("SECRET_PATH", receipt)
        self.assertNotIn("stage10_error_phase", receipt)

    def test_stage15_partial_records_failure_and_completed_stage12_review(self):
        def partial_review(root):
            result = valid_collection(root)
            result["stage10"] = {
                "status": "STAGE10_HOURLY_PARTIAL_NO_GO",
                "stage13_history_status": "STAGE13_EXTERNAL_HISTORY_DISABLED",
                "stage15_fix_evidence_status":
                    "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO",
                "stage15_failure_source": "python/cpython",
                "stage15_failure_category": "PUBLIC_PATCH_OR_RELEASE_REJECTED",
                "stage12_review_status": "STAGE12_UNVERIFIED_REVIEW_UPDATED_NO_GO",
                "stage12_review_proposals_added": 3,
            }
            return result
        result = run_cycle(self.repo, collect=partial_review, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTED_UNVERIFIED")
        self.assertEqual(result["stage10_status"], "STAGE10_HOURLY_PARTIAL_NO_GO")
        self.assertEqual(result["stage15_failure_source"], "python/cpython")
        self.assertEqual(result["stage15_failure_category"],
                         "PUBLIC_PATCH_OR_RELEASE_REJECTED")
        self.assertEqual(result["stage12_review_status"],
                         "STAGE12_UNVERIFIED_REVIEW_UPDATED_NO_GO")
        self.assertEqual(result["stage12_review_proposals_added"], 3)
        self.assertFalse(result["production_approved"])
        receipt = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
        self.assertNotIn("SECRET", receipt)

    def test_stage15_partial_cannot_forge_source_or_hide_failure(self):
        for source, status in (
            ("unapproved/private", "STAGE10_HOURLY_PARTIAL_NO_GO"),
            ("python/cpython", "STAGE10_UNVERIFIED_STAGED_NO_GO"),
        ):
            with self.subTest(source=source, status=status):
                def forged(root):
                    result = valid_collection(root)
                    result["stage10"] = {
                        "status": status,
                        "stage13_history_status": "STAGE13_EXTERNAL_HISTORY_DISABLED",
                        "stage15_fix_evidence_status":
                            "STAGE15_PUBLIC_EVIDENCE_REJECTED_PARTIAL_NO_GO",
                        "stage15_failure_source": source,
                        "stage15_failure_category": "PUBLIC_PATCH_OR_RELEASE_REJECTED",
                    }
                    return result
                result = run_cycle(
                    self.repo, collect=forged, write_report=local_report)
                self.assertEqual(result["status"], "COLLECTION_FAILED")
                saved = (self.repo / "runtime" / "last_run.json").read_text("utf-8")
                self.assertNotIn("unapproved/private", saved)
                self.assertNotIn("stage15_failure_source", saved)

    def test_reject_verification_claim(self):
        def fake_verified(root):
            result = valid_collection(root)
            result["verification_pass"] = 9
            return result
        result = run_cycle(self.repo, collect=fake_verified, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTION_FAILED")

    def test_reject_external_report_path(self):
        with tempfile.TemporaryDirectory() as other:
            external = Path(other) / "external.md"
            external.write_text("NOPE")
            result = run_cycle(self.repo, collect=valid_collection, write_report=lambda _: external)
        self.assertEqual(result["status"], "COLLECTION_FAILED")

    def test_single_instance_lock(self):
        runtime = _runtime(self.repo)
        with _single_instance(runtime) as first:
            self.assertTrue(first)
            result = run_cycle(self.repo, collect=valid_collection, write_report=local_report)
            self.assertEqual(result["status"], "SKIPPED_ALREADY_RUNNING")
        # OS released its lock and the next run can proceed
        result = run_cycle(self.repo, collect=valid_collection, write_report=local_report)
        self.assertEqual(result["status"], "COLLECTED_UNVERIFIED")

    def test_hourly_opt_in_guards_intermediate_task_triggers(self):
        now=datetime.now(timezone.utc)
        root=self.repo/"runtime"
        root.mkdir(exist_ok=True)
        old={
            "schema":"UCIE_MINER_CYCLE_V1",
            "status":"COLLECTED_UNVERIFIED",
            "started_utc":(now-timedelta(minutes=10,seconds=10)).isoformat(),
            "finished_utc":(now-timedelta(minutes=10)).isoformat(),
            "consecutive_failures":0,"verification_pass":0,
            "production_approved":False,
        }
        (root/"last_run.json").write_text(json.dumps(old),encoding="utf-8")
        before=(root/"last_run.json").read_bytes()
        hourly=run_cycle(
            self.repo,collect=lambda _root:self.fail("hourly must not GET"),
            write_report=lambda _root:self.fail("hourly must not report"),
            enforce_schedule=True,effective_interval_minutes=60)
        self.assertEqual(hourly["status"],"SKIPPED_NOT_DUE")
        self.assertEqual(hourly["effective_interval_minutes"],60)
        self.assertGreater(hourly["retry_after_seconds"],40*60)
        self.assertEqual((root/"last_run.json").read_bytes(),before)
        legacy=run_cycle(
            self.repo,collect=valid_collection,write_report=local_report,
            enforce_schedule=True)
        self.assertEqual(legacy["status"],"COLLECTED_UNVERIFIED")
        self.assertNotIn("effective_interval_minutes",legacy)

    def test_hourly_opt_in_never_clears_old_stage10_http403(self):
        now=datetime.now(timezone.utc)
        root=self.repo/"runtime"
        root.mkdir(exist_ok=True)
        prior={
            "schema":"UCIE_MINER_CYCLE_V1",
            "status":"COLLECTED_UNVERIFIED",
            "started_utc":(now-timedelta(hours=2)).isoformat(),
            "finished_utc":(now-timedelta(hours=2,seconds=1)).isoformat(),
            "stage10_status":"STAGE10_HOURLY_FAILED_NO_GO",
            "stage10_error_category":"UPSTREAM_HTTP_403",
            "stage10_403_carried_forward":True,
            "owner_base_recovery":True,
            "consecutive_failures":0,"verification_pass":0,
            "production_approved":False,
        }
        (root/"last_run.json").write_text(json.dumps(prior),encoding="utf-8")
        before=(root/"last_run.json").read_bytes()
        result=run_cycle(
            self.repo,collect=lambda _root:self.fail("rate HOLD must stop GET"),
            write_report=lambda _root:self.fail("rate HOLD must not report"),
            enforce_schedule=True,effective_interval_minutes=60)
        self.assertEqual(result["status"],
                         "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")
        self.assertEqual(result["public_gets_this_run"],0)
        self.assertEqual((root/"last_run.json").read_bytes(),before)

    def test_hourly_opt_in_rejects_unsupported_modes(self):
        for mode in (True,0,15,61,"60",None):
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                run_cycle(self.repo,collect=valid_collection,
                          write_report=local_report,enforce_schedule=True,
                          effective_interval_minutes=mode)
        with self.assertRaises(ValueError):
            run_cycle(self.repo,collect=valid_collection,
                      write_report=local_report,
                      effective_interval_minutes=60)
        self.assertFalse((self.repo/"runtime"/"last_run.json").exists())

    def _owner_pilot_prior(self):
        now=datetime.now(timezone.utc)
        runtime=self.repo/"runtime"
        runtime.mkdir(exist_ok=True)
        op="d"*64
        prior={
            "schema":"UCIE_MINER_CYCLE_V1",
            "status":"COLLECTED_UNVERIFIED",
            "started_utc":(now-timedelta(minutes=62)).isoformat(),
            "finished_utc":(now-timedelta(minutes=61)).isoformat(),
            "sources_checked":1,"new_candidates":1,
            "consecutive_failures":0,"verification_pass":0,
            "production_approved":False,
            "owner_base_recovery":True,
            "owner_recovery_operation_sha256":op,
            "stage10_403_carried_forward":True,
            "stage10_status":"STAGE10_HOURLY_FAILED_NO_GO",
            "stage10_error_type":"DiscoveryError",
            "stage10_error_category":"UPSTREAM_HTTP_403",
            "stage10_error_phase":"STAGE10_BATCH",
        }
        (runtime/"last_run.json").write_text(
            json.dumps(prior),encoding="utf-8")
        return op

    def test_owner_hourly_base_only_pilot_one_source_keeps_403_hold(self):
        op=self._owner_pilot_prior()
        def base_only(root):
            r=valid_collection(root)
            r["owner_pilot_gets_attempted"]=1
            return r
        output=run_cycle(
            self.repo,collect=base_only,write_report=local_report,
            enforce_schedule=True,effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=op)
        self.assertEqual(output["status"],"COLLECTED_UNVERIFIED")
        self.assertEqual(output["sources_checked"],1)
        self.assertTrue(output["owner_base_hourly_pilot"])
        self.assertEqual(output["owner_pilot_gets_attempted"],1)
        self.assertEqual(output["owner_recovery_operation_sha256"],op)
        self.assertTrue(output["stage10_403_carried_forward"])
        self.assertEqual(output["stage10_error_category"],"UPSTREAM_HTTP_403")
        default=run_cycle(
            self.repo,collect=lambda _:self.fail("old 403 still holds"),
            write_report=local_report,enforce_schedule=True)
        self.assertEqual(default["status"],
                         "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")
        later=run_cycle(
            self.repo,collect=lambda _:self.fail("hourly not due"),
            write_report=local_report,enforce_schedule=True,
            effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=op)
        self.assertEqual(later["status"],"SKIPPED_NOT_DUE")
        self.assertEqual(later["effective_interval_minutes"],60)

    def test_owner_hourly_mismatch_and_two_source_payload_fail_closed(self):
        op=self._owner_pilot_prior()
        prior=(self.repo/"runtime"/"last_run.json").read_bytes()
        denied=run_cycle(
            self.repo,collect=lambda _:self.fail("wrong op must not GET"),
            write_report=local_report,enforce_schedule=True,
            effective_interval_minutes=60,
            owner_base_hourly_operation_sha256="e"*64)
        self.assertEqual(denied["public_gets_this_run"],0)
        self.assertEqual(denied["status"],
                         "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")
        self.assertEqual((self.repo/"runtime"/"last_run.json").read_bytes(),
                         prior)
        def oversized(_root):
            return {**valid_collection(_root),
                    "sources_checked":2,"owner_pilot_gets_attempted":4}
        outcome=run_cycle(
            self.repo,collect=oversized,write_report=local_report,
            enforce_schedule=True,effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=op)
        self.assertEqual(outcome["status"],"COLLECTION_FAILED")
        self.assertTrue(outcome["stage10_403_carried_forward"])
        blocked=run_cycle(
            self.repo,collect=lambda _:self.fail("pilot cannot retry failure"),
            write_report=local_report,enforce_schedule=True,
            effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=op)
        self.assertEqual(blocked["public_gets_this_run"],0)
        self.assertEqual(blocked["status"],
                         "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")

    def test_pilot_error_reason_and_get_count_sealed_in_receipt(self):
        from ucie_miner.core import MiningError
        operation=self._owner_pilot_prior()
        private_marker="UCIE_PRIVATE_UNTRUSTED_TOKEN_DO_NOT_RETAIN"
        def bounded_failure(_root):
            error=MiningError(private_marker)
            error.ucie_owner_pilot_reason_code="PILOT_LOW_PRIMARY_REMAINING"
            error.ucie_owner_pilot_gets_attempted=1
            raise error
        result=run_cycle(
            self.repo,collect=bounded_failure,write_report=local_report,
            enforce_schedule=True,effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=operation)
        self.assertEqual(result["status"],"COLLECTION_FAILED")
        self.assertEqual(result["error_type"],"MiningError")
        self.assertEqual(result["owner_pilot_gets_attempted"],1)
        self.assertEqual(result["owner_pilot_failure_reason_code"],
                         "PILOT_LOW_PRIMARY_REMAINING")
        self.assertTrue(result["stage10_403_carried_forward"])
        raw=(self.repo/"runtime"/"last_run.json").read_text("utf-8")
        self.assertNotIn(private_marker,raw)
        self.assertNotIn("https://",raw)
        self.assertEqual(result,json.loads(raw))
        previous=raw.encode("utf-8")
        denied=run_cycle(
            self.repo,collect=lambda _root:self.fail("failed cycle is held"),
            write_report=local_report,enforce_schedule=True,
            effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=operation)
        self.assertEqual(denied["status"],
                         "SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")
        self.assertEqual(previous,
                         (self.repo/"runtime"/"last_run.json").read_bytes())

    def test_untrusted_pilot_reason_and_get_count_not_persisted(self):
        from ucie_miner.core import MiningError
        operation=self._owner_pilot_prior()
        secret="PRIVATE_RESPONSE_TEXT_DO_NOT_STORE"
        def forged(_root):
            error=MiningError(secret)
            error.ucie_owner_pilot_reason_code="PILOT_UNTRUSTED_"+secret
            error.ucie_owner_pilot_gets_attempted=999
            raise error
        receipt=run_cycle(
            self.repo,collect=forged,write_report=local_report,
            enforce_schedule=True,effective_interval_minutes=60,
            owner_base_hourly_operation_sha256=operation)
        self.assertEqual(receipt["status"],"COLLECTION_FAILED")
        self.assertNotIn("owner_pilot_failure_reason_code",receipt)
        self.assertNotIn("owner_pilot_gets_attempted",receipt)
        self.assertNotIn(secret,
                         (self.repo/"runtime"/"last_run.json").read_text())

    def test_local_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            try:
                (self.repo / "runtime").symlink_to(Path(outside), target_is_directory=True)
            except (NotImplementedError, OSError):
                self.skipTest("test system cannot create symlink")
            with self.assertRaises(ValueError):
                _runtime(self.repo)

if __name__ == "__main__":
    unittest.main()
