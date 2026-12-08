"""Bounded UCIE-only B4 evolution regression and fail-closed controls."""
from copy import deepcopy
from unittest import TestCase

from ucie_miner import ucie_v2_transfer_knowledge_evolution_v01 as e


class KnowledgeEvolutionTests(TestCase):
    def test_deduplicated_three_claims_and_pinned_sources(self):
        idx = e.build_knowledge_index()
        self.assertEqual(len(idx["concepts"]), 3)
        self.assertEqual(len({c["concept_id"] for c in idx["concepts"]}), 3)
        self.assertEqual({c["claim_code"] for c in idx["concepts"]},
                         e.ALLOWED_CLAIMS)
        for concept in idx["concepts"]:
            self.assertEqual(set(concept["source_pins"]), e.SOURCE_IDS)
            self.assertFalse(concept["export_allowed"])
            self.assertFalse(concept["independent_qa_verified"])

    def test_negative_lessons_and_targeted_retest(self):
        idx = e.build_fixed_evolution_demo()
        self.assertEqual(idx["event_count"], 4)
        self.assertEqual([x["decision"] for x in idx["events"]],
                         ["COUNTEREXAMPLE_RETAINED",
                          "COUNTEREXAMPLE_RETAINED",
                          "RETEST_PROPOSED", "NO_CHANGE"])
        self.assertEqual(idx["events"][2]["affected_concepts"],
                         ["BOUNDED_INPUT_AND_EXPLICIT_SCOPE"])
        self.assertEqual(idx["events"][3]["affected_concepts"], [])
        self.assertEqual(sum(x["retest_proposed"] for x in idx["events"]), 1)
        self.assertFalse(idx["source_version_current_verified"])
        self.assertFalse(idx["customer_release_authorized"])

    def test_duplicate_is_not_a_new_event(self):
        state = e.build_fixed_evolution_demo()
        row = state["events"][0]
        self.assertEqual(e.record_review_observation(
            state, source_id=row["source_id"], claim_code=row["claim_code"],
            reason_code=row["reason_code"], observed_pin=row["observed_pin"]),
            state)
        self.assertEqual(state, e.build_fixed_evolution_demo())

    def test_no_approval_no_network_no_operating_db(self):
        state = e.build_fixed_evolution_demo()
        for field in ("independent_qa_verified", "rights_approved",
                      "customer_release_authorized", "auto_promotion",
                      "history_persisted"):
            self.assertIs(state[field], False)
        self.assertEqual(state["operating_database_writes"], 0)
        self.assertEqual(state["network_requests"], 0)

    def test_unapproved_source_rejected(self):
        state = e.build_knowledge_index()
        with self.assertRaises(e.EvolutionError):
            e.record_review_observation(
                state, source_id="repo:unapproved/private",
                claim_code="BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
                reason_code="UNCHANGED_PIN", observed_pin="a" * 40)

    def test_changed_pin_rejected_not_claimed_as_current(self):
        state = e.build_knowledge_index()
        with self.assertRaises(e.EvolutionError):
            e.record_review_observation(
                state, source_id="doc:git/git",
                claim_code="BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
                reason_code="SOURCE_REVALIDATION_NEEDED",
                observed_pin="f" * 64)

    def test_unknown_claim_rejected(self):
        state = e.build_knowledge_index()
        with self.assertRaises(e.EvolutionError):
            e.record_review_observation(
                state, source_id="doc:git/git",
                claim_code="PROMOTE_ANYTHING",
                reason_code="UNCHANGED_PIN",
                observed_pin=state["concepts"][0]["source_pins"]["doc:git/git"])

    def test_invalid_positive_counterexample_rejected(self):
        state = e.build_knowledge_index()
        with self.assertRaises(e.EvolutionError):
            e.record_review_observation(
                state, source_id="doc:git/git",
                claim_code="BOUNDED_INPUT_AND_EXPLICIT_SCOPE",
                reason_code="FIRST_PARTY_COUNTEREXAMPLE",
                observed_pin=state["concepts"][0]["source_pins"]["doc:git/git"])

    def test_unhashable_claim_is_controlled_rejection(self):
        bad = deepcopy(e.build_fixed_evolution_demo())
        bad["events"][0]["claim_code"] = ["ALL_OUTPUTS_ANONYMIZED"]
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_non_boolean_retest_flag_is_controlled_rejection(self):
        bad = deepcopy(e.build_fixed_evolution_demo())
        bad["events"][0]["retest_proposed"] = 0
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_tampered_event_detected(self):
        state = e.build_fixed_evolution_demo()
        bad = deepcopy(state)
        bad["events"][0]["decision"] = "NO_CHANGE"
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_forged_release_even_with_rehashed_content_rejected(self):
        bad = deepcopy(e.build_fixed_evolution_demo())
        bad["customer_release_authorized"] = True
        bad["content_sha256"] = e._digest(e._core(bad))
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_event_reorder_detected(self):
        bad = deepcopy(e.build_fixed_evolution_demo())
        bad["events"].reverse()
        bad["content_sha256"] = e._digest(e._core(bad))
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_counterexample_attribution_requires_actual_heldout_source(self):
        state = e.build_knowledge_index()
        pins = state["concepts"][0]["source_pins"]
        for sid in sorted(pins):
            for claim in sorted(e.ALLOWED_CLAIMS):
                with self.subTest(source=sid, claim=claim):
                    kwargs = dict(source_id=sid, claim_code=claim,
                                  reason_code="FIRST_PARTY_COUNTEREXAMPLE",
                                  observed_pin=pins[sid])
                    if (sid == "repo:modelcontextprotocol/python-sdk"
                            and claim != "BOUNDED_INPUT_AND_EXPLICIT_SCOPE"):
                        recorded = e.record_review_observation(state, **kwargs)
                        self.assertEqual(recorded["event_count"], 1)
                        self.assertEqual(e.record_review_observation(recorded, **kwargs), recorded)
                    else:
                        with self.assertRaises(e.EvolutionError):
                            e.record_review_observation(state, **kwargs)

    def test_rehashed_counterexample_with_wrong_parent_source_is_rejected(self):
        for sid in ("doc:python/cpython", "doc:git/git"):
            for claim in ("ALL_OUTPUTS_ANONYMIZED", "UNIVERSAL_SDK_COMPATIBILITY"):
                state = e.build_knowledge_index()
                pins = state["concepts"][0]["source_pins"]
                bad = e.record_review_observation(
                    state, source_id="repo:modelcontextprotocol/python-sdk",
                    claim_code=claim, reason_code="FIRST_PARTY_COUNTEREXAMPLE",
                    observed_pin=pins["repo:modelcontextprotocol/python-sdk"])
                row = bad["events"][0]
                row["source_id"] = sid
                row["observed_pin"] = pins[sid]
                row["event_hash"] = e._digest({
                    k: v for k, v in row.items() if k != "event_hash"})
                bad["latest_event_hash"] = row["event_hash"]
                bad["content_sha256"] = e._digest(e._core(bad))
                with self.subTest(source=sid, claim=claim):
                    with self.assertRaises(e.EvolutionError):
                        e.validate_knowledge_index(bad)

    def test_rehashed_wrong_types_are_not_equivalent_to_canonical_claims(self):
        canonical = e.build_fixed_evolution_demo()
        for key, value in (("rights_approved", 0),
                           ("customer_release_authorized", 0),
                           ("network_requests", False),
                           ("operating_database_writes", 0.0),
                           ("event_count", 4.0),
                           ("concepts", tuple(canonical["concepts"]))):
            bad = deepcopy(canonical)
            bad[key] = value
            bad["content_sha256"] = e._digest(e._core(bad))
            with self.subTest(key=key):
                with self.assertRaises(e.EvolutionError):
                    e.validate_knowledge_index(bad)
        bad = deepcopy(canonical)
        bad["concepts"][0]["export_allowed"] = 0
        bad["content_sha256"] = e._digest(e._core(bad))
        with self.assertRaises(e.EvolutionError):
            e.validate_knowledge_index(bad)

    def test_each_public_operation_reuses_one_review_snapshot(self):
        from unittest.mock import patch
        state = e.build_knowledge_index()
        sid = "repo:modelcontextprotocol/python-sdk"
        kwargs = dict(source_id=sid, claim_code="ALL_OUTPUTS_ANONYMIZED",
                      reason_code="FIRST_PARTY_COUNTEREXAMPLE",
                      observed_pin=state["concepts"][0]["source_pins"][sid])
        with patch.object(e, "_baseline", wraps=e._baseline) as reader:
            recorded = e.record_review_observation(state, **kwargs)
            self.assertEqual(reader.call_count, 1)
            reader.reset_mock()
            self.assertEqual(e.record_review_observation(recorded, **kwargs), recorded)
            self.assertEqual(reader.call_count, 1)
            reader.reset_mock()
            self.assertEqual(e.validate_knowledge_index(recorded), recorded)
            self.assertEqual(reader.call_count, 1)
        self.assertEqual(state["event_count"], 0)
        self.assertEqual(recorded["event_count"], 1)

    def test_deterministic_fixed_replay(self):
        self.assertEqual(e.build_fixed_evolution_demo(),
                         e.build_fixed_evolution_demo())


