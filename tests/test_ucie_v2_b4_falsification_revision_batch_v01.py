"""B4 end-to-end first-party executable counterexamples and revision review."""
from copy import deepcopy
from unittest import TestCase

from ucie_miner import ucie_v2_b4_falsification_revision_batch_v01 as b


class FalsificationBatchTests(TestCase):
    def test_executable_first_party_positive_and_negative(self):
        result = b.evaluate_first_party_trials(b._trial_specs())
        self.assertEqual(result["case_count"], 6)
        self.assertEqual(result["counts"]["baseline_correct"], 4)
        self.assertEqual(result["counts"]["challenger_correct"], 6)
        self.assertEqual(result["counts"]["baseline_false_accepts"], 2)
        self.assertEqual(result["counts"]["challenger_false_accepts"], 0)
        self.assertTrue(result["first_party_pure_python_executed"])
        self.assertFalse(result["upstream_runtime_executed"])

    def test_bounded_candidate_does_not_accept_prefix_spoof(self):
        self.assertTrue(b._legacy_prefix_match("7.6.6", "7.6.60"))
        self.assertFalse(b._bounded_exact_match("7.6.6", "7.6.60"))
        self.assertFalse(b._bounded_exact_match("3.15.0", "3.15.00"))
        self.assertTrue(b._bounded_exact_match("3.15.0", "3.15.0"))

    def test_non_numeric_version_is_not_valid(self):
        self.assertFalse(b._bounded_exact_match("7.6.6", "7.6.6-preview"))
        self.assertFalse(b._bounded_exact_match("7.6.6", "<script>"))

    def test_actual_review_batch_produces_original_assets(self):
        result = b.build_falsification_revision_batch()
        self.assertTrue(result["revision"]["observed_first_party_gain"])
        self.assertEqual(
            result["revision"]["review_option"],
            "PROPOSE_REVISION_FOR_INDEPENDENT_REVIEW")
        self.assertIn("접두 문자열", result["skillbook_chapter_draft"]["text"])
        self.assertEqual(
            result["machine_engine_draft"]["algorithm"],
            "EXACT_NUMERIC_VERSION_TOKEN_MATCH")
        self.assertFalse(result["machine_engine_draft"]["export_allowed"])
        self.assertFalse(result["skillbook_chapter_draft"]["publication_authorized"])
        self.assertFalse(result["actual_upstream_python_or_powershell_tested"])

    def test_same_fixture_replay_deterministic(self):
        self.assertEqual(b.build_falsification_revision_batch(),
                         b.build_falsification_revision_batch())

    def test_reordered_fixture_still_deterministic(self):
        self.assertEqual(
            b.evaluate_first_party_trials(b._trial_specs()),
            b.evaluate_first_party_trials(list(reversed(b._trial_specs()))))

    def test_tampered_expected_truth_rejected(self):
        cases = b._trial_specs()
        cases[1]["expected"] = True
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases)

    def test_boolean_truth_int_spoof_rejected(self):
        cases = b._trial_specs()
        cases[0]["expected"] = 1
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases)

    def test_affected_only_retests_and_unchanged_controls(self):
        revision = b.build_falsification_revision_batch()["revision"]
        self.assertEqual(revision["affected_only_retest_case_ids"],
                         ["ps-prefix-spoof", "py-prefix-spoof"])
        self.assertEqual(revision["unaffected_controls_preserved"],
                         ["ps-other", "py-other"])

    def test_bad_version_fields_rejected(self):
        cases = b._trial_specs()
        cases[0]["observed_version"] = ["7.6.6"]
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases)

    def test_synthetic_draft_not_customer_proof(self):
        result = b.build_falsification_revision_batch()
        self.assertTrue(result["first_party_synthetic_trials_executed"])
        self.assertFalse(result["actual_upstream_python_or_powershell_tested"])
        self.assertFalse(result["revision"]["engine_activated"])
        self.assertFalse(result["revision"]["original_skillbook_replaced"])

    def test_unreviewed_fixture_id_rejected(self):
        cases = b._trial_specs()
        cases[0]["case_id"] = "outside"
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases)

    def test_duplicate_fixture_rejected(self):
        cases = b._trial_specs()
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases + [deepcopy(cases[0])])

    def test_untrusted_extra_field_rejected(self):
        cases = b._trial_specs()
        cases[0]["owner_approved"] = True
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(cases)

    def test_unbounded_fixture_list_rejected(self):
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials([])
        with self.assertRaises(b.FalsificationError):
            b.evaluate_first_party_trials(b._trial_specs() * 5)

    def test_review_ledger_append_and_idempotent_replay(self):
        empty = b.new_in_memory_revision_ledger()
        bundle = b.build_falsification_revision_batch()
        once = b.append_revision_for_review(empty, bundle)
        twice = b.append_revision_for_review(once, bundle)
        self.assertEqual(once["count"], 1)
        self.assertEqual(once, twice)
        self.assertNotEqual(empty["content_sha256"], once["content_sha256"])
        self.assertFalse(once["persisted"])
        self.assertFalse(once["owner_approved"])

    def test_forged_release_in_rehashed_bundle_refused(self):
        bundle = b.build_falsification_revision_batch()
        forged = deepcopy(bundle)
        forged["owner_release_authorized"] = True
        forged["content_sha256"] = b._hash({
            k: v for k, v in forged.items() if k != "content_sha256"})
        with self.assertRaises(b.FalsificationError):
            b.append_revision_for_review(b.new_in_memory_revision_ledger(), forged)

    def test_history_hash_tampering_rejected(self):
        ledger = b.append_revision_for_review(
            b.new_in_memory_revision_ledger(),
            b.build_falsification_revision_batch())
        bad = deepcopy(ledger)
        bad["events"][0]["bundle"]["revision"]["baseline_correct"] = 6
        bad["content_sha256"] = b._hash({
            k: v for k, v in bad.items() if k != "content_sha256"})
        with self.assertRaises(b.FalsificationError):
            b.validate_in_memory_revision_ledger(bad)

    def test_no_io_or_auto_adoption(self):
        bundle = b.build_falsification_revision_batch()
        for name in ("source_revision_authenticated", "independent_qa_verified",
                     "rights_approved", "owner_release_authorized",
                     "auto_promotion", "model_training_performed",
                     "history_persisted"):
            self.assertIs(bundle[name], False)
        self.assertEqual(bundle["network_requests"], 0)
        self.assertEqual(bundle["operating_database_writes"], 0)


