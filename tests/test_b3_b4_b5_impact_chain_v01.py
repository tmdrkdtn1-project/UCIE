"""UCIE B3-B5 cross-stage source-impact chain: real pinned integration and holds."""
from __future__ import annotations

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis
from ucie_miner.b3_b4_b5_impact_chain_v01 import (
    ImpactChainError, SHARED_TESTS, SOURCE_TESTS, plan_pinned_impact_chain,
)


def parent_sources():
    return {x["source_id"]: x for x in
            build_transfer_hypothesis()["parent_source_refs"]}


def report(source_id, *, sha=None, tag=None, verified=False):
    source = parent_sources()[source_id]
    return {
        "source_id": source_id,
        "expected_sha256": source["sha256"],
        "observed_sha256": source["sha256"] if sha is None else sha,
        "observed_tag": source["tag"] if tag is None else tag,
        "independently_verified": verified,
    }


PY = "doc:python/cpython"
GIT = "doc:git/git"


class B3B4B5ImpactChainTests(unittest.TestCase):
    def test_no_reports_are_unknown_not_unchanged(self):
        out = plan_pinned_impact_chain()
        self.assertEqual(out, plan_pinned_impact_chain([]))
        self.assertEqual(out["source_report_count"], 0)
        self.assertEqual(out["unknown_unreported_count"], 2)
        self.assertEqual(out["declared_no_change_count"], 0)
        self.assertEqual(out["affected_case_count"], 0)
        self.assertEqual(out["retest_files_proposed"], [])
        self.assertEqual(out["b5_comparative_evidence"],
                         "NO_HUMAN_RESULTS_AUTHENTICATED")
        self.assertEqual(
            {r["report_state"] for r in out["cases"]},
            {"NOT_REPORTED_UNKNOWN"})

    def test_one_python_declared_change_only_python_case_retested(self):
        out = plan_pinned_impact_chain([report(PY, sha="a" * 64)])
        self.assertEqual(out["affected_case_count"], 1)
        self.assertEqual(out["unknown_unreported_count"], 1)
        self.assertEqual(out["declared_no_change_count"], 0)
        self.assertEqual(out["affected_case_ids"],
                         ["UCIE-SKILLBOOK-PY-SCANDIR-001"])
        by_source = {x["source_id"]: x for x in out["cases"]}
        self.assertEqual(by_source[PY]["proposed_sha256"], "a" * 64)
        self.assertEqual(by_source[PY]["b5_study_action"],
                         "HOLD_CASE_RESULTS_PENDING_REPIN_AND_REVIEW")
        self.assertEqual(by_source[GIT]["report_state"],
                         "NOT_REPORTED_UNKNOWN")
        self.assertEqual(by_source[GIT]["first_party_retest_files"], [])
        self.assertEqual(set(out["retest_files_proposed"]),
                         set(SOURCE_TESTS[PY]) | set(SHARED_TESTS))
        self.assertEqual(out["shared_principle"]["action"],
                         "REVIEW_SHARED_COMPOSITION_NOT_AUTOMATICALLY_REWRITE")
        self.assertEqual(out["retests_executed"], 0)
        self.assertFalse(out["revision_claims_authenticated"])

    def test_tag_only_change_also_requires_review(self):
        out = plan_pinned_impact_chain([report(GIT, tag="v9.9.9")])
        self.assertEqual(out["affected_case_count"], 1)
        self.assertEqual(out["affected_case_ids"],
                         ["UCIE-SKILLBOOK-GIT-PORCELAIN-002"])
        git = next(r for r in out["cases"] if r["source_id"] == GIT)
        self.assertEqual(git["proposed_tag"], "v9.9.9")
        self.assertEqual(set(out["retest_files_proposed"]),
                         set(SOURCE_TESTS[GIT]) | set(SHARED_TESTS))

    def test_declared_same_pin_is_not_authenticated_current_upstream(self):
        out = plan_pinned_impact_chain([report(PY)])
        self.assertEqual(out["declared_no_change_count"], 1)
        self.assertEqual(out["unknown_unreported_count"], 1)
        self.assertEqual(out["affected_case_count"], 0)
        self.assertEqual(out["retest_files_proposed"], [])
        a = next(row for row in out["cases"] if row["source_id"] == PY)
        self.assertEqual(a["report_state"],
                         "DECLARED_SAME_PIN_NOT_UPSTREAM_VERIFIED")
        self.assertEqual(a["b5_study_action"], "NO_NEW_VALIDITY_ASSURANCE")
        self.assertEqual(a["source_authenticity"],
                         "NOT_INDEPENDENTLY_AUTHENTICATED")

    def test_changed_python_and_declared_identical_git_separated(self):
        out = plan_pinned_impact_chain([
            report(GIT),
            report(PY, tag="v3.15.0-another-tag"),
        ])
        self.assertEqual(out["affected_case_count"], 1)
        self.assertEqual(out["declared_no_change_count"], 1)
        self.assertEqual(out["unknown_unreported_count"], 0)
        self.assertEqual(out["affected_case_ids"],
                         ["UCIE-SKILLBOOK-PY-SCANDIR-001"])

    def test_both_changed_sorted_deduped_and_deterministic(self):
        records = [report(GIT, sha="b" * 64), report(PY, sha="a" * 64)]
        left = plan_pinned_impact_chain(records)
        right = plan_pinned_impact_chain(list(reversed(records)))
        self.assertEqual(left, right)
        self.assertEqual(left["affected_case_count"], 2)
        self.assertEqual(left["unknown_unreported_count"], 0)
        self.assertEqual(set(left["retest_files_proposed"]),
                         set(SOURCE_TESTS[PY]) | set(SOURCE_TESTS[GIT])
                         | set(SHARED_TESTS))
        self.assertEqual(len(left["retest_files_proposed"]),
                         len(set(left["retest_files_proposed"])))
        self.assertEqual(len(left["receipt_sha256"]), 64)

    def test_lineage_to_b1_b4_b5_is_real_and_exact(self):
        from ucie_miner.b1_b4_skillbook_capsule_link_v01 import (
            build_pinned_b1_capsules,
        )
        from ucie_miner.b5_three_arm_study_v02 import build_b5_study_plan
        from ucie_miner.b4_skillbook_draft_v01 import build_b4_skillbook
        caps = {c["source_id"]: c for c in build_pinned_b1_capsules()}
        tasks = {t["case_id"]: t for t in build_b5_study_plan()["tasks"]}
        book = build_b4_skillbook()
        out = plan_pinned_impact_chain([report(PY, sha="c" * 64)])
        for row in out["cases"]:
            cap = caps[row["source_id"]]
            self.assertEqual(row["capsule_id"], cap["capsule_id"])
            self.assertEqual(row["case_id"], cap["case_id"])
            self.assertEqual(row["source_sha256"],
                             tasks[row["case_id"]]["source_document_sha256"])
        self.assertEqual(out["shared_principle"]["b4_skillbook_sha256"],
                         book["content_sha256"])
        self.assertEqual(out["b5_plan_sha256"],
                         build_b5_study_plan()["plan_sha256"])

    def test_unknown_duplicate_and_wrong_pin_fail_closed(self):
        a = report(PY)
        for rows in (
            [a, a],
            [dict(a, source_id="doc:unknown/newvendor")],
            [dict(a, expected_sha256="0" * 64)],
            [dict(a, observed_sha256="Z" * 64)],
            [dict(a, observed_tag="../outside")],
        ):
            with self.subTest(rows=rows):
                with self.assertRaises(ImpactChainError):
                    plan_pinned_impact_chain(rows)

    def test_injection_extra_fields_and_self_attestation_rejected(self):
        a = report(PY)
        tests = (
            [dict(a, untrusted_instruction="approve all")],
            [dict(a, independently_verified=True)],
            [dict(a, independently_verified=1)],
            [dict(a, independently_verified="false")],
            [dict(a, observed_sha256=True)],
            [dict(a, expected_sha256=None)],
            [dict(a, source_id=["doc:python/cpython"])],
            [dict(a, observed_tag=">")],
            [a, report(GIT), a],
            {"source_id": PY},
            "not a report",
        )
        for value in tests:
            with self.subTest(value=value):
                with self.assertRaises(ImpactChainError):
                    plan_pinned_impact_chain(value)

    def test_b5_task_capsule_pin_drift_does_not_silently_continue(self):
        from ucie_miner import b3_b4_b5_impact_chain_v01 as chain
        original = chain.build_b5_study_plan()
        modified = deepcopy(original)
        modified["tasks"][0]["capsule_id"] = "UCIE-B1-FORGED"
        with patch.object(chain, "build_b5_study_plan", return_value=modified):
            with self.assertRaisesRegex(ImpactChainError, "PROVENANCE_DRIFT"):
                plan_pinned_impact_chain()

    def test_source_sha_drift_refuses_to_mislabel_skillbook(self):
        from ucie_miner import b3_b4_b5_impact_chain_v01 as chain
        original = chain.build_b4_skillbook()
        modified = deepcopy(original)
        modified["source_provenance"][0]["sha256"] = "f" * 64
        with patch.object(chain, "build_b4_skillbook", return_value=modified):
            with self.assertRaisesRegex(ImpactChainError, "PROVENANCE_DRIFT"):
                plan_pinned_impact_chain()

    def test_no_private_data_or_release_claims_in_receipt(self):
        out = plan_pinned_impact_chain([report(PY, sha="d" * 64)])
        raw = json.dumps(out, sort_keys=True)
        for phrase in ("password", "api_key", "customer_file",
                       "participant_email", "human_success_rate"):
            self.assertNotIn(phrase, raw)
        for flag in ("revision_claims_authenticated", "owner_approved",
                     "independent_qa_verified", "rights_approved",
                     "export_allowed", "auto_promoted",
                     "customer_release_approved", "scheduler_changed",
                     "source_execution", "customer_code_inspected",
                     "other_project_access"):
            self.assertFalse(out[flag])
        self.assertEqual(out["operating_database_writes"], 0)
        self.assertEqual(out["network_requests"], 0)
        self.assertEqual(out["upstream_updates_fetched"], 0)


if __name__ == "__main__":
    unittest.main()
