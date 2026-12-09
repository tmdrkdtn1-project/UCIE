"""UCIE-authored fixtures; no live ledger, external repo or upstream execution."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from ucie_miner import skillbook_sqlite_snapshot_review_v01 as m

APP=0x55434932
SCHEMA_PIN=sha256(json.dumps([['table','evidence','evidence','CREATE TABLE evidence(id INTEGER PRIMARY KEY, value TEXT)']],ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()


def prepare(c):
    c.execute(f'PRAGMA application_id={APP}')
    c.execute('PRAGMA user_version=1')
    c.execute('CREATE TABLE evidence(id INTEGER PRIMARY KEY, value TEXT)')
    c.execute('INSERT INTO evidence VALUES(1,?)',('fixture',))
    c.commit()


def review(c, **kw):
    return m.capture_snapshot_review(c, **({'observation_pin':'a'*64,'application_id':APP,
            'user_version':1,'tables':('evidence',),'expected_schema_sha256':SCHEMA_PIN} | kw))


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='ucie-snapshot-test-')
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.db'
        with closing(sqlite3.connect(self.path)) as c:prepare(c)

    def ro(self, suffix=''):
        c=sqlite3.connect(self.path.as_uri()+'?mode=ro'+suffix,uri=True,timeout=0.1)
        self.addCleanup(c.close);c.execute('PRAGMA query_only=ON');return c

    def test_closed_snapshot_contract(self):
        before=self.path.read_bytes();c=self.ro();r=review(c)
        self.assertEqual(r['table_counts'],{'evidence':1});self.assertEqual(r['snapshot_header_mode'],'0101')
        self.assertEqual(r['snapshot_image_bytes'],len(before));self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(r['review_sha256'],m.digest({k:v for k,v in r.items() if k!='review_sha256'}))
        for k in ('source_immutability_verified','current_freshness_verified','cross_database_atomicity_verified','portable_image_produced','source_rows_exported','operating_use_authorized','rights_approved','export_allowed','source_connection_open_mode_attested','source_sidecar_effects_excluded','full_integrity_check_performed'):
            self.assertIs(r[k],False)
        self.assertEqual(c.execute('PRAGMA query_only').fetchone(),(1,));self.assertFalse(c.in_transaction)
        self.assertNotIn('fixture',json.dumps(r))

    def test_wal_backup_capture_not_portable_image(self):
        with closing(sqlite3.connect(self.path)) as w:
            w.execute('PRAGMA journal_mode=WAL');w.execute('PRAGMA wal_autocheckpoint=0')
            self.assertEqual(w.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone(),(0,0,0))
            w.execute("INSERT INTO evidence VALUES(2,'second')");w.commit()
            before=self.path.read_bytes();wal=Path(str(self.path)+'-wal');before_wal=wal.read_bytes()
            c=self.ro();r=review(c)
            self.assertEqual(r['table_counts'],{'evidence':2});self.assertEqual(r['source_journal_mode_observed'],'wal')
            self.assertEqual(r['snapshot_header_mode'],'0202');self.assertFalse(r['portable_image_produced'])
            self.assertEqual(self.path.read_bytes(),before);self.assertEqual(wal.read_bytes(),before_wal)
            w.execute("INSERT INTO evidence VALUES(3,'third')");w.commit();r2=review(c)
            self.assertEqual(r2['table_counts'],{'evidence':3});self.assertEqual(r['table_counts'],{'evidence':2})
            self.assertNotEqual(r['snapshot_image_sha256'],r2['snapshot_image_sha256'])
            self.assertFalse(r['current_freshness_verified'])
            c.close()

    def test_wrong_immutable_caller_context_is_not_certified(self):
        with closing(sqlite3.connect(self.path)) as w:
            w.execute('PRAGMA journal_mode=WAL');w.execute('PRAGMA wal_autocheckpoint=0');w.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            w.execute("INSERT INTO evidence VALUES(2,'second')");w.commit()
            good=self.ro();wrong=self.ro('&immutable=1')
            a=review(good);b=review(wrong)
            self.assertEqual(a['table_counts'],{'evidence':2});self.assertEqual(b['table_counts'],{'evidence':1})
            self.assertFalse(b['source_connection_open_mode_attested']);self.assertFalse(b['source_immutability_verified'])
            self.assertFalse(b['operating_use_authorized']);self.assertNotEqual(a['snapshot_image_sha256'],b['snapshot_image_sha256'])
            good.close();wrong.close()

    def test_query_only_required(self):
        with closing(sqlite3.connect(self.path)) as c:
            with self.assertRaisesRegex(m.SnapshotError,'QUERY_ONLY_REQUIRED'):review(c)
            self.assertEqual(c.execute('PRAGMA query_only').fetchone(),(0,))

    def test_active_transaction_not_closed_or_changed(self):
        c=self.ro();c.execute('BEGIN');c.execute('SELECT * FROM evidence').fetchall()
        with self.assertRaisesRegex(m.SnapshotError,'IDLE_STANDARD'):review(c)
        self.assertTrue(c.in_transaction);c.rollback()

    def test_attachment_rejected(self):
        c=self.ro();c.execute("ATTACH DATABASE ':memory:' AS other")
        with self.assertRaisesRegex(m.SnapshotError,'ATTACHMENT_HOLD'):review(c)

    def test_expected_identity_rejected(self):
        c=self.ro()
        for kw in ({'application_id':1},{'user_version':2}):
            with self.assertRaisesRegex(m.SnapshotError,'DB_IDENTITY_HOLD'):review(c,**kw)

    def test_page_and_row_bounds(self):
        c=self.ro()
        with self.assertRaisesRegex(m.SnapshotError,'PAGE_BUDGET_HOLD'):review(c,max_bytes=512)
        with closing(sqlite3.connect(self.path)) as w:
            w.execute("INSERT INTO evidence VALUES(2,'second')");w.commit()
        with self.assertRaisesRegex(m.SnapshotError,'ROW_BUDGET_HOLD'):review(c,max_rows=1)

    def test_unexpected_tables_and_views(self):
        with closing(sqlite3.connect(self.path)) as w:
            w.execute('CREATE VIEW unexpected AS SELECT * FROM evidence');w.commit()
        c=self.ro()
        with self.assertRaisesRegex(m.SnapshotError,'ORDINARY_TABLE_SET_HOLD'):review(c)
        with self.assertRaisesRegex(m.SnapshotError,'ORDINARY_TABLE_SET_HOLD'):review(c,tables=('evidence','unexpected'))

    def test_trigger_rejected(self):
        with closing(sqlite3.connect(self.path)) as w:
            w.execute('CREATE TRIGGER side AFTER INSERT ON evidence BEGIN SELECT 1; END');w.commit()
        with self.assertRaisesRegex(m.SnapshotError,'SCHEMA_OBJECT_HOLD'):review(self.ro())

    def test_same_identity_and_table_but_changed_schema(self):
        with closing(sqlite3.connect(self.path)) as w:
            w.execute('ALTER TABLE evidence ADD COLUMN extra TEXT');w.commit()
        with self.assertRaisesRegex(m.SnapshotError,'SCHEMA_PIN_MISMATCH_HOLD'):review(self.ro())

    def test_malformed_contracts(self):
        c=self.ro()
        for kw in ({'tables':('evidence','evidence')},{'tables':('evidence;drop',)},{'tables':('sqlite_schema',)},{'max_rows':True},{'observation_pin':'wrong'},{'expected_schema_sha256':'wrong'},{'application_id':True},{'max_bytes':m.MAX_BYTES+1}):
            with self.assertRaises(m.SnapshotError):review(c,**kw)
        c.row_factory=sqlite3.Row
        with self.assertRaisesRegex(m.SnapshotError,'IDLE_STANDARD'):review(c)

    def test_schema_digest_and_pin_separate_from_image(self):
        c=self.ro();a=review(c);b=review(c,observation_pin='b'*64)
        self.assertEqual(a['schema_sha256'],b['schema_sha256']);self.assertEqual(a['snapshot_image_sha256'],b['snapshot_image_sha256'])
        self.assertNotEqual(a['review_sha256'],b['review_sha256'])

    def test_original_editorial_record(self):
        r=m.build_editorial_record();self.assertEqual(len(r['chapters']),5)
        self.assertEqual(r,m.build_editorial_record());self.assertLess(len(json.dumps(r).encode('ascii')),17000)
        for a,b in zip(m.source_metadata(),r['sources']):self.assertEqual(m.digest(a),b['evidence_sha256'])
        self.assertEqual({s['source_id'] for s in r['sources']},{'repo:python/cpython','repo:git/git'})


@unittest.skipUnless(shutil.which('git'),'Git fixture needs installed Git')
class GitIdentityControl(unittest.TestCase):
    def test_mutable_ref_vs_pinned_object(self):
        with tempfile.TemporaryDirectory(prefix='ucie-git-state-') as d:
            root=Path(d);env={'PATH':os.environ['PATH'],'HOME':d,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,'GIT_CONFIG_SYSTEM':os.devnull,'LC_ALL':'C'}
            def git(*args):
                return subprocess.run([shutil.which('git'),'-c','user.name=UCIE Fixture','-c','user.email=fixture@example.invalid','-c','commit.gpgsign=false','-c','core.hooksPath='+os.devnull,*args],cwd=root,env=env,capture_output=True,check=True,timeout=10).stdout
            git('init','--template=','-b','fixture');p=root/'state.txt';p.write_bytes(b'first\n');git('add','state.txt');git('commit','-m','first')
            pin=git('rev-parse','--verify','--end-of-options','refs/heads/fixture^{commit}').decode().strip()
            p.write_bytes(b'second\n');git('add','state.txt');git('commit','-m','second')
            self.assertNotEqual(git('rev-parse','--verify','--end-of-options','refs/heads/fixture^{commit}').decode().strip(),pin)
            self.assertEqual(git('show',pin+':state.txt'),b'first\n');self.assertEqual(git('show','refs/heads/fixture:state.txt'),b'second\n')


class FullUCIEIntegrationTests(unittest.TestCase):
    """Requires real full dependencies; separately executed on exact review head."""
    def test_existing_editorial_compiler(self):
        r=m.build_review_handoff();v=r['receipt'];self.assertEqual((v['source_count'],v['chapter_count']),(2,5))
        self.assertEqual(v['human_markdown_sha256'],sha256(r['human_markdown']).hexdigest());self.assertEqual(v['machine_json_sha256'],sha256(r['machine_json']).hexdigest());self.assertFalse(v['export_allowed'])

    def test_existing_scoped_hypothesis(self):
        r=m.build_scoped_snapshot_hypothesis();p=r['scope_review']['test_proposals'][0]
        self.assertEqual(len(r['scope_review']['test_proposals']),1);self.assertEqual(p['mechanism'],'CALLER_BOUNDED_SCOPE')
        self.assertEqual({x['source_id'] for x in p['supporting_scopes']},{'repo:python/cpython','repo:git/git'})
        self.assertFalse(p['scope_satisfied_by_transfer_target']);self.assertFalse(r['export_allowed'])
