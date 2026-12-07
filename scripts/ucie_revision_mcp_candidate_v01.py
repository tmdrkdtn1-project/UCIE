"""Host-side binding candidate; no MCP registration or authority grant.

A trusted UCIE administrator supplies an exact reviewed synthetic grant and a
server-owned, durable atomic claim callback. Remote callers get a no-argument
function, not control over commits, paths, profiles, or approval. The caller
must not be able to alter the grant, callback, interpreter, or local code.
An audit hook is not an OS sandbox. Never bind owner_snapshot_revision here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import Lock

SCHEMA = "UCIE_FIXED_SYNTHETIC_PROBE_ADAPTER_V01"
PROJECT = "UCIE"
REPOSITORY = "tmdrkdtn1-project/UCIE"
PROFILE = "synthetic_revision"
RUNNER_NAME = "ucie_revision_acceptance_runner_v01.py"
RUNNER_SCHEMA = "UCIE_LOCAL_REVISION_ACCEPTANCE_V01"
RUNNER_SHA = "124229268bb175018889deffb76d687c46b73fe296362fb174984701990ef46a"
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True, slots=True)
class LocalGrant:
    project: str
    repository: str
    grant_id: str
    commit: str
    tree: str
    profile: str
    runner_sha256: str
    expires_utc: datetime


def _hex(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _utc_now():
    return datetime.now(timezone.utc)


def _valid(grant, now):
    return (type(grant) is LocalGrant and grant.project == PROJECT
            and grant.repository == REPOSITORY and grant.profile == PROFILE
            and _hex(grant.grant_id, HEX64) and _hex(grant.commit, HEX40)
            and _hex(grant.tree, HEX40) and grant.runner_sha256 == RUNNER_SHA
            and type(grant.expires_utc) is datetime
            and grant.expires_utc.tzinfo is timezone.utc
            and now < grant.expires_utc <= now + timedelta(hours=1))


def _pinned_runner():
    path = Path(__file__).absolute().with_name(RUNNER_NAME)
    if (any(p.is_symlink() or p.is_junction() for p in (path, *path.parents))
            or not path.is_file() or path.stat().st_nlink != 1
            or not 1 <= path.stat().st_size <= 256000):
        raise ValueError("RUNNER_PATH_HOLD")
    with path.open("rb") as stream:
        raw = stream.read(256001)
    if len(raw) > 256000 or sha256(raw).hexdigest() != RUNNER_SHA:
        raise ValueError("RUNNER_BYTES_HOLD")
    return raw


def _response(grant, status, **fields):
    return dict(schema=SCHEMA, status=status, project=PROJECT,
                repository=REPOSITORY, commit=grant.commit, tree=grant.tree,
                profile=PROFILE, runner_sha256=RUNNER_SHA,
                owner_database_access_authorized=False,
                operating_database_writes=0, production_adopted=False,
                automatic_scheduling=False, **fields)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_RESULT_KEY")
        result[key] = value
    return result


def _execute(grant, raw):
    # Execute only the bytes already checked by SHA-256. No user commands,
    # caller paths, shell, or unpinned interpreter-selected module imports.
    done = subprocess.run([sys.executable, "-I", "-B", "-", "--commit", grant.commit,
                           "--tree", grant.tree, "--profile", PROFILE, "--approve"],
                          input=raw, capture_output=True, timeout=720, check=False)
    if len(done.stdout) > 16000:
        raise ValueError("RESPONSE_BOUND_HOLD")
    value = json.loads(done.stdout.decode("ascii"), object_pairs_hook=_unique)
    if (type(value) is not dict or value.get("schema") != RUNNER_SCHEMA
            or value.get("commit") != grant.commit or value.get("tree") != grant.tree
            or value.get("profile") != PROFILE
            or type(value.get("operating_database_writes")) is not int
            or value["operating_database_writes"] != 0
            or value.get("production_adopted") is not False
            or value.get("automatic_scheduling") is not False):
        raise ValueError("RESPONSE_IDENTITY_HOLD")
    if done.returncode == 2 and value.get("status") == "PROBE_HOLD":
        # No raw stdout, failed test strings, local paths, or tracebacks.
        return _response(grant, "SYNTHETIC_PROBE_HELD", native_verified=False)
    expected = {"schema", "commit", "tree", "profile", "operating_database_writes",
                "production_adopted", "automatic_scheduling", "status", "source_files",
                "runtime", "result"}
    result = value.get("result")
    if (done.returncode != 0 or set(value) != expected or value.get("status") != "PROBE_PASS"
            or value.get("runtime") != "3.15.0"
            or type(value.get("source_files")) is not int
            or not 4 <= value["source_files"] <= 450 or type(result) is not dict
            or set(result) != {"status", "tests", "failures", "errors", "skipped",
                               "failed_tests", "log_sha256"}
            or result.get("status") != "SYNTHETIC_REVISION_PASS"
            or type(result.get("tests")) is not int or result["tests"] != 14
            or any(type(result.get(k)) is not int or result[k] != 0
                   for k in ("failures", "errors", "skipped"))
            or result.get("failed_tests") != [] or not _hex(result.get("log_sha256"), HEX64)):
        raise ValueError("RESPONSE_ACCEPTANCE_HOLD")
    return _response(grant, "SYNTHETIC_PROBE_PASS", native_verified=True,
                     source_files=value["source_files"], runtime=value["runtime"],
                     tests=14, failures=0, errors=0, skipped=0,
                     log_sha256=result["log_sha256"])


def bind_synthetic_probe(grant, claim_once):
    """Return a no-argument tool; the owner bridge alone constructs the grant.

    claim_once must atomically validate the full current grant (including the
    principal, revocation, reviewed commit and expiry) and consume it in a
    durable owner-controlled store BEFORE execution. Its implementation and
    actual authorization are outside this candidate. A successful claim is
    not retried on failure/timeout. A new grant needs a new owner decision.
    """
    if not _valid(grant, _utc_now()) or not callable(claim_once):
        raise ValueError("LOCAL_GRANT_REQUIRED")
    lock = Lock()
    attempted = False

    def ucie_run_fixed_synthetic_revision():
        nonlocal attempted
        with lock:
            if attempted:
                return _response(grant, "GRANT_ALREADY_ATTEMPTED", native_verified=False)
            attempted = True
        if not _valid(grant, _utc_now()):
            return _response(grant, "GRANT_EXPIRED_OR_INVALID", native_verified=False)
        try:
            raw = _pinned_runner()
        except (OSError, ValueError):
            return _response(grant, "RUNNER_INTEGRITY_HOLD", native_verified=False)
        try:
            if claim_once(grant) is not True:
                return _response(grant, "LOCAL_CLAIM_DENIED", native_verified=False)
        except Exception:
            return _response(grant, "LOCAL_CLAIM_UNKNOWN_NO_REPLAY", native_verified=False)
        try:
            return _execute(grant, raw)
        except (OSError, ValueError, subprocess.SubprocessError):
            return _response(grant, "EXECUTION_UNKNOWN_OR_INVALID_NO_REPLAY", native_verified=False)

    return ucie_run_fixed_synthetic_revision
