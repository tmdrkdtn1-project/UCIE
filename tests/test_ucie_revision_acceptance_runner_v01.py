"""Real Git object recovery and SQLite snapshot checks, no network or owner DB."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

P=Path(__file__).resolve().parents[1]/"scripts"/"ucie_revision_acceptance_runner_v01.py"
spec=importlib.util.spec_from_file_location("revision_probe",P)
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)


class ProbeTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(prefix="ucie_probe_test_"); self.addCleanup(t.cleanup)
        self.tmp=Path(t.name); self.repo=self.tmp/"repo"; self.repo.mkdir()
        r.git(self.repo,"init","--template=")
        self.write("src/ucie_miner/__init__.py",b"# first\r\n")
        self.write("src/ucie_public/__init__.py",b"# second\n")
        for name in r.TESTS:
            self.write("tests/"+name,b"# fixed test\n")
        self.write("runtime/private.txt",b"must not restore")
        self.commit()
    def write(self,name,content):
        p=self.repo/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(content)
    def commit(self):
        r.git(self.repo,"-c","core.autocrlf=false","add","--all")
        r.git(self.repo,"-c","user.name=UCIE Test","-c","user.email=test@example.invalid","commit","-m","fixture")
        self.head=r.git(self.repo,"rev-parse","HEAD").decode().strip()
        self.tree=r.git(self.repo,"rev-parse","HEAD^{tree}").decode().strip()
    def restore(self):
        return r.restore(self.repo,self.tmp/"restored",self.head,self.tree)
    def test_exact_git_objects_not_dirty_worktree_or_runtime(self):
        self.write("src/ucie_miner/__init__.py",b"dirty")
        self.assertEqual(self.restore(),4)
        dest=self.tmp/"restored"
        self.assertEqual((dest/"src/ucie_miner/__init__.py").read_bytes(),b"# first\r\n")
        self.assertFalse((dest/"runtime").exists())
        self.assertEqual((self.repo/"src/ucie_miner/__init__.py").read_bytes(),b"dirty")
    def test_wrong_tree_is_held_before_restore(self):
        with self.assertRaisesRegex(r.ProbeHold,"TREE_HOLD"):
            r.restore(self.repo,self.tmp/"restored",self.head,"0"*40)
        self.assertFalse((self.tmp/"restored").exists())
    def test_invalid_git_argument_rejected(self):
        with self.assertRaisesRegex(r.ProbeHold,"PIN_HOLD"):
            r.restore(self.repo,self.tmp/"restored","--help",self.tree)
    def test_existing_destination_held(self):
        (self.tmp/"restored").mkdir()
        with self.assertRaisesRegex(r.ProbeHold,"DESTINATION_HOLD"): self.restore()
    def test_windows_reserved_name_held(self):
        if sys.platform=="win32":
            # Simulate only the OS-specific forbidden Git path listing.
            raw=r.git(self.repo,"ls-tree","-rz","-l",self.head,"--","src",*("tests/"+x for x in r.TESTS))
            with patch.object(r,"git",side_effect=[self.head.encode(),self.tree.encode(),raw.replace(b"src/ucie_miner/__init__.py",b"src/ucie_miner/CON.py")]):
                with self.assertRaisesRegex(r.ProbeHold,"SOURCE_PATH_HOLD"): self.restore()
        else:
            self.write("src/ucie_miner/CON.py",b"invalid")
            self.commit()
            with self.assertRaisesRegex(r.ProbeHold,"SOURCE_PATH_HOLD"): self.restore()
    def test_blob_tamper_held(self):
        original=r.git
        def corrupted(root,*args,data=None):
            out=original(root,*args,data=data)
            return out.replace(b"# first",b"# other") if args[0]=="cat-file" else out
        with patch.object(r,"git",side_effect=corrupted):
            with self.assertRaisesRegex(r.ProbeHold,"BLOB_HASH_HOLD"): self.restore()
    def make_owner(self):
        owner=self.tmp/"owner"; rt=owner/"runtime"; rt.mkdir(parents=True)
        db=rt/r.DB
        c=sqlite3.connect(db); c.execute("CREATE TABLE old (value TEXT)"); c.execute("INSERT INTO old VALUES ('preserve')"); c.commit(); c.close()
        (rt/r.MARKER).write_bytes(r.TOKEN)
        dest=self.tmp/"isolated"; dest.mkdir()
        return owner,db,dest
    def test_snapshot_is_actual_copy_and_owner_unchanged(self):
        owner,db,dest=self.make_owner(); before=db.read_bytes()
        copy=r.snapshot(owner,dest)
        c=sqlite3.connect(copy); self.assertEqual(c.execute("SELECT value FROM old").fetchall(),[("preserve",)]); c.execute("DELETE FROM old"); c.commit(); c.close()
        self.assertEqual(db.read_bytes(),before)
    def test_missing_opt_in_rejected(self):
        owner,db,dest=self.make_owner(); (db.parent/r.MARKER).unlink()
        with self.assertRaisesRegex(r.ProbeHold,"OWNER_OPT_IN_HOLD"): r.snapshot(owner,dest)
        self.assertFalse((dest/"runtime").exists())
    def test_no_approval_no_git_or_snapshot(self):
        with patch.object(r,"git",side_effect=AssertionError("GIT")),patch.object(r,"snapshot",side_effect=AssertionError("DB")):
            result=r.run_probe(self.head,self.tree,"owner_snapshot_revision")
        self.assertEqual(result["reason"],"REQUEST_HOLD")
    def test_unreviewed_profile_rejected(self):
        self.assertEqual(r.run_probe(self.head,self.tree,"arbitrary",approved=True)["reason"],"REQUEST_HOLD")
    def test_child_missing_tests_cannot_pass(self):
        dest=self.tmp/"child"; (dest/"tests").mkdir(parents=True); (dest/"src").mkdir()
        p=subprocess.run([sys.executable,"-I","-B","-c",r.CHILD,str(dest),"synthetic_revision"],capture_output=True,text=True,check=True,timeout=15)
        out=json.loads(p.stdout); self.assertEqual(out["status"],"SYNTHETIC_REVISION_HOLD"); self.assertGreater(out["errors"],0)
    def test_child_requires_all_14_tests(self):
        dest=self.tmp/"child"; (dest/"tests").mkdir(parents=True); (dest/"src").mkdir()
        for name,n in zip(r.TESTS,(13,1)):
            (dest/"tests"/name).write_text("import unittest\nclass T(unittest.TestCase):\n"+"".join(f"    def test_{i}(self): self.assertTrue(True)\n" for i in range(n)),encoding="utf-8")
        p=subprocess.run([sys.executable,"-I","-B","-c",r.CHILD,str(dest),"synthetic_revision"],capture_output=True,text=True,check=True,timeout=15)
        out=json.loads(p.stdout); self.assertEqual(out["status"],"SYNTHETIC_REVISION_PASS"); self.assertEqual(out["tests"],14)

    def test_owner_projection_rejects_extra_data_and_inconsistent_pass(self):
        value=dict(status="OWNER_SNAPSHOT_REVISION_PASS",first_trials=1,duplicate_trials=0,
                   existing_tables_unchanged=True,totals=dict(baseline_count=51,v03_count=69,candidate_count=87),
                   regressions=0,history_scope="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY",full_history_validated=False)
        self.assertTrue(r.project_result(value,r.PROFILES[1])[0])
        self.assertFalse(r.project_result({**value,"duplicate_trials":1},r.PROFILES[1])[0])
        with self.assertRaisesRegex(r.ProbeHold,"CHILD_SCHEMA_HOLD"):
            r.project_result({**value,"private_rows":["not allowed"]},r.PROFILES[1])

    def test_synthetic_projection_rejects_false_green(self):
        value=dict(status="SYNTHETIC_REVISION_PASS",tests=14,failures=0,errors=0,skipped=0,
                   failed_tests=[],log_sha256="a"*64)
        self.assertTrue(r.project_result(value,r.PROFILES[0])[0])
        self.assertFalse(r.project_result({**value,"skipped":1},r.PROFILES[0])[0])
        with self.assertRaisesRegex(r.ProbeHold,"CHILD_SCHEMA_HOLD"):
            r.project_result({**value,"failed_tests":["arbitrary text"]},r.PROFILES[0])

if __name__=="__main__": unittest.main()
