"""Exact source cohort routing for the scoped machine-receipt review."""
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import ucie_v2_revision_impact_v01 as mod
from ucie_miner import skillbook_structured_receipt_review_v01 as book
from ucie_miner.public_discovery import SOURCE_SKILL

PYTHON = "python/cpython"
POWERSHELL = "PowerShell/PowerShell"
PY_PR = 133712
PS_PR = 17857
PY_PIN = "c89a66feb12110e68e63a6293e3ed9c9fd180412"
PS_PIN = "2424ad83aa4d44fe9e8f507485744e00c66cde58"


def handoff(*refs, status="LINKED_UNVERIFIED_NO_GO"):
    tasks = []
    for source, reference, evidence in refs:
        tasks.append({
            "source": source, "reference": reference,
            "skill_id": SOURCE_SKILL.get(source, "invalid"),
            "pattern_code": "MACHINE_RECEIPT_TRANSPORT_REVIEW",
            "evidence_sha256": evidence,
            "candidate_id_sha256": sha256((source + reference + evidence).encode("ascii")).hexdigest(),
            "status": "UNVERIFIED_CANDIDATE_ONLY", "approval": False,
            "blocking_reasons": ["VERIFICATION_NOT_PERFORMED"],
            "stage6_candidate": None,
        })
    return {"schema": "UCIE_PUBLIC_CANDIDATE_VERIFICATION_HANDOFF_V1",
            "status": status, "source_revisions": len(tasks),
            "linked_revisions": len(tasks), "pending_source_revisions": 0,
            "auto_promoted": False, "production_approved": False,
            "deploy_allowed": False, "tasks": tasks}


def ref(source, number, pin, digest="a" * 64):
    return source, f"pr:{number}:{pin}", digest


