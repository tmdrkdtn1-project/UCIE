"""Source-only MCP adapter candidate. No registration, I/O or trial execution.

A future owner-authorized server supplies the two retained receipt byte strings
and independently provisioned SHA-256 pins. Never take those arguments from an
MCP caller. Pins bind bytes, not their provenance or current runtime health.
"""
from hashlib import sha256
import json
import re

SCHEMA = "UCIE_REVISION_RETAINED_RECEIPTS_V01"
PROBE_SCHEMA = "UCIE_LOCAL_REVISION_ACCEPTANCE_V01"
COMMIT = "a47f0d12e62b1a31be4b697dcc4285f06761c870"
TREE = "b31ab856386e56eb8b79f52d1fbee4d25ecdec73"
PROFILES = ("synthetic_revision", "owner_snapshot_revision")
MAX_BYTES = 16384
HEX = re.compile(r"[0-9a-f]{64}\Z")


def _require(ok):
    if not ok:
        raise ValueError("RETAINED_RECEIPT_HOLD")


def _unique(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value)
        value[key] = item
    return value


def _exact(actual, expected):
    # Python bool compares equal to int; do not permit that substitution.
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return actual.keys() == expected.keys() and all(
            _exact(actual[k], v) for k, v in expected.items())
    if type(expected) is list:
        return len(actual) == len(expected) and all(
            _exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _validate(raw, pin, profile):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES
             and type(pin) is str and HEX.fullmatch(pin) is not None
             and sha256(raw).hexdigest() == pin)
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    _require(type(obj) is dict and "result" in obj)
    result = obj.pop("result")
    _require(_exact(obj, dict(schema=PROBE_SCHEMA, commit=COMMIT, tree=TREE,
        profile=profile, operating_database_writes=0, production_adopted=False,
        automatic_scheduling=False, status="PROBE_PASS", source_files=308,
        runtime="3.15.0")))
    _require(type(result) is dict)
    if profile == PROFILES[0]:
        log = result.pop("log_sha256", None)
        _require(type(log) is str and HEX.fullmatch(log) is not None)
        _require(_exact(result, dict(status="SYNTHETIC_REVISION_PASS", tests=14,
            failures=0, errors=0, skipped=0, failed_tests=[])))
        return dict(tests=14, failures=0, errors=0, skipped=0)
    _require(_exact(result, dict(status="OWNER_SNAPSHOT_REVISION_PASS",
        first_trials=1, duplicate_trials=0, existing_tables_unchanged=True,
        totals=dict(baseline_count=51, v03_count=69, candidate_count=87),
        regressions=0, history_scope="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY",
        full_history_validated=False)))
    return {k: v for k, v in result.items() if k != "status"}


def make_retained_receipt_reader(*, receipts=None, expected_sha256=None):
    """Create a zero-argument read handler from trusted server-side inputs.

    Missing, malformed or mismatched evidence returns HOLD; no retry, fallback
    trial, caller paths, DB access, or implicit owner authorization exists.
    """
    payload = dict(schema=SCHEMA, status="RETAINED_RECEIPTS_HOLD",
        evidence_commit=COMMIT, evidence_tree=TREE, evidence_runtime="3.15.0",
        retained_aggregate=None, receipt_pins_matched=False,
        fixed_trials_executed=0, operating_database_writes=0,
        current_runtime_verified=False, full_history_validated=False,
        independent_qa_verified=False, mcp_registration_verified=False,
        production_adopted=False, automatic_scheduling=False)
    try:
        _require(type(receipts) is dict and set(receipts) == set(PROFILES)
                 and type(expected_sha256) is dict and set(expected_sha256) == set(PROFILES))
        aggregate = {p: _validate(receipts[p], expected_sha256[p], p) for p in PROFILES}
        payload.update(status="RETAINED_RECEIPTS_MATCHED_REVIEW_ONLY",
                       retained_aggregate=aggregate, receipt_pins_matched=True)
    except (ValueError, UnicodeError, RecursionError):
        pass
    # Freeze an independent projection. No raw receipt bytes, paths or hashes
    # are emitted and mutating one response cannot affect another response.
    encoded = json.dumps(payload, sort_keys=True, allow_nan=False)

    def read():
        return json.loads(encoded)

    return read
