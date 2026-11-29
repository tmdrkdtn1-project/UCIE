"""UCIE B4 bounded full-source byte proof and scoped documentation delta.

Four full public source-file payloads were observed from approved official
repositories at immutable commits on 2026-11-29. The reported Git blob SHA-1
was independently recomputed from received bytes. Caller input is UNTRUSTED.
No independent provider signature, new-version native QA, rights or release.
Offline; no raw source execution, stores, publishing, or other projects.
"""
from __future__ import annotations

from hashlib import sha1, sha256
import json
import re

from .b4_documented_revision_boundary_trial_v01 import (
    GIT, PY, OBSERVED_DELTAS, _linked_cases,
)
from .skillbook_pinned_source_review_v01 import MAX_SOURCE_BYTES

SCHEMA = "UCIE_V2_B4_FULL_SOURCE_BYTES_SCOPED_DIFF_REVIEW_V01"
PINNED_MATERIAL = {
    PY: {
        "repository": "python/cpython",
        "path": "Doc/library/os.rst",
        "old": {
            "tag": "v3.15.0",
            "commit": "d220409a13b77de7a6c30abe16ea90db01528edc",
            "byte_count": 221596,
            "sha256": "9d78f43c4d521c1adfe339731628feadc834728ff09112c29e63ebc09406c45a",
            "git_blob_sha1": "74419ee7f3588f1baec83c85b05716e6388719e3",
        },
        "new": {
            "tag": "v3.15.2",
            "commit": "5e58eaad7c58df58dfa8ea549c87996e01dd1077",
            "byte_count": 221863,
            "sha256": "559d2148fcef306996670c2dc2af8b3e5d569f96f472901a81bb50da35ab4075",
            "git_blob_sha1": "bb7361d661576fa86aa2f0a968cdfe84da070846",
        },
    },
    GIT: {
        "repository": "git/git",
        "path": "Documentation/git-status.adoc",
        "old": {
            "tag": "v2.51.0",
            "commit": "c44beea485f0f2feaf460e2ac87fdd5608d63cf0",
            "byte_count": 20380,
            "sha256": "1cdd1c7339dfc64093687b6e072d59feee584b8639c0203ece0a1150ce23d325",
            "git_blob_sha1": "9a376886a5867a63d173d85162c57027f336f915",
        },
        "new": {
            "tag": "v2.56.1",
            "commit": "03b41523c576f26ad34085378717a0c1b287470f",
            "byte_count": 20045,
            "sha256": "3d4ef22e3c74d417c7ba2fce01f6b1905ee8946a88e8e8610700ab09e9d9aa7f",
            "git_blob_sha1": "9acca52bfb1abd7a123d822d3c67474543dbd835",
        },
    },
}
HEX40 = re.compile(r"[a-f0-9]{40}\Z")
HEX64 = re.compile(r"[a-f0-9]{64}\Z")


class FullSourceDeltaError(ValueError):
    """Invalid source bytes, unapproved publisher, or case pin drift."""


def _canon(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _git_blob(raw: bytes) -> str:
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\x00" +
                raw).hexdigest()


def _verify_material(raw: bytes, pin: dict) -> str:
    if (type(raw) is not bytes or not 1 <= len(raw) <= MAX_SOURCE_BYTES
            or type(pin) is not dict
            or len(raw) != pin["byte_count"]
            or sha256(raw).hexdigest() != pin["sha256"]
            or _git_blob(raw) != pin["git_blob_sha1"]):
        raise FullSourceDeltaError("SOURCE_BYTES_DO_NOT_MATCH_EXACT_PIN")
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise FullSourceDeltaError("SOURCE_NOT_VALID_UTF8") from exc


def _section(text: str, beginning: str, ending: str) -> str:
    if text.count(beginning) != 1:
        raise FullSourceDeltaError("EXPECTED_UNIQUE_DOCUMENT_SECTION")
    start = text.index(beginning)
    stop = text.find(ending, start + len(beginning))
    if stop <= start or stop - start > 24_000:
        raise FullSourceDeltaError("UNBOUNDED_OR_MISSING_DOCUMENT_SECTION")
    return text[start:stop]


