"""UCIE shared CORE and dependent collector regressions; no live network."""
from contextlib import closing
from email.message import Message
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from ucie_miner import public_discovery as discovery
from ucie_miner import public_hourly_staging as staging
from ucie_miner import owner_dependent_cycle as dependent
from ucie_miner import shared_core_authority as authority
from ucie_miner import shared_core_quota as quota
from ucie_miner.shared_core_followup import FollowupBudget

class SharedCoreIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "UCIE"
        self.runtime = self.root / "runtime"
        self.runtime.mkdir(parents=True)
        self.now = 1790000000
        self.q = quota.SharedCoreQuota(self.root, clock=lambda: self.now)
        self.reset = self.now + 3500
        self.op = "a" * 64

    def headers(self, remaining=55, reset=None):
        return {"X-RateLimit-Limit":"60", "X-RateLimit-Remaining":str(remaining),
                "X-RateLimit-Reset":str(self.reset if reset is None else reset),
                "X-RateLimit-Resource":"core"}

    def bootstrap(self, remaining=55):
        token = self.q.reserve(quota.BASE_URL, reviewed_bootstrap=True)
        self.assertEqual(self.q.complete(token, status_code=200,
                         headers=self.headers(remaining))["phase"], "READY")

    def enable(self):
        (self.runtime / authority.OP_RECEIPT).write_text(json.dumps({
            "schema":"UCIE_OWNER_BASE_RECOVERY_AFTER_STAGE10_V01",
            "state":"SUCCESS","operation_sha256":self.op,"stage10_held":True,
            "p11_rearmed":False,"auto_promoted":False}), encoding="ascii")
        (self.runtime / authority.MARKER).write_text(json.dumps({
            "schema":authority.SCHEMA,"owner_recovery_operation_sha256":self.op,
            "stage10":True,"p11":True}), encoding="ascii")
        (self.runtime / staging.OPT_IN_FILENAME).write_text(
            staging.OPT_IN_TOKEN, encoding="ascii")

    def opener(self, remaining=55):
        msg = Message()
        msg["Content-Type"] = "application/json"
        for key, value in self.headers(remaining).items():
            msg[key] = value
        response = MagicMock()
        response.status = 200
        response.headers = msg
        response.read.return_value = b"[]"
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        return opener

    def test_dependent_cannot_bootstrap_or_reset(self):
        url = discovery.public_feed_url("git/git")
        self.assertFalse(self.q.dependent_admission("P11")["admitted_preview"])
        with self.assertRaises(quota.CoreQuotaHold):
            self.q.reserve(url, role="P11")
        self.assertFalse(self.q.path.exists())
        self.bootstrap()
        self.now = self.reset + quota.RESET_SETTLE
        self.assertEqual(self.q.first_get_admission()["decision"], "ADMIT")
        with self.assertRaises(quota.CoreQuotaHold):
            self.q.reserve(url, role="P11")
        self.assertEqual(self.q.inspect()["phase"], "READY")
        token = self.q.reserve(quota.BASE_URL)
        self.assertEqual(self.q.complete(token, status_code=200,
            headers=self.headers(reset=self.now+3500))["phase"], "READY")

    def test_p11_uses_same_transactional_ledger(self):
        self.bootstrap()
        op = self.opener(54)
        url = discovery.public_feed_url("PowerShell/PowerShell")
        callbacks = []
        with patch.object(discovery.urllib.request, "build_opener", return_value=op):
            result = discovery.public_feed_get(url, core_quota=self.q,
                core_role="P11", before_http=lambda: callbacks.append(self.q.inspect()["phase"]))
        self.assertEqual(result, [])
        self.assertEqual(callbacks, ["INFLIGHT"])
        self.assertEqual(op.open.call_count, 1)
        self.assertEqual(self.q.inspect()["remaining_estimate"], 54)
        self.assertEqual(self.q.inspect()["phase"], "READY")
        request = op.open.call_args.args[0]
        self.assertEqual(request.full_url, url)
        self.assertEqual(request.get_method(), "GET")
        self.assertIsNone(request.get_header("Authorization"))

    def test_concurrent_reservation_and_sticky_403(self):
        self.bootstrap()
        first = self.q.reserve(discovery.public_feed_url("git/git"), role="P11")
        other = quota.SharedCoreQuota(self.root, clock=lambda: self.now)
        with self.assertRaises(quota.CoreQuotaHold):
            other.reserve(quota.BASE_URL)
        other.complete(first, status_code=403)
        self.assertEqual(self.q.inspect()["reason"], "UPSTREAM_403_429_STICKY_HOLD")
        self.now = self.reset + quota.RESET_SETTLE
        self.assertEqual(self.q.first_get_admission()["decision"], "HOLD")
        with self.assertRaises(quota.CoreQuotaHold):
            self.q.reserve(quota.BASE_URL)

    def test_role_allowlist_and_reserve_floor(self):
        self.bootstrap(quota.STAGE10_RESERVE_FLOOR)
        self.assertFalse(self.q.dependent_admission("P11")["admitted_preview"])
        for url,role in [
            ("https://api.github.com/repos/unknown/private/pulls/1","STAGE15"),
            ("https://api.github.com/repos/git/git/commits?per_page=20","P11"),
            ("https://api.github.com/repos/git/git/releases?per_page=10&page=101","STAGE14"),
            ("https://api.github.com/repos/git/git/pulls?state=closed&sort=updated&direction=desc&per_page=20&page=501","STAGE13"),
            (discovery.public_feed_url("git/git"),"P11")]:
            with self.assertRaises(quota.CoreQuotaHold):
                self.q.reserve(url, role=role)
        self.assertEqual(self.q.inspect()["remaining_estimate"],quota.STAGE10_RESERVE_FLOOR)
        token = self.q.reserve(quota.BASE_URL)
        self.assertEqual(self.q.inspect()["phase"],"INFLIGHT")
        self.q.complete(token, status_code=200,
                        headers=self.headers(quota.STAGE10_RESERVE_FLOOR-1))

    def test_real_stage10_batch_shared_transport(self):
        self.bootstrap()
        self.enable()
        op = self.opener()
        with patch.object(discovery.urllib.request,"build_opener",return_value=op):
            result = staging.optional_public_skill_staging(self.root,
                shared_core_quota=self.q, include_downstream_core=False)
        self.assertEqual(result["status"],"STAGE10_SHARED_CORE_STAGED_UNVERIFIED_NO_GO")
        self.assertEqual(result["public_gets_attempted"],6)
        self.assertEqual(op.open.call_count,6)
        self.assertFalse(result["downstream_stages_run"])
        self.assertEqual(result["approved_rules_added"],0)
        self.assertFalse(result["production_approved"])
        self.assertEqual(self.q.inspect()["remaining_estimate"],49)
        self.assertFalse((self.runtime/"public_miner.sqlite3").exists())

    def test_stale_batch_and_missing_owner_optin_no_get(self):
        self.bootstrap()
        with patch.object(discovery.urllib.request,"build_opener") as op:
            self.assertEqual(dependent.run_after_base(self.root,{},quota=self.q)
                             ["dependent_stage_status"],dependent.DISABLED)
            self.enable()
            self.now += quota.MAX_OBSERVATION_AGE+1
            self.assertEqual(dependent.run_after_base(self.root,{},quota=self.q)
                             ["dependent_stage_status"],dependent.PAUSED)
            op.assert_not_called()

    def test_owner_marker_drift_never_enables(self):
        self.enable()
        self.assertTrue(authority.approved(self.root,"p11"))
        path = self.runtime/authority.MARKER
        cfg=json.loads(path.read_text())
        cfg["owner_recovery_operation_sha256"]="b"*64
        path.write_text(json.dumps(cfg),encoding="ascii")
        with self.assertRaises(ValueError):
            authority.approved(self.root,"p11")
        self.assertEqual(dependent.run_after_base(self.root,{},quota=self.q)
                         ["dependent_stage_status"],dependent.FAILED)

    def test_followup_limits_and_failure_stop(self):
        self.bootstrap()
        budget = FollowupBudget(self.root,self.q)
        url=discovery.public_feed_url("git/git")
        transport=MagicMock(return_value=[])
        for _ in range(quota.DEPENDENT_LIMITS["STAGE13"]):
            budget.fetch("STAGE13",transport,url)
        with self.assertRaises(discovery.DiscoveryError):
            budget.fetch("STAGE13",transport,url)
        self.assertEqual(transport.call_count,5)
        with self.assertRaises(discovery.DiscoveryError):
            budget.fetch("STAGE14",MagicMock(side_effect=discovery.DiscoveryError("synthetic")),url)
        self.assertFalse(budget.admitted("STAGE15"))
        with self.assertRaises(discovery.DiscoveryError):
            budget.fetch("STAGE15",transport,url)
        self.assertEqual(transport.call_count,5)

    def test_dependent_failure_hold_preserves_history(self):
        self.bootstrap()
        self.enable()
        with patch.object(staging,"optional_public_skill_staging") as stage:
            for status in (dependent.FAILED,dependent.HELD):
                self.assertEqual(dependent.run_after_base(self.root,
                    {"dependent_stage_status":status},quota=self.q),
                    {"dependent_stage_status":dependent.HELD})
            stage.assert_not_called()

    def test_ambiguous_headers_stop_next_stage(self):
        self.bootstrap()
        opener=self.opener()
        opener.open.return_value.__enter__.return_value.headers["X-RateLimit-Remaining"]="55"
        with patch.object(discovery.urllib.request,"build_opener",return_value=opener):
            with self.assertRaises(discovery.DiscoveryError):
                discovery.public_feed_get(discovery.public_feed_url("git/git"),
                    core_quota=self.q,core_role="P11")
            self.assertEqual(self.q.inspect()["phase"],"HOLD")
            with self.assertRaises(discovery.DiscoveryError):
                discovery.public_feed_get(discovery.public_feed_url("git/git"),
                    core_quota=self.q,core_role="P11")
        self.assertEqual(opener.open.call_count,1)

if __name__=="__main__":
    unittest.main()
