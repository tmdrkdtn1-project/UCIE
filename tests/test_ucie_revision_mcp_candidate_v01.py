import dataclasses
from datetime import datetime, timedelta, timezone
import importlib.util
import inspect
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
import threading
import unittest
from unittest.mock import patch

P = Path(__file__).resolve().parents[1] / "scripts" / "ucie_revision_mcp_candidate_v01.py"
spec = importlib.util.spec_from_file_location("ucie_fixed_adapter", P)
a = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = a
spec.loader.exec_module(a)


def grant(**changes):
    fields = dict(project=a.PROJECT, repository=a.REPOSITORY, grant_id="a"*64,
                  commit="b"*40, tree="c"*40, profile=a.PROFILE,
                  runner_sha256=a.RUNNER_SHA,
                  expires_utc=datetime.now(timezone.utc)+timedelta(minutes=10))
    return a.LocalGrant(**(fields|changes))


def response(g, **changes):
    value = dict(schema=a.RUNNER_SCHEMA, status="PROBE_PASS", commit=g.commit,
                 tree=g.tree, profile=g.profile, operating_database_writes=0,
                 production_adopted=False, automatic_scheduling=False,
                 source_files=308, runtime="3.15.0", result=dict(
                     status="SYNTHETIC_REVISION_PASS", tests=14, failures=0,
                     errors=0, skipped=0, failed_tests=[], log_sha256="d"*64))
    return subprocess.CompletedProcess([], 0, json.dumps(value|changes).encode("ascii"), b"")


