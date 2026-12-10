"""Read-only application of one retained UCIE revision to fixed developer tasks.

Bind the existing trusted receipt reader at construction, never at request time.
Only three UCIE-authored examples and one exact approved public cue are supported.
No historical trial replay, customer source input, new ledger or live activation.
"""
from hashlib import sha256
import json
from pathlib import Path
import stat
import types

SCHEMA = "UCIE_ASYNCIO_RETAINED_APPLICATION_V01"
SOURCE = "repo:python/cpython"
REVISION = "ba4a0790aa8438ccd847e86910f71c9823849d05"
URL = "https://github.com/python/cpython/pull/156401"
RULE = "PY_ASYNCIO_PROTOCOL_FACTORY_PRETRANSPORT_LEAK"
REVIEW = "ucie_asyncio_revision_review_v01"
REVIEW_PIN = "f8f6e3aa155d008ab5ca37adcef095c685e6c91350ac07d7357c2d3561809a24"
CANDIDATE = "static_asyncio_resource_review_v04"
CANDIDATE_PIN = "05e70cecd5339c02c261a69dc360d4edfd71920dd94730b8c4d6d9a53ab8837b"
# Fixed developer examples. These are illustrative transfers of known patterns,
# not a new independent held-out cohort or upstream execution.
CASES = types.MappingProxyType({
    "EXCEPTION_NAME_REVIEW": ("    try:\n        protocol = protocol_factory()\n    except BaseException as pipe:\n        pipe.close()\n        raise\n", 1),
    "ORIGINAL_RESOURCE_REVIEW": ("    try:\n        protocol = protocol_factory()\n    except BaseException as exc:\n        pipe.close()\n        raise\n", 0),
    "CONTEXT_SUPPRESSION_REVIEW": ("    try:\n        with manager:\n            protocol = protocol_factory()\n    except BaseException:\n        pipe.close()\n        raise\n", 1),
})


def _exact(a, b):
    if type(a) is not type(b):
        return False
    if type(b) is dict:
        return a.keys() == b.keys() and all(_exact(a[k], v) for k, v in b.items())
    return a == b


def _historical_contract():
    # Public-safe aggregate from the exact historical reader contract. A match
    # is not independent attestation of the bound reader or of current runtime.
    return dict(schema="UCIE_REVISION_RETAINED_RECEIPTS_V01",
        status="RETAINED_RECEIPTS_MATCHED_REVIEW_ONLY",
        evidence_commit="a47f0d12e62b1a31be4b697dcc4285f06761c870",
        evidence_tree="b31ab856386e56eb8b79f52d1fbee4d25ecdec73",
        evidence_runtime="3.15.0", receipt_pins_matched=True,
        retained_aggregate=dict(synthetic_revision=dict(tests=14, failures=0, errors=0, skipped=0),
            owner_snapshot_revision=dict(first_trials=1, duplicate_trials=0,
                existing_tables_unchanged=True, totals=dict(baseline_count=51, v03_count=69, candidate_count=87),
                regressions=0, history_scope="P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY",
                full_history_validated=False)), fixed_trials_executed=0, operating_database_writes=0,
        current_runtime_verified=False, full_history_validated=False, independent_qa_verified=False,
        mcp_registration_verified=False, production_adopted=False, automatic_scheduling=False)


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                             allow_nan=False).encode("ascii")).hexdigest()


def _load(name, pin):
    # Execute only exact first-party module bytes, not the source under review.
    path = Path(__file__).absolute().parent / (name + ".py")
    for part in (*reversed(path.parents), path):
        s = part.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            raise ValueError("SOURCE_PATH_HOLD")
        if part == path:
            if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
                raise ValueError("SOURCE_PATH_HOLD")
        elif not stat.S_ISDIR(s.st_mode):
            raise ValueError("SOURCE_PATH_HOLD")
    with path.open("rb") as f:
        raw = f.read(128001)
    if not 0 < len(raw) <= 128000 or sha256(raw).hexdigest() != pin:
        raise ValueError("SOURCE_PIN_HOLD")
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), mod.__dict__)
    return mod


