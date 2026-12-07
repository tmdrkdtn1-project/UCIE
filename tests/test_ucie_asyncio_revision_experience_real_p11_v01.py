"""Full-repository CI: actual P11 reader + actual fixed trial + disposable DB.
No operating database is opened. No private historical receipt is reconstructed.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CHILD = r'''
import json, sqlite3, sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
root = Path(sys.argv[1])
sys.path.insert(0, str(root / "src"))
from ucie_miner import runtime_pipeline as p10, p11_closed_loop as p11
from ucie_miner import experience_application as exp
from ucie_miner import ucie_asyncio_revision_experience_v01 as store
from ucie_miner import ucie_asyncio_revision_review_v01 as review
T0 = datetime(2026,12,7,4,30,tzinfo=timezone.utc)
(root/"runtime").mkdir()
with patch("urllib.request.urlopen",side_effect=AssertionError("NO NETWORK")), \
     patch("urllib.request.build_opener",side_effect=AssertionError("NO NETWORK")):
    p10.initialize(root)
    p11.activate(root)
    source = p11.SOURCES[0]
    p11.collect_one(root,now=T0,fetch=lambda _:[dict(number=1,title="fix regression",
        merged_at="2026-12-05T12:00:00Z",html_url=f"https://github.com/{source}/pull/1",
        merge_commit_sha="1".zfill(40),base={"repo":{"full_name":source}})])
    learned=p11.learn_one(root,now=T0+timedelta(seconds=1))
    assert learned["status"]=="P11_FIRST_PARTY_EXPERIENCE_RECORDED_NO_GO"
    db=root/"runtime"/p11.DB_NAME
    def old_tables():
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
            names=c.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name<>? ORDER BY name",
                            (store.TABLE,)).fetchall()
            return [(name,sql,c.execute('SELECT * FROM "'+name+'" ORDER BY rowid').fetchall()) for name,sql in names]
    old=old_tables()
    before=db.read_bytes()
    assert store.read_sandbox()==[] and db.read_bytes()==before
    first=store.run_one_sandbox(now=T0+timedelta(seconds=2))
    assert first["status"]=="REVISION_EXPERIENCE_RECORDED_REVIEW_ONLY", first["status"]
    assert first["fixed_trials_executed"]==1 and first["sandbox_ledger_writes"]==1
    assert first["experience"]["bundle"]["receipt"]["totals"]==dict(baseline_count=51,v03_count=69,candidate_count=87)
    assert first["experience"]["bundle"]["receipt"]["regressions"]==0
    assert old_tables()==old
    saved=db.read_bytes()
    with patch.object(review,"build_review_bundle",side_effect=AssertionError("NO DUPLICATE")):
        again=store.run_one_sandbox(now=T0+timedelta(seconds=3))
        assert again["status"]=="REVISION_ALREADY_RECORDED_NO_RETEST"
        assert again["experience"]==first["experience"]
        assert again["fixed_trials_executed"]==again["sandbox_ledger_writes"]==0
        assert store.read_sandbox()==[first["experience"]]
    assert db.read_bytes()==saved and old_tables()==old
    full=exp.p11_feedback_preview(root,include_operation_matrices=True)
    assert full["operation_matrix_history"] is None
    assert full["operation_matrix_history_status"]=="MATRIX_RECEIPT_LINKAGE_HELD"
    with closing(sqlite3.connect(db)) as c:
        c.execute("UPDATE experience SET receipt_sha256=?",("0"*64,)); c.commit()
    damaged=db.read_bytes()
    with patch.object(review,"build_review_bundle",side_effect=AssertionError("NO INVALID HISTORY TRIAL")):
        held=store.run_one_sandbox(now=T0+timedelta(seconds=4))
        assert held["status"]=="REVISION_CONTEXT_HELD_NO_TRIAL"
    assert db.read_bytes()==damaged and len(store.read_sandbox())==1
    print(json.dumps(dict(status="ACTUAL_DISPOSABLE_P11_REVISION_STORE_VERIFIED",old_tables_unchanged=True,
        first_trials=1,duplicate_trials=0,retained_revision_records=1,full_legacy_history_held=True,
        damaged_history_blocked=True,production_adopted=False,operating_database_writes=0)))
'''


class RealP11RevisionExperienceTests(unittest.TestCase):
    def test_real_p11_reader_trial_dedup_and_legacy_hold(self):
        source = Path(__file__).resolve().parents[1] / "src"
        with TemporaryDirectory(prefix="ucie_revision_sandbox_") as folder:
            root = Path(folder) / "UCIE"
            shutil.copytree(source, root / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            done = subprocess.run([sys.executable, "-I", "-B", "-c", CHILD, str(root)],
                                  capture_output=True, text=True, timeout=90, check=False)
            self.assertEqual(done.returncode, 0, done.stdout+"\n"+done.stderr)
            receipt = json.loads(done.stdout.strip().splitlines()[-1])
            self.assertEqual(receipt["status"], "ACTUAL_DISPOSABLE_P11_REVISION_STORE_VERIFIED")
            self.assertTrue(receipt["old_tables_unchanged"])
            self.assertEqual(receipt["first_trials"],1)
            self.assertEqual(receipt["duplicate_trials"],0)
            self.assertEqual(receipt["retained_revision_records"],1)
            self.assertTrue(receipt["full_legacy_history_held"])
            self.assertTrue(receipt["damaged_history_blocked"])
            self.assertFalse(receipt["production_adopted"])
            self.assertEqual(receipt["operating_database_writes"],0)


if __name__ == "__main__":
    unittest.main()
