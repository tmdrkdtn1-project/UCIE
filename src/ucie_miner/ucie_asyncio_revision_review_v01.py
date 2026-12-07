"""Isolated UCIE revision review candidate. No production activation.

Fixed, first-party fixtures only. No caller source, live ledger, network,
upstream code execution or approval path. Existing historical receipt IDs
remain unchanged. The output is a draft library bundle, not an installed skill.
"""
from __future__ import annotations

from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys

SCHEMA = "UCIE_ASYNCIO_REVISION_REVIEW_DRAFT_V01"
BASE_MAIN = "55ef7ce538389207437492445905978c968a0ad0"
BASE_BLOB = "1897623dc90c05f22aee16fdcce50a0ff116cce1"
PRIOR_RECEIPT_SHA = "7d21e1443459acc32448522c8e0977b740a15160c666e226ceaaf4a79e81c5c9"
PINNED_MODULES = {
    "static_asyncio_resource": "a070e11d3bedfa44fe822e81370c5c7db3d6a2401aecee38dd58e0799b466d3b",
    "static_asyncio_resource_review_v03": "c4dec33d9e44a4ad2b53e2ac087ca1e67e148a000fc12f7c2c084896aa90ebec",
    "static_asyncio_resource_review_v04": "05e70cecd5339c02c261a69dc360d4edfd71920dd94730b8c4d6d9a53ab8837b",
    "ucie_asyncio_revision_fixtures_v01": "4f0109118d0d24604def25dc44e38316369595cdf5ae8279ac368f18b88f9cb3",
}
RULE = "PY_ASYNCIO_PROTOCOL_FACTORY_PRETRANSPORT_LEAK"
# Existing first-party tests only; not a user-configurable execution graph.
_BASE_TEST = "tests/test_ucie_static_asyncio_resource.py"
_COMPAT_TEST = "tests/test_ucie_asyncio_revision_compatibility_v01.py"
_REVIEW_TEST = "tests/test_ucie_asyncio_revision_review_v01.py"
_RETEST_TEST = "tests/test_ucie_asyncio_dependency_retest_v01.py"
_LEARNING_TEST = "tests/test_ucie_asyncio_revision_learning_v01.py"
_REAL_P11_TEST = "tests/test_ucie_asyncio_real_p11_reader_v01.py"
_DEPENDENCY_TESTS = {
    "static_asyncio_resource": (_BASE_TEST, _COMPAT_TEST, _REVIEW_TEST, _RETEST_TEST, _LEARNING_TEST, _REAL_P11_TEST),
    "static_asyncio_resource_review_v03": (_REVIEW_TEST, _RETEST_TEST, _LEARNING_TEST, _REAL_P11_TEST),
    "static_asyncio_resource_review_v04": (_COMPAT_TEST, _REVIEW_TEST, _RETEST_TEST, _LEARNING_TEST, _REAL_P11_TEST),
    "ucie_asyncio_revision_fixtures_v01": (_REVIEW_TEST, _RETEST_TEST, _LEARNING_TEST, _REAL_P11_TEST),
}
_RETEST_SCHEMA = "UCIE_ASYNCIO_DEPENDENCY_RETEST_PROPOSAL_V01"
CASE_COUNTS = {
    "asyncio_original_matrix": 12,
    "asyncio_ordered_handler_heldout": 21,
    "post_patch_challenge": 18,
    "reconstructed_prior_control": 6,
    "ownership_and_context_revision": 30,
}


class RevisionReviewError(ValueError):
    """Stop a draft when scope, source identity or trial contract drifts."""


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                             separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def _require(condition, message):
    if not condition:
        raise RevisionReviewError(message)


def preview_dependency_retest():
    """Inspect only the fixed dependency bytes, without importing detectors.

    This is a bounded source-drift proposal, not a runtime, test-file, upstream,
    or whole-product validation. Matching bytes do not validate old receipts
    for a new environment. Unavailable dependencies require review as well.
    No caller path, approval, receipt, or executable is accepted.
    """
    _require(set(PINNED_MODULES) == set(_DEPENDENCY_TESTS),
             "DEPENDENCY_MAP_HOLD")
    root = Path(__file__).absolute().parent
    changed, unavailable, matching = [], [], []
    for name, pin in sorted(PINNED_MODULES.items()):
        path = root / (name + ".py")
        try:
            if (any(p.is_symlink() or p.is_junction()
                    for p in (path, *path.parents)) or not path.is_file()):
                unavailable.append(name)
                continue
            with path.open("rb") as stream:
                raw = stream.read(128001)
            if not 1 <= len(raw) <= 128000:
                unavailable.append(name)
            elif sha256(raw).hexdigest() != pin:
                changed.append(name)
            else:
                matching.append(name)
        except OSError:
            unavailable.append(name)
    affected = sorted({test for name in changed + unavailable
                       for test in _DEPENDENCY_TESTS[name]})
    payload = dict(schema=_RETEST_SCHEMA,
        status=("DEPENDENCY_DRIFT_REVIEW_REQUIRED" if affected else
                "NO_LINKED_DEPENDENCY_BYTE_CHANGE"),
        baseline_source_pins=dict(PINNED_MODULES),
        changed_dependencies=changed, unavailable_dependencies=unavailable,
        matching_dependencies=matching, proposed_test_files=affected,
        bounded_dependency_byte_review_only=True,
        runtime_applicability_assessed=False, test_file_identity_assessed=False,
        historical_result_is_current_pass=False, global_coverage_verified=False,
        tests_executed=0, network_requests=0, operating_database_writes=0,
        automatic_scheduling=False, auto_promoted=False,
        production_adopted=False, owner_approval_required=True,
        independent_qa_verified=False, release_authorized=False,
        rights_approved=False, export_allowed=False)
    return {**payload, "content_sha256": digest(payload)}


