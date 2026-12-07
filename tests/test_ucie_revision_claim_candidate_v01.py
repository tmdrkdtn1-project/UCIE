"""Durability and authorization-binding tests; no live owner grants or DB."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import inspect
import sqlite3
import subprocess
import sys
import unittest

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
import ucie_revision_mcp_candidate_v01 as adapter
import ucie_revision_claim_candidate_v01 as claims


@contextmanager
def connect(path):
    with closing(sqlite3.connect(path)) as conn, conn:
        yield conn


class ClaimTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(prefix="ucie_claim_test_"); self.addCleanup(t.cleanup)
        self.db=Path(t.name)/claims.DB_NAME
        self.grant=adapter.LocalGrant(adapter.PROJECT,adapter.REPOSITORY,"a"*64,"b"*40,
            "c"*40,adapter.PROFILE,adapter.RUNNER_SHA,datetime.now(timezone.utc)+timedelta(minutes=10))
        self.principal="ucie-owner"
        with connect(self.db) as c:
            c.execute(claims.DDL)
            c.execute("INSERT INTO revision_grants VALUES (?,?,?,?,?)",
                      (self.grant.grant_id,claims.grant_digest(self.grant),self.principal,0,None))

    def bind(self, resolve=None):
        return claims.bind_host_synthetic_probe(self.grant,claims_db=self.db,
            expected_principal=self.principal,resolve_principal=resolve or (lambda:self.principal))

    def claim(self):
        return claims._claim_existing(self.db,self.grant,self.principal,lambda:self.principal)

    def consumed(self):
        with connect(self.db) as c:
            return c.execute("SELECT consumed_utc FROM revision_grants").fetchone()[0]

    def test_durable_exactly_one_after_rebinding(self):
        self.assertTrue(self.claim()); saved=self.consumed(); self.assertIsNotNone(saved)
        self.assertFalse(self.claim()); self.assertEqual(saved,self.consumed())

    def test_eight_independent_connections_only_one_claim(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(lambda _:self.claim(),range(8))),1)

    def test_process_restart_does_not_replay(self):
        code="""import sys,datetime
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import ucie_revision_mcp_candidate_v01 as a,ucie_revision_claim_candidate_v01 as c
x=a.LocalGrant(a.PROJECT,a.REPOSITORY,'a'*64,'b'*40,'c'*40,a.PROFILE,a.RUNNER_SHA,datetime.datetime.fromisoformat(sys.argv[3]))
print(c._claim_existing(Path(sys.argv[2]),x,'ucie-owner',lambda:'ucie-owner'))"""
        args=[sys.executable,"-I","-B","-c",code,str(SCRIPTS),str(self.db),self.grant.expires_utc.isoformat()]
        first=subprocess.run(args,capture_output=True,text=True,check=True,timeout=15)
        second=subprocess.run(args,capture_output=True,text=True,check=True,timeout=15)
        self.assertEqual((first.stdout.strip(),second.stdout.strip()),("True","False"))

    def test_wrong_principal_does_not_exhaust_authorized_call(self):
        identity=["wrong"]
        call=self.bind(lambda:identity[0]); self.assertEqual(len(inspect.signature(call).parameters),0)
        with patch.object(adapter,"_execute",return_value={"status":"TEST_EXECUTED"}) as execute:
            self.assertEqual(call()["status"],"HOST_PRINCIPAL_DENIED"); self.assertIsNone(self.consumed())
            identity[0]=self.principal
            self.assertEqual(call()["status"],"TEST_EXECUTED"); self.assertIsNotNone(self.consumed())
            self.assertEqual(execute.call_count,1)

    def test_revoked_after_binding_is_held(self):
        call=self.bind()
        with connect(self.db) as c:c.execute("UPDATE revision_grants SET revoked=1")
        with patch.object(adapter,"_execute",side_effect=AssertionError("NO EXECUTION")):
            self.assertEqual(call()["status"],"LOCAL_CLAIM_DENIED")
        self.assertIsNone(self.consumed())

    def test_modified_grant_digest_denied(self):
        with connect(self.db) as c:c.execute("UPDATE revision_grants SET grant_sha256=?",("0"*64,))
        self.assertFalse(self.claim()); self.assertIsNone(self.consumed())

    def test_expired_grant_held(self):
        with patch.object(adapter,"_utc_now",return_value=self.grant.expires_utc):
            self.assertFalse(self.claim()); self.assertIsNone(self.consumed())

    def test_missing_database_not_created(self):
        self.db.unlink()
        with self.assertRaisesRegex(ValueError,"CLAIM_DB_MISSING"): self.bind()
        self.assertFalse(self.db.exists())

    def test_unknown_schema_held_without_consumption(self):
        with connect(self.db) as c:c.execute("CREATE TABLE unknown (x TEXT)")
        with self.assertRaisesRegex(ValueError,"CLAIM_SCHEMA_HOLD"):self.claim()
        self.assertIsNone(self.consumed())

    def test_changed_principal_during_claim_held(self):
        values=iter([self.principal,"wrong"])
        self.assertFalse(claims._claim_existing(self.db,self.grant,self.principal,lambda:next(values)))
        self.assertIsNone(self.consumed())

    def test_claimed_failed_execution_never_replayed(self):
        call=self.bind()
        with patch.object(adapter,"_execute",side_effect=ValueError("failed")) as execute:
            self.assertEqual(call()["status"],"EXECUTION_UNKNOWN_OR_INVALID_NO_REPLAY")
            self.assertEqual(self.bind()()["status"],"LOCAL_CLAIM_DENIED")
            self.assertEqual(execute.call_count,1)
        self.assertIsNotNone(self.consumed())

    def test_missing_host_identity_returns_bounded_hold(self):
        def unavailable():raise RuntimeError("private message")
        call=self.bind(unavailable)
        out=call();self.assertEqual(out["status"],"HOST_PRINCIPAL_DENIED")
        self.assertNotIn("private message",str(out));self.assertIsNone(self.consumed())

if __name__=="__main__":unittest.main()