def _python_scandir_delta(old: str, new: str) -> tuple[str, dict]:
    a = _section(old, ".. function:: scandir(", ".. class:: DirEntry")
    b = _section(new, ".. function:: scandir(", ".. class:: DirEntry")
    old_lines, new_lines = a.splitlines(keepends=True), b.splitlines(
        keepends=True)
    prefix = 0
    while (prefix < len(old_lines) and prefix < len(new_lines)
           and old_lines[prefix] == new_lines[prefix]):
        prefix += 1
    suffix = 0
    while (suffix < len(old_lines)-prefix and suffix < len(new_lines)-prefix
           and old_lines[-suffix-1] == new_lines[-suffix-1]):
        suffix += 1
    removed = old_lines[prefix:len(old_lines)-suffix]
    added = new_lines[prefix:len(new_lines)-suffix]
    text = "".join(added).lower()
    required = (
        "sharing a :func:" + chr(96) + "scandir" + chr(96) +
        " iterator between threads",
        "race conditions",
        "which entries each thread receives is unspecified",
        "closing the iterator",
        "while another thread is iterating ends that iteration early",
    )
    verified = (not removed and len(added) == 5
                and all(needle in text for needle in required))
    return (
        "SCANDIR_THREAD_SHARING_CAUTION_INSERTION_SCOPED_ONLY"
        if verified else "SCANDIR_SCOPE_CHANGE_UNCLASSIFIED_HOLD",
        {
            "old_section_sha256": sha256(a.encode()).hexdigest(),
            "new_section_sha256": sha256(b.encode()).hexdigest(),
            "scoped_added_lines": 5 if verified else None,
            "scoped_removed_lines": 0 if verified else None,
            "newly_documented_not_proven_new_runtime_behavior": True,
        },
    )


def _git_markup_only(text: str) -> str:
    # Fixed-format text comparison, NOT proof of Git executable behavior.
    return (text.replace(r"\->", "->").replace(chr(96), "")
            .replace("_NUL_", "NUL").replace("'->'", "->")
            .replace("'from -> to'", "from -> to")
            .replace("'to from'", "to from"))


def _git_porcelain_delta(old: str, new: str) -> tuple[str, dict]:
    a = _section(old, "Porcelain Format Version 1\n",
                 "Porcelain Format Version 2\n")
    b = _section(new, "Porcelain Format Version 1\n",
                 "Porcelain Format Version 2\n")
    normalized_equal = a != b and _git_markup_only(a) == _git_markup_only(b)
    return (
        "PORCELAIN_V1_SCOPED_MARKUP_NORMALIZED_EQUAL_ONLY"
        if normalized_equal else "PORCELAIN_V1_SCOPE_CHANGE_UNCLASSIFIED_HOLD",
        {
            "old_section_sha256": sha256(a.encode()).hexdigest(),
            "new_section_sha256": sha256(b.encode()).hexdigest(),
            "scoped_normalization_equal": normalized_equal,
            "full_git_executable_behavior_equivalent": False,
        },
    )


