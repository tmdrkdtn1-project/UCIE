"""B4 executable first-party falsification and review-only asset revision.

Runs UCIE-authored benign exact-version matching trials. No external SDK,
public source code, host project file or native PowerShell command is run.
A synthetic improvement may justify a DRAFT, never release or source claims.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import re

from .local_v1_priority_v01 import require_local_work
from .ucie_v2_b4_typed_mechanism_annotation_v01 import (
    ORIGIN, compare_draft_annotations,
)
from .ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence

SCHEMA = "UCIE_V2_B4_EXECUTABLE_FALSIFICATION_REVISION_V01"
LEDGER_SCHEMA = "UCIE_V2_B4_FALSIFICATION_CHAIN_V01"
MAX_CASES = 24
MAX_EVENTS = 16
VERSION_RE = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}\Z")
TRIAL_ORIGIN = "UCIE_FIRST_PARTY_BENIGN_VERSION_FIXTURE"
CLAIM = "VERSION_PINNED_TRIAL"


class FalsificationError(ValueError):
    """Forbid any unsupported source proof or synthetic-to-release escalation."""


def _hash(data: object) -> str:
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def _source_candidates() -> list[dict]:
    # Metadata-only W02 candidate fixtures. These digests are *not*
    # independent authentication of upstream revisions or rights.
    return [
        {
            "kind": "TEST_RECIPE", "source_id": "repo:PowerShell/PowerShell",
            "evidence_reference":
                "pr:28087:373f6a7b7972a0a4b73bfd9737a0d768d28b347e",
            "evidence_sha256":
                "bfb46af89433268872ddb43d1ca7a3f433452ee91ed356a9786940f90118e285",
            "purpose_code": "PINNED_VERSION_EXPERIMENT",
            "version_scope": "7.6.6", "dependencies": [],
        },
        {
            "kind": "TEST_RECIPE", "source_id": "repo:python/cpython",
            "evidence_reference":
                "pr:153462:999a046b24cff4ba0e72b574196721f66bd08237",
            # Explicit synthetic placeholder, never described as verified.
            "evidence_sha256": "a" * 64,
            "purpose_code": "PINNED_VERSION_EXPERIMENT",
            "version_scope": "3.15.0", "dependencies": [],
        },
    ]


def _draft_annotations(records: list[dict]) -> list[dict]:
    queue = triage_w02_evidence(records)["review_queue"]
    return [
        {
            "library_item_id": row["library_item_id"],
            "evidence_sha256": row["evidence_sha256"],
            "mechanisms": [CLAIM],
            "preconditions": ["EXACT_VERSION_REQUIRED",
                              "POSITIVE_NEGATIVE_CONTROL_REQUIRED"],
            "counterexamples":
                ["HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY"],
            "origin": ORIGIN, "status": "REVIEW_ONLY_UNVERIFIED",
        }
        for row in queue
    ]


def _trial_specs() -> list[dict]:
    # All strings and expected labels are UCIE-authored; nothing remote runs.
    return [
        {"case_id": "ps-exact", "technology": "PowerShell",
         "target_version": "7.6.6", "observed_version": "7.6.6",
         "expected": True, "control": "POSITIVE"},
        {"case_id": "ps-prefix-spoof", "technology": "PowerShell",
         "target_version": "7.6.6", "observed_version": "7.6.60",
         "expected": False, "control": "NEGATIVE"},
        {"case_id": "ps-other", "technology": "PowerShell",
         "target_version": "7.6.6", "observed_version": "7.6.5",
         "expected": False, "control": "UNCHANGED"},
        {"case_id": "py-exact", "technology": "Python",
         "target_version": "3.15.0", "observed_version": "3.15.0",
         "expected": True, "control": "POSITIVE"},
        {"case_id": "py-prefix-spoof", "technology": "Python",
         "target_version": "3.15.0", "observed_version": "3.15.00",
         "expected": False, "control": "NEGATIVE"},
        {"case_id": "py-other", "technology": "Python",
         "target_version": "3.15.0", "observed_version": "3.14.0",
         "expected": False, "control": "UNCHANGED"},
    ]


def _legacy_prefix_match(target: str, observed: str) -> bool:
    """UCIE-authored intentionally weak baseline for regression comparison."""
    return observed.startswith(target)


def _bounded_exact_match(target: str, observed: str) -> bool:
    """Working first-party candidate: match complete numeric version token."""
    return bool(VERSION_RE.fullmatch(target) and
                VERSION_RE.fullmatch(observed) and target == observed)


def evaluate_first_party_trials(cases: list[dict]) -> dict:
    """Execute only controlled string comparison, not a technology runtime."""
    require_local_work("VIRTUAL_LIBRARY")
    if type(cases) is not list or not 1 <= len(cases) <= MAX_CASES:
        raise FalsificationError("bounded first-party test cohort required")
    valid = {x["case_id"]: x for x in _trial_specs()}
    seen = set()
    rows = []
    for case in cases:
        if (type(case) is not dict or set(case) != set(next(iter(valid.values())))
                or type(case.get("case_id")) is not str
                or type(case.get("expected")) is not bool
                or type(case.get("control")) is not str
                or type(case.get("technology")) is not str
                or type(case.get("target_version")) is not str
                or type(case.get("observed_version")) is not str
                or case["case_id"] not in valid or case != valid[case["case_id"]]
                or case["case_id"] in seen):
            raise FalsificationError("unreviewed, duplicate, or altered fixture")
        seen.add(case["case_id"])
        expected = case["expected"]
        baseline = _legacy_prefix_match(case["target_version"],
                                        case["observed_version"])
        challenger = _bounded_exact_match(case["target_version"],
                                          case["observed_version"])
        rows.append({
            "case_id": case["case_id"], "control": case["control"],
            "technology": case["technology"], "expected": expected,
            "baseline_observed": baseline,
            "challenger_observed": challenger,
            "baseline_correct": baseline is expected,
            "challenger_correct": challenger is expected,
            "source": TRIAL_ORIGIN,
        })
    rows.sort(key=lambda x: x["case_id"])
    counts = {
        "baseline_correct": sum(x["baseline_correct"] for x in rows),
        "challenger_correct": sum(x["challenger_correct"] for x in rows),
        "baseline_false_accepts": sum(
            x["baseline_observed"] and not x["expected"] for x in rows),
        "challenger_false_accepts": sum(
            x["challenger_observed"] and not x["expected"] for x in rows),
        "baseline_false_rejects": sum(
            not x["baseline_observed"] and x["expected"] for x in rows),
        "challenger_false_rejects": sum(
            not x["challenger_observed"] and x["expected"] for x in rows),
    }
    return {
        "trial_origin": TRIAL_ORIGIN,
        "cases": rows, "case_count": len(rows),
        "counts": counts, "first_party_pure_python_executed": True,
        "upstream_runtime_executed": False,
        "independent_qa_verified": False,
    }


def build_falsification_revision_batch() -> dict:
    """Bounded end-to-end W02->B4->trial->revision->SkillBook/engine drafts."""
    require_local_work("VIRTUAL_LIBRARY")
    records = _source_candidates()
    review = compare_draft_annotations(records, _draft_annotations(records))
    proposals = review["test_proposals"]
    if (len(proposals) != 1 or proposals[0]["mechanism"] != CLAIM
            or proposals[0]["distinct_technology_count"] != 2
            or review["source_revision_authenticated"] is not False
            or review["actual_first_party_trials_executed"] is not False):
        raise FalsificationError("wrong source boundary or proposal")
    trials = evaluate_first_party_trials(_trial_specs())
    cases = trials["cases"]
    expected_controls = {
        "PowerShell": {"POSITIVE", "NEGATIVE", "UNCHANGED"},
        "Python": {"POSITIVE", "NEGATIVE", "UNCHANGED"},
    }
    for technology, expected in expected_controls.items():
        if {c["control"] for c in cases if c["technology"] == technology} != expected:
            raise FalsificationError("unbalanced first-party control cohort")
    before, after = (trials["counts"]["baseline_correct"],
                     trials["counts"]["challenger_correct"])
    before_fp = trials["counts"]["baseline_false_accepts"]
    after_fp = trials["counts"]["challenger_false_accepts"]
    improved = (after > before and after_fp < before_fp
                and trials["counts"]["challenger_false_rejects"] <=
                    trials["counts"]["baseline_false_rejects"]
                and all(x["challenger_correct"] for x in cases)
                and all(x["baseline_correct"] and x["challenger_correct"]
                        for x in cases if x["control"] == "UNCHANGED"))
    review_option = ("PROPOSE_REVISION_FOR_INDEPENDENT_REVIEW"
                     if improved else "HOLD_OR_REJECT_NO_SAFE_SYNTHETIC_GAIN")
    hypothesis = proposals[0]
    affected_trials = sorted(
        x["case_id"] for x in cases if not x["baseline_correct"]
        or not x["challenger_correct"])
    if not affected_trials:
        raise FalsificationError("no falsification-triggering cases observed")
    candidate_core = {
        "hypothesis_id": hypothesis["hypothesis_id"],
        "source_review_sha256": review["content_sha256"],
        "trial_digest": _hash(trials),
        "claim": CLAIM,
        "review_option": review_option,
        "observed_first_party_gain": improved,
        "baseline_correct": before, "candidate_correct": after,
        "baseline_false_accepts": before_fp,
        "candidate_false_accepts": after_fp,
        "affected_only_retest_case_ids": affected_trials,
        "unaffected_controls_preserved": sorted(
            x["case_id"] for x in cases if x["control"] == "UNCHANGED"),
        "preconditions": ["EXACT_VERSION_REQUIRED",
                          "POSITIVE_NEGATIVE_CONTROL_REQUIRED"],
        "negative_lessons": [
            "VERSION_PREFIX_IS_NOT_EXACT_APPLICABILITY",
            "HISTORICAL_TRIAL_DOES_NOT_PROVE_CURRENT_UPSTREAM_FIX",
        ],
    }
    revision_sha = _hash(candidate_core)
    revision = {
        **candidate_core,
        "revision_id": "UCIE-V2-B4-REV-" + revision_sha[:20],
        "revision_sha256": revision_sha,
        "source_revision_authenticated": False,
        "engine_activated": False,
        "original_skillbook_replaced": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "customer_release_authorized": False,
    }
    chapter = (
        "UCIE 독립 초안: 버전 적용 범위는 완전한 숫자 토큰으로 확인하고 "
        "접두 문자열 일치로 호환성을 판단하지 않는다. Python 및 PowerShell "
        "이름을 붙인 UCIE 자체의 무해한 문자열 예제에서만 시험했다. "
        "이는 해당 런타임 자체의 결함 수정, 최신 릴리스 포함 여부, "
        "다른 플랫폼 호환성을 증명하지 않는다. 부정 사례를 유지하며 "
        "독립 QA 및 사용권 승인 전 배포하지 않는다."
    )
    engine = {
        "kind": "UCIE_FIRST_PARTY_INERT_ENGINE_CONTRACT_DRAFT",
        "algorithm": "EXACT_NUMERIC_VERSION_TOKEN_MATCH",
        "input_contract": "TWO_BOUNDED_VERSION_STRINGS",
        "output_contract": "BOOLEAN_EXACT_MATCH",
        "negative_cases": ["PREFIX_SPOOF", "DIFFERENT_VERSION"],
        "replay_test_module":
            "tests/test_ucie_v2_b4_falsification_revision_batch_v01.py",
        "runtime_execution_enabled": False,
        "external_sdk_execution_allowed": False,
        "rights_approved": False, "export_allowed": False,
    }
    payload = {
        "schema": SCHEMA, "origin": TRIAL_ORIGIN,
        "annotation_review_sha256": review["content_sha256"],
        "test_proposal_id": hypothesis["hypothesis_id"],
        "test_summary": trials, "revision": revision,
        "skillbook_chapter_draft": {
            "kind": "UCIE_ORIGINAL_HUMAN_SKILLBOOK_DRAFT",
            "text": chapter,
            "text_sha256": sha256(chapter.encode("utf-8")).hexdigest(),
            "publication_authorized": False,
        },
        "machine_engine_draft": engine,
        "first_party_synthetic_trials_executed": True,
        "actual_upstream_python_or_powershell_tested": False,
        "source_revision_authenticated": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "owner_release_authorized": False,
        "auto_promotion": False,
        "model_training_performed": False,
        "history_persisted": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**payload, "content_sha256": _hash(payload)}


def new_in_memory_revision_ledger() -> dict:
    core = {
        "schema": LEDGER_SCHEMA, "events": [],
        "count": 0, "head": None, "persisted": False,
        "owner_approved": False, "customer_export_authorized": False,
    }
    return {**core, "content_sha256": _hash(core)}


def validate_in_memory_revision_ledger(ledger: dict) -> dict:
    empty = new_in_memory_revision_ledger()
    if (type(ledger) is not dict or set(ledger) != set(empty)
            or ledger["schema"] != LEDGER_SCHEMA
            or ledger["persisted"] is not False
            or ledger["owner_approved"] is not False
            or ledger["customer_export_authorized"] is not False
            or type(ledger["events"]) is not list
            or len(ledger["events"]) > MAX_EVENTS):
        raise FalsificationError("invalid or forged revision ledger")
    previous = None
    seen = set()
    for i, event in enumerate(ledger["events"], 1):
        if (type(event) is not dict or set(event) != {
                "sequence", "previous_hash", "bundle", "event_hash"}
                or type(event["sequence"]) is not int
                or event["sequence"] != i
                or event["previous_hash"] != previous
                or event["bundle"] != build_falsification_revision_batch()):
            raise FalsificationError("unrecognized or tampered revision event")
        digest = event["bundle"]["content_sha256"]
        if digest in seen:
            raise FalsificationError("duplicate revision event")
        seen.add(digest)
        if event["event_hash"] != _hash({
                k: v for k, v in event.items() if k != "event_hash"}):
            raise FalsificationError("broken revision hash chain")
        previous = event["event_hash"]
    if (type(ledger["count"]) is not int
            or ledger["count"] != len(ledger["events"])
            or ledger["head"] != previous
            or ledger["content_sha256"] != _hash({
                k: v for k, v in ledger.items() if k != "content_sha256"})):
        raise FalsificationError("ledger digest mismatch")
    return deepcopy(ledger)


def append_revision_for_review(ledger: dict, bundle: dict) -> dict:
    state = validate_in_memory_revision_ledger(ledger)
    canonical = build_falsification_revision_batch()
    if type(bundle) is not dict or bundle != canonical:
        raise FalsificationError("not a canonical first-party revision")
    if any(e["bundle"]["content_sha256"] == bundle["content_sha256"]
           for e in state["events"]):
        return state
    if len(state["events"]) >= MAX_EVENTS:
        raise FalsificationError("bounded history capacity reached")
    event = {
        "sequence": len(state["events"]) + 1,
        "previous_hash": state["head"],
        "bundle": deepcopy(bundle),
    }
    event["event_hash"] = _hash(event)
    state["events"].append(event)
    state["count"] = len(state["events"])
    state["head"] = event["event_hash"]
    state["content_sha256"] = _hash({
        k: v for k, v in state.items() if k != "content_sha256"})
    return validate_in_memory_revision_ledger(state)

# V02 challenger is separate from the historical V01 replay contract.
# An exact textual match is not proof of installed runtime compatibility.
VERSION_REVIEW_SCHEMA = "UCIE_V2_B4_CANONICAL_VERSION_ENGINE_REVIEW_V02"
_CANONICAL_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){1,3}\Z")


def compare_version_tokens(target: object, observed: object) -> str:
    """Reusable pure engine for bounded ASCII numeric version tokens.

    Unsupported syntax (including prerelease/build metadata) is UNKNOWN,
    not equivalent and not a proven runtime mismatch. Never normalize away
    leading zeros or silently append missing components. No IO or execution.
    """
    for token in (target, observed):
        if (type(token) is not str or len(token) > 39
                or _CANONICAL_VERSION.fullmatch(token) is None):
            return "UNKNOWN_UNSUPPORTED_TOKEN"
    if target == observed:
        return "EXACT_TOKEN_MATCH"
    return "DIFFERENT_TOKEN"


def _canonical_version_holdout() -> tuple:
    # Fixed UCIE-authored controls, never attributed to actual upstream APIs.
    return (
        ("py-positive", "Python", "3.15.0", "3.15.0", "EXACT_TOKEN_MATCH"),
        ("py-prefix", "Python", "3.15.0", "3.15.00", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("py-unchanged", "Python", "3.15.0", "3.14.0", "DIFFERENT_TOKEN"),
        ("py-zero", "Python", "03.15.0", "03.15.0", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("py-unicode", "Python", "3.15.0", "3.\uFF11\uFF15.0", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("py-pre", "Python", "3.15.0rc1", "3.15.0rc1", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("ps-positive", "PowerShell", "7.6.6", "7.6.6", "EXACT_TOKEN_MATCH"),
        ("ps-prefix", "PowerShell", "7.6.6", "7.6.60", "DIFFERENT_TOKEN"),
        ("ps-unchanged", "PowerShell", "7.6.6", "7.6.5", "DIFFERENT_TOKEN"),
        ("ps-trailing", "PowerShell", "7.6.6", "7.6.6 ", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("ps-preview", "PowerShell", "7.6.6-preview", "7.6.6-preview", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("ps-zero", "PowerShell", "7.06.6", "7.06.6", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("git-positive", "Git", "2.47.1", "2.47.1", "EXACT_TOKEN_MATCH"),
        ("git-vendor", "Git", "2.47.1.windows.1", "2.47.1.windows.1", "UNKNOWN_UNSUPPORTED_TOKEN"),
        ("git-unchanged", "Git", "2.47.1", "2.47.2", "DIFFERENT_TOKEN"),
        ("git-long", "Git", "1234567890.1", "1234567890.1", "UNKNOWN_UNSUPPORTED_TOKEN"),
    )


def build_canonical_version_engine_review() -> dict:
    """Reprocess prior revision into a second original draft and held-out trial.

    Keep the original V01 bundle and ledger validator byte-contract intact.
    The Git-labelled controls are synthetic transfer probes, not new Git
    evidence. The new engine compares tokens, never authenticates versions.
    """
    require_local_work("VIRTUAL_LIBRARY")
    parent = build_falsification_revision_batch()
    if (parent["source_revision_authenticated"] is not False
            or parent["rights_approved"] is not False
            or parent["owner_release_authorized"] is not False):
        raise FalsificationError("parent evidence boundary drift")
    rows = []
    for case, technology, target, observed, expected in _canonical_version_holdout():
        previous = _bounded_exact_match(target, observed)
        result = compare_version_tokens(target, observed)
        rows.append({
            "case_id": case, "technology_label": technology,
            "expected": expected, "v01_match": previous,
            "v02_result": result, "v02_correct": result == expected,
            "v01_false_match": previous and expected != "EXACT_TOKEN_MATCH",
            "v02_false_match": result == "EXACT_TOKEN_MATCH" and expected != "EXACT_TOKEN_MATCH",
        })
    before = sum(r["v01_false_match"] for r in rows)
    after = sum(r["v02_false_match"] for r in rows)
    passed = all(r["v02_correct"] for r in rows)
    gain = passed and after < before
    text = (
        "UCIE 버전 토큰 비교 원리: 숫자 버전은 정규 형태를 먼저 확인하고 "
        "문자열 전체를 비교한다. 선행 0, 전각 숫자, 프리릴리스, 벤더 접미사, "
        "과도하게 긴 숫자 등 지원하지 않는 표기는 미확인으로 남긴다. "
        "정확히 같은 토큰도 설치 환경이나 API 호환성의 증거는 아니다. "
        "Python·PowerShell·Git 이름을 붙인 자체 문자열 시험이며 "
        "실제 제품 런타임 검증 또는 배포 승인이 아니다."
    )
    core = {
        "schema": VERSION_REVIEW_SCHEMA,
        "parent_revision_sha256": parent["revision"]["revision_sha256"],
        "parent_bundle_sha256": parent["content_sha256"],
        "source_lineage": "INHERITED_V01_UNAUTHENTICATED_REVIEW_ONLY",
        "trial_origin": "UCIE_AUTHORED_HELDOUT_STRING_FIXTURES",
        "trial_rows": rows,
        "case_count": len(rows),
        "correct_count": sum(r["v02_correct"] for r in rows),
        "v01_false_matches": before, "v02_false_matches": after,
        "affected_case_ids": [r["case_id"] for r in rows if r["v01_false_match"]],
        "status": "REVIEW_CANDIDATE_SYNTHETIC_GAIN" if gain else "HOLD_NO_SAFE_GAIN",
        "skillbook_addendum": {"text": text, "text_sha256": sha256(text.encode("utf-8")).hexdigest()},
        "machine_engine": {
            "algorithm": "CANONICAL_ASCII_NUMERIC_TOKEN_COMPARE",
            "entrypoint": "compare_version_tokens",
            "input_contract": "TWO_STRINGS_2_TO_4_CANONICAL_COMPONENTS_MAX_9_DIGITS_EACH",
            "output_codes": ["EXACT_TOKEN_MATCH", "DIFFERENT_TOKEN", "UNKNOWN_UNSUPPORTED_TOKEN"],
            "runtime_compatibility_verified": False,
            "external_execution_enabled": False,
            "export_allowed": False,
        },
        "upstream_runtime_executed": False,
        "source_revision_authenticated": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "owner_release_authorized": False,
        "auto_promotion": False,
        "network_requests": 0,
        "operating_database_writes": 0,
    }
    return {**core, "content_sha256": _hash(core)}


# UCIE-owned execution-boundary research. Separate from version V01/V02.
COMPILE_PROBE_SCHEMA = "UCIE_B4_COMPILE_ONLY_TRANSPORT_V01"
MAX_COMPILE_SOURCE_BYTES = 16384
MAX_COMPILE_RECEIPT_BYTES = 1024
COMPILE_PROBE_ARGS = ("-B", "-I", "-X", "utf8", "-")
COMPILE_PROBE_RESULTS = ("COMPILE_OK", "SOURCE_SYNTAX_REJECTED",
                         "TRANSPORT_OR_RECEIPT_UNVERIFIED")


def build_compile_probe_request(source: bytes) -> dict:
    """Build a compile-only probe for bounded UCIE-authored fixture bytes.

    This is not a shell executor or a customer-code intake API. The fixed
    ASCII program receives encoded data, never interpolated executable source.
    No path access, code evaluation, import of the compiled object or runtime
    compatibility claim. A caller must choose its separately authorized
    interpreter, timeout and background process policy.
    """
    from base64 import b64encode
    require_local_work("VIRTUAL_LIBRARY")
    if type(source) is not bytes or not 0 < len(source) <= MAX_COMPILE_SOURCE_BYTES:
        raise FalsificationError("bounded first-party fixture bytes required")
    digest = sha256(source).hexdigest()
    encoded = b64encode(source).decode("ascii")
    # Encoded data contains only base64 alphabet; source never becomes code.
    program = (
        "import base64, hashlib, json, sys\n"
        "raw = base64.b64decode('" + encoded + "', validate=True)\n"
        "digest = hashlib.sha256(raw).hexdigest()\n"
        "try:\n"
        "    compile(raw, '<ucie-owned-fixture>', 'exec', dont_inherit=True)\n"
        "except SyntaxError:\n"
        "    result, status = 'SOURCE_SYNTAX_REJECTED', 2\n"
        "else:\n"
        "    result, status = 'COMPILE_OK', 0\n"
        "print(json.dumps({'schema': '" + COMPILE_PROBE_SCHEMA
        + "', 'source_sha256': digest, 'result': result}, sort_keys=True))\n"
        "sys.exit(status)\n"
    )
    return {
        "schema": COMPILE_PROBE_SCHEMA, "source_sha256": digest,
        "source_bytes": len(source), "argv_suffix": list(COMPILE_PROBE_ARGS),
        "stdin_ascii": program,
        "stdin_sha256": sha256(program.encode("ascii")).hexdigest(),
        "shell": False, "timeout_seconds": 15, "compiled_code_execution": False,
        "customer_input_allowed": False, "external_execution_enabled": False,
        "export_allowed": False,
    }


def classify_compile_probe_receipt(source_sha256: str, returncode: object,
                                  stdout: object, stderr: object) -> str:
    """Check digest, exact receipt vocabulary and paired process exit.

    No claim that a matching unsigned receipt authenticates a process.
    Transport faults, missing output, unexpected errors and wrong source
    identity must not be reported as a syntax failure or a successful compile.
    """
    unknown = COMPILE_PROBE_RESULTS[2]
    if (type(source_sha256) is not str
            or re.fullmatch(r"[0-9a-f]{64}", source_sha256) is None
            or type(returncode) is not int or returncode not in (0, 2)
            or type(stdout) is not bytes or not 0 < len(stdout) <= MAX_COMPILE_RECEIPT_BYTES
            or type(stderr) is not bytes or stderr != b""):
        return unknown

    def unique(pairs):
        row = {}
        for key, value in pairs:
            if key in row:
                raise ValueError("duplicate receipt field")
            row[key] = value
        return row

    try:
        receipt = json.loads(stdout.decode("ascii"), object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        return unknown
    expected = COMPILE_PROBE_RESULTS[0 if returncode == 0 else 1]
    if receipt != {"schema": COMPILE_PROBE_SCHEMA,
                   "source_sha256": source_sha256, "result": expected}:
        return unknown
    return expected


def build_compile_transport_review_asset() -> dict:
    """Original reusable recipe from owner failure and official references.

    The owner observed the broken quote transport and subsequent windowless
    migration. Those are separate historical observations, not a proof of
    this new engine's execution or of all customer launchers.
    """
    require_local_work("VIRTUAL_LIBRARY")
    incident = {
        "case_id": "UCIE-P10-20261203-COMPILE-MODE",
        "origin": "OWNER_REPORTED_NATIVE_RECEIPTS",
        "failed_status": "UCIE_CANDIDATE_PYTHON_COMPILE_FAILED",
        "observed_error": "TypeError: compile mode received builtin instead of str",
        "source_files_changed_on_failure": 0,
        "subsequent_status": "P10_WINDOWLESS_NATURAL_TICK_VERIFIED",
        "native_no_console_self_test": True,
        "native_dispatch_observed": True,
        "customer_environment_verified": False,
        "independently_authenticated": False,
    }
    references = [
        {"url": "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing?view=powershell-5.1",
         "owner": "Microsoft", "scope": "Windows PowerShell 5.1 native argument parsing"},
        {"url": "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing?view=powershell-7.6",
         "owner": "Microsoft", "scope": "PowerShell 7.3+ changed native argument passing"},
        {"url": "https://docs.python.org/3.15/using/cmdline.html",
         "owner": "Python documentation", "scope": "stdin and isolated interpreter mode"},
        {"url": "https://docs.python.org/3.15/library/subprocess.html",
         "owner": "Python documentation", "scope": "argument list, timeout, CREATE_NO_WINDOW"},
    ]
    # URLs and version scopes are public reference pointers, not immutable
    # content pins. Do not imply that this asset has authenticated upstream bytes.
    lesson = (
        "PowerShell과 Python의 실행 경계에서는 소스 문자열과 인수를 분리한다. "
        "인용부호 손실은 검사할 Python 소스의 문법 오류와 다른 전송 오류다. "
        "고정 ASCII 표준입력 프로그램과 인코딩된 데이터, 소스 SHA 및 종료 코드로 "
        "검사 결과를 구분한다. compile 성공은 문법 검사에 한정되며 코드 실행이나 "
        "런타임 안전성을 보장하지 않는다. 백그라운드 실행은 별도로 창 미생성, "
        "시간 제한, 오류 기록을 확인해야 한다. PowerShell 5.1과 7.3 이후를 "
        "동일한 인수 전달 환경으로 가정하지 않는다."
    )
    core = {
        "schema": "UCIE_B4_COMPILE_TRANSPORT_REVIEW_ASSET_V01",
        "asset_id": "UCIE-B4-EXECUTION-BOUNDARY-COMPILE",
        "incident": incident, "incident_sha256": _hash(incident),
        "official_reference_pointers": references,
        "immutable_public_content_pins_verified": False,
        "skillbook": {"text": lesson, "text_sha256": sha256(lesson.encode("utf-8")).hexdigest()},
        "machine_engine": {
            "build_entrypoint": "build_compile_probe_request",
            "check_entrypoint": "classify_compile_probe_receipt",
            "argv_suffix": list(COMPILE_PROBE_ARGS),
            "input_limit_bytes": MAX_COMPILE_SOURCE_BYTES,
            "result_codes": list(COMPILE_PROBE_RESULTS),
            "test_module": "test_ucie_v2_b4_falsification_revision_batch_v01.py",
            "customer_input_allowed": False, "export_allowed": False,
        },
        "negative_lesson": "NO_SYNTAX_VERDICT_FROM_TRANSPORT_FAILURE",
        "native_tests_run_by_asset_builder": False,
        "integrated_revision_graph_member": False,
        "independent_qa_verified": False, "rights_approved": False,
        "customer_release_authorized": False, "automatic_promotion": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**core, "content_sha256": _hash(core)}


def build_status_capture_transfer_asset() -> dict:
    """Transfer execution-boundary reasoning to a second existing technique.

    Preserve the compile asset's original digest and the historical Git
    SkillBook. New inference is limited to a declared process-result tuple.
    Do not equate a Git result with the compile JSON source identity receipt.
    """
    from .skillbook_git_porcelain_product_v01 import build_skillbook
    from .skillbook_git_porcelain_recipe_v01 import STATUS_CAPTURE_ARGS, MAX_BYTES, MAX_ENTRIES
    require_local_work("VIRTUAL_LIBRARY")
    parent = build_compile_transport_review_asset()
    book = build_skillbook()
    if (parent["customer_release_authorized"] is not False
            or book["export_allowed"] is not False
            or book["proof_gates"]["independent_test_verified"] is not False):
        raise FalsificationError("transfer parent authority drift")
    text = (
        "공통 실행 경계 원리: 종료 코드, 결과 형식, 입력·요청 범위를 각각 확인한다. "
        "Python 컴파일 검사는 소스 SHA와 JSON 결과를 대조하고 Git은 고정 상태 명령의 "
        "NUL 종료 레코드를 제한된 예산 안에서 해석한다. Git 종료 코드 0은 변경 없음이 "
        "아니다. 출력 없음도 정상 종료와 완전한 수신 조건이 없으면 판단을 보류한다. "
        "Git 결과에는 컴파일 검사의 소스 SHA 증명 계약이 없으며, 호출자 제공 결과의 "
        "실제 저장소와 명령 출처를 독립 인증하지 않는다. 무시된 파일, 저장소 전체 "
        "보안 및 코드 안전성은 이 검사 범위 밖이다."
    )
    core = {
        "schema": "UCIE_B4_EXECUTION_BOUNDARY_TRANSFER_V01",
        "asset_id": "UCIE-B4-EXECUTION-BOUNDARY-GIT-STATUS",
        "hypothesis_id": "UCIE-HYPOTHESIS-CAPTURE-CONTRACT-TRANSFER-001",
        "parent_compile_asset_sha256": parent["content_sha256"],
        "parent_git_skillbook_id": book["skillbook_id"],
        "historical_git_document_sha256": book["source_evidence"]["source_document_sha256"],
        "historical_git_source_tag": book["source_evidence"]["source_tag"],
        "public_document_url": "https://git-scm.com/docs/git-status",
        "mechanism": "SEPARATE_EXIT_STATUS_FORMAT_AND_REQUEST_SCOPE",
        "transfer_limit": "NO_GIT_CAPTURE_OR_REPOSITORY_AUTHENTICATION",
        "skillbook": {"text": text, "text_sha256": sha256(text.encode("utf-8")).hexdigest()},
        "machine_engine": {
            "entrypoint": "ucie_miner.skillbook_git_porcelain_recipe_v01.classify_status_capture",
            "argv_suffix": list(STATUS_CAPTURE_ARGS),
            "max_bytes": MAX_BYTES, "max_entries": MAX_ENTRIES,
            "result_codes": ["STATUS_NO_CHANGES_REPORTED", "STATUS_CHANGES_REPORTED",
                             "STATUS_CAPTURE_UNVERIFIED", "STATUS_FORMAT_OR_BUDGET_REJECTED"],
            "test_module": "test_ucie_v2_b4_falsification_revision_batch_v01.py",
            "export_allowed": False,
        },
        "negative_lesson": "NO_CLEAN_VERDICT_FROM_EXIT_ZERO_OR_EMPTY_STDOUT_ALONE",
        "native_tests_run_by_asset_builder": False,
        "integrated_revision_graph_member": False,
        "source_document_reauthenticated": False,
        "independent_qa_verified": False, "rights_approved": False,
        "customer_release_authorized": False, "automatic_promotion": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**core, "content_sha256": _hash(core)}


def build_mcp_session_transfer_asset() -> dict:
    """Transfer the existing boundary principle, retaining all parent digests."""
    from . import mcp_prompt_regression_v01 as m
    from .ucie_v2_capsule_v01 import build_from_existing_ucie
    require_local_work("VIRTUAL_LIBRARY")
    compile_asset = build_compile_transport_review_asset()
    git_asset = build_status_capture_transfer_asset()
    capsule = build_from_existing_ucie()
    if (capsule.fixed_commit != m.UPSTREAM_MERGE_SHA
            or capsule.official_source_url != m.SOURCE_PR
            or capsule.customer_release != "NOT_AUTHORIZED"
            or any(a["customer_release_authorized"] is not False
                   for a in (compile_asset, git_asset))):
        raise FalsificationError("session transfer parent identity or authority drift")
    text = (
        "MCP에서는 개별 JSON 메시지의 해석뿐 아니라 요청과 응답의 ID 일치, "
        "결과와 오류의 구분, 같은 요청자의 세션 내 ID 재사용 금지를 검사한다. "
        "중복 JSON 키는 파싱 중 덮어쓰기로 근거가 사라질 수 있어 UCIE 제한 계약에서 "
        "거부한다. 올바른 오류 응답은 정상적인 오류 처리 증거일 뿐 업무 성공이 아니다. "
        "Python은 소스 SHA, Git은 명령 결과 형식, MCP는 요청 식별자와 선언된 세션 범위가 "
        "각각 핵심이다. 수집 완료 여부와 서버 신원은 이 입력만으로 인증할 수 없다. "
        "고정 prompts/get 시험 이외의 API와 알림, 여러 방향의 요청, 실제 SDK 동작은 "
        "검증 범위 밖이다."
    )
    core = {
        "schema": "UCIE_B4_EXECUTION_BOUNDARY_MCP_SESSION_TRANSFER_V01",
        "asset_id": "UCIE-B4-EXECUTION-BOUNDARY-MCP-SESSION",
        "parent_compile_asset_sha256": compile_asset["content_sha256"],
        "parent_git_asset_sha256": git_asset["content_sha256"],
        "parent_capsule_id": capsule.capsule_id,
        "historical_mcp_commit": capsule.fixed_commit,
        "official_reference_pointers": [
            "https://modelcontextprotocol.io/specification/2025-11-25/basic",
            m.SOURCE_SPEC, m.SOURCE_PR],
        "public_content_reauthenticated": False,
        "skillbook": {"text": text, "text_sha256": sha256(text.encode("utf-8")).hexdigest()},
        "machine_engine": {
            "entrypoint": "ucie_miner.mcp_prompt_regression_v01.assess_session_capture",
            "raw_entrypoint": "ucie_miner.mcp_prompt_regression_v01.assess_raw_transcript",
            "max_pairs": m.MAX_SESSION_PAIRS, "max_pair_bytes": m.MAX_TRANSCRIPT_BYTES,
            "result_codes": ["SESSION_FIXTURE_CONTRACT_MATCH", "SESSION_CONTROL_ONLY_REVIEW",
                             "SESSION_CONTRACT_VIOLATION", "SESSION_CAPTURE_UNVERIFIED"],
            "test_module": "test_ucie_mcp_prompt_regression_v01.py",
            "export_allowed": False},
        "negative_lesson": "INDIVIDUAL_VALID_PAIRS_DO_NOT_PROVE_SESSION_VALIDITY",
        "integrated_revision_graph_member": False,
        "sdk_executed": False, "independent_qa_verified": False, "rights_approved": False,
        "customer_release_authorized": False, "automatic_promotion": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**core, "content_sha256": _hash(core)}
