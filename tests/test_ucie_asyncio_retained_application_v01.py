"""Retained reader reuse, without live databases or historical trial replay."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import Mock, patch

from ucie_miner import ucie_asyncio_retained_application_v01 as app


def call(reader, case="EXCEPTION_NAME_REVIEW", source=app.SOURCE, revision=app.REVISION):
    return app.make_retained_application(reader)(source_id=source, public_revision=revision, case_id=case)


def evidence():
    # Synthetic projection fixture, not an independently authenticated receipt.
    return dict(schema="UCIE_REVISION_RETAINED_RECEIPTS_V01", status="RETAINED_RECEIPTS_MATCHED_REVIEW_ONLY",
        evidence_commit="a47f0d12e62b1a31be4b697dcc4285f06761c870", evidence_tree="b31ab856386e56eb8b79f52d1fbee4d25ecdec73",
        evidence_runtime="3.15.0", receipt_pins_matched=True,
        retained_aggregate=dict(synthetic_revision=dict(tests=14, failures=0, errors=0, skipped=0),
            owner_snapshot_revision=dict(first_trials=1, duplicate_trials=0, existing_tables_unchanged=True,
                totals=dict(baseline_count=51, v03_count=69, candidate_count=87), regressions=0,
                history_scope="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY", full_history_validated=False)),
        fixed_trials_executed=0, operating_database_writes=0, current_runtime_verified=False,
        full_history_validated=False, independent_qa_verified=False, mcp_registration_verified=False,
        production_adopted=False, automatic_scheduling=False)


def review_fixture(*, drift=False, count=1):
    pins = {app.CANDIDATE: app.CANDIDATE_PIN}
    plan = dict(status="DEPENDENCY_DRIFT_REVIEW_REQUIRED" if drift else "NO_LINKED_DEPENDENCY_BYTE_CHANGE",
        baseline_source_pins=pins, historical_result_is_current_pass=False, tests_executed=0,
        proposed_test_files=["tests/test_ucie_asyncio_revision_review_v01.py"] if drift else [],
        changed_dependencies=[app.CANDIDATE] if drift else [], unavailable_dependencies=[])
    plan["content_sha256"] = app._digest(plan)
    return SimpleNamespace(PINNED_MODULES=pins, preview_dependency_retest=Mock(return_value=plan),
                           _classification=Mock(return_value=count))


class PolicyTests(unittest.TestCase):
    def test_unsupported_route_does_not_read_evidence_or_source(self):
        reader = Mock(side_effect=AssertionError("reader"))
        with patch.object(app, "_load", side_effect=AssertionError("source")):
            for kw in (dict(source="repo:git/git"), dict(revision="0"*40), dict(case="OTHER"), dict(case=[])):
                self.assertEqual(call(reader, **kw)["status"], "RETAINED_APPLICATION_HOLD")
        reader.assert_not_called()

    def test_missing_tampered_or_escalated_history_never_loads_code(self):
        cases = [None, {}, {**evidence(), "status":"HOLD"}, {**evidence(), "production_adopted":True},
                 {**evidence(), "fixed_trials_executed":False}, {**evidence(), "evidence_runtime":"3.13.0"}]
        wrong = evidence(); wrong["retained_aggregate"]["owner_snapshot_revision"]["totals"]["candidate_count"] = 86
        cases.append(wrong)
        with patch.object(app, "_load", side_effect=AssertionError("source")):
            for row in cases:
                with self.subTest(value=row):
                    r = call(Mock(return_value=row))
                    self.assertEqual(r["reason"], "RETAINED_RECEIPT_HOLD")
                    self.assertEqual(r["static_reviews"], 0)

    def test_reader_exception_holds(self):
        with patch.object(app, "_load", side_effect=AssertionError("source")):
            self.assertEqual(call(Mock(side_effect=OSError()))["reason"], "RETAINED_RECEIPT_HOLD")

    def test_exact_pins_and_selected_candidate(self):
        reader = Mock(return_value=evidence()); review = review_fixture(); detector = object()
        with patch.object(app, "_load", side_effect=[review, detector]) as load:
            r = call(reader)
        reader.assert_called_once_with()
        self.assertEqual(load.call_args_list[0].args, (app.REVIEW, app.REVIEW_PIN))
        self.assertEqual(load.call_args_list[1].args, (app.CANDIDATE, app.CANDIDATE_PIN))
        self.assertEqual(r["status"], "RETAINED_EXPERIENCE_APPLIED_REVIEW_ONLY")
        self.assertEqual(r["candidate_count"], 1)
        self.assertEqual(r["static_reviews"], 1)
        source = review._classification.call_args.args[1]
        self.assertEqual(r["case_sha256"], hashlib.sha256(source.encode()).hexdigest())
        for key in ("historical_trials_replayed", "operating_database_writes", "experience_ledger_writes"):
            self.assertEqual(r[key], 0)
        for key in ("production_adopted", "auto_promoted", "source_executed", "current_runtime_verified", "independent_qa_verified", "upstream_fix_verified", "rights_approved", "automatic_scheduling", "release_authorized", "export_allowed"):
            self.assertIs(r[key], False)

    def test_drift_reuses_existing_affected_only_plan_without_detector(self):
        review = review_fixture(drift=True)
        with patch.object(app, "_load", return_value=review) as load:
            r = call(Mock(return_value=evidence()))
        load.assert_called_once_with(app.REVIEW, app.REVIEW_PIN)
        review._classification.assert_not_called()
        self.assertEqual(r["affected_test_files"], ["tests/test_ucie_asyncio_revision_review_v01.py"])
        self.assertEqual(r["static_reviews"], 0)
        self.assertEqual(r["reason"], "DEPENDENCY_SOURCE_HOLD")

    def test_tampered_plan_does_not_run_detector(self):
        review = review_fixture(); review.preview_dependency_retest.return_value["tests_executed"] = 1
        with patch.object(app, "_load", return_value=review) as load:
            r = call(Mock(return_value=evidence()))
        load.assert_called_once(); review._classification.assert_not_called()
        self.assertEqual(r["status"], "RETAINED_APPLICATION_HOLD")

    def test_detector_pin_failure_holds(self):
        with patch.object(app, "_load", side_effect=[review_fixture(), ValueError("pin")]):
            r = call(Mock(return_value=evidence()))
        self.assertEqual(r["reason"], "DEPENDENCY_SOURCE_HOLD")
        self.assertEqual(r["static_reviews"], 0)

    def test_unexpected_detection_does_not_create_success(self):
        for count in (0, 2, True):
            with self.subTest(count=count), patch.object(app, "_load", side_effect=[review_fixture(count=count), object()]):
                r = call(Mock(return_value=evidence()))
                self.assertEqual(r["reason"], "STATIC_REVIEW_HOLD")
                self.assertIsNone(r["candidate_count"])

    def test_zero_findings_never_means_runtime_safety(self):
        with patch.object(app, "_load", side_effect=[review_fixture(count=0), object()]):
            r = call(Mock(return_value=evidence()), case="ORIGINAL_RESOURCE_REVIEW")
        self.assertEqual(r["review_action"], "NO_LISTED_PATTERN_FOUND_NOT_A_RUNTIME_SAFETY_PASS")
        self.assertFalse(r["current_runtime_verified"])

    def test_response_independence(self):
        reader = Mock(side_effect=lambda: evidence())
        with patch.object(app, "_load", side_effect=lambda n,p: review_fixture() if n == app.REVIEW else object()):
            a = call(reader); a["historical_counts"]["candidate_count"] = 0
            b = call(reader)
        self.assertEqual(b["historical_counts"]["candidate_count"], 87)
        self.assertEqual(reader.call_count, 2)


def retained_reader_fixture(*, damaged=False):
    """Real existing validator, synthetic input bytes; never use an owner receipt."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "ucie_revision_receipt_reader_v01.py"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "86069a9e50b77cd0ed73c36fde306cd3d454bad2d0b80f409deba67a3c281ec8":
        raise AssertionError("READER_PIN_HOLD")
    mod = ModuleType("retained_reader_fixture")
    exec(compile(raw, str(path), "exec"), mod.__dict__)
    e = evidence(); rows = e["retained_aggregate"]
    results = {"synthetic_revision": dict(status="SYNTHETIC_REVISION_PASS", **rows["synthetic_revision"],
                                             failed_tests=[], log_sha256="1"*64),
               "owner_snapshot_revision": dict(status="OWNER_SNAPSHOT_REVISION_PASS", **rows["owner_snapshot_revision"])}
    receipts = {profile: json.dumps(dict(schema="UCIE_LOCAL_REVISION_ACCEPTANCE_V01",
        commit=e["evidence_commit"], tree=e["evidence_tree"], profile=profile,
        operating_database_writes=0, production_adopted=False, automatic_scheduling=False,
        status="PROBE_PASS", source_files=308, runtime=e["evidence_runtime"], result=record)).encode("utf-8")
        for profile,record in results.items()}
    pins = {profile:hashlib.sha256(raw).hexdigest() for profile,raw in receipts.items()}
    if damaged:
        receipts["synthetic_revision"] += b" "
    return mod.make_retained_receipt_reader(receipts=receipts, expected_sha256=pins)