def review_full_source_revision(
    source_id: str, old_raw: bytes, new_raw: bytes,
) -> dict:
    """Verify two full file payloads by exact pins; never return source text."""
    if type(source_id) is not str or source_id not in PINNED_MATERIAL:
        raise FullSourceDeltaError("UNAPPROVED_SOURCE_ID")
    pins = PINNED_MATERIAL[source_id]
    if (pins["repository"] != source_id.removeprefix("doc:")
            or pins["path"] != OBSERVED_DELTAS[source_id]["document_path"]):
        raise FullSourceDeltaError("SOURCE_ID_PATH_DRIFT")
    cases, b4 = _linked_cases()
    matches = [r for r in cases if r["source_id"] == source_id]
    if len(matches) != 1 or b4.get("export_allowed") is not False:
        raise FullSourceDeltaError("B1_B4_PARENT_DRIFT")
    case = matches[0]
    obs = OBSERVED_DELTAS[source_id]
    if (case["old_tag"] != pins["old"]["tag"]
            or case["new_tag"] != pins["new"]["tag"]
            or case["baseline_source_sha256"] != pins["old"]["sha256"]
            or case["old_source_git_blob_sha1"] != pins["old"]["git_blob_sha1"]
            or case["new_source_git_blob_sha1_provider_observed"] !=
                pins["new"]["git_blob_sha1"]
            or obs["old_blob"] != pins["old"]["git_blob_sha1"]
            or obs["new_blob"] != pins["new"]["git_blob_sha1"]
            or not all(type(p["byte_count"]) is int
                       and 0 < p["byte_count"] <= MAX_SOURCE_BYTES
                       and HEX64.fullmatch(p["sha256"]) is not None
                       and HEX40.fullmatch(p["git_blob_sha1"]) is not None
                       and HEX40.fullmatch(p["commit"]) is not None
                       for p in (pins["old"], pins["new"]))):
        raise FullSourceDeltaError("EXACT_CASE_OR_SOURCE_PIN_DRIFT")

    chapter = case.get("chapter_candidate")
    if (type(chapter) is not dict
            or chapter.get("claim_type") != "UCIE_AUTHORED_REVIEW_ONLY"
            or chapter.get("actual_source_change_accepted") is not False
            or chapter.get("version_change_approved") is not False
            or type(chapter.get("chapter_id")) is not str
            or not chapter["chapter_id"].startswith("UCIE_B4_")):
        raise FullSourceDeltaError("B4_CHAPTER_CANDIDATE_CONTRACT_DRIFT")

    old = _verify_material(old_raw, pins["old"])
    new = _verify_material(new_raw, pins["new"])
    scope, scope_info = (
        _python_scandir_delta(old, new) if source_id == PY
        else _git_porcelain_delta(old, new))
    state = ("FULL_SOURCE_BYTES_PIN_MATCHED_SCOPED_REVIEW_ONLY_HOLD"
             if "UNCLASSIFIED" not in scope else
             "FULL_SOURCE_BYTES_PIN_MATCHED_SCOPE_UNCLASSIFIED_HOLD")
    body = {
        "schema": SCHEMA, "status": state, "source_id": source_id,
        "repository": pins["repository"], "path": pins["path"],
        "case_id": case["case_id"], "capsule_id": case["capsule_id"],
        "baseline_capsule_sha256": case["baseline_capsule_sha256"],
        "b4_parent_skillbook_id": b4["skillbook_id"],
        "b4_parent_skillbook_sha256": b4["content_sha256"],
        "b4_chapter_review_candidate_id": chapter["chapter_id"],
        "b4_chapter_review_original_guidance": chapter["original_ucie_guidance"],
        "b4_chapter_review_applicability": chapter["applicability"],
        "b4_chapter_review_counterexample": chapter["counterexample"],
        "old_tag": pins["old"]["tag"], "new_tag": pins["new"]["tag"],
        "old_commit": pins["old"]["commit"], "new_commit": pins["new"]["commit"],
        "old_full_sha256": pins["old"]["sha256"],
        "new_full_sha256": pins["new"]["sha256"],
        "old_git_blob_sha1": pins["old"]["git_blob_sha1"],
        "new_git_blob_sha1": pins["new"]["git_blob_sha1"],
        "old_bytes_verified": pins["old"]["byte_count"],
        "new_bytes_verified": pins["new"]["byte_count"],
        "document_scope_change_classification": scope,
        "document_scope_details": scope_info,
        "both_full_source_file_digests_recalculated": True,
        "old_and_new_raw_source_blobs_exactly_matched": True,
        "source_provider_api_origin_independently_attested": False,
        "annotated_tag_signature_independently_verified": False,
        "native_new_version_runtime_tested": False,
        "independent_qa_verified": False, "rights_approved": False,
        "human_approved": False, "skillbook_changed": False,
        "export_allowed": False, "customer_release_approved": False,
        "source_bytes_executed": False, "network_requests": 0,
        "operating_database_writes": 0,
        "persistent_journal_written": False, "other_project_access": False,
    }
    return {**body, "receipt_sha256": sha256(_canon(body)).hexdigest()}