def _modules():
    root = Path(__file__).resolve().parent
    for name, pin in PINNED_MODULES.items():
        path = root / (name + ".py")
        _require(path.is_file() and not path.is_symlink() and not path.is_junction()
                 and 1 <= path.stat().st_size <= 128000
                 and sha256(path.read_bytes()).hexdigest() == pin,
                 "PINNED_SOURCE_BYTES_HOLD")
    out = {}
    for name in PINNED_MODULES:
        module = import_module("." + name, package=__package__)
        _require(Path(module.__file__).resolve() == root / (name + ".py"),
                 "PINNED_MODULE_IDENTITY_HOLD")
        out[name] = module
    return out


def _classification(module, source, source_hash):
    r = module.inspect_asyncio_protocol_factory_source(source)
    _require(type(r) is dict and r.get("schema") == "UCIE_FIFTH_ASYNCIO_RESOURCE_CANDIDATE_V1"
             and r.get("source_sha256") == source_hash and r.get("rule_id") == RULE,
             "DETECTOR_CONTRACT_HOLD")
    _require(all(r.get(k) is False for k in (
        "source_executed", "auto_fix", "auto_promoted", "owner_signed",
        "released_python_version_fix_coverage_verified", "independent_human_qa"))
        and all(type(r.get(k)) is int and r[k] == 0 for k in ("source_files_read", "persistent_writes")),
        "DETECTOR_AUTHORITY_HOLD")
    findings = r.get("candidates")
    count = r.get("candidate_count")
    _require(type(findings) is list and type(count) is int and 0 <= count <= 20
             and len(findings) == count and all(type(x) is dict and x.get("rule_id") == RULE
             and x.get("runtime_bug_confirmed_for_input") is False for x in findings),
             "DETECTOR_FINDINGS_HOLD")
    _require(r.get("status") == ("STATIC_CANDIDATE_REVIEW_REQUIRED" if count else
              "NO_PATTERN_DETECTED_NOT_A_SAFETY_PASS"), "DETECTOR_STATUS_HOLD")
    return count


