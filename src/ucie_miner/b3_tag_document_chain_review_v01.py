"""UCIE B3 source tag->commit->tree->document chain reconciler (offline).

Consumes *normalized, caller-supplied* public GitHub API metadata and bounded
tagged source-file bytes. Consistency with an approved public source and
previous UCIE pinned material is useful evidence, NOT independent provider
authentication, tag signing, new-version correctness or release authority.
No network, Git process, code execution, persistent storage or promotion.
"""
from __future__ import annotations

from hashlib import sha1, sha256
import json
import re

from .b3_b4_b5_impact_chain_v01 import plan_pinned_impact_chain
from .skillbook_pinned_source_review_v01 import (
    MAX_SOURCE_BYTES, SourceReviewError, _pinned_book,
)

SCHEMA = "UCIE_V2_GITHUB_TAG_DOCUMENT_CHAIN_RECONCILIATION_V01"
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
VERSION = re.compile(r"v[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\Z")
# Verified by reading the two *approved repositories* and the exact old
# tag/commit/document path via GitHub public API on 2026-11-29. Immutable
# baseline snapshot metadata only. Never automatically add a new publisher.
BASELINE_ANCHORS = {
    "doc:python/cpython": {
        "tag_object_sha1": "7212e49729737c864e3f17b69ed83c8443c75acf",
        "commit_sha1": "d220409a13b77de7a6c30abe16ea90db01528edc",
        "tree_sha1": "9877a96876c985862e38d100d139e414dc447122",
    },
    "doc:git/git": {
        "tag_object_sha1": "6d075e4a2aa4cfa87c49a5a3b9584eae49f49b05",
        "commit_sha1": "c44beea485f0f2feaf460e2ac87fdd5608d63cf0",
        "tree_sha1": "e9e5d10eabf9594442ebce05f25c7580234f2cf6",
    },
}


# Intermediate provider-reported nonrecursive tree entries at the *old*
# pinned commit (Python Doc/library; Git Documentation). They prevent a
# mutable document-path claim from silently replacing old subtrees.
BASELINE_SUBTREES = {
    "doc:python/cpython": (
        "6f52e8d54dba7ab92757fd27640d8b48802b3e47",
        "f274d0ea14ada4d37b7a9c3082704e5c6f5aa198",
    ),
    "doc:git/git": ("3e2ac4a6d62226460ff61a5ab97730302f1c4d45",),
}


class TagChainError(ValueError):
    """Untrusted official-source metadata or a broken relationship."""


def _sha40(value):
    return type(value) is str and HEX40.fullmatch(value) is not None


def _strict(record: dict, fields: tuple[str, ...], label: str) -> None:
    if type(record) is not dict or set(record) != set(fields):
        raise TagChainError("INVALID_" + label + "_SCHEMA")


def _canonical(item: dict) -> bytes:
    return json.dumps(
        item, sort_keys=True, ensure_ascii=True, allow_nan=False,
        separators=(",", ":")).encode("ascii")