class PinnedIntegrationTests(unittest.TestCase):
    def test_actual_pinned_reader_and_detector_on_three_fixed_tasks(self):
        # Actual reader, static detector, dependency preview; synthetic receipts,
        # no cohort run and no independently authenticated owner history.
        root = Path(app.__file__).parent
        for name,pin in ((app.REVIEW, app.REVIEW_PIN), (app.CANDIDATE, app.CANDIDATE_PIN)):
            self.assertEqual(hashlib.sha256((root/(name+".py")).read_bytes()).hexdigest(), pin)
        reader = Mock(wraps=retained_reader_fixture())
        for case,want in (("EXCEPTION_NAME_REVIEW",1), ("ORIGINAL_RESOURCE_REVIEW",0), ("CONTEXT_SUPPRESSION_REVIEW",1)):
            with self.subTest(case=case):
                r = call(reader, case=case)
                self.assertEqual(r["status"], "RETAINED_EXPERIENCE_APPLIED_REVIEW_ONLY", r)
                self.assertEqual(r["candidate_count"], want)
                self.assertEqual(r["historical_trials_replayed"], 0)
                self.assertEqual(r["static_reviews"], 1)
        self.assertEqual(reader.call_count, 3)

    def test_actual_reader_rejects_tampering_before_detector(self):
        with patch.object(app, "_load", side_effect=AssertionError("source")):
            r = call(retained_reader_fixture(damaged=True))
        self.assertEqual(r["reason"], "RETAINED_RECEIPT_HOLD")
        self.assertEqual(r["static_reviews"], 0)


if __name__ == "__main__":
    unittest.main()