def build_review_bundle():
    """Run only the fixed comparison, returning a digest-bound draft.

    A passing result is not an independent QA or current Windows acceptance.
    Unknown context-manager semantics are reviewed, not asserted leaks.
    No caller-supplied result or approval is accepted by this API.
    """
    modules = _modules()
    fixtures = modules["ucie_asyncio_revision_fixtures_v01"].fixed_cases()
    _require(type(fixtures) is tuple and len(fixtures) == sum(CASE_COUNTS.values()), "COHORT_SIZE_HOLD")
    counts = {k: 0 for k in CASE_COUNTS}
    seen = set()
    rows = []
    versions = ("static_asyncio_resource", "static_asyncio_resource_review_v03", "static_asyncio_resource_review_v04")
    for group, name, source, expected in fixtures:
        _require(group in counts and type(name) is str and name not in seen
                 and type(source) is str and 0 < len(source.encode("utf-8")) <= 8192
                 and type(expected) is bool, "COHORT_IDENTITY_HOLD")
        seen.add(name)
        counts[group] += 1
        source_hash = sha256(source.encode("utf-8")).hexdigest()
        # One finding is expected in a positive fixture, not merely any number.
        got = [_classification(modules[key], source, source_hash) for key in versions]
        rows.append(dict(group=group, case_id=name, fixture_sha256=source_hash,
                         expected_count=int(expected), baseline_count=got[0],
                         v03_count=got[1], candidate_count=got[2]))
    _require(counts == CASE_COUNTS, "COHORT_GROUP_HOLD")
    # Avoid duplicate observation inflation, including renamed fixture texts.
    _require(len({x["fixture_sha256"] for x in rows}) == len(rows), "COHORT_DUPLICATE_HOLD")
    totals = {k: sum(r[k] == r["expected_count"] for r in rows)
              for k in ("baseline_count", "v03_count", "candidate_count")}
    regressions = sum(r["candidate_count"] != r["expected_count"] and
                      (r["baseline_count"] == r["expected_count"] or
                       r["v03_count"] == r["expected_count"]) for r in rows)
    cohort = [{k:r[k] for k in ("group", "case_id", "fixture_sha256", "expected_count")} for r in rows]
    runtime = dict(implementation=sys.implementation.name, version=sys.version.split()[0], platform=sys.platform)
    receipt = dict(schema=SCHEMA, base_main=BASE_MAIN, base_blob=BASE_BLOB,
                   source_pins=dict(PINNED_MODULES), prior_receipt_sha256=PRIOR_RECEIPT_SHA,
                   cohort_sha256=digest(cohort), runtime=runtime, rows=rows,
                   totals=totals, cases=len(rows), regressions=regressions,
                   reconstructed_prior_controls=6, newly_authored_cases=30,
                   independently_authenticated_history=False,
                   first_party_static_fixture_only=True, fixture_source_executed=False,
                   real_upstream_fix_verified=False, independent_qa=False,
                   production_adopted=False, auto_promoted=False, rights_approved=False,
                   release_authorized=False, operating_database_writes=0, network_requests=0)
    receipt_sha = digest(receipt)
    identity = digest(dict(source_pins=PINNED_MODULES, cohort_sha256=receipt["cohort_sha256"],
                           runtime=runtime, base_main=BASE_MAIN, schema=SCHEMA))
    matched = totals["candidate_count"] == len(rows) and regressions == 0
    chapter = (
        "# UCIE 기술 원리 검토: 자원 정리와 예외 전달 경계\n\n"
        "상태: 자체 합성 정적 시험, 검토용 초안. 배포 불가.\n\n"
        "예외 처리기가 있다는 사실과 실제 원래 자원이 닫힌다는 사실은 다르다. "
        "일치한 예외 처리기는 뒤쪽 처리기로 넘어가지 않으며, 예외 대상 이름이 기존 자원 이름을 가릴 수 있다. "
        "컨텍스트 관리자는 예외를 억제할 수 있으므로 외부 except만으로 정리가 보장된다고 단정하지 않는다.\n\n"
        "다만 with 자체가 누수를 의미하지는 않는다. 원래 자원의 이름이 유지되고 정리 finally가 적용되는 경우, "
        "이 한정된 패턴을 검토 대상으로 추가하지 않는다. 정상 경로에서 자원을 닫아도 되는지와 실제 객체의 close 성공은 별도 문제다. "
        "동적 이름 해석, 별칭과 임의 호출, 일반 제어흐름 및 실제 Python 설치 버전의 수정 여부는 확인하지 않는다.\n\n"
        "공개 연구 단서: python/cpython PR 156401 (기존 고정 개정 ba4a0790aa8438ccd847e86910f71c9823849d05). "
        "이번 시험에서 upstream 코드를 실행하거나 변경 근거를 독립 재인증하지 않았다.\n\n"
        f"시험: {len(rows)}개 조건, 기존 {totals['baseline_count']}, V03 {totals['v03_count']}, "
        f"V04 {totals['candidate_count']} 일치. 회귀 {regressions}개. "
        "51개 이전 생성기 조건, 6개 재구성 통제군, 30개 신규 개발 조건. 독립 검수 세트 아님.\n"
    )
    payload = dict(schema=SCHEMA, review_id=identity,
        status="FIRST_PARTY_REVISION_MATCH_NOT_ADOPTED" if matched else "REVISION_REGRESSION_HOLD",
        receipt=receipt, receipt_sha256=receipt_sha,
        chapter=dict(asset_kind="UCIE_ORIGINAL_HUMAN_SKILLBOOK_CHAPTER_DRAFT", text=chapter,
                     text_sha256=sha256(chapter.encode("utf-8")).hexdigest(), receipt_sha256=receipt_sha,
                     publication_status="REVIEW_ONLY_NOT_APPROVED"),
        machine=dict(asset_kind="UCIE_FIRST_PARTY_MACHINE_ENGINE_TEST_CONTRACT", rule_id=RULE,
                     candidate_module="ucie_miner.static_asyncio_resource_review_v04",
                     candidate_sha256=PINNED_MODULES["static_asyncio_resource_review_v04"],
                     cohort_sha256=receipt["cohort_sha256"], receipt_sha256=receipt_sha,
                     expected_fixtures=cohort, fixture_source_execution_allowed=False,
                     customer_data_input_allowed=False, runtime_execution_enabled=False,
                     rights_approved=False, independent_qa_verified=False, export_allowed=False),
        revision=dict(prior_receipt_sha256=PRIOR_RECEIPT_SHA,
                      historical_receipt_valid_for_new_candidate=False,
                      proposed_affected_only_tests=sorted(
                          {test for tests in _DEPENDENCY_TESTS.values() for test in tests}),
                      operating_history_mutated=False, retest_scheduled=False,
                      current_windows_validation=False, owner_approval_required=True),
        production_adopted=False, rights_approved=False, independent_qa_verified=False,
        automatic_training=False, auto_promoted=False, release_authorized=False,
        export_allowed=False, network_requests=0, operating_database_writes=0)
    return {**payload, "content_sha256": digest(payload)}
