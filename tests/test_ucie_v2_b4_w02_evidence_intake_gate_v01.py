"""W02 intake never silently promotes public metadata to verified B4."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import ucie_v2_b4_w02_evidence_intake_gate_v01 as gate


def _powershell():
    return {
        "kind": "TEST_RECIPE",
        "source_id": "repo:PowerShell/PowerShell",
        "evidence_reference":
            "pr:28087:373f6a7b7972a0a4b73bfd9737a0d768d28b347e",
        "evidence_sha256":
            "bfb46af89433268872ddb43d1ca7a3f433452ee91ed356a9786940f90118e285",
        "purpose_code": "BOUNDED_VERSION_TEST",
        "version_scope": "7.6.6",
        "dependencies": [],
    }


def _python():
    return {
        "kind": "TEST_RECIPE",
        "source_id": "repo:python/cpython",
        "evidence_reference":
            "pr:153462:999a046b24cff4ba0e72b574196721f66bd08237",
        "evidence_sha256": "a" * 64,
        "purpose_code": "BOUNDED_VERSION_TEST",
        "version_scope": "3.15.0",
        "dependencies": [],
    }


class W02IntakeGateTests(TestCase):
    def test_one_real_preexisting_public_record_held(self):
        result = gate.triage_w02_evidence([_powershell()])
        self.assertEqual(result["unique_count"], 1)
        self.assertEqual(result["hypothesis_count"], 0)
        self.assertFalse(result["review_queue"][0]["hypothesis_created"])
        self.assertEqual(result["review_queue"][0]["triage_status"],
                         "HOLD_MECHANISM_NOT_REVIEWED")

    def test_two_approved_sources_same_purpose_do_not_prove_mechanism(self):
        result = gate.triage_w02_evidence([_powershell(), _python()])
        self.assertEqual(result["unique_count"], 2)
        self.assertEqual(result["cross_source_purpose_matches"][0]
                         ["distinct_sources"], 2)
        self.assertEqual(result["hypothesis_count"], 0)

    def test_duplicate_not_counted_twice(self):
        x = _powershell()
        result = gate.triage_w02_evidence([x, deepcopy(x)])
        self.assertEqual(result["submitted_count"], 2)
        self.assertEqual(result["duplicate_count"], 1)
        self.assertEqual(result["unique_count"], 1)

    def test_source_order_deterministic(self):
        self.assertEqual(gate.triage_w02_evidence([_python(), _powershell()])
                         ["content_sha256"],
                         gate.triage_w02_evidence([_powershell(), _python()])
                         ["content_sha256"])

    def test_same_revision_conflicting_evidence_blocked(self):
        x = _powershell()
        y = deepcopy(x)
        y["evidence_sha256"] = "f" * 64
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x, y])

    def test_same_identity_different_version_is_not_silent_duplicate(self):
        x = _powershell()
        y = deepcopy(x)
        y["version_scope"] = "7.6.7"
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x, y])

    def test_unapproved_repository_blocked(self):
        x = _powershell()
        x["source_id"] = "repo:unknown/secret"
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x])

    def test_fake_approval_field_blocked(self):
        x = _powershell()
        x["owner_signed"] = True
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x])

    def test_invalid_sha_blocked(self):
        x = _powershell()
        x["evidence_sha256"] = "bad"
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x])

    def test_empty_and_oversize_blocked(self):
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([])
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([_powershell()] * (gate.MAX_ITEMS + 1))

    def test_unsupported_version_blocked(self):
        x = _powershell()
        x["version_scope"] = "<unspecified>"
        with self.assertRaises(gate.IntakeGateError):
            gate.triage_w02_evidence([x])

    def test_false_w02_qa_escalation_blocked(self):
        from ucie_miner import library_entry as original
        real = original.build_library_entry(_powershell())
        forged = deepcopy(real)
        forged["independent_qa_status"] = "PASSED"
        with patch.object(gate, "build_library_entry", return_value=forged):
            with self.assertRaises(gate.IntakeGateError):
                gate.triage_w02_evidence([_powershell()])

    def test_no_implicit_network_approval_or_release(self):
        result = gate.triage_w02_evidence([_powershell()])
        self.assertFalse(result["source_fetch_performed"])
        self.assertFalse(result["source_code_executed"])
        self.assertFalse(result["rights_approved"])
        self.assertFalse(result["customer_release_authorized"])
        self.assertFalse(result["auto_promoted"])
        self.assertEqual(result["network_requests"], 0)
        self.assertEqual(result["operating_database_writes"], 0)

    def test_curated_and_new_unreviewed_evidence_stay_separate(self):
        result = gate.combined_curated_and_unreviewed([_powershell(), _python()])
        self.assertEqual(result["pending_intake"]["hypothesis_count"], 0)
        self.assertEqual(result["curated_review"]
                         ["source_pinned_synthesis"]["record_count"], 4)
        self.assertFalse(result["unreviewed_evidence_used_as_hypothesis_proof"])


def _handoff(*refs, status="LINKED_UNVERIFIED_NO_GO"):
    """UCIE-authored W04 handoff shape; no actual collector DB is read."""
    from hashlib import sha256
    from ucie_miner.public_discovery import SOURCE_SKILL
    tasks = []
    for source, reference, evidence in refs:
        tasks.append({
            "source": source, "reference": reference,
            "skill_id": SOURCE_SKILL[source], "pattern_code": "BOUNDED_VERSION_TEST",
            "evidence_sha256": evidence,
            "candidate_id_sha256": sha256(
                (source + reference + evidence).encode("ascii")).hexdigest(),
            "status": "UNVERIFIED_CANDIDATE_ONLY", "approval": False,
            "blocking_reasons": ["VERIFICATION_NOT_PERFORMED"],
            "stage6_candidate": None,
        })
    return {
        "schema": "UCIE_PUBLIC_CANDIDATE_VERIFICATION_HANDOFF_V1",
        "status": status, "source_revisions": len(tasks),
        "linked_revisions": len(tasks), "pending_source_revisions": 0,
        "auto_promoted": False, "production_approved": False,
        "deploy_allowed": False, "tasks": tasks,
    }


class CollectedEvidenceReviewTests(TestCase):
    PS = "PowerShell/PowerShell"
    PIN = "373f6a7b7972a0a4b73bfd9737a0d768d28b347e"
    PY = "python/cpython"
    PY_PIN = "999a046b24cff4ba0e72b574196721f66bd08237"

    def test_existing_parent_pin_metadata_does_not_trigger_retest(self):
        result = gate.review_collected_handoff(_handoff(
            (self.PS, "pr:28087:" + self.PIN, "a" * 64),
            (self.PS, "fix-pr:28087:" + self.PIN + ":" + "c" * 64, "b" * 64)))
        self.assertEqual(result["returned_count"], 2)
        self.assertEqual(result["grouped_revision_count"], 1)
        self.assertEqual(len(result["rows"][0]["review_candidate_sha256s"]), 2)
        self.assertEqual(result["rows"][0]["route_status"],
                         "KNOWN_PARENT_PIN_METADATA_ONLY_NO_RETEST")
        self.assertEqual(result["proposed_test_files"], [])

    def test_new_pr_in_same_repo_never_claims_parent_revision(self):
        result = gate.review_collected_handoff(_handoff(
            (self.PS, "pr:28088:" + "d" * 40, "a" * 64)))
        self.assertEqual(result["rows"][0]["route_status"],
                         "HOLD_NEW_RESEARCH_CANDIDATE_NOT_PARENT_REVISION")
        self.assertEqual(result["affected_assets"], [])

    def test_exact_parent_candidate_routes_to_existing_impact_engine(self):
        batch = _handoff(
            (self.PS, "pr:28087:" + "d" * 40, "a" * 64),
            (self.PY, "pr:153462:" + "e" * 40, "b" * 64))
        result = gate.review_collected_handoff(batch)
        self.assertEqual(len(result["affected_assets"]), 3)
        self.assertEqual(result["proposed_test_files"],
                         ["test_ucie_v2_b4_falsification_revision_batch_v01.py"])
        self.assertTrue(result["whole_snapshot_reviewed"])
        self.assertEqual(result["content_sha256"], gate._digest({
            k: v for k, v in result.items() if k != "content_sha256"}))
        reverse = deepcopy(batch)
        reverse["tasks"].reverse()
        self.assertEqual(result, gate.review_collected_handoff(reverse))
        for flag in ("source_revision_authenticated", "automatic_scheduling",
                     "tests_executed", "customer_release_authorized", "history_persisted"):
            self.assertIs(result[flag], False)

    def test_competing_pins_never_selected(self):
        result = gate.review_collected_handoff(_handoff(
            (self.PS, "pr:28087:" + "d" * 40, "a" * 64),
            (self.PS, "pr:28087:" + "e" * 40, "b" * 64)))
        self.assertEqual(result["proposed_test_files"], [])
        self.assertEqual({r["route_status"] for r in result["rows"]},
                         {"HOLD_COMPETING_PARENT_REVISION_HINTS"})

    def test_partial_snapshot_checks_hidden_competing_parent_pin(self):
        batch = _handoff(
            (self.PS, "pr:28087:" + "d" * 40, "a" * 64),
            (self.PS, "pr:28087:" + "e" * 40, "b" * 64))
        result = gate.review_collected_handoff(batch, limit=1)
        self.assertFalse(result["whole_snapshot_reviewed"])
        self.assertEqual(result["next_offset"], 1)
        self.assertEqual(result["proposed_test_files"], [])
        self.assertEqual(result["rows"][0]["route_status"], "HOLD_COMPETING_PARENT_REVISION_HINTS")
        self.assertEqual(result["complete_changed_parent_cohorts"], ["repo:" + self.PS])

    def test_large_unrelated_page_does_not_block_complete_parent_cohort(self):
        parent = (self.PS, "pr:28087:" + "d" * 40, "a" * 64)
        other = [(self.PS, "pr:" + str(29000 + i) + ":" + "f" * 40, "b" * 64)
                 for i in range(24)]
        batch = _handoff(parent, *other)
        # W04 sorts by item ID, so locate the parent on its actual page.
        from ucie_miner.library_search import search_linked_public_candidates
        offset = next(i for i in range(len(batch["tasks"]))
                      if search_linked_public_candidates(batch, offset=i, limit=1)
                      ["items"][0]["public_url"].endswith("/28087"))
        result = gate.review_collected_handoff(batch, offset=offset, limit=1)
        self.assertFalse(result["whole_snapshot_reviewed"])
        self.assertEqual(len(result["affected_assets"]), 3)
        self.assertEqual(len(result["proposed_test_files"]), 1)

    def test_overlarge_parent_cohort_holds_without_guessing(self):
        # Different evidence digests on one exact PR revision remain distinct.
        refs = [(self.PS, "pr:28087:" + "d" * 40, format(i, "064x"))
                for i in range(21)]
        result = gate.review_collected_handoff(_handoff(*refs), limit=1)
        self.assertEqual(result["proposed_test_files"], [])
        self.assertEqual(result["rows"][0]["route_status"],
                         "HOLD_PARENT_COHORT_EXCEEDS_REVIEW_BOUND")

    def test_mcp_parent_uses_existing_two_asset_dependency(self):
        result = gate.review_collected_handoff(_handoff(
            ("modelcontextprotocol/python-sdk", "pr:3696:" + "e" * 40, "a" * 64)))
        self.assertEqual(len(result["affected_assets"]), 2)
        self.assertEqual(len(result["proposed_test_files"]), 3)
        self.assertNotIn("UCIE-B4-VERSION-ENGINE", result["affected_assets"])

    def test_missing_source_linkage_is_explicit_hold(self):
        result = gate.review_collected_handoff(
            _handoff(status="REVIEW_LEDGER_ABSENT_NO_GO"))
        self.assertEqual(result["status"], "HOLD_SOURCE_LINKAGE_INCOMPLETE")
        self.assertIsNone(result["total_matches"])
        self.assertEqual(result["proposed_test_files"], [])

    def test_forged_approval_and_unapproved_repo_rejected(self):
        batch = _handoff((self.PS, "pr:28087:" + self.PIN, "a" * 64))
        batch["tasks"][0]["approval"] = True
        with self.assertRaises(ValueError):
            gate.review_collected_handoff(batch)
        batch = _handoff((self.PS, "pr:28087:" + self.PIN, "a" * 64))
        batch["tasks"][0]["source"] = "private/other"
        with self.assertRaises(ValueError):
            gate.review_collected_handoff(batch)


    def test_complete_handoff_cannot_hide_missing_task_count(self):
        batch = _handoff((self.PS, "pr:28087:" + "d" * 40, "a" * 64))
        batch["linked_revisions"] = batch["source_revisions"] = 2
        with self.assertRaises(gate.IntakeGateError):
            gate.review_collected_handoff(batch)

    def test_opt_in_entry_uses_existing_reader_and_no_missing_ledger_creation(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "UCIE"
            root.mkdir()
            from ucie_miner.public_discovery import DiscoveryError
            with self.assertRaises(DiscoveryError):
                gate.review_existing_collected_library(root)
            self.assertEqual(list(root.iterdir()), [])
            (root / "runtime").mkdir()
            before = sorted(root.rglob("*"))
            result = gate.review_existing_collected_library(root)
            self.assertEqual(result["status"], "HOLD_SOURCE_LINKAGE_INCOMPLETE")
            self.assertEqual(before, sorted(root.rglob("*")))
            with self.assertRaises(gate.IntakeGateError):
                gate.review_existing_collected_library(Path(tmp))
            with self.assertRaises(gate.IntakeGateError):
                gate.review_existing_collected_library(root, limit=21)

    def test_opt_in_entry_passes_validated_reader_output_to_impact(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        batch = _handoff((self.PS, "pr:28087:" + "d" * 40, "a" * 64))
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "UCIE"
            root.mkdir()
            with patch("ucie_miner.verification_handoff.prepare_verification_handoff",
                       return_value=batch) as read:
                result = gate.review_existing_collected_library(root)
            read.assert_called_once_with(root)
            self.assertEqual(len(result["affected_assets"]), 3)
            self.assertEqual(len(result["proposed_test_files"]), 1)


    def test_hidden_parent_changes_are_not_hidden_by_display_pagination(self):
        from ucie_miner.library_search import search_linked_public_candidates
        batch = _handoff((self.PS, "pr:28087:" + "d" * 40, "a" * 64),
                         (self.PS, "pr:28088:" + "f" * 40, "b" * 64))
        offset = next(i for i in range(2)
                      if search_linked_public_candidates(batch, offset=i, limit=1)
                      ["items"][0]["public_url"].endswith("/28088"))
        result = gate.review_collected_handoff(batch, offset=offset, limit=1)
        self.assertEqual(result["rows"][0]["route_status"],
                         "HOLD_NEW_RESEARCH_CANDIDATE_NOT_PARENT_REVISION")
        self.assertEqual(len(result["affected_assets"]), 3)
        self.assertEqual(len(result["proposed_test_files"]), 1)
        self.assertEqual(result["parent_impact_scope"], "ALL_THREE_PINNED_PARENT_COHORTS")

    def test_conflict_holds_assets_without_inventing_candidate(self):
        result = gate.review_collected_handoff(_handoff(
            (self.PS, "pr:28087:" + "d" * 40, "a" * 64),
            (self.PS, "pr:28087:" + "e" * 40, "b" * 64)), limit=1)
        self.assertEqual(result["affected_assets"], [])
        self.assertEqual(result["proposed_test_files"], [])
        self.assertEqual(len(result["unresolved_parent_asset_ids"]), 3)
        self.assertEqual(result["unresolved_parent_source_ids"], ["repo:" + self.PS])