class VersionAssetShelfTests(TestCase):
    def test_existing_review_creates_three_distinct_searchable_assets(self):
        result = e.search_version_review_assets()
        self.assertEqual(result["matched_count"], 3)
        self.assertEqual(result["synthetic_correct_count"], 16)
        self.assertEqual({r["kind"] for r in result["assets"]},
                         {"ENGINE", "SKILLBOOK", "NEGATIVE_LESSON"})
        self.assertEqual(len({r["asset_id"] for r in result["assets"]}), 3)
        for row in result["assets"]:
            self.assertEqual(row["content_sha256"], e._digest(e._core(row)))
            self.assertFalse(row["export_allowed"])
            self.assertFalse(row["rights_approved"])
            self.assertEqual({p["source_id"] for p in row["source_lineage"]},
                             {"repo:python/cpython", "repo:PowerShell/PowerShell"})
        self.assertEqual(result, e.search_version_review_assets())

    def test_search_kind_and_bilingual_terms(self):
        self.assertEqual(e.search_version_review_assets("버전", "ENGINE")["matched_count"], 1)
        self.assertEqual(e.search_version_review_assets("python token")["matched_count"], 3)
        self.assertEqual(e.search_version_review_assets("unmatched")["matched_count"], 0)

    def test_invalid_search_never_echoed(self):
        for query, kind in (("<script>", ""), ("x" * 81, ""),
                            (None, ""), ("", "APPROVED"), ("", [])):
            with self.assertRaises(e.EvolutionError):
                e.search_version_review_assets(query, kind)

    def test_changed_parent_affects_only_three_review_assets(self):
        source = e.search_version_review_assets()["source_lineage"][0]
        sid, pin = source["source_id"], source["revision_hint"]
        candidate = ("0" if pin[0] != "0" else "1") + pin[1:]
        signal = {"source_id": sid, "previous_pin": pin, "candidate_pin": candidate}
        out = e.assess_version_asset_revision_signals((signal,))
        self.assertEqual(len(out["affected_assets"]), 3)
        self.assertEqual(out["proposed_test_files"], [e.VERSION_TEST_FILE])
        self.assertFalse(out["candidate_pin_independently_authenticated"])
        self.assertFalse(out["tests_executed_by_impact_assessment"])
        self.assertFalse(out["automatic_scheduling"])
        self.assertFalse(out["export_allowed"])

    def test_unchanged_and_unlinked_source_do_not_trigger_retest(self):
        source = e.search_version_review_assets()["source_lineage"][0]
        sid, pin = source["source_id"], source["revision_hint"]
        out = e.assess_version_asset_revision_signals((
            {"source_id": sid, "previous_pin": pin, "candidate_pin": pin},
            {"source_id": "doc:git/git", "previous_pin": None, "candidate_pin": "a" * 64},
        ))
        self.assertEqual(out["affected_assets"], [])
        self.assertEqual(out["proposed_test_files"], [])
        self.assertEqual(out["unlinked_source_ids"], ["doc:git/git"])

    def test_invalid_or_duplicate_signal_holds(self):
        source = e.search_version_review_assets()["source_lineage"][0]
        sid, pin = source["source_id"], source["revision_hint"]
        good = {"source_id": sid, "previous_pin": pin, "candidate_pin": pin}
        for signals in ((good, good), ({**good, "previous_pin": None},),
                        ({**good, "candidate_pin": "bad"},),
                        ({**good, "source_id": "repo:external/private"},),
                        ({**good, "execute": True},)):
            with self.assertRaises(e.EvolutionError):
                e.assess_version_asset_revision_signals(signals)
