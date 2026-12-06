"""BASE/B6 integration: real local worker and synthetic evidence, no live GET."""
from __future__ import annotations

from contextlib import closing, redirect_stdout, redirect_stderr
from datetime import datetime, timedelta, timezone
from email.message import Message
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from ucie_miner import core, worker, shared_core_quota as quota_module
from ucie_miner import owner_dependent_cycle as dependent
from ucie_miner import public_hourly_staging as staging
from ucie_miner import public_discovery as discovery

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
OPERATION = "a" * 64
EPOCH = 1799000000


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class BaseB6Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "UCIE"
        self.runtime = self.root / "runtime"
        self.runtime.mkdir(parents=True)
        self.entry = load("ucie_base_entry_fixture", SCRIPTS / "public_miner_cycle.py")
        self.gate = load("ucie_base_root_fixture", SCRIPTS / "ucie_owner_root_gate_v01.py")
        self.entry.ROOT = self.root
        self.now = EPOCH

    def prior(self, *, age=3700):
        prior = {
            "schema":"UCIE_MINER_CYCLE_V1", "status":"COLLECTED_UNVERIFIED",
            "started_utc":datetime.fromtimestamp(self.now-age, timezone.utc).isoformat(),
            "finished_utc":datetime.fromtimestamp(self.now-age+2, timezone.utc).isoformat(),
            "sources_checked":1,"new_candidates":0,"consecutive_failures":0,
            "verification_pass":0,"production_approved":False,
            "owner_base_recovery":True,"owner_recovery_operation_sha256":OPERATION,
            "stage10_403_carried_forward":True,"stage10_status":"STAGE10_HOURLY_FAILED_NO_GO",
            "stage10_error_type":"DiscoveryError","stage10_error_category":"UPSTREAM_HTTP_403",
            "stage10_error_phase":"STAGE10_BATCH",
        }
        return prior

    def save_prior(self, prior):
        (self.runtime/"last_run.json").write_text(json.dumps(prior), encoding="ascii")

    def cli(self, args):
        out=io.StringIO()
        with redirect_stdout(out):
            code=self.entry.main(args)
        return code,json.loads(out.getvalue())

    def test_cli_relocation_gate_precedes_imports(self):
        with patch.object(self.entry,"os",SimpleNamespace(name="nt")), \
             patch.dict(sys.modules, {"ucie_owner_root_gate_v01":self.gate}), \
             patch.object(self.gate,"require_owner_runtime_root",
                          side_effect=self.gate.OwnerRootError("missing marker")) as check, \
             patch.object(self.entry,"_load_runtime") as imports:
            code,receipt=self.cli(["--owner-relocated-runtime"])
            self.assertEqual(code,2)
            self.assertEqual(receipt["reason"],"UCIE_OWNER_RUNTIME_ROOT_NOT_APPROVED")
            check.assert_called_once_with(self.root,relocated=True,platform="nt")
            imports.assert_not_called()
        self.assertEqual(list(self.runtime.iterdir()),[])

    def test_cli_mixed_modes_denied_before_runtime(self):
        with patch.object(self.entry,"_require_launch_root") as root, \
             patch.object(self.entry,"_load_runtime") as imports, \
             redirect_stderr(io.StringIO()):
            for args in (["--owner-relocated-runtime","--owner-base-hourly"],
                         ["--owner-relocated-runtime","--owner-relocated-runtime"],
                         ["--owner-relocated-runtime","--owner-reviewed-failed-receipt-sha256",OPERATION],
                         ["--owner-base-hourl"],["--unknown"]):
                with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                    self.entry.main(args)
                self.assertEqual(exc.exception.code,2)
            root.assert_not_called()
            imports.assert_not_called()

    def test_legacy_and_relocated_preserve_worker_contract(self):
        def completed(_root, *, collect, enforce_schedule):
            self.assertTrue(enforce_schedule)
            return collect(_root)
        base={"status":"COLLECTED_UNVERIFIED","sources_checked":2,
              "new_candidates":1,"verification_pass":0,"production_approved":False}
        staged={"status":"STAGE10_UNVERIFIED_STAGED_NO_GO",
                "stage17_quality_status":"STAGE17_QUALITY_OBSERVED_UNVERIFIED_NO_GO",
                "stage17_quality_candidate_count":3,"stage17_quality_candidate_delta":-1}
        with patch.object(self.entry,"_require_launch_root") as gate, \
             patch.object(self.entry,"_load_runtime",return_value=(
                 completed,MagicMock(return_value=base.copy()),
                 discovery.classify_stage10_discovery_error,discovery.STAGE10_FAILURE_PHASES)), \
             patch.object(staging,"optional_public_skill_staging",return_value=staged):
            for args,relocated in (([],False),(["--owner-relocated-runtime"],True)):
                code,receipt=self.cli(args)
                self.assertEqual(code,0)
                gate.assert_called_with(self.root,relocated=relocated)
                self.assertEqual(receipt["stage10"]["stage17_quality_candidate_delta"],-1)
                self.assertFalse(receipt["production_approved"])

    def test_owner_cli_mode_requires_provenance_and_disables_dependents_on_bootstrap(self):
        run=MagicMock(return_value={"status":"COLLECTED_UNVERIFIED"})
        with patch.object(self.entry,"_require_launch_root"), \
             patch.object(self.entry,"_load_runtime",return_value=(
                 run,MagicMock(),discovery.classify_stage10_discovery_error,
                 discovery.STAGE10_FAILURE_PHASES)), \
             patch.object(self.entry,"_owner_hourly_provenance",return_value=OPERATION) as verify:
            for args,bootstrap in ((["--owner-base-hourly"],False),
                                  (["--owner-base-shared-core"],False),
                                  (["--owner-base-shared-core-bootstrap-once",
                                    "--owner-reviewed-failed-receipt-sha256","b"*64],True)):
                code,_=self.cli(args)
                self.assertEqual(code,0)
                kwargs=run.call_args.kwargs
                self.assertEqual(kwargs["owner_base_hourly_operation_sha256"],OPERATION)
                self.assertEqual(kwargs["effective_interval_minutes"],60)
                self.assertIs(kwargs["owner_core_bootstrap_once"],bootstrap)
                self.assertIs(kwargs["owner_dependent_stage10"],not bootstrap)
                self.assertIs(kwargs["owner_base_core_hourly"],True)
                if bootstrap:
                    verify.assert_called_with(self.root,reviewed_failed_sha="b"*64)
                else:
                    verify.assert_called_with(self.root)

    def test_missing_owner_provenance_blocks_worker(self):
        run=MagicMock()
        with patch.object(self.entry,"_require_launch_root"), \
             patch.object(self.entry,"_load_runtime",return_value=(
                 run,MagicMock(),discovery.classify_stage10_discovery_error,
                 discovery.STAGE10_FAILURE_PHASES)), \
             patch.object(self.entry,"_owner_hourly_provenance",side_effect=ValueError("missing")):
            code,receipt=self.cli(["--owner-base-hourly"])
            self.assertEqual(code,2)
            self.assertEqual(receipt["status"],"FAIL_CLOSED")
            run.assert_not_called()
        self.assertEqual(list(self.runtime.iterdir()),[])

    def test_real_owner_provenance_and_backup_sha(self):
        rt=self.runtime
        raw_before=b'{"synthetic":"historical owner preimage"}\n'
        raw_probe=b'{"synthetic":"historical rate probe"}\n'
        (rt/"public_miner_base_recovery_prior_v01.json").write_bytes(raw_before)
        (rt/"public_miner_stage10_403_owner_probe_v01.json").write_bytes(raw_probe)
        backup=rt/"public_miner_base_recovery_snapshot_v01.sqlite3"
        with closing(sqlite3.connect(backup)) as c,c:
            c.execute("CREATE TABLE candidates(id INTEGER PRIMARY KEY)")
            c.execute("CREATE TABLE runs(id INTEGER PRIMARY KEY)")
        queue=rt/"ucie_internal_pending_queue_v1.sqlite3"
        with closing(sqlite3.connect(queue)) as c,c:
            c.execute("CREATE TABLE jobs(kind TEXT, status TEXT)")
        op={"schema":"UCIE_OWNER_BASE_RECOVERY_AFTER_STAGE10_V01",
            "state":"SUCCESS","public_gets_requested":3,"stage10_held":True,
            "p11_rearmed":False,"auto_promoted":False,"task_modified":False,
            "operation_sha256":OPERATION,"old_last_run_sha256":sha256(raw_before).hexdigest(),
            "stage10_probe_sha256":sha256(raw_probe).hexdigest(),
            "db_backup_sha256":sha256(backup.read_bytes()).hexdigest()}
        (rt/"public_miner_base_recovery_once_v01.json").write_text(json.dumps(op),encoding="ascii")
        self.save_prior(self.prior())
        with patch.object(self.entry,"os",SimpleNamespace(name="nt")), \
             patch.object(self.entry,"Path") as path:
            # Both sides of the production comparison are canonical paths.
            # Windows runner temporary paths may include aliases/junctions.
            canonical_root = self.root.resolve()
            path.return_value.resolve.return_value = canonical_root.parent / "wrong-root"
            with self.assertRaisesRegex(ValueError, "UCIE_OWNER_HOURLY_ROOT_HOLD"):
                self.entry._owner_hourly_provenance(self.root)
            path.return_value.resolve.return_value = canonical_root
            self.assertEqual(self.entry._owner_hourly_provenance(self.root),OPERATION)
            with closing(sqlite3.connect(queue)) as c,c:
                c.execute("INSERT INTO jobs VALUES('PUBLIC_INCREMENTAL_MINING','PENDING')")
            with self.assertRaisesRegex(ValueError,"P11_NETWORK_ACTIVE"):
                self.entry._owner_hourly_provenance(self.root)
            with closing(sqlite3.connect(queue)) as c,c:
                c.execute("DELETE FROM jobs")
            (rt/"public_miner_base_recovery_prior_v01.json").write_bytes(b'{"synthetic":"changed owner preimage"}\n')
            with self.assertRaisesRegex(ValueError,"OPERATION_DRIFT"):
                self.entry._owner_hourly_provenance(self.root)

    def clock_types(self):
        testcase=self
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):
                return cls.fromtimestamp(testcase.now,tz or timezone.utc)
        original=quota_module.SharedCoreQuota
        class Quota(original):
            def __init__(self,root,**kwargs):
                super().__init__(root,clock=lambda:testcase.now)
        return Clock,Quota

    def seed_quota(self,Q,reset):
        q=Q(self.root)
        token=q.reserve(quota_module.BASE_URL,reviewed_bootstrap=True)
        h={"X-RateLimit-Limit":"60","X-RateLimit-Remaining":"55",
           "X-RateLimit-Reset":str(reset),"X-RateLimit-Resource":"core"}
        q.complete(token,status_code=200,headers=h)
        return q

    def test_core_requires_exact_start_and_sixty_minutes(self):
        Clock,Q=self.clock_types()
        q=self.seed_quota(Q,self.now+3500)
        initial=q.inspect()
        collect=MagicMock(side_effect=AssertionError("no GET before exact due"))
        kwargs={"collect":collect,"enforce_schedule":True,"effective_interval_minutes":60,
                "owner_base_hourly_operation_sha256":OPERATION,"owner_base_core_hourly":True}
        with patch.object(worker,"datetime",Clock),patch.object(quota_module,"SharedCoreQuota",Q):
            self.save_prior(self.prior(age=3599))
            out=worker.run_cycle(self.root,**kwargs)
            self.assertEqual(out["status"],"SKIPPED_NOT_DUE")
            self.assertEqual(out["retry_after_seconds"],1)
            prior=self.prior()
            prior.pop("started_utc")
            self.save_prior(prior)
            out=worker.run_cycle(self.root,**kwargs)
            self.assertEqual(out["reason"],"BASE_HOURLY_START_TIME_UNTRUSTED")
            self.assertEqual(out["status"],"SKIPPED_PUBLIC_RATE_OWNER_REVIEW_NO_GET")
        collect.assert_not_called()
        self.assertEqual(q.inspect(),initial)

    def test_real_scheduled_base_resumes_with_shared_quota(self):
        Clock,Q=self.clock_types()
        first=self.now
        q=self.seed_quota(Q,first+3400)
        self.save_prior(self.prior(age=0))
        # Prior collection started and finished before the next hourly tick.
        self.now=first+3600
        headers=Message()
        headers["Content-Type"]="application/json"
        for key,value in {"X-RateLimit-Limit":"60","X-RateLimit-Remaining":"59",
                          "X-RateLimit-Reset":str(self.now+3400),
                          "X-RateLimit-Resource":"core"}.items():
            headers[key]=value
        response=MagicMock()
        response.status=200
        response.headers=headers
        response.read.return_value=b"[]"
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value=response
        with patch.object(worker,"datetime",Clock), \
             patch.object(quota_module,"SharedCoreQuota",Q), \
             patch.object(core.urllib.request,"build_opener",return_value=opener):
            out=worker.run_cycle(self.root,collect=self.entry._collect_owner_base_hourly,
                enforce_schedule=True,effective_interval_minutes=60,
                owner_base_hourly_operation_sha256=OPERATION,
                owner_base_core_hourly=True,owner_dependent_stage10=True)
        self.assertEqual(out["status"],"COLLECTED_UNVERIFIED",out)
        self.assertEqual(out["owner_pilot_gets_attempted"],1)
        self.assertTrue(out["stage10_403_carried_forward"])
        self.assertEqual(out["dependent_stage_status"],dependent.DISABLED)
        self.assertFalse(out["production_approved"])
        self.assertEqual(opener.open.call_count,1)
        self.assertEqual(q.inspect()["phase"],"READY")
        self.assertEqual(q.inspect()["reset_epoch"],self.now+3400)
        self.assertTrue((self.runtime/"public_miner.sqlite3").is_file())
        self.assertTrue((self.root/out["report_path"]).is_file())

if __name__=="__main__":
    unittest.main()
