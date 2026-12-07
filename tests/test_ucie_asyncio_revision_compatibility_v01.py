"""Replay the unchanged Main asyncio contract against the inert V04 candidate.

No production routing or rule activation. Each inherited test is a separate
unittest case, including a real stdin CLI probe for the candidate module.
"""
from __future__ import annotations

import json
import subprocess
import sys
from unittest.mock import patch

import test_ucie_static_asyncio_resource as legacy
from ucie_miner import static_asyncio_resource_review_v04 as candidate


class AsyncioRevisionCompatibilityTests(legacy.FifthAsyncioCandidateTests):
    def setUp(self):
        super().setUp()
        replacements = patch.multiple(
            legacy,
            CandidateScanError=candidate.CandidateScanError,
            inspect_asyncio_protocol_factory_source=candidate.inspect_asyncio_protocol_factory_source,
        )
        replacements.start()
        self.addCleanup(replacements.stop)

    def test_stdin_cli_is_inert_and_never_claims_rulepack(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m",
             "ucie_miner.static_asyncio_resource_review_v04"],
            input=legacy.PRE.encode("utf-8"),
            capture_output=True, check=False, timeout=15,
        )
        self.assertEqual(result.returncode, 0,
                         result.stderr[:800].decode(errors="replace"))
        output = json.loads(result.stdout)
        self.assertEqual(output["candidate_count"], 3)
        self.assertIs(output["owner_signed"], False)
        self.assertIs(output["auto_fix"], False)
        self.assertIs(output["auto_promoted"], False)
        self.assertIs(output["source_executed"], False)
        self.assertEqual(output["persistent_writes"], 0)
        self.assertEqual(output["source_files_read"], 0)
