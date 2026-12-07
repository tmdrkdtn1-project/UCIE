"""Bounded local UCIE revision probe; candidate, not an active MCP grant.
Only exact Git objects from the UCIE public repository; no dirty checkout,
caller command, uploaded code, or operating database write. The owner profile
requires a separate authorized invocation. Child checks are not an OS sandbox.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import subprocess
import sys
import tempfile
import time

SCHEMA = "UCIE_LOCAL_REVISION_ACCEPTANCE_V01"
URL = "https://github.com/tmdrkdtn1-project/UCIE.git"
DB = "ucie_p11_public_experience.sqlite3"
MARKER = "ucie_p11_closed_loop_opt_in.txt"
TOKEN = b"UCIE_P11_PUBLIC_EXPERIENCE_OPT_IN_V1"
TESTS = ("test_ucie_asyncio_revision_experience_v01.py",
         "test_ucie_asyncio_revision_experience_real_p11_v01.py")
PROFILES = ("synthetic_revision", "owner_snapshot_revision")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")


class ProbeHold(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise ProbeHold(reason)


def plain(path):
    return not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(["git", "--no-replace-objects", "--no-optional-locks",
                           "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                           "-c", "http.followRedirects=false", "-C", str(root), *args], input=data, capture_output=True,
                          check=True, timeout=90, env=env).stdout


def restore(repo, dest, commit, tree):
    need(HEX40.fullmatch(commit) and HEX40.fullmatch(tree), "PIN_HOLD")
    need(plain(dest) and not dest.exists(), "DESTINATION_HOLD")
    need(git(repo, "rev-parse", commit+"^{commit}").decode().strip()==commit
         and git(repo,"rev-parse",commit+"^{tree}").decode().strip()==tree, "TREE_HOLD")
    listing=git(repo,"ls-tree","-rz","-l",commit,"--","src",*("tests/"+x for x in TESTS))
    files=[]
    for entry in listing.rstrip(b"\0").split(b"\0"):
        if not entry:
            continue
        meta,name=entry.split(b"\t",1)
        mode,kind,oid,n=meta.split()
        path=PurePosixPath(name.decode("utf-8"))
        need(mode==b"100644" and kind==b"blob" and HEX40.fullmatch(oid.decode())
             and (path.parts[:2] in (("src","ucie_miner"),("src","ucie_public"))
                  or str(path) in {"tests/"+x for x in TESTS})
             and all(re.fullmatch(r"[A-Za-z0-9_.-]+",p) and p not in (".","..")
                     and not p.endswith(("."," ")) and not re.fullmatch(
                         r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?",p)
                     for p in path.parts)
             and 0<=int(n)<=512000,"SOURCE_PATH_HOLD")
        files.append((path,oid,int(n)))
    names={str(p) for p,_,_ in files}
    need({"tests/"+x for x in TESTS}<=names and "src/ucie_miner/__init__.py" in names
         and "src/ucie_public/__init__.py" in names,"SOURCE_SET_HOLD")
    need(4<=len(files)<=450 and sum(n for _,_,n in files)<=10000000
         and len({str(p).casefold() for p,_,_ in files})==len(files),"SOURCE_BOUND_HOLD")
    raw=git(repo,"cat-file","--batch",data=b"".join(o+b"\n" for _,o,_ in files))
    pos=0
    for path,oid,n in files:
        end=raw.index(b"\n",pos)
        need(raw[pos:end].split()==[oid,b"blob",str(n).encode()],"BLOB_HEADER_HOLD")
        content=raw[end+1:end+1+n]
        need(hashlib.sha1(b"blob "+str(n).encode()+b"\0"+content).hexdigest().encode()==oid
             and raw[end+1+n:end+2+n]==b"\n","BLOB_HASH_HOLD")
        target=dest.joinpath(*path.parts)
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as f:
            f.write(content)
        pos=end+2+n
    need(pos==len(raw),"BLOB_TAIL_HOLD")
    return len(files)


def snapshot(owner, dest):
    source=owner/"runtime"/DB; marker=source.with_name(MARKER)
    side=[source.with_name(DB+s) for s in ("-wal","-shm")]
    need(all(plain(p) for p in (source,marker,*side)),"OWNER_PATH_HOLD")
    need(source.is_file() and marker.is_file() and marker.stat().st_size<=100
         and marker.read_bytes().strip()==TOKEN,"OWNER_OPT_IN_HOLD")
    need(all(p.is_file() and p.stat().st_nlink==1 for p in (source,marker,*side) if p.exists())
         and sum(p.stat().st_size for p in (source,*side) if p.exists())<=64000000,"OWNER_DB_BOUND_HOLD")
    rt=dest/"runtime"; rt.mkdir()
    db=rt/DB; deadline=time.monotonic()+20
    def progress(*_):
        need(time.monotonic()<deadline,"SNAPSHOT_TIMEOUT_HOLD")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=1)) as src, \
         closing(sqlite3.connect(db)) as dst:
        src.execute("PRAGMA query_only=ON"); src.execute("PRAGMA trusted_schema=OFF")
        src.backup(dst,pages=128,progress=progress,sleep=.05)
        dst.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000)
        need(dst.execute("PRAGMA quick_check(1)").fetchone()==("ok",),"SNAPSHOT_INTEGRITY_HOLD")
    (rt/MARKER).write_bytes(TOKEN)
    return db


CHILD = r'''
import hashlib, io, json, sqlite3, sys, unittest
from contextlib import closing
from pathlib import Path
root=Path(sys.argv[1]); profile=sys.argv[2]
sys.path.insert(0,str(root/'src')); sys.path.insert(0,str(root/'tests'))
def require(ok):
    if not ok: raise RuntimeError('CHILD_CONTRACT_HOLD')
def audit(event,args):
    if event.startswith('socket.'):
        raise RuntimeError('NETWORK_FORBIDDEN')
    if profile=='owner_snapshot_revision':
        if event=='subprocess.Popen': raise RuntimeError('PROCESS_FORBIDDEN')
        if event=='sqlite3.connect':
            uri=(root/'runtime'/'ucie_p11_public_experience.sqlite3').as_uri()
            if args[0] not in (uri+'?mode=ro',uri+'?mode=rw'):
                raise RuntimeError('OTHER_DB_FORBIDDEN')
sys.addaudithook(audit)
if profile=='synthetic_revision':
    suite=unittest.defaultTestLoader.loadTestsFromNames([
        'test_ucie_asyncio_revision_experience_v01',
        'test_ucie_asyncio_revision_experience_real_p11_v01'])
    log=io.StringIO(); r=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    out=dict(status='SYNTHETIC_REVISION_PASS' if r.wasSuccessful() and not r.skipped and r.testsRun==14 else 'SYNTHETIC_REVISION_HOLD',
             tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),skipped=len(r.skipped),
             failed_tests=[t.id() for t,_ in r.failures+r.errors],log_sha256=hashlib.sha256(log.getvalue().encode()).hexdigest())
else:
    from ucie_miner import ucie_asyncio_revision_experience_v01 as store
    db=root/'runtime'/'ucie_p11_public_experience.sqlite3'
    def old_digest():
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('PRAGMA query_only=ON'); c.execute('PRAGMA trusted_schema=OFF')
            h=hashlib.sha256()
            rows=c.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name<>? AND tbl_name<>? ORDER BY type,name",(store.TABLE,store.TABLE)).fetchall()
            h.update(repr(rows).encode())
            for kind,name,_,_ in rows:
                if kind=='table':
                    q='"'+name.replace('"','""')+'"'
                    values=sorted(hashlib.sha256(repr(row).encode()).digest() for row in c.execute('SELECT * FROM '+q))
                    for value in values: h.update(value)
            return h.hexdigest()
    before=old_digest(); require(store.read_sandbox()==[])
    first=store.run_one_sandbox(); saved=hashlib.sha256(db.read_bytes()).hexdigest()
    second=store.run_one_sandbox(); old_unchanged=old_digest()==before
    row=first.get('experience') or {}; receipt=(row.get('bundle') or {}).get('receipt') or {}
    ok=(first['status']=='REVISION_EXPERIENCE_RECORDED_REVIEW_ONLY' and first['fixed_trials_executed']==1
        and first['sandbox_ledger_writes']==1 and second['status']=='REVISION_ALREADY_RECORDED_NO_RETEST'
        and second['fixed_trials_executed']==0 and second['sandbox_ledger_writes']==0
        and second['experience']==row and store.read_sandbox()==[row] and old_unchanged
        and saved==hashlib.sha256(db.read_bytes()).hexdigest() and receipt.get('regressions')==0
        and receipt.get('totals')==dict(baseline_count=51,v03_count=69,candidate_count=87))
    out=dict(status='OWNER_SNAPSHOT_REVISION_PASS' if ok else 'OWNER_SNAPSHOT_REVISION_HOLD',
        first_trials=first['fixed_trials_executed'],duplicate_trials=second['fixed_trials_executed'],
        existing_tables_unchanged=old_unchanged,totals=receipt.get('totals'),regressions=receipt.get('regressions'),
        history_scope=row.get('history_scope'),full_history_validated=False)
print(json.dumps(out,ensure_ascii=True))
'''


def project_result(result, profile):
    # Return only the defined aggregate fields; never forward child stdout,
    # tracebacks, arbitrary keys, or any database row to the caller.
    need(type(result) is dict, "CHILD_SCHEMA_HOLD")
    if profile == PROFILES[0]:
        fields = {"status", "tests", "failures", "errors", "skipped", "failed_tests", "log_sha256"}
        need(set(result)==fields and all(type(result[k]) is int and 0<=result[k]<=1000
             for k in ("tests","failures","errors","skipped"))
             and type(result["failed_tests"]) is list and len(result["failed_tests"])<=30
             and all(type(x) is str and re.fullmatch(r"[A-Za-z0-9_.]+",x) and len(x)<=200
                     for x in result["failed_tests"])
             and type(result["log_sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}",result["log_sha256"]),
             "CHILD_SCHEMA_HOLD")
        ok=(result["status"]=="SYNTHETIC_REVISION_PASS" and result["tests"]==14
            and not any(result[k] for k in ("failures","errors","skipped","failed_tests")))
    else:
        fields={"status","first_trials","duplicate_trials","existing_tables_unchanged","totals","regressions","history_scope","full_history_validated"}
        need(set(result)==fields and all(type(result[k]) is int and result[k] in (0,1)
             for k in ("first_trials","duplicate_trials"))
             and type(result["existing_tables_unchanged"]) is bool and result["full_history_validated"] is False
             and result["history_scope"] in (None,"P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY")
             and (result["regressions"] is None or type(result["regressions"]) is int and 0<=result["regressions"]<=87)
             and (result["totals"] is None or type(result["totals"]) is dict
                  and set(result["totals"])=={"baseline_count","v03_count","candidate_count"}
                  and all(type(v) is int and 0<=v<=87 for v in result["totals"].values())),
             "CHILD_SCHEMA_HOLD")
        ok=(result["status"]=="OWNER_SNAPSHOT_REVISION_PASS" and result["first_trials"]==1
            and result["duplicate_trials"]==0 and result["existing_tables_unchanged"]
            and result["regressions"]==0 and result["totals"]==dict(baseline_count=51,v03_count=69,candidate_count=87)
            and result["history_scope"]=="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY")
    need(type(result["status"]) is str and result["status"] in ("SYNTHETIC_REVISION_PASS","SYNTHETIC_REVISION_HOLD",
         "OWNER_SNAPSHOT_REVISION_PASS","OWNER_SNAPSHOT_REVISION_HOLD"),"CHILD_STATUS_HOLD")
    return ok, result


def run_probe(commit, tree, profile, *, approved=False):
    """Fixed invocation for a future authorized UCIE bridge; no live registration."""
    base=dict(schema=SCHEMA,commit=commit,tree=tree,profile=profile,
              operating_database_writes=0,production_adopted=False,automatic_scheduling=False)
    stage="REQUEST"
    try:
        need(approved is True and type(commit) is str and type(tree) is str
             and HEX40.fullmatch(commit) and HEX40.fullmatch(tree) and profile in PROFILES,"REQUEST_HOLD")
        need(sys.platform=="win32" and sys.version_info[:3]==(3,15,0),"NATIVE_RUNTIME_HOLD")
        with tempfile.TemporaryDirectory(prefix="ucie_revision_sandbox_") as tmp:
            folder=Path(tmp); repo=folder/"objects"; repo.mkdir(); root=folder/"UCIE"
            stage="SOURCE_FETCH"
            git(repo,"init","--bare","--template=")
            git(repo,"fetch","--no-tags","--depth=1","--no-recurse-submodules",URL,commit)
            stage="SOURCE_RESTORE"; count=restore(repo,root,commit,tree)
            if profile=="owner_snapshot_revision":
                stage="OWNER_SNAPSHOT"; snapshot(Path("D:/UCIE"),root)
            stage="CHILD_CHECK"
            done=subprocess.run([sys.executable,"-I","-B","-c",CHILD,str(root),profile],
                cwd=root,capture_output=True,text=True,timeout=150,check=True)
            need(len(done.stdout)<=16000,"CHILD_OUTPUT_HOLD")
            result=json.loads(done.stdout.strip().splitlines()[-1])
            ok, result=project_result(result,profile)
            return {**base,"status":"PROBE_PASS" if ok else "PROBE_HOLD",
                    "source_files":count,"runtime":sys.version.split()[0],"result":result}
    except ProbeHold as exc:
        return {**base,"status":"PROBE_HOLD","stage":stage,"reason":str(exc)}
    except (OSError,ValueError,sqlite3.Error,subprocess.SubprocessError,IndexError) as exc:
        return {**base,"status":"PROBE_HOLD","stage":stage,"reason":type(exc).__name__}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--commit",required=True); parser.add_argument("--tree",required=True)
    parser.add_argument("--profile",choices=PROFILES,required=True); parser.add_argument("--approve",action="store_true")
    a=parser.parse_args(); r=run_probe(a.commit,a.tree,a.profile,approved=a.approve)
    print(json.dumps(r,ensure_ascii=True)); raise SystemExit(0 if r["status"]=="PROBE_PASS" else 2)
