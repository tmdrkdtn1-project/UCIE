"""UCIE B4 documented revision deltas -> bounded first-party trial & draft assets.

Review only. GitHub metadata/diff findings are observed public evidence,
not independently attested current version raw bytes or authorized code use.
Only old pinned UCIE-owned Python/Git recipes are executed, and only with
explicit opt-in against self-created disposable data.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread

from .b1_b4_skillbook_capsule_link_v01 import build_pinned_b1_capsules
from .b4_skillbook_draft_v01 import build_b4_skillbook
from .skillbook_git_porcelain_product_v01 import (
    DEMO_OBSERVED, demonstrate_in_memory_consumer,
)
from .skillbook_git_porcelain_recipe_v01 import (
    PorcelainSummaryError, summarize_porcelain_v1_z,
)
from .skillbook_product_v01 import build_skillbook as build_python_book
from .skillbook_git_porcelain_product_v01 import (
    build_skillbook as build_git_book,
)
from .skillbook_scandir_recipe_v01 import bounded_regular_file_names

SCHEMA = "UCIE_V2_B4_DOCUMENTED_DELTA_BOUNDED_TRIAL_V01"
PY = "doc:python/cpython"
GIT = "doc:git/git"
REVIEW_STATES = (
    "REVISION_DELTA_FIRST_PARTY_TRIAL_NOT_RUN_HOLD",
    "BOUNDED_FIRST_PARTY_TRIAL_PASS_UPSTREAM_UNVERIFIED_HOLD",
    "BOUNDED_FIRST_PARTY_TRIAL_REGRESSION_HOLD",
)
OBSERVED_DELTAS = {
    PY: {
        "old_tag": "v3.15.0",
        "new_tag": "v3.15.2",
        "old_blob": "74419ee7f3588f1baec83c85b05716e6388719e3",
        "new_blob": "bb7361d661576fa86aa2f0a968cdfe84da070846",
        "document_path": "Doc/library/os.rst",
        "claim_kind": "DOCUMENTED_NEW_CAUTION_NOT_NEW_RUNTIME_BEHAVIOR_PROOF",
        "review_topic": "SCANDIR_ITERATOR_SHARING_ACROSS_THREADS",
    },
    GIT: {
        "old_tag": "v2.51.0",
        "new_tag": "v2.56.1",
        "old_blob": "9a376886a5867a63d173d85162c57027f336f915",
        "new_blob": "9acca52bfb1abd7a123d822d3c67474543dbd835",
        "document_path": "Documentation/git-status.adoc",
        "claim_kind": "PORCELAIN_V1_Z_MARKUP_CHANGE_BEHAVIOR_UNVERIFIED",
        "review_topic": "PORCELAIN_V1_NUL_AND_RENAME_FIELD_ORDER",
    },
}
CHAPTERS = {
    PY: {
        "chapter_id": "UCIE_B4_SCANDIR_THREAD_SHARING_LIMIT_REVIEW_V01",
        "title": "반복자 수명 관리와 스레드 공유 경계",
        "original_ucie_guidance": (
            "한 함수에서 with os.scandir()로 열고 즉시 소비한 뒤 닫는다. "
            "반복자 자체를 스레드나 호출자에게 돌려주지 않는다."
        ),
        "applicability": (
            "Python 3.15.2의 문서에서 스레드 간 동일 scandir 반복자 공유 "
            "중 엔트리 분배가 미지정이며, 다른 스레드가 닫으면 일찍 종료될 수 "
            "있음을 추가 설명한다. 이전 버전에도 존재했는지 미확인이다."
        ),
        "counterexample": (
            "서로 다른 스레드가 동일 반복자를 공유해 동시에 읽는 코드를 "
            "이 단일 함수의 검사 결과만으로 안전하다고 일반화하면 안 된다."
        ),
    },
    GIT: {
        "chapter_id": "UCIE_B4_GIT_PORCELAIN_V1_Z_VERSION_REVIEW_V01",
        "title": "Git porcelain v1 -z 파싱 계약과 문서 표기",
        "original_ucie_guidance": (
            "허가받아 전달된 NUL 종료 bytes만 파싱하고, rename/copy에 "
            "두 번째 경로 필드를 요구하며, 경로 자체는 반환하지 않는다."
        ),
        "applicability": (
            "Git v2.56.1의 문서 blob이 변경되었고 Porcelain v1 설명에서 "
            "코드 표기 형식 차이를 관찰했다. 기존 파싱 계약 불변은 아직 "
            "독립적으로 확증되지 않았다."
        ),
        "counterexample": (
            "문서의 글꼴·백틱 표시 변경만 보고 특정 Git 버전의 전체 "
            "명령 동작이 같다고 승인하는 판단은 허용하지 않는다."
        ),
    },
}


class B4DocumentedTrialError(ValueError):
    """Unsupported review input, source drift or incomplete prior evidence."""


def _receipt(value: dict) -> str:
    return sha256(json.dumps(
        value, sort_keys=True, ensure_ascii=True,
        allow_nan=False, separators=(",", ":"),
    ).encode("ascii")).hexdigest()


def _linked_cases() -> tuple[dict, dict]:
    """Anchor actual original source, B1 capsules and original B4 draft."""
    books = {
        PY: build_python_book(),
        GIT: build_git_book(),
    }
    caps = build_pinned_b1_capsules()
    b4 = build_b4_skillbook()
    if (type(caps) is not tuple or len(caps) != 2
            or type(b4) is not dict
            or b4.get("released") is not False
            or b4.get("export_allowed") is not False
            or len(b4.get("source_provenance", [])) != 2):
        raise B4DocumentedTrialError("EXISTING_B1_B4_REVIEW_CONTRACT_DRIFT")
    provenance = {row["source_id"]: row for row in b4["source_provenance"]}
    capsule_map = {c["source_id"]: c for c in caps}
    if (set(books) != set(provenance) or set(books) != set(capsule_map)
            or len(capsule_map) != 2):
        raise B4DocumentedTrialError("SOURCE_CASE_BOUNDARY_DRIFT")
    cases = []
    for sid in (PY, GIT):
        book, cap = books[sid], capsule_map[sid]
        source, fixed, parent = (
            book["source_evidence"], OBSERVED_DELTAS[sid], provenance[sid],
        )
        if (book["skillbook_id"] != cap["case_id"]
                or cap["source_id"] != sid
                or cap["source_tag"] != fixed["old_tag"]
                or cap["source_document_sha256"] !=
                   source["source_document_sha256"]
                or source["publisher"] != sid[4:]
                or source["source_file"] != fixed["document_path"]
                or source["source_tag"] != fixed["old_tag"]
                or source["source_document_git_blob_sha1"] != fixed["old_blob"]
                or parent["tag"] != cap["source_tag"]
                or parent["sha256"] != cap["source_document_sha256"]
                or book["export_allowed"] is not False
                or cap["export_allowed"] is not False
                or cap["rights_approved"] is not False):
            raise B4DocumentedTrialError("PINNED_SOURCE_OR_CASE_DRIFT")
        cases.append({
            "source_id": sid,
            "case_id": cap["case_id"],
            "capsule_id": cap["capsule_id"],
            "baseline_capsule_sha256": cap["content_sha256"],
            "old_tag": fixed["old_tag"],
            "new_tag": fixed["new_tag"],
            "baseline_source_sha256": cap["source_document_sha256"],
            "old_source_git_blob_sha1": fixed["old_blob"],
            "new_source_git_blob_sha1_provider_observed": fixed["new_blob"],
            "new_source_full_sha256_independently_verified": False,
            "new_source_full_raw_bytes_revalidated": False,
            "source_diff_claim_kind": fixed["claim_kind"],
            "chapter_candidate": {
                **CHAPTERS[sid],
                "claim_type": "UCIE_AUTHORED_REVIEW_ONLY",
                "actual_source_change_accepted": False,
                "version_change_approved": False,
            },
        })
    return tuple(cases), b4


def _probe(probe_id: str, passed: bool) -> dict:
    return {
        "probe_id": probe_id,
        "status": "PASS" if passed else "FAIL",
        "fixture_kind": "UCIE_AUTHORED_SYNTHETIC_ONLY",
    }


def _python_trials() -> list[dict]:
    """Deterministic cross-thread explicit close, not a free-running race.

    Thread A consumes one real iterator entry then WAITS. Thread B (main)
    closes the shared iterator, then resumes A; A observes StopIteration.
    Any timeout, exception or changed first-party behavior is FAIL, never
    silently a PASS. No real user path can be supplied to this function.
    """
    try:
        with TemporaryDirectory(prefix="UCIE_B4_SCANDIR_THREAD_FIXTURE_") as folder:
            root = Path(folder)
            (root / "alpha.txt").write_bytes(b"UCIE_SYNTHETIC_ALPHA")
            (root / "zeta.txt").write_bytes(b"UCIE_SYNTHETIC_ZETA")
            (root / "nested").mkdir()
            allowed = bounded_regular_file_names(root, max_entries=3)
            one = _probe(
                "PY_SCOPED_RECIPE_SORTED_TUPLE_NO_LIVE_ITERATOR",
                type(allowed) is tuple
                and allowed == ("alpha.txt", "zeta.txt"),
            )
            read_once = Event()
            continue_after_close = Event()
            events: dict[str, bool] = {
                "first_entry_read": False,
                "stopped_after_explicit_other_thread_close": False,
                "worker_failed": False,
            }
            with os.scandir(root) as shared:
                def reader() -> None:
                    try:
                        item = next(shared)
                        events["first_entry_read"] = item is not None
                        read_once.set()
                        if not continue_after_close.wait(timeout=4):
                            events["worker_failed"] = True
                            return
                        try:
                            next(shared)
                        except StopIteration:
                            events["stopped_after_explicit_other_thread_close"] = True
                        else:
                            events["worker_failed"] = True
                    except Exception:
                        events["worker_failed"] = True
                        read_once.set()

                worker = Thread(
                    target=reader, name="UCIE_SYNTHETIC_SCANDIR_READER",
                    daemon=True,
                )
                worker.start()
                ready = read_once.wait(timeout=4)
                shared.close()
                continue_after_close.set()
                worker.join(timeout=4)
                finished = not worker.is_alive()
            two = _probe(
                "PY_CONTROLLED_CROSS_THREAD_CLOSE_ENDS_ITERATION",
                ready and finished and events["first_entry_read"] is True
                and events["stopped_after_explicit_other_thread_close"] is True
                and events["worker_failed"] is False,
            )
            three = _probe(
                "PY_FIRST_PARTY_BUDGET_REMAINS_BOUNDED",
                type(allowed) is tuple and len(allowed) <= 3,
            )
        return [one, two, three]
    except Exception:
        # Never expose host path, transient exception or thread details.
        return [_probe("PY_SYNTHETIC_TRIAL_EXECUTION_FAIL_CLOSED", False)]


def _git_trials() -> list[dict]:
    """Real UCIE in-memory parser; no Git binary or working-tree access."""
    try:
        baseline = demonstrate_in_memory_consumer()
        first = _probe(
            "GIT_OLD_FIRST_PARTY_CONSUMER_STILL_WITHIN_ITS_BOUNDARY",
            baseline.get("status") == DEMO_OBSERVED
            and baseline.get("demo_entries") == 4
            and baseline.get("budget_3_rejected") is True
            and baseline.get("real_ucie_recipe_executed") is True
            and baseline.get("real_repository_inspected") is False
            and baseline.get("git_subprocess_invoked") is False
            and baseline.get("export_allowed") is False,
        )
        # R/C -z ordering uses destination then source, not LF records.
        accepted = summarize_porcelain_v1_z(
            b"R  dest.txt\x00source.txt\x00", max_entries=1)
        second = _probe(
            "GIT_NUL_RENAME_TWO_FIELDS_VALID",
            accepted.get("total_entries") == 1
            and accepted.get("counts", {}).get("renamed") == 1
            and accepted.get("filenames_or_content_returned") is False,
        )
        rejected = False
        try:
            summarize_porcelain_v1_z(b"R  dest.txt\x00", max_entries=1)
        except PorcelainSummaryError:
            rejected = True
        third = _probe("GIT_NUL_RENAME_MISSING_SOURCE_REJECTED", rejected)
        return [first, second, third]
    except Exception:
        return [_probe("GIT_SYNTHETIC_TRIAL_EXECUTION_FAIL_CLOSED", False)]


def review_b4_documented_revision_deltas(*, run_synthetic: bool = False) -> dict:
    """Draft-only linked B4 machine/human chapter candidate with trial outcomes.

    Revisions were observed through approved public provider metadata, but
    neither full new raw bytes nor independent license/signature/native
    behavior verification is supplied through this API.
    """
    if type(run_synthetic) is not bool:
        raise B4DocumentedTrialError("EXPLICIT_BOOLEAN_OPT_IN_REQUIRED")
    cases, parent = _linked_cases()
    rows = []
    for case in cases:
        sid = case["source_id"]
        probes = (_python_trials() if sid == PY else _git_trials()) \
            if run_synthetic else []
        rows.append({
            **case,
            "synthetic_probes": probes,
            "synthetic_probe_count": len(probes),
            "synthetic_failures": sum(p["status"] != "PASS" for p in probes),
            "retest_scope": "OLD_PINNED_FIRST_PARTY_CODE_ONLY",
            "upstream_new_version_executed": False,
            "actual_git_binary_executed": False,
        })
    total = sum(r["synthetic_probe_count"] for r in rows)
    failures = sorted(
        p["probe_id"] for row in rows for p in row["synthetic_probes"]
        if p["status"] != "PASS")
    state = (REVIEW_STATES[0] if not run_synthetic else
             REVIEW_STATES[2] if failures else REVIEW_STATES[1])
    body = {
        "schema": SCHEMA, "status": state,
        "b4_parent_skillbook_id": parent["skillbook_id"],
        "b4_parent_skillbook_sha256": parent["content_sha256"],
        "scope": "TWO_APPROVED_PUBLIC_SOURCE_DELTA_B4_REVIEW_CANDIDATES",
        "cases": rows,
        "affected_case_ids": [r["case_id"] for r in rows],
        "synthetic_opt_in": run_synthetic,
        "synthetic_probe_count": total,
        "synthetic_passed_count": total-len(failures),
        "synthetic_failed_count": len(failures),
        "synthetic_failed_probe_ids": failures,
        "negative_result_visible_in_receipt": bool(failures),
        "shared_mechanism_hypothesis": {
            "candidate_id": "UCIE_B4_VERSIONED_INPUT_LIFETIME_BOUNDARIES_V01",
            "claim_type": "UCIE_AUTHORED_GENERALIZATION_HYPOTHESIS",
            "principle": (
                "Safely reusing metadata-oriented techniques requires both "
                "explicit input ownership/lifetime and bounded exposure."
            ),
            "valid_scope": (
                "UCIE bounded scoped scandir iterator and explicit in-memory "
                "Git status bytes only."
            ),
            "nontransferable_counterexample": (
                "A Git bytes parser has no live iterator and cannot be used "
                "to infer shared scandir iterator thread safety."
            ),
            "human_review_required": True,
            "original_b4_draft_unmodified": True,
        },
        "machine_contract": {
            "schema": "UCIE_B4_DOCUMENTED_REVISION_BOUNDARY_CONTRACT_V01",
            "new_source_execution_allowed": False,
            "approved_source_ids": [PY, GIT],
            "probe_execution_requires_explicit_opt_in": True,
            "python_boundary": "TEMPORARY_FILES_FORCED_THREAD_CLOSE_ONLY",
            "git_boundary": "UCIE_AUTHORED_BOUNDED_MEMORY_BYTES_ONLY",
            "cross_source_generalization_proven": False,
        },
        "actual_new_version_document_sha256_pinned": False,
        "official_source_origin_independently_attested": False,
        "new_version_native_tests_passed": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "human_approved": False,
        "customer_release_approved": False,
        "auto_promoted": False,
        "skillbook_files_modified": False,
        "persistent_journal_written": False,
        "source_code_executed_from_upstream": False,
        "customer_directory_scanned": False,
        "operating_database_writes": 0,
        "network_requests": 0,
        "other_project_access": False,
        "python_runtime_observed": f"{sys.version_info.major}.{sys.version_info.minor}",
    }
    return {**body, "receipt_sha256": _receipt(body)}