def reconcile_tagged_source_chain(
    source_id: str, snapshot: dict, document_raw: bytes,
) -> dict:
    """Check actual same-material Git blob digest and linked tag metadata.

    Snapshot is an explicit normalized structure, not a trusted network
    receipt. Its source repo/tag/document must match one approved pinned
    first-party book. The input bytes are never imported or executed.
    """
    if type(source_id) is not str or source_id not in BASELINE_ANCHORS:
        raise TagChainError("UNAPPROVED_SOURCE_ID")
    if (type(document_raw) is not bytes
            or not 1 <= len(document_raw) <= MAX_SOURCE_BYTES):
        raise TagChainError("INVALID_OR_OVERSIZE_SOURCE_DOCUMENT_BYTES")
    try:
        book = _pinned_book(source_id)
    except SourceReviewError as exc:
        raise TagChainError("PINNED_UCIE_SOURCE_ID_DRIFT") from exc
    src = book["source_evidence"]
    if src.get("publisher") != source_id.removeprefix("doc:"):
        raise TagChainError("SOURCE_PUBLISHER_PIN_DRIFT")
    anchor = BASELINE_ANCHORS[source_id]
    _strict(snapshot, ("repository", "tag", "tag_ref",
                       "annotated_tag", "commit", "tree_path", "document"),
            "SOURCE_CHAIN")
    _strict(snapshot["tag_ref"], ("ref", "object_type", "object_sha1"),
            "TAG_REF")
    _strict(snapshot["annotated_tag"],
            ("sha1", "tag", "target_type", "target_sha1",
             "verification_verified", "verification_reason"), "TAG_OBJECT")
    _strict(snapshot["commit"], ("sha1", "tree_sha1"), "COMMIT")
    _strict(snapshot["document"], ("path", "blob_sha1"), "DOCUMENT")
    tag = snapshot["tag"]
    tag_ref = snapshot["tag_ref"]
    annotated = snapshot["annotated_tag"]
    commit = snapshot["commit"]
    document = snapshot["document"]
    if (type(tag) is not str or VERSION.fullmatch(tag) is None
            or snapshot["repository"] != src["publisher"]
            or tag_ref["ref"] != "refs/tags/" + tag
            or tag_ref["object_type"] != "tag"
            or annotated["tag"] != tag
            or annotated["target_type"] != "commit"
            or document["path"] != src["source_file"]
            or not all(_sha40(value) for value in (
                tag_ref["object_sha1"], annotated["sha1"],
                annotated["target_sha1"], commit["sha1"],
                commit["tree_sha1"], document["blob_sha1"]))
            or tag_ref["object_sha1"] != annotated["sha1"]
            or annotated["target_sha1"] != commit["sha1"]
            or type(annotated["verification_verified"]) is not bool
            or type(annotated["verification_reason"]) is not str
            or not 1 <= len(annotated["verification_reason"]) <= 48
            or not annotated["verification_reason"].isascii()
            or not re.fullmatch(r"[a-z_]{1,48}",
                                annotated["verification_reason"])
            or (annotated["verification_verified"] is True) !=
               (annotated["verification_reason"] == "valid")):
        raise TagChainError("UNTRUSTED_TAG_COMMIT_OR_SOURCE_CHAIN")
    # Check each path component against a provider-reported nonrecursive
    # Git tree object. This is structural consistency of UNTRUSTED metadata;
    # no raw tree objects or independent provider signatures are verified.
    parts = src["source_file"].split("/")
    steps = snapshot["tree_path"]
    if (type(steps) is not list or len(steps) != len(parts)
            or not 2 <= len(steps) <= 5):
        raise TagChainError("MISSING_OR_EXTRA_TREE_PATH_PROOF")
    current_tree = commit["tree_sha1"]
    intermediate = []
    for index, (name, step) in enumerate(zip(parts, steps)):
        _strict(step, ("tree_sha1", "name", "entry_type",
                       "entry_sha1", "mode"), "TREE_PATH_STEP")
        last = index == len(parts) - 1
        required_type = "blob" if last else "tree"
        required_mode = "100644" if last else "040000"
        if (step["tree_sha1"] != current_tree
                or step["name"] != name
                or step["entry_type"] != required_type
                or step["mode"] != required_mode
                or not _sha40(step["entry_sha1"])):
            raise TagChainError("DISCONNECTED_GIT_TREE_DOCUMENT_PATH")
        current_tree = step["entry_sha1"]
        if not last:
            intermediate.append(current_tree)
    if current_tree != document["blob_sha1"]:
        raise TagChainError("TREE_FINAL_ENTRY_DOES_NOT_MATCH_DOCUMENT")
    raw_sha256 = sha256(document_raw).hexdigest()
    raw_git_blob = sha1(
        b"blob " + str(len(document_raw)).encode("ascii") +
        b"\x00" + document_raw
    ).hexdigest()
    if raw_git_blob != document["blob_sha1"]:
        raise TagChainError("DOCUMENT_BYTES_DO_NOT_MATCH_PROVIDER_BLOB")
    # An attached provider snapshot can be fabricated by a caller. We can
    # still reject contradictory chains and preserve immutable old pins.
    baseline_tag = tag == src["source_tag"]
    pin_match = (
        all((
            annotated["sha1"] == anchor["tag_object_sha1"],
            commit["sha1"] == anchor["commit_sha1"],
            commit["tree_sha1"] == anchor["tree_sha1"],
            raw_git_blob == src["source_document_git_blob_sha1"],
            raw_sha256 == src["source_document_sha256"],
            tuple(intermediate) == BASELINE_SUBTREES[source_id],
        ))
    )
    if not baseline_tag and annotated["sha1"] == anchor["tag_object_sha1"]:
        # An annotated tag object embeds its name. A claimed different tag
        # cannot reuse the exact immutable annotated tag object unchanged.
        raise TagChainError("NEW_TAG_REUSED_OLD_ANNOTATED_OBJECT")
    if baseline_tag:
        state = ("EXACT_OLD_TAG_CHAIN_AND_SOURCE_BYTES_MATCH_UNATTESTED"
                 if pin_match else "EXISTING_TAG_PIN_CONFLICT_HOLD")
    else:
        state = "NEW_TAG_CHAIN_COHERENT_BUT_SOURCE_NOT_ATTESTED_HOLD"
    changes = []
    affected_case_ids = []
    impact_receipt = None
    if not baseline_tag:
        changes = [{
            "source_id": source_id,
            "expected_sha256": src["source_document_sha256"],
            "observed_sha256": raw_sha256,
            "observed_tag": tag,
            "independently_verified": False,
        }]
        plan = plan_pinned_impact_chain(changes)
        if (plan["revision_claims_authenticated"] is not False
                or plan["affected_case_ids"] != [book["skillbook_id"]]
                or plan["retests_executed"] != 0
                or plan["customer_release_approved"] is not False):
            raise TagChainError("B3_B5_PLAN_OR_VERSION_CONTRADICTION")
        affected_case_ids = plan["affected_case_ids"]
        impact_receipt = plan["receipt_sha256"]
    body = {
        "schema": SCHEMA, "status": state,
        "source_id": source_id, "skillbook_id": book["skillbook_id"],
        "approved_repository": src["publisher"],
        "source_file": src["source_file"],
        "baseline_tag": src["source_tag"], "candidate_tag": tag,
        "tag_object_sha1": annotated["sha1"],
        "commit_sha1": commit["sha1"],
        "tree_sha1": commit["tree_sha1"],
        "source_git_blob_sha1": raw_git_blob,
        "source_raw_sha256": raw_sha256,
        "source_byte_count": len(document_raw),
        "tree_path_segments_checked": len(steps),
        "tree_path_provider_metadata_internally_consistent": True,
        "raw_git_tree_object_bytes_independently_verified": False,
        "old_baseline_pins_match": baseline_tag and pin_match,
        "provider_signature_check_reported_valid":
            annotated["verification_verified"],
        "provider_signature_check_reason":
            annotated["verification_reason"],
        "provider_payload_from_caller_unattested": True,
        "official_source_origin_independently_authenticated": False,
        "tag_signature_independently_verified": False,
        "upstream_new_version_tested": False,
        "affected_case_ids": affected_case_ids,
        "b3_b5_impact_receipt_sha256": impact_receipt,
        "first_party_retests_executed": 0,
        "source_bytes_executed": False,
        "revalidation_required": state !=
            "EXACT_OLD_TAG_CHAIN_AND_SOURCE_BYTES_MATCH_UNATTESTED",
        "rights_approved": False, "independent_qa_verified": False,
        "owner_approved": False, "customer_release_approved": False,
        "auto_promoted": False, "operating_database_writes": 0,
        "network_requests": 0, "other_project_access": False,
    }
    return {**body, "receipt_sha256": sha256(_canonical(body)).hexdigest()}
