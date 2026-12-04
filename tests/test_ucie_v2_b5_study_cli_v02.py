"""Smoke test the bounded B5 CLI without real participant observations."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from ucie_miner.b5_three_arm_study_v02 import b5_arm_order

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "ucie_v2_b5_study_v02.py"
PYTHON = str(ROOT / "src")


def call(*args, raw=b""):
    env = dict(os.environ)
    env["PYTHONPATH"] = PYTHON
    return subprocess.run(
        [sys.executable, str(CLI), *args], input=raw,
        capture_output=True, check=False, env=env, timeout=30,
    )


class B5StudyCliTests(unittest.TestCase):
    def test_plan_no_invented_results(self):
        r = call("plan")
        self.assertEqual(r.returncode, 0, r.stderr.decode(errors="replace"))
        output = json.loads(r.stdout)
        self.assertEqual(output["status"], "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES")
        self.assertEqual(output["actual_human_observations"], 0)
        self.assertIsNone(output["success_rate"])

    def test_order_is_same_as_pinned_protocol(self):
        case = "UCIE-SKILLBOOK-PY-SCANDIR-001"
        r = call("order", "--case", case, "--block", "1")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["order"], list(b5_arm_order(case, 1)))

    def test_empty_score_stays_no_human_observations(self):
        r = call("score", raw=b"[]")
        self.assertEqual(r.returncode, 0)
        output = json.loads(r.stdout)
        self.assertEqual(output["status"], "NO_HUMAN_OBSERVATIONS")
        self.assertEqual(output["complete_blocks"], 0)

    def test_bad_input_and_duplicate_keys_are_not_echoed(self):
        for payload in (
            b"",
            b'{"secret":"sensitive","secret":"another"}',
            b'{"note":"PRIVATE_CONTENT"}',
            b'{"n":NaN}',
            b'garbage_PRIVATE_CONTENT',
        ):
            with self.subTest(payload=payload[:12]):
                r = call("score", raw=payload)
                self.assertEqual(r.returncode, 2)
                self.assertIn(b"UCIE_B5_HOLD", r.stderr)
                self.assertNotIn(b"PRIVATE_CONTENT", r.stderr)
                self.assertNotIn(b"sensitive", r.stderr)
                self.assertEqual(r.stdout, b"")

    def test_unapproved_case_fails(self):
        r = call("order", "--case", "NON_UCIE_CASE", "--block", "1")
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"UCIE_B5_HOLD: UNKNOWN_CASE", r.stderr)


if __name__ == "__main__":
    unittest.main()