class CanonicalVersionEngineTests(TestCase):
    def test_canonical_tokens_and_distinct_components(self):
        for target, observed, expected in (
                ("3.15.0", "3.15.0", "EXACT_TOKEN_MATCH"),
                ("7.6.6", "7.6.60", "DIFFERENT_TOKEN"),
                ("2.47", "2.47.0", "DIFFERENT_TOKEN"),
                ("0.0", "0.0", "EXACT_TOKEN_MATCH"),
                ("999999999.999999999.999999999.999999999",
                 "999999999.999999999.999999999.999999999", "EXACT_TOKEN_MATCH")):
            with self.subTest(target=target, observed=observed):
                self.assertEqual(b.compare_version_tokens(target, observed), expected)

    def test_unsupported_equal_values_never_count_as_match(self):
        for token in ("03.15.0", "3.15.00", "3.\uFF11\uFF15.0", "3.15.0rc1",
                      "2.47.1.windows.1", "7.6.6 ", "7.6.6\n", "1..2",
                      "1", "1.2.3.4.5", "1234567890.1", "1" * 4000,
                      None, True, [], {"version": "1.2"}):
            with self.subTest(token_type=type(token)):
                self.assertEqual(b.compare_version_tokens(token, token),
                                 "UNKNOWN_UNSUPPORTED_TOKEN")

    def test_heldout_trial_produces_original_assets_not_runtime_claims(self):
        result = b.build_canonical_version_engine_review()
        self.assertEqual(result["case_count"], 16)
        self.assertEqual(result["correct_count"], 16)
        self.assertEqual(result["v01_false_matches"], 3)
        self.assertEqual(result["v02_false_matches"], 0)
        self.assertEqual(result["status"], "REVIEW_CANDIDATE_SYNTHETIC_GAIN")
        self.assertEqual(result["machine_engine"]["entrypoint"], "compare_version_tokens")
        self.assertFalse(result["machine_engine"]["runtime_compatibility_verified"])
        for flag in ("upstream_runtime_executed", "source_revision_authenticated",
                     "independent_qa_verified", "rights_approved",
                     "owner_release_authorized", "auto_promotion"):
            self.assertIs(result[flag], False)

    def test_parent_bundle_and_existing_ledger_are_preserved(self):
        parent = b.build_falsification_revision_batch()
        ledger = b.append_revision_for_review(b.new_in_memory_revision_ledger(), parent)
        result = b.build_canonical_version_engine_review()
        self.assertEqual(result["parent_bundle_sha256"], parent["content_sha256"])
        self.assertEqual(result["parent_revision_sha256"], parent["revision"]["revision_sha256"])
        self.assertEqual(parent, b.build_falsification_revision_batch())
        self.assertEqual(ledger, b.validate_in_memory_revision_ledger(ledger))
        self.assertEqual(result, b.build_canonical_version_engine_review())


