"""Original pure review tests and actual Linux access-context controls."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from ucie_miner import skillbook_evidence_handoff_review_v01 as m

DATA = b'UCIE synthetic evidence only\n'
SHA = sha256(DATA).hexdigest()


def plan():
    return m.make_plan(SHA, len(DATA), 'a'*64, 'PRODUCER', 'CONSUMER', 'b'*64)


def row(p, role, outcome='READ', digest=SHA, size=len(DATA)):
    return {'plan_sha256': p['plan_sha256'], 'reader': role, 'outcome': outcome,
            'sha256': digest if outcome == 'READ' else None,
            'bytes': size if outcome == 'READ' else None}


class ReviewTests(unittest.TestCase):
    def test_both_readbacks(self):
        p=plan(); r=m.evaluate_handoff(p,[row(p,'PRODUCER'),row(p,'CONSUMER')])
        self.assertEqual(r['status'],'REVIEW_ONLY_BOTH_READBACKS_MATCH')
        for k in ('identity_authenticated','freshness_authenticated','permission_policy_verified','safe_for_elevated_execution','export_allowed','rights_approved','auto_promoted'):
            self.assertIs(r[k],False)
        self.assertEqual(r['review_sha256'],m.digest({k:v for k,v in r.items() if k!='review_sha256'}))

    def test_producer_only_not_delivery(self):
        p=plan(); self.assertEqual(m.evaluate_handoff(p,[row(p,'PRODUCER')])['status'],'HOLD_CONSUMER_NOT_OBSERVED')

    def test_consumer_only_not_complete(self):
        p=plan(); self.assertEqual(m.evaluate_handoff(p,[row(p,'CONSUMER')])['status'],'HOLD_PRODUCER_NOT_OBSERVED')

    def test_missing_denied_or_error(self):
        p=plan()
        for state in ('ACCESS_DENIED','ABSENT','READ_ERROR'):
            self.assertEqual(m.evaluate_handoff(p,[row(p,'PRODUCER'),row(p,'CONSUMER',state)])['status'],'HOLD_READ_OR_CONTENT_MISMATCH')

    def test_digest_and_length_mismatch(self):
        p=plan()
        for o in (row(p,'CONSUMER',digest='c'*64),row(p,'CONSUMER',size=1)):
            self.assertEqual(m.evaluate_handoff(p,[row(p,'PRODUCER'),o])['status'],'HOLD_READ_OR_CONTENT_MISMATCH')

    def test_conflict_not_overwritten_by_success(self):
        p=plan();obs=[row(p,'PRODUCER'),row(p,'CONSUMER'),row(p,'CONSUMER','ACCESS_DENIED')]
        self.assertEqual(m.evaluate_handoff(p,obs)['status'],'HOLD_CONFLICTING_OBSERVATIONS')
        self.assertEqual(m.evaluate_handoff(p,obs),m.evaluate_handoff(p,list(reversed(obs))))

    def test_duplicate_observations_not_extra_evidence(self):
        p=plan();obs=[row(p,'PRODUCER'),row(p,'CONSUMER')]
        self.assertEqual(m.evaluate_handoff(p,obs),m.evaluate_handoff(p,obs+obs))

    def test_different_failed_observations_have_distinct_receipts(self):
        p=plan();a=m.evaluate_handoff(p,[row(p,'CONSUMER',digest='c'*64)]);b=m.evaluate_handoff(p,[row(p,'CONSUMER',digest='d'*64)])
        self.assertEqual(a['status'],b['status']);self.assertNotEqual(a['review_sha256'],b['review_sha256'])

    def test_wrong_context_and_stale_plan(self):
        p=plan();fresh=m.make_plan(SHA,len(DATA),'a'*64,'PRODUCER','CONSUMER','c'*64)
        for bad in (row(p,'OTHER'),row(fresh,'CONSUMER')):
            with self.assertRaises(m.HandoffError):m.evaluate_handoff(p,[bad])

    def test_forged_plan_and_bad_shapes(self):
        p=plan();bad=dict(p,byte_count=1)
        with self.assertRaises(m.HandoffError):m.evaluate_handoff(bad,[])
        for args in ((SHA,True,'a'*64,'PRODUCER','CONSUMER','b'*64),(SHA,1,'a'*64,'PRODUCER','PRODUCER','b'*64),(SHA,m.MAX_BYTES+1,'a'*64,'PRODUCER','CONSUMER','b'*64)):
            with self.assertRaises(m.HandoffError):m.make_plan(*args)
        with self.assertRaises(m.HandoffError):m.evaluate_handoff(p,[row(p,'PRODUCER')]*9)
        with self.assertRaises(m.HandoffError):m.evaluate_handoff(p,[dict(row(p,'CONSUMER','ACCESS_DENIED'),sha256=SHA)])

    def test_original_book_contract_and_metadata_digests(self):
        record=m.build_editorial_record()
        self.assertEqual(len(record['chapters']),5)
        self.assertEqual({s['source_id'] for s in record['sources']},{'repo:python/cpython','repo:git/git'})
        for r,s in zip(m.source_metadata(),record['sources']):self.assertEqual(m.digest(r),s['evidence_sha256'])
        self.assertEqual(record,m.build_editorial_record())
        self.assertLess(len(json.dumps(record).encode('ascii')),17000)
        self.assertEqual(record['draft_version'],'0.1.0-draft')


CHILD = '''import os,sys,json,hashlib
p=sys.argv[1]; out={'uid':os.geteuid(),'gid':os.getegid()}
try:
    with open(p,'rb') as f: data=f.read(2000001)
    out.update(outcome='READ',sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
except PermissionError: out.update(outcome='ACCESS_DENIED',sha256=None,bytes=None)
try:
    fd=os.open(p,os.O_WRONLY);os.close(fd);out['write_open']=True
except PermissionError: out['write_open']=False
print(json.dumps(out))
'''


@unittest.skipUnless(os.name=='posix' and os.geteuid()==0, 'requires isolated POSIX root fixture to drop identity')
class RealPermissionControls(unittest.TestCase):
    def read_as(self,path,uid,gid):
        proc=subprocess.run([sys.executable,'-I','-S','-B','-c',CHILD,str(path)],user=uid,group=gid,extra_groups=[],cwd='/tmp',stdin=subprocess.DEVNULL,capture_output=True,timeout=10,check=True)
        self.assertEqual(proc.stderr,b'');result=json.loads(proc.stdout)
        self.assertEqual((result.pop('uid'),result.pop('gid')),(uid,gid));return result

    def test_private_scratch_and_authorized_readonly_destination(self):
        p=plan()
        with tempfile.TemporaryDirectory(prefix='ucie-handoff-') as temp:
            root=Path(temp);root.chmod(0o711)
            private=Path(tempfile.mkdtemp(dir=root));self.assertEqual(private.stat().st_mode&0o777,0o700)
            original=private/'evidence';original.write_bytes(DATA);original.chmod(0o600)
            producer=row(p,'PRODUCER',digest=sha256(original.read_bytes()).hexdigest())
            denied=self.read_as(original,65534,65534);self.assertEqual(denied['outcome'],'ACCESS_DENIED');self.assertFalse(denied.pop('write_open'))
            self.assertEqual(m.evaluate_handoff(p,[producer,dict(denied,reader='CONSUMER',plan_sha256=p['plan_sha256'])])['status'],'HOLD_READ_OR_CONTENT_MISMATCH')
            shared=root/'delivery';shared.mkdir();os.chown(shared,0,65534);shared.chmod(0o750)
            delivered=shared/'evidence';delivered.write_bytes(DATA);os.chown(delivered,0,65534);delivered.chmod(0o640)
            producer=row(p,'PRODUCER',digest=sha256(delivered.read_bytes()).hexdigest())
            allowed=self.read_as(delivered,65534,65534);self.assertFalse(allowed.pop('write_open'))
            outsider=self.read_as(delivered,65533,65533);self.assertEqual(outsider['outcome'],'ACCESS_DENIED');self.assertFalse(outsider['write_open'])
            self.assertEqual(m.evaluate_handoff(p,[producer,dict(allowed,reader='CONSUMER',plan_sha256=p['plan_sha256'])])['status'],'REVIEW_ONLY_BOTH_READBACKS_MATCH')
            self.assertEqual(original.read_bytes(),delivered.read_bytes());self.assertEqual(private.stat().st_mode&0o777,0o700)

    @unittest.skipUnless(shutil.which('git'), 'Git fixture requires installed Git')
    def test_git_shared_mode_is_repository_specific(self):
        with tempfile.TemporaryDirectory(prefix='ucie-git-handoff-') as temp:
            root=Path(temp);root.chmod(0o711);repo=root/'fixture.git';repo.mkdir();os.chown(repo,0,65534);repo.chmod(0o2750)
            env={'PATH':os.environ['PATH'],'HOME':temp,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_CONFIG_SYSTEM':'/dev/null','LC_ALL':'C'}
            subprocess.run([shutil.which('git'),'-c','init.templateDir=','init','--bare','--shared=0640',str(repo)],env=env,capture_output=True,timeout=10,check=True)
            config=repo/'config';self.assertEqual(config.stat().st_gid,65534)
            group=self.read_as(config,65534,65534);other=self.read_as(config,65533,65533)
            self.assertEqual(group['outcome'],'READ');self.assertFalse(group['write_open']);self.assertEqual(other['outcome'],'ACCESS_DENIED')


class FullUCIEIntegrationTests(unittest.TestCase):
    """Full repository checks; not covered by the isolated standalone suite."""
    def test_existing_editorial_compiler(self):
        result=m.build_review_handoff();r=result['receipt']
        self.assertEqual((r['source_count'],r['chapter_count']),(2,5))
        self.assertEqual(r['human_markdown_sha256'],sha256(result['human_markdown']).hexdigest())
        self.assertEqual(r['machine_json_sha256'],sha256(result['machine_json']).hexdigest())
        self.assertFalse(r['export_allowed']);self.assertFalse(r['source_content_verified'])

    def test_existing_scope_bound_generalization(self):
        result=m.build_scoped_handoff_hypothesis();review=result['scope_review'];p=review['test_proposals'][0]
        self.assertEqual(len(review['test_proposals']),1)
        self.assertEqual(p['mechanism'],'CALLER_BOUNDED_SCOPE')
        self.assertEqual({x['source_id'] for x in p['supporting_scopes']},{'repo:python/cpython','repo:git/git'})
        self.assertEqual(result['editorial_sha256'],m.digest(m.build_editorial_record()))
        self.assertFalse(p['scope_satisfied_by_transfer_target']);self.assertFalse(result['export_allowed'])