class AdapterTests(unittest.TestCase):
    def test_grant_rejects_other_project_repo_profile_and_wrong_hash(self):
        for fields in (dict(project="OTHER"), dict(repository="other/repo"),
                       dict(profile="owner_snapshot_revision"), dict(commit="--help"),
                       dict(tree="x"*40), dict(runner_sha256="0"*64),
                       dict(grant_id="fake"), dict(expires_utc=datetime.now(timezone.utc)-timedelta(seconds=1)),
                       dict(expires_utc=datetime.now(timezone.utc)+timedelta(hours=2))):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                a.bind_synthetic_probe(grant(**fields), lambda _: True)

    def test_no_caller_arguments_and_frozen_grant(self):
        g=grant(); tool=a.bind_synthetic_probe(g, lambda _: False)
        self.assertEqual(len(inspect.signature(tool).parameters),0)
        with self.assertRaises(TypeError): tool(approved=True)
        with self.assertRaises(dataclasses.FrozenInstanceError): g.commit="e"*40

    def test_integrity_before_claim_and_no_execution_on_bad_bytes(self):
        calls=[]; tool=a.bind_synthetic_probe(grant(),lambda g:calls.append(g) or True)
        with patch.object(a,"_pinned_runner",side_effect=ValueError("wrong bytes")), \
             patch.object(a,"_execute",side_effect=AssertionError("must not run")):
            self.assertEqual(tool()["status"],"RUNNER_INTEGRITY_HOLD")
            self.assertEqual(tool()["status"],"GRANT_ALREADY_ATTEMPTED")
        self.assertEqual(calls,[])

    def test_claim_denial_and_unknown_are_terminal(self):
        for callback, status in ((lambda _:False,"LOCAL_CLAIM_DENIED"),
                                 (lambda _:1,"LOCAL_CLAIM_DENIED")):
            tool=a.bind_synthetic_probe(grant(),callback)
            with patch.object(a,"_execute",side_effect=AssertionError("must not run")):
                self.assertEqual(tool()["status"],status)
                self.assertEqual(tool()["status"],"GRANT_ALREADY_ATTEMPTED")
        def broken(_): raise OSError("secret detail")
        tool=a.bind_synthetic_probe(grant(),broken)
        self.assertEqual(tool()["status"],"LOCAL_CLAIM_UNKNOWN_NO_REPLAY")
        self.assertEqual(tool()["status"],"GRANT_ALREADY_ATTEMPTED")

    def test_expires_between_binding_and_call(self):
        g=grant(); tool=a.bind_synthetic_probe(g,lambda _:self.fail("claim"))
        with patch.object(a,"_utc_now",return_value=g.expires_utc):
            self.assertEqual(tool()["status"],"GRANT_EXPIRED_OR_INVALID")

    def test_repeated_and_concurrent_calls_execute_once(self):
        g=grant(); count=[]; lock=threading.Lock()
        def claim(v):
            with lock: count.append(v)
            return True
        tool=a.bind_synthetic_probe(g,claim)
        with patch.object(a.subprocess,"run",return_value=response(g)) as run:
            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes=list(pool.map(lambda _:tool()["status"],range(8)))
            self.assertEqual(outcomes.count("SYNTHETIC_PROBE_PASS"),1)
            self.assertEqual(outcomes.count("GRANT_ALREADY_ATTEMPTED"),7)
            self.assertEqual(run.call_count,1)
            args, kw=run.call_args
            self.assertEqual(args[0],[sys.executable,"-I","-B","-","--commit",g.commit,"--tree",g.tree,"--profile",a.PROFILE,"--approve"])
            self.assertEqual(a.sha256(kw["input"]).hexdigest(),a.RUNNER_SHA)
        self.assertEqual(count,[g])

    def test_server_claim_prevents_rebinding_replay(self):
        g=grant(); seen=set()
        def claim(v):
            if v.grant_id in seen:return False
            seen.add(v.grant_id);return True
        with patch.object(a.subprocess,"run",return_value=response(g)) as run:
            self.assertEqual(a.bind_synthetic_probe(g,claim)()["status"],"SYNTHETIC_PROBE_PASS")
            self.assertEqual(a.bind_synthetic_probe(g,claim)()["status"],"LOCAL_CLAIM_DENIED")
            self.assertEqual(run.call_count,1)

    def test_bad_child_receipts_do_not_pass_or_leak(self):
        g=grant()
        for changes in (dict(commit="0"*40),dict(operating_database_writes=True),
                        dict(profile="owner_snapshot_revision"),dict(runtime="3.13.5"),
                        dict(production_adopted=True),dict(private_rows=["never leak"]),
                        dict(result=dict(status="SYNTHETIC_REVISION_PASS",tests=14,failures=0,
                                         errors=0,skipped=1,failed_tests=[],log_sha256="d"*64))):
            tool=a.bind_synthetic_probe(g,lambda _:True)
            with patch.object(a.subprocess,"run",return_value=response(g,**changes)):
                out=tool()
            self.assertEqual(out["status"],"EXECUTION_UNKNOWN_OR_INVALID_NO_REPLAY")
            self.assertNotIn("never leak",json.dumps(out))

    def test_timeout_is_not_retried(self):
        tool=a.bind_synthetic_probe(grant(),lambda _:True)
        with patch.object(a.subprocess,"run",side_effect=subprocess.TimeoutExpired("hidden",1)) as run:
            self.assertEqual(tool()["status"],"EXECUTION_UNKNOWN_OR_INVALID_NO_REPLAY")
            self.assertEqual(tool()["status"],"GRANT_ALREADY_ATTEMPTED")
            self.assertEqual(run.call_count,1)

    @unittest.skipIf(sys.platform=="win32" and sys.version_info[:3]==(3,15,0),"native run requires real reviewed grant")
    def test_actual_pinned_child_non_native_hold(self):
        # Real process; the pinned runner rejects the environment before Git/DB.
        tool=a.bind_synthetic_probe(grant(),lambda _:True)
        result=tool()
        self.assertEqual(result["status"],"SYNTHETIC_PROBE_HELD")
        self.assertFalse(result["native_verified"])
        self.assertEqual(result["operating_database_writes"],0)


if __name__=="__main__": unittest.main()
