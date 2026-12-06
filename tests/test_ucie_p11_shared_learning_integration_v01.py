"""P11 source-only integration: synthetic metadata and disposable ledgers only."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from email.message import Message
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from ucie_miner import p11_closed_loop as p11
from ucie_miner import runtime_pipeline as p10
from ucie_miner import shared_core_authority as authority
from ucie_miner import shared_core_quota as quota
from ucie_miner import public_discovery as discovery
from ucie_miner import experience_application as exp
from ucie_miner import operation_improvement_learning as improvement
from ucie_miner import operation_followup_learning as followup
from ucie_miner import p11_owner_one_get_trial_v01 as legacy
from ucie_miner import worker

T0=datetime(2026,12,6,1,0,tzinfo=timezone.utc)
OP="a"*64

class P11SharedLearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"UCIE"
        self.rt=self.root/"runtime"
        self.rt.mkdir(parents=True)
        p10.initialize(self.root)
        p11.activate(self.root)
        self.epoch=int(T0.timestamp())
        self.q=quota.SharedCoreQuota(self.root,clock=lambda:self.epoch)
        self.reset=self.epoch+3500

    def row(self,number,title="fix regression",source=None):
        source=source or p11.SOURCES[0]
        return {"number":number,"title":title,
                "merged_at":"2026-12-05T12:00:00Z",
                "html_url":f"https://github.com/{source}/pull/{number}",
                "merge_commit_sha":f"{number:040x}",
                "base":{"repo":{"full_name":source}}}

    def owner_optin(self):
        (self.rt/authority.OP_RECEIPT).write_text(json.dumps({
            "schema":"UCIE_OWNER_BASE_RECOVERY_AFTER_STAGE10_V01",
            "state":"SUCCESS","operation_sha256":OP,"stage10_held":True,
            "p11_rearmed":False,"auto_promoted":False}),encoding="ascii")
        (self.rt/authority.MARKER).write_text(json.dumps({
            "schema":authority.SCHEMA,"owner_recovery_operation_sha256":OP,
            "stage10":True,"p11":True}),encoding="ascii")

    def headers(self,remaining):
        return {"X-RateLimit-Limit":"60","X-RateLimit-Remaining":str(remaining),
                "X-RateLimit-Reset":str(self.reset),"X-RateLimit-Resource":"core"}

    def bootstrap(self):
        lease=self.q.reserve(quota.BASE_URL,reviewed_bootstrap=True)
        self.q.complete(lease,status_code=200,headers=self.headers(55))

    def cursor(self):
        with closing(sqlite3.connect((self.rt/p11.DB_NAME).as_uri()+"?mode=ro",uri=True)) as c:
            return c.execute("SELECT source_index,last_attempt_at,last_attempt_failed,total_public_gets FROM cursor").fetchone()

    def test_owner_optin_and_stale_budget_no_get_no_cursor_advance(self):
        self.bootstrap()
        before=self.cursor()
        with patch.object(discovery.urllib.request,"build_opener") as opener:
            result=p11.collect_one(self.root,now=T0,shared_core_quota=self.q)
            self.assertEqual(result["status"],"P11_SHARED_CORE_OWNER_HOLD_NO_GET")
            self.assertEqual(result["public_api_gets_this_call"],0)
            self.owner_optin()
            self.epoch+=quota.MAX_OBSERVATION_AGE+1
            result=p11.collect_one(self.root,now=T0+timedelta(seconds=quota.MAX_OBSERVATION_AGE+1),
                                   shared_core_quota=self.q)
            self.assertEqual(result["status"],"P11_SHARED_CORE_WAIT_NO_GET")
            self.assertEqual(result["public_api_gets_this_call"],0)
            opener.assert_not_called()
        self.assertEqual(self.cursor(),before)

    def test_actual_guarded_p11_transport_commits_once(self):
        self.bootstrap()
        self.owner_optin()
        msg=Message()
        msg["Content-Type"]="application/json"
        for k,v in self.headers(54).items():
            msg[k]=v
        response=MagicMock()
        response.status=200
        response.headers=msg
        response.read.return_value=json.dumps([self.row(1)]).encode()
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value=response
        with patch.object(discovery.urllib.request,"build_opener",return_value=opener):
            result=p11.collect_one(self.root,now=T0,shared_core_quota=self.q)
            self.assertEqual(result["status"],"P11_PUBLIC_HASH_METADATA_STAGED_UNVERIFIED")
            self.assertEqual(result["public_api_gets_this_call"],1)
            self.assertEqual(result["new_unverified_leads"],1)
            early=p11.collect_one(self.root,now=T0+timedelta(seconds=1),shared_core_quota=self.q)
            self.assertEqual(early["status"],"P11_RATE_WINDOW_NOT_DUE")
            self.assertEqual(early["public_api_gets_this_call"],0)
        self.assertEqual(opener.open.call_count,1)
        self.assertEqual(self.q.inspect()["remaining_estimate"],54)
        self.assertEqual(self.cursor(),(1,p11._stamp(T0),0,1))

    def test_protected_owner_roots_and_injected_transport_denial(self):
        for root in (Path("D:/UCIE"),Path("D:/UCIE_PROJECT/UCIE")):
            self.assertTrue(authority.owner_runtime_requires_authority(root))
        self.assertFalse(authority.owner_runtime_requires_authority(self.root))
        with patch.object(authority,"owner_runtime_requires_authority",return_value=True):
            with self.assertRaisesRegex(p11.P11Error,"transport cannot be replaced"):
                p11.collect_one(self.root,now=T0,fetch=MagicMock())
            self.owner_optin()
            with self.assertRaisesRegex(p11.P11Error,"clock and quota"):
                p11.collect_one(self.root,now=T0,shared_core_quota=self.q)

    def test_revoked_owner_authority_blocks_learning_and_rearm(self):
        p11.collect_one(self.root,now=T0,fetch=lambda _:[self.row(2)])
        before=(self.rt/p11.DB_NAME).read_bytes()
        with patch.object(authority,"owner_runtime_requires_authority",return_value=True), \
             patch.object(p11,"evaluate_ucie_owned_recipe") as evaluate:
            out=p11.learn_one(self.root,now=T0+timedelta(seconds=1))
            self.assertEqual(out["reason"],"OWNER_OPT_IN_REQUIRED")
            self.assertEqual(out["experience_ledger_writes"],0)
            self.assertTrue(p10._safe_handler(self.root,"EXPERIENCE_CLOSED_LOOP"))
            p10._schedule(self.root,now=T0)
            evaluate.assert_not_called()
        self.assertEqual(before,(self.rt/p11.DB_NAME).read_bytes())
        with closing(sqlite3.connect(self.rt/p10.queue.DB_NAME)) as c:
            kinds={x[0] for x in c.execute("SELECT kind FROM jobs")}
        self.assertTrue(kinds.isdisjoint(p10.P11_KINDS))

    def test_novel_nominal_coverage_then_no_duplicate(self):
        p11.collect_one(self.root,now=T0,fetch=lambda _:[self.row(n) for n in range(1,5)])
        results=[p11.learn_one(self.root,now=T0+timedelta(seconds=n)) for n in (1,2,3)]
        self.assertEqual([r["workload"] for r in results],[128,256,512])
        self.assertTrue(all(r["auto_promoted"] is False for r in results))
        with patch.object(p11,"evaluate_ucie_owned_recipe",
                          side_effect=AssertionError("duplicate nominal work")):
            hold=p11.learn_one(self.root,now=T0+timedelta(seconds=4))
        self.assertEqual(hold["status"],"P11_IMPROVEMENT_REVIEW_HOLD_NO_GO")
        self.assertEqual(hold["pending_lead_dispositions"]["coverage_deferred"],1)
        self.assertEqual(p11.status(self.root)["first_party_experiences"],3)
        self.assertEqual(p11.status(self.root)["awaiting_synthetic_experiment"],1)

    def test_private_history_absent_is_explicit_hold_not_fake_receipt(self):
        path=self.root/"src"/"ucie_miner"
        before=(self.rt/p11.DB_NAME).read_bytes()
        with patch.object(exp,"__file__",str(path/"experience_application.py")), \
             patch.object(p11,"__file__",str(path/"p11_closed_loop.py")):
            with self.assertRaisesRegex(exp.ExperienceApplicationError,"missing or unbounded"):
                exp.read_operation_matrix_history(self.root)
            result=exp.p11_feedback_preview(self.root,include_records=True,
                                            include_operation_matrices=True,
                                            include_compositional_trials=True)
            self.assertIsNone(result["operation_matrix_history"])
            self.assertEqual(result["operation_matrix_history_status"],"MATRIX_RECEIPT_LINKAGE_HELD")
            self.assertEqual(result["recorded_experiments"],0)
            self.assertFalse(result["auto_promoted"])
            self.assertEqual(exp.review_operation_comparisons(self.root,result)["status"],
                             "OPERATION_COMPARISON_REVIEW_HELD")
        self.assertEqual(before,(self.rt/p11.DB_NAME).read_bytes())
        self.assertFalse((self.root/"docs").exists())

    def test_compositional_and_followup_evaluators_are_first_party_bounded(self):
        # Pure evaluators only: never adopt a candidate or infer a historical
        # record. These are new test observations, not an owner DB replay.
        with patch("urllib.request.urlopen",side_effect=AssertionError("NO NETWORK")), \
             patch("urllib.request.build_opener",side_effect=AssertionError("NO NETWORK")), \
             patch("subprocess.run",side_effect=AssertionError("NO COMMAND")):
            for module in (improvement,followup):
                for domain in module.DOMAINS:
                    with self.subTest(module=module.__name__,domain=domain):
                        result=module.evaluate(domain)
                        self.assertEqual(result["case_count"],16)
                        self.assertEqual(len(result["observations"]),16)
                        self.assertEqual(result["candidate_exact"],16)
                        self.assertEqual(result["regressions"],0)
                        self.assertEqual(result["weakened_hold_cases"],0)
        self.assertEqual(p11.status(self.root)["first_party_experiences"],0)

    def test_legacy_owner_route_stops_before_consuming_proof(self):
        with patch.object(legacy,"_scope",return_value=self.root), \
             patch.object(authority,"owner_runtime_requires_authority",return_value=True), \
             patch.object(legacy,"_prepare") as prepare, \
             patch.object(worker,"_single_instance") as lock:
            with self.assertRaisesRegex(legacy.OneGetError,"shared CORE review"):
                legacy.apply_one(self.root,expected_sha256="b"*64,
                                 consent=legacy.CONSENT,now=T0)
            prepare.assert_not_called()
            lock.assert_not_called()

if __name__=="__main__":
    unittest.main()