def make_retained_application(receipt_reader):
    """Construct a bounded advisory, with the server-owned zero-argument reader.

    The caller may choose a supported task ID, not supply evidence, paths, code,
    a detector version or approval. This is not a registered MCP handler.
    """
    if not callable(receipt_reader):
        raise TypeError("trusted receipt reader required")

    def apply(*, source_id, public_revision, case_id):
        result = dict(schema=SCHEMA, status="RETAINED_APPLICATION_HOLD", reason="UNSUPPORTED_CASE",
            source_id=SOURCE, public_revision=REVISION, public_url=URL, rule_id=RULE,
            case_id=None, case_sha256=None, candidate_module=None, candidate_sha256=None,
            historical_context_sha256=None, historical_counts=None, affected_test_files=[],
            candidate_count=None, review_action=None, receipt_read_calls=0, static_reviews=0,
            historical_trials_replayed=0, operating_database_writes=0, experience_ledger_writes=0,
            source_executed=False, production_adopted=False, auto_promoted=False,
            automatic_scheduling=False, current_runtime_verified=False, full_history_validated=False,
            independent_qa_verified=False, rights_approved=False, upstream_fix_verified=False,
            release_authorized=False, export_allowed=False)
        if (type(source_id) is not str or source_id != SOURCE or type(public_revision) is not str
                or public_revision != REVISION or type(case_id) is not str or case_id not in CASES):
            return result
        result["case_id"] = case_id
        try:
            result["reason"] = "RETAINED_RECEIPT_HOLD"
            result["receipt_read_calls"] = 1
            evidence = receipt_reader()
            if not _exact(evidence, _historical_contract()):
                return result
            result["historical_context_sha256"] = _digest(evidence)
            result["historical_counts"] = dict(evidence["retained_aggregate"]["owner_snapshot_revision"]["totals"])
            result["reason"] = "DEPENDENCY_SOURCE_HOLD"
            review = _load(REVIEW, REVIEW_PIN)
            plan = review.preview_dependency_retest()
            if (plan.get("content_sha256") != _digest({k:v for k,v in plan.items() if k != "content_sha256"})
                    or plan.get("baseline_source_pins") != review.PINNED_MODULES
                    or review.PINNED_MODULES.get(CANDIDATE) != CANDIDATE_PIN
                    or plan.get("historical_result_is_current_pass") is not False
                    or type(plan.get("tests_executed")) is not int or plan["tests_executed"] != 0):
                return result
            if plan.get("status") == "DEPENDENCY_DRIFT_REVIEW_REQUIRED":
                result["affected_test_files"] = list(plan["proposed_test_files"])
                return result
            if (plan.get("status") != "NO_LINKED_DEPENDENCY_BYTE_CHANGE"
                    or plan.get("proposed_test_files") or plan.get("changed_dependencies")
                    or plan.get("unavailable_dependencies")):
                return result
            detector = _load(CANDIDATE, CANDIDATE_PIN)
            body, expected = CASES[case_id]
            source = ('async def connect_read_pipe(self, protocol_factory, pipe):\n'
                      '    """UCIE fixed developer-review example, not upstream code."""\n'
                      + body + '    return self._make_read_pipe_transport(pipe, protocol)\n')
            result.update(candidate_module="ucie_miner." + CANDIDATE, candidate_sha256=CANDIDATE_PIN,
                          case_sha256=sha256(source.encode("utf-8")).hexdigest(),
                          reason="STATIC_REVIEW_HOLD", static_reviews=1)
            count = review._classification(detector, source, result["case_sha256"])
            if type(count) is not int or count != expected:
                return result
            result.update(status="RETAINED_EXPERIENCE_APPLIED_REVIEW_ONLY", reason=None,
                          candidate_count=count, review_action=(
                              "REVIEW_ORIGINAL_RESOURCE_OWNERSHIP_AND_ALL_EXCEPTION_PATHS" if count else
                              "NO_LISTED_PATTERN_FOUND_NOT_A_RUNTIME_SAFETY_PASS"))
            return result
        except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError,
                SyntaxError, RuntimeError, RecursionError, MemoryError):
            return result

    return apply