class CompileTransportTests(TestCase):
    def _native_probe(self, source):
        import os
        import subprocess
        import sys
        req = b.build_compile_probe_request(source)
        result = subprocess.run([sys.executable, *req["argv_suffix"]],
                                input=req["stdin_ascii"].encode("ascii"),
                                capture_output=True, timeout=15, shell=False,
                                creationflags=(subprocess.CREATE_NO_WINDOW
                                               if os.name == "nt" else 0))
        return req, result

    def test_native_compile_success_does_not_execute_source(self):
        for source in (b"raise RuntimeError('must not execute')",
                       b"x = 'a\\\"b'\n", "name = '한글'\n".encode("utf-8"),
                       b"assert False\n"):
            req, result = self._native_probe(source)
            self.assertEqual(b.classify_compile_probe_receipt(
                req["source_sha256"], result.returncode, result.stdout, result.stderr),
                "COMPILE_OK")
            self.assertFalse(req["compiled_code_execution"])

    def test_native_syntax_failure_and_null_bytes_are_not_success(self):
        for source in (b"def broken(:", b"x = \x00"):
            req, result = self._native_probe(source)
            self.assertEqual(b.classify_compile_probe_receipt(
                req["source_sha256"], result.returncode, result.stdout, result.stderr),
                "SOURCE_SYNTAX_REJECTED")

    def test_actual_python_wrong_mode_failure_is_transport_unknown(self):
        import os
        import subprocess
        import sys
        req = b.build_compile_probe_request(b"x = 1")
        result = subprocess.run([sys.executable, *req["argv_suffix"]],
                                input=b"compile(b'x = 1', '<fixture>', exec)\n",
                                capture_output=True, timeout=15, shell=False,
                                creationflags=(subprocess.CREATE_NO_WINDOW
                                               if os.name == "nt" else 0))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"TypeError", result.stderr)
        self.assertEqual(b.classify_compile_probe_receipt(
            req["source_sha256"], result.returncode, result.stdout, result.stderr),
            "TRANSPORT_OR_RECEIPT_UNVERIFIED")

    def test_receipt_wrong_source_exit_duplicate_and_extra_output(self):
        import json
        req, result = self._native_probe(b"x = 1")
        digest = req["source_sha256"]
        row = json.loads(result.stdout)
        variants = (
            (0, json.dumps({**row, "source_sha256": "f"*64}).encode(), b""),
            (2, result.stdout, b""),
            (True, result.stdout, b""),
            (0, result.stdout + b"extra", b""),
            (0, result.stdout, b"unexpected stderr"),
            (0, b'{"schema":1,"schema":2}', b""),
            (0, b"x"*1025, b""),
            (None, b"", b""),
        )
        for code, out, err in variants:
            self.assertEqual(b.classify_compile_probe_receipt(digest, code, out, err),
                             "TRANSPORT_OR_RECEIPT_UNVERIFIED")

    def test_bounded_and_no_interpolated_program(self):
        for source in (None, "", b"", bytearray(b"x"), b"x"*16385):
            with self.assertRaises(b.FalsificationError):
                b.build_compile_probe_request(source)
        req = b.build_compile_probe_request(b"print('UNIQUE_UNTRUSTED_TEXT')")
        self.assertNotIn("UNIQUE_UNTRUSTED_TEXT", req["stdin_ascii"])
        self.assertFalse(req["shell"])
        self.assertFalse(req["customer_input_allowed"])

    def test_original_asset_preserves_incident_not_false_release(self):
        asset = b.build_compile_transport_review_asset()
        self.assertEqual(asset["incident"]["source_files_changed_on_failure"], 0)
        self.assertFalse(asset["immutable_public_content_pins_verified"])
        self.assertFalse(asset["native_tests_run_by_asset_builder"])
        self.assertFalse(asset["integrated_revision_graph_member"])
        self.assertFalse(asset["customer_release_authorized"])
        self.assertEqual(asset, b.build_compile_transport_review_asset())


