"""Synthetic receipt fixtures only; no owner receipt, DB or MCP registration."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import unittest

P = Path(__file__).resolve().parents[1] / "scripts" / "ucie_revision_receipt_reader_v01.py"
spec = importlib.util.spec_from_file_location("receipt_reader", P)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class ReceiptReaderTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = r.PROFILES
        self.values = {p: dict(schema=r.PROBE_SCHEMA, commit=r.COMMIT, tree=r.TREE,
            profile=p, operating_database_writes=0, production_adopted=False,
            automatic_scheduling=False, status="PROBE_PASS", source_files=308,
            runtime="3.15.0") for p in r.PROFILES}
        self.values[self.a]["result"] = dict(status="SYNTHETIC_REVISION_PASS",
            tests=14, failures=0, errors=0, skipped=0, failed_tests=[], log_sha256="a"*64)
        self.values[self.b]["result"] = dict(status="OWNER_SNAPSHOT_REVISION_PASS",
            first_trials=1, duplicate_trials=0, existing_tables_unchanged=True,
            totals=dict(baseline_count=51, v03_count=69, candidate_count=87), regressions=0,
            history_scope="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY", full_history_validated=False)

    def inputs(self):
        raw = {p: json.dumps(v).encode() for p, v in self.values.items()}
        return raw, {p: sha256(v).hexdigest() for p, v in raw.items()}

    def reader(self):
        raw, pins = self.inputs()
        return r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)

    def assert_hold(self, value):
        self.assertEqual(value["status"], "RETAINED_RECEIPTS_HOLD")
        self.assertIsNone(value["retained_aggregate"])
        self.assertFalse(value["receipt_pins_matched"])
        self.assertEqual(value["fixed_trials_executed"], 0)
        self.assertEqual(value["operating_database_writes"], 0)

    def test_valid_aggregate_reused_without_current_pass(self):
        read = self.reader()
        first = read()
        self.assertEqual(first["status"], "RETAINED_RECEIPTS_MATCHED_REVIEW_ONLY")
        self.assertEqual(first["retained_aggregate"][self.b]["totals"]["candidate_count"], 87)
        self.assertEqual(first["fixed_trials_executed"], 0)
        self.assertEqual(first["operating_database_writes"], 0)
        for key in ("current_runtime_verified", "full_history_validated", "independent_qa_verified",
                    "mcp_registration_verified", "production_adopted", "automatic_scheduling"):
            self.assertIs(first[key], False)
        first["retained_aggregate"][self.b]["totals"]["candidate_count"] = -1
        self.assertEqual(read()["retained_aggregate"][self.b]["totals"]["candidate_count"], 87)
        self.assertEqual(read(), read())
        with self.assertRaises(TypeError):
            read("caller supplied value")

    def test_no_receipts_or_missing_pin(self):
        self.assert_hold(r.make_retained_receipt_reader()())
        raw, pins = self.inputs()
        pins.pop(self.a)
        self.assert_hold(r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)())

    def test_tampered_bytes_with_old_pin(self):
        raw, pins = self.inputs()
        raw[self.a] += b" "
        self.assert_hold(r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)())

    def test_wrong_commit_tree_runtime_or_profile_even_with_new_digest(self):
        for key, bad in (("commit", "0"*40), ("tree", "0"*40), ("runtime", "3.13.5"), ("profile", self.b)):
            with self.subTest(key=key):
                old = self.values[self.a][key]
                self.values[self.a][key] = bad
                self.assert_hold(self.reader()())
                self.values[self.a][key] = old

    def test_wrong_status_write_or_authority(self):
        for key, bad in (("status", "PROBE_HOLD"), ("operating_database_writes", 1),
                         ("production_adopted", True), ("automatic_scheduling", True)):
            with self.subTest(key=key):
                old = self.values[self.b][key]
                self.values[self.b][key] = bad
                self.assert_hold(self.reader()())
                self.values[self.b][key] = old

    def test_bool_not_integer(self):
        self.values[self.b]["result"]["first_trials"] = True
        self.assert_hold(self.reader()())

    def test_duplicate_trials_or_regression(self):
        for key, bad in (("duplicate_trials", 1), ("regressions", 1),
                         ("existing_tables_unchanged", False), ("full_history_validated", True)):
            with self.subTest(key=key):
                old = self.values[self.b]["result"][key]
                self.values[self.b]["result"][key] = bad
                self.assert_hold(self.reader()())
                self.values[self.b]["result"][key] = old

    def test_bad_trial_counts(self):
        self.values[self.a]["result"]["skipped"] = 1
        self.assert_hold(self.reader()())

    def test_unexpected_private_field_not_echoed(self):
        self.values[self.b]["result"]["private_rows"] = ["do-not-echo"]
        value = self.reader()()
        self.assert_hold(value)
        self.assertNotIn("do-not-echo", json.dumps(value))

    def test_duplicate_json_fields(self):
        raw, pins = self.inputs()
        raw[self.a] = raw[self.a].replace(b'"tests": 14', b'"tests": 0, "tests": 14')
        pins[self.a] = sha256(raw[self.a]).hexdigest()
        self.assert_hold(r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)())

    def test_oversized_or_malformed_input(self):
        for bad in (b"x"*(r.MAX_BYTES+1), b"\xff", b"[", b"["*2000+b"]"*2000):
            raw, pins = self.inputs()
            raw[self.a] = bad
            pins[self.a] = sha256(bad).hexdigest()
            self.assert_hold(r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)())

    def test_inputs_mutated_after_creation_do_not_change_response(self):
        raw, pins = self.inputs()
        read = r.make_retained_receipt_reader(receipts=raw, expected_sha256=pins)
        raw.clear(); pins.clear()
        self.assertTrue(read()["receipt_pins_matched"])


if __name__ == "__main__":
    unittest.main()
