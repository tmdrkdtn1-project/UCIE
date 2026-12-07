"""Owner-run, one-shot recovery journal for the two historical UCIE probes.

Source-only candidate. No MCP registration, scheduler or operating DB writer.
A reserved slot is never retried automatically, even after a crash or HOLD.
Local seals check integrity, not independent provenance or current acceptance.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import sys
import types

COMMIT = 'a47f0d12e62b1a31be4b697dcc4285f06761c870'
TREE = 'b31ab856386e56eb8b79f52d1fbee4d25ecdec73'
PROFILES = ('synthetic_revision', 'owner_snapshot_revision')
SCHEMA = 'UCIE_REVISION_RECEIPT_JOURNAL_V01'
ROOT = Path(r'D:\UCIE_DATA\revision_acceptance_v01')
RUNNER = ('ucie_revision_acceptance_runner_v01.py', '4feab7255c3d373b9004d2720b9c451c920da993')
READER = ('ucie_revision_receipt_reader_v01.py', 'e1ecf434ff2983cc3c67b66639cba2d44e81e813')
LIMIT = 16384


def need(ok):
    if not ok:
        raise ValueError('JOURNAL_HOLD')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=True, sort_keys=True, allow_nan=False) + '\n').encode('ascii')


def decode(raw):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            need(k not in obj)
            obj[k] = v
        return obj
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique)


def plain(path, directory):
    for part in (*reversed(path.parents), path):
        s = part.lstat()
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 0x400)
        need(stat.S_ISDIR(s.st_mode) if part != path or directory else
             stat.S_ISREG(s.st_mode) and s.st_nlink == 1)


def read(path, limit=LIMIT):
    plain(path, False)
    with path.open('rb') as f:
        raw = f.read(limit + 1)
    need(0 < len(raw) <= limit)
    return raw


def write(path, raw):
    plain(path.parent, True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def pinned(folder, source):
    raw = read(folder / source[0], 200000)
    need(hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest() == source[1])
    return raw


def identity(profile):
    need(profile in PROFILES)
    return dict(schema=SCHEMA, commit=COMMIT, tree=TREE, runtime='3.15.0', profile=profile,
                recovery_generation='MISSING_ORIGINAL_01', runner_blob=RUNNER[1], reader_blob=READER[1])


def receipt_status(raw, profile, validate_pass):
    obj = decode(raw)
    need(type(obj) is dict)
    base = dict(schema='UCIE_LOCAL_REVISION_ACCEPTANCE_V01', commit=COMMIT, tree=TREE,
                profile=profile, operating_database_writes=0, production_adopted=False,
                automatic_scheduling=False)
    for k, v in base.items():
        need(type(obj.get(k)) is type(v) and obj[k] == v)
    status = obj.get('status')
    need(status in ('PROBE_PASS', 'PROBE_HOLD'))
    if status == 'PROBE_PASS':
        validate_pass(raw, digest(raw), profile)
    else:
        extra = set(obj) - set(base) - {'status'}
        if extra == {'stage', 'reason'}:
            need(obj['stage'] in ('REQUEST', 'SOURCE_FETCH', 'SOURCE_RESTORE', 'OWNER_SNAPSHOT', 'CHILD_CHECK')
                 and type(obj['reason']) is str and re.fullmatch(r'[A-Za-z0-9_]{1,80}', obj['reason']))
        else:
            need(extra == {'source_files', 'runtime', 'result'} and obj['runtime'] == '3.15.0'
                 and type(obj['source_files']) is int and 4 <= obj['source_files'] <= 450
                 and type(obj['result']) is dict)
            fields = ({'status', 'tests', 'failures', 'errors', 'skipped', 'failed_tests', 'log_sha256'}
                      if profile == PROFILES[0] else {'status', 'first_trials', 'duplicate_trials',
                      'existing_tables_unchanged', 'totals', 'regressions', 'history_scope', 'full_history_validated'})
            need(set(obj['result']) == fields)
    return status


def summary(profile, state, calls=0, sha=None):
    return dict(identity(profile), state=state, probe_invocations_this_call=calls,
                receipt_sha256=sha, current_runtime_verified=False,
                independent_provenance_verified=False, full_history_validated=False,
                operating_database_writes=0, production_adopted=False, automatic_scheduling=False)


def location(root, profile):
    need(profile in PROFILES)
    return root / (COMMIT + '_' + profile + '_MISSING_ORIGINAL_01')


def inspect(root, profile, validate_pass):
    slot = location(root, profile)
    try:
        plain(root.parent, True)
        if not os.path.lexists(root):
            return summary(profile, 'NOT_STARTED')
        plain(root, True)
        if not os.path.lexists(slot):
            return summary(profile, 'NOT_STARTED')
        plain(slot, True)
        start = read(slot / 'started.json')
        need(start == encoded(identity(profile)))
        raw = read(slot / 'receipt.json')
        sha = digest(raw)
        status = receipt_status(raw, profile, validate_pass)
        seal = decode(read(slot / 'seal.json'))
        need(type(seal) is dict and set(seal) == {'identity', 'receipt_sha256', 'status', 'observed_utc'}
             and encoded(seal['identity']) == start and seal['receipt_sha256'] == sha and seal['status'] == status)
        stamp = datetime.fromisoformat(seal['observed_utc'])
        need(stamp.tzinfo is not None and stamp.utcoffset() == timezone.utc.utcoffset(stamp))
        return summary(profile, 'RETAINED_' + status, sha=sha)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return summary(profile, 'RESERVED_OR_INVALID_HOLD')


def recover(root, profile, validate_pass, probe, *, approved=False):
    previous = inspect(root, profile, validate_pass)
    if previous['state'] != 'NOT_STARTED' or approved is not True:
        return previous
    slot = location(root, profile)
    calls = 0
    try:
        plain(root.parent, True)
        root.mkdir(exist_ok=True)
        plain(root, True)
        try:
            slot.mkdir()
        except FileExistsError:
            return inspect(root, profile, validate_pass)
        write(slot / 'started.json', encoded(identity(profile)))
        calls = 1
        raw = probe(profile)
        need(type(raw) is bytes and 0 < len(raw) <= LIMIT)
        status = receipt_status(raw, profile, validate_pass)
        sha = digest(raw)
        write(slot / 'receipt.json', raw)
        write(slot / 'seal.json', encoded(dict(identity=identity(profile), receipt_sha256=sha,
              status=status, observed_utc=datetime.now(timezone.utc).isoformat())))
        return dict(inspect(root, profile, validate_pass), probe_invocations_this_call=calls)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, subprocess.SubprocessError):
        return summary(profile, 'RESERVED_OR_INVALID_HOLD', calls)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--recover-once', action='store_true')
    a = parser.parse_args()
    try:
        need(sys.platform == 'win32' and sys.version_info[:3] == (3, 15, 0))
        folder = Path(__file__).absolute().parent
        reader = types.ModuleType('pinned_receipt_reader')
        exec(compile(pinned(folder, READER), READER[0], 'exec'), reader.__dict__)
        if a.recover_once:
            runner = pinned(folder, RUNNER)
            def probe(profile):
                p = subprocess.run([sys.executable, '-I', '-B', '-', '--commit', COMMIT,
                    '--tree', TREE, '--profile', profile, '--approve'], input=runner,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=600)
                need(p.returncode in (0, 2))
                status = receipt_status(p.stdout, profile, reader._validate)
                need((p.returncode == 0) == (status == 'PROBE_PASS'))
                return p.stdout
            result = recover(ROOT, a.profile, reader._validate, probe, approved=True)
        else:
            result = inspect(ROOT, a.profile, reader._validate)
    except (OSError, ValueError, TypeError, SyntaxError, RecursionError):
        result = summary(a.profile, 'SOURCE_OR_RUNTIME_HOLD')
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result['state'] == 'RETAINED_PROBE_PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