class StatusCaptureTransferTests(TestCase):
    def _classify(self, code, out, err=b"", complete=True, args=None):
        from ucie_miner import skillbook_git_porcelain_recipe_v01 as git
        return git.classify_status_capture(code, out, err, capture_complete=complete,
            argv_suffix=git.STATUS_CAPTURE_ARGS if args is None else args)

    def test_actual_git_disposable_repository_clean_changed_rename_failure(self):
        import os
        import shutil
        import subprocess
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from ucie_miner import skillbook_git_porcelain_recipe_v01 as git
        executable = shutil.which("git")
        self.assertIsNotNone(executable, "native Git required for this test")
        with TemporaryDirectory(prefix="UCIE_NATIVE_STATUS_FIXTURE_") as tmp:
            base = Path(tmp).resolve()
            root = base / "repo"
            root.mkdir()
            template = base / "empty-template"
            template.mkdir()
            config = base / "empty-config"
            config.write_bytes(b"")
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(config),
                       GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
                       GIT_CEILING_DIRECTORIES=str(base), HOME=str(base),
                       XDG_CONFIG_HOME=str(base), LC_ALL="C")
            def run(*args, cwd=root):
                return subprocess.run([executable, "-c", "core.fsmonitor=false",
                                       "-c", "core.hooksPath=" + str(template), *args],
                                      cwd=cwd, env=env, capture_output=True,
                                      timeout=20, shell=False,
                                      creationflags=(subprocess.CREATE_NO_WINDOW
                                                     if os.name == "nt" else 0))
            def setup(*args):
                result = run(*args)
                self.assertEqual(result.returncode, 0, "fixture setup failed")
            def capture(cwd=root):
                result = run(*git.STATUS_CAPTURE_ARGS, cwd=cwd)
                return self._classify(result.returncode, result.stdout, result.stderr)
            setup("init", "--template=" + str(template))
            (root / "tracked.txt").write_bytes(b"fixture\n")
            setup("add", "--", "tracked.txt")
            setup("-c", "user.name=UCIE Fixture", "-c", "user.email=fixture@example.invalid",
                  "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
            clean = capture()
            self.assertEqual(clean["result"], "STATUS_NO_CHANGES_REPORTED")
            self.assertEqual(clean["total_entries"], 0)
            (root / "tracked.txt").write_bytes(b"modified\n")
            (root / "synthetic space.txt").write_bytes(b"untracked\n")
            dirty = capture()
            self.assertEqual(dirty["result"], "STATUS_CHANGES_REPORTED")
            self.assertEqual(dirty["counts"]["tracked_changed"], 1)
            self.assertEqual(dirty["counts"]["untracked"], 1)
            setup("restore", "--", "tracked.txt")
            setup("mv", "--", "tracked.txt", "renamed.txt")
            renamed = capture()
            self.assertEqual(renamed["counts"]["renamed"], 1)
            self.assertEqual(renamed["total_entries"], 2)
            self.assertNotIn("renamed.txt", str(renamed))
            outside = base / "not-a-repository"
            outside.mkdir()
            failed = capture(outside)
            self.assertEqual(failed["result"], "STATUS_CAPTURE_UNVERIFIED")
            self.assertIsNone(failed["counts"])
            self.assertFalse(clean["actual_repository_clean_verified"])

    def test_heldout_capture_controls_reject_false_clean(self):
        cases = (
            (0, b"", b"", True, None, "STATUS_NO_CHANGES_REPORTED"),
            (0, b" M x\x00", b"", True, None, "STATUS_CHANGES_REPORTED"),
            (0, b"?? x\x00", b"", True, None, "STATUS_CHANGES_REPORTED"),
            (0, b"R  new\x00old\x00", b"", True, None, "STATUS_CHANGES_REPORTED"),
            (1, b"", b"", True, None, "STATUS_CAPTURE_UNVERIFIED"),
            (0, b"", b"warning", True, None, "STATUS_CAPTURE_UNVERIFIED"),
            (0, b"", b"", False, None, "STATUS_CAPTURE_UNVERIFIED"),
            (0, b"", b"", True, ("status",), "STATUS_CAPTURE_UNVERIFIED"),
            (0, b" M x", b"", True, None, "STATUS_FORMAT_OR_BUDGET_REJECTED"),
            (0, b"R  new\x00", b"", True, None, "STATUS_FORMAT_OR_BUDGET_REJECTED"),
            (0, b"## branch\x00", b"", True, None, "STATUS_FORMAT_OR_BUDGET_REJECTED"),
            (0, b"x"*8193, b"", True, None, "STATUS_CAPTURE_UNVERIFIED"),
        )
        old_false = new_false = 0
        for rc, out, err, complete, args, expected in cases:
            row = self._classify(rc, out, err, complete, args)
            self.assertEqual(row["result"], expected)
            old_false += rc == 0 and expected != "STATUS_NO_CHANGES_REPORTED"
            new_false += (row["result"] == "STATUS_NO_CHANGES_REPORTED"
                          and expected != "STATUS_NO_CHANGES_REPORTED")
        self.assertEqual((old_false, new_false), (10, 0))

    def test_untrusted_capture_types_and_truncated_at_record_boundary(self):
        for code, out, err, complete, args in (
                (True, b"", b"", True, None),
                (0, "", b"", True, None),
                (0, b"", "", True, None),
                (0, b"", b"", 1, None),
                (0, b" M x\x00", b"", False, None),
                (0, b"", b"", True, ["status"])):
            row = self._classify(code, out, err, complete, args)
            self.assertEqual(row["result"], "STATUS_CAPTURE_UNVERIFIED")
            self.assertIsNone(row["total_entries"])
        row = self._classify(0, b"", b"")
        self.assertFalse(row["capture_origin_authenticated"])
        self.assertFalse(row["ignored_files_assessed"])

    def test_transfer_preserves_existing_compile_and_git_lineage(self):
        from ucie_miner import skillbook_git_porcelain_product_v01 as git
        parent = b.build_compile_transport_review_asset()
        book = git.build_skillbook()
        asset = b.build_status_capture_transfer_asset()
        self.assertEqual(asset["parent_compile_asset_sha256"], parent["content_sha256"])
        self.assertEqual(asset["historical_git_document_sha256"], git.SOURCE_DOC_SHA256)
        self.assertEqual(asset["parent_git_skillbook_id"], book["skillbook_id"])
        self.assertFalse(asset["source_document_reauthenticated"])
        self.assertFalse(asset["native_tests_run_by_asset_builder"])
        self.assertFalse(asset["customer_release_authorized"])
        self.assertEqual(parent, b.build_compile_transport_review_asset())
        self.assertEqual(book, git.build_skillbook())
        self.assertEqual(asset, b.build_status_capture_transfer_asset())