class ScopedTransportImpactTests(TestCase):
    def test_graph_uses_original_scope_and_exact_pr_anchors_without_running_trials(self):
        with patch.object(book, "run_scoped_transport_trials", side_effect=AssertionError("must not run")):
            graph = mod.build_scoped_transport_review_graph()
        h = book.build_scoped_transport_hypothesis()
        self.assertEqual(graph["previous_hypothesis_id"], h["hypothesis_id"])
        self.assertEqual(graph["asset_review_sha256s"][h["hypothesis_id"]], h["content_sha256"])
        self.assertEqual(graph["asset_review_sha256s"][mod.TRANSPORT_BOOK], h["editorial_record_sha256"])
        self.assertEqual(graph["source_pins"], {"repo:"+PYTHON: PY_PIN, "repo:"+POWERSHELL: PS_PIN})
        self.assertEqual(graph["exact_pr_anchors"]["repo:"+PYTHON]["pr_number"], PY_PR)
        self.assertEqual(graph["trial_asset_digest_kind"], "RECIPE_NOT_EXECUTED_RECEIPT")
        self.assertFalse(graph["source_revision_authenticated"])
        self.assertEqual(graph["graph_sha256"], mod._digest({k:v for k,v in graph.items() if k!="graph_sha256"}))

    def test_exact_parent_change_routes_all_and_only_four_linked_assets(self):
        graph = mod.build_scoped_transport_review_graph()
        with patch.object(mod, "_assess_graph", wraps=mod._assess_graph) as closure:
            r = mod.review_scoped_transport_handoff(handoff(ref(PYTHON,PY_PR,"d"*40)))
        closure.assert_called_once()
        self.assertEqual(closure.call_args.args[0], ({"source_id":"repo:"+PYTHON,"previous_pin":PY_PIN,"candidate_pin":"d"*40},))
        self.assertEqual(r["affected_assets"], list(graph["assets"]))
        self.assertEqual(len(r["affected_assets"]), 4)
        self.assertEqual(len(r["proposed_test_files"]), 5)
        self.assertEqual(r["status"], "REVIEW_ONLY_AFFECTED_RETEST_PROPOSAL")
        self.assertEqual({x["previous_review_sha256"] for x in r["asset_review_states"]}, set(graph["asset_review_sha256s"].values()))
        self.assertTrue(all(x["status"]=="HOLD_CANDIDATE_CHANGE_RETEST_PROPOSED" for x in r["asset_review_states"]))

    def test_two_changed_parents_deduplicate_and_order_is_stable(self):
        h = handoff(ref(PYTHON,PY_PR,"d"*40), ref(POWERSHELL,PS_PR,"e"*40))
        before = deepcopy(h)
        a = mod.review_scoped_transport_handoff(h)
        self.assertEqual(h,before)
        h["tasks"].reverse()
        self.assertEqual(a,mod.review_scoped_transport_handoff(h))
        self.assertEqual(len(a["candidate_changed_source_ids"]),2)
        self.assertEqual(len(a["proposed_test_files"]),len(set(a["proposed_test_files"])))
        self.assertEqual(a["receipt_sha256"],mod._digest({k:v for k,v in a.items() if k!="receipt_sha256"}))

    def test_older_version_recipe_prs_and_other_sources_do_not_trigger(self):
        h = handoff(ref(PYTHON,153462,"d"*40),ref(POWERSHELL,28087,"e"*40),ref("git/git",42,"f"*40))
        r = mod.review_scoped_transport_handoff(h)
        self.assertEqual(r["affected_assets"],[])
        self.assertEqual(r["proposed_test_files"],[])
        self.assertEqual({x["status"] for x in r["cohorts"]},{"NO_PARENT_OBSERVATION_NOT_FRESHNESS_PROOF"})
        self.assertFalse(r["current_applicability_verified"])

    def test_same_revision_different_metadata_preserved_not_a_new_pin(self):
        h = handoff(ref(PYTHON,PY_PR,PY_PIN), (PYTHON,f"fix-pr:{PY_PR}:{PY_PIN}:"+"c"*64,"b"*64))
        r = mod.review_scoped_transport_handoff(h)
        row = next(x for x in r["cohorts"] if x["source_id"]=="repo:"+PYTHON)
        self.assertEqual(row["status"],"KNOWN_PARENT_PIN_METADATA_ONLY_NO_RETEST")
        self.assertEqual(len(row["metadata_observations"][0]["metadata"]),2)
        self.assertEqual(r["proposed_test_files"],[])

    def test_conflicting_pin_holds_all_even_if_other_parent_has_unique_change(self):
        h = handoff(ref(PYTHON,PY_PR,"d"*40),ref(PYTHON,PY_PR,"e"*40),ref(POWERSHELL,PS_PR,"f"*40))
        r = mod.review_scoped_transport_handoff(h)
        self.assertEqual(r["status"],"HOLD_SCOPED_PARENT_COHORT_UNRESOLVED")
        self.assertEqual(r["unresolved_parent_source_ids"],["repo:"+PYTHON])
        self.assertEqual(len(r["unresolved_parent_asset_ids"]),4)
        self.assertEqual(r["proposed_test_files"],[])
        self.assertEqual(r["unaffected_assets"],[])
        self.assertTrue(all(x["status"]=="HOLD_PARENT_COHORT_UNRESOLVED" for x in r["asset_review_states"]))

    def test_oversize_exact_cohort_holds_not_truncated_guess(self):
        h = handoff(*(ref(PYTHON,PY_PR,"d"*40,f"{i:064x}") for i in range(21)))
        r = mod.review_scoped_transport_handoff(h)
        self.assertEqual(r["proposed_test_files"],[])
        row = next(x for x in r["cohorts"] if x["source_id"]=="repo:"+PYTHON)
        self.assertEqual((row["returned_count"],row["total_matches"]),(20,21))
        self.assertEqual(row["status"],"HOLD_PARENT_COHORT_EXCEEDS_REVIEW_BOUND")

    def test_large_unrelated_cohort_does_not_block_exact_parent(self):
        h = handoff(ref(PYTHON,PY_PR,"d"*40),*(ref(PYTHON,200000+i,"f"*40) for i in range(24)))
        r = mod.review_scoped_transport_handoff(h)
        self.assertEqual(len(r["affected_assets"]),4)
        self.assertEqual(r["source_linked_count"],25)

    def test_incomplete_source_linkage_never_claims_unchanged(self):
        r = mod.review_scoped_transport_handoff(handoff(status="REVIEW_LEDGER_ABSENT_NO_GO"))
        self.assertEqual(r["status"],"HOLD_SOURCE_LINKAGE_INCOMPLETE")
        self.assertIsNone(r["source_linked_count"])
        self.assertEqual(r["unaffected_assets"],[])
        self.assertEqual(len(r["unresolved_parent_asset_ids"]),4)

    def test_bad_handoff_counts_approval_and_foreign_source_rejected(self):
        h = handoff(ref(PYTHON,PY_PR,"d"*40))
        h["source_revisions"] = h["linked_revisions"] = 2
        with self.assertRaises(mod.RevisionImpactError):
            mod.review_scoped_transport_handoff(h)
        h = handoff(ref(PYTHON,PY_PR,"d"*40));h["tasks"][0]["approval"] = True
        with self.assertRaises(ValueError):
            mod.review_scoped_transport_handoff(h)
        with self.assertRaises(ValueError):
            mod.review_scoped_transport_handoff(handoff(ref("unapproved/private",1,"d"*40)))

    def test_wrong_pr_in_returned_cohort_is_rejected(self):
        from ucie_miner.library_search import search_linked_public_candidates
        h = handoff(ref(PYTHON,PY_PR,"d"*40))
        def corrupt(*args,**kwargs):
            r = search_linked_public_candidates(*args,**kwargs)
            if r["items"]: r["items"][0]["public_url"] = "https://github.com/python/cpython/pull/153462"
            return r
        with patch("ucie_miner.library_search.search_linked_public_candidates",side_effect=corrupt):
            with self.assertRaises(mod.RevisionImpactError):
                mod.review_scoped_transport_handoff(h)

    def test_no_authority_escalation_and_existing_graph_not_mutated(self):
        graph = mod.build_scoped_transport_review_graph()
        r = mod.review_scoped_transport_handoff(handoff(ref(PYTHON,PY_PR,"d"*40)))
        for k in ("tests_executed","source_revision_authenticated","candidate_pin_independently_authenticated","independent_qa_verified","customer_release_authorized","automatic_scheduling","auto_promoted","model_trained","history_persisted","historical_receipts_rebound","current_applicability_verified"):
            self.assertIs(r[k],False)
        self.assertEqual(r["operating_database_writes"],0)
        self.assertEqual(r["network_requests"],0)
        self.assertEqual(graph,mod.build_scoped_transport_review_graph())

    def test_existing_reader_is_reused_without_an_extra_intake(self):
        from pathlib import Path
        h = handoff(ref(PYTHON,PY_PR,"d"*40))
        with patch("ucie_miner.ucie_v2_b4_w02_evidence_intake_gate_v01.read_existing_collection_handoff",return_value=h) as reader:
            result = mod.review_existing_scoped_transport_library(Path("UCIE"))
        reader.assert_called_once_with(Path("UCIE"))
        self.assertEqual(result,mod.review_scoped_transport_handoff(h))
