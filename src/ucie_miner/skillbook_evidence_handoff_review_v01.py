"""Original UCIE access-context handoff review; no filesystem or ACL authority."""
from hashlib import sha256
import json
import re

SCHEMA = "UCIE_EVIDENCE_HANDOFF_REVIEW_V01"
TOPIC = "ACCESS_CONTEXT_EVIDENCE_HANDOFF_REVIEW"
MAX_BYTES = 2_000_000
HEX = re.compile(r"[a-f0-9]{64}\Z")
LABEL = re.compile(r"[A-Z][A-Z0-9_]{2,63}\Z")


class HandoffError(ValueError):
    pass


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                             separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def _hex(value):
    return type(value) is str and HEX.fullmatch(value) is not None


def make_plan(artifact_sha256, byte_count, revision_sha256, producer, consumer, challenge):
    """Bind an expected artifact to declared contexts and a caller-owned nonce."""
    if (not all(_hex(x) for x in (artifact_sha256, revision_sha256, challenge))
            or type(byte_count) is not int or not 0 <= byte_count <= MAX_BYTES
            or any(type(x) is not str or LABEL.fullmatch(x) is None for x in (producer, consumer))
            or producer == consumer):
        raise HandoffError("invalid bounded artifact or context plan")
    plan = {"schema": SCHEMA, "artifact_sha256": artifact_sha256,
            "byte_count": byte_count, "revision_sha256": revision_sha256,
            "producer": producer, "consumer": consumer, "challenge": challenge}
    return {**plan, "plan_sha256": digest(plan)}


def evaluate_handoff(plan, observations):
    """Evaluate declared read observations, not identity or access authorization.

    No path is opened, no permission is granted and no bytes are executed.
    A caller must separately establish actor identity and fresh observations.
    """
    keys = {"schema", "artifact_sha256", "byte_count", "revision_sha256",
            "producer", "consumer", "challenge", "plan_sha256"}
    if type(plan) is not dict or set(plan) != keys or plan != make_plan(
            plan["artifact_sha256"], plan["byte_count"], plan["revision_sha256"],
            plan["producer"], plan["consumer"], plan["challenge"]):
        raise HandoffError("plan identity mismatch")
    if type(observations) is not list or len(observations) > 8:
        raise HandoffError("bounded observation list required")
    roles = {plan["producer"]: set(), plan["consumer"]: set()}
    for row in observations:
        if (type(row) is not dict or set(row) != {"plan_sha256", "reader", "outcome", "sha256", "bytes"}
                or row["plan_sha256"] != plan["plan_sha256"]
                or type(row["reader"]) is not str or row["reader"] not in roles
                or type(row["outcome"]) is not str):
            raise HandoffError("unbound read observation")
        outcome = row["outcome"]
        if outcome == "READ":
            if not _hex(row["sha256"]) or type(row["bytes"]) is not int or not 0 <= row["bytes"] <= MAX_BYTES:
                raise HandoffError("invalid observed bytes")
        elif outcome not in ("ACCESS_DENIED", "ABSENT", "READ_ERROR") or row["sha256"] is not None or row["bytes"] is not None:
            raise HandoffError("invalid failed-read observation")
        roles[row["reader"]].add((outcome, row["sha256"], row["bytes"]))
    expected = ("READ", plan["artifact_sha256"], plan["byte_count"])
    if any(len(values) > 1 for values in roles.values()):
        status = "HOLD_CONFLICTING_OBSERVATIONS"
    elif any(values and values != {expected} for values in roles.values()):
        status = "HOLD_READ_OR_CONTENT_MISMATCH"
    elif not roles[plan["producer"]]:
        status = "HOLD_PRODUCER_NOT_OBSERVED"
    elif not roles[plan["consumer"]]:
        status = "HOLD_CONSUMER_NOT_OBSERVED"
    else:
        status = "REVIEW_ONLY_BOTH_READBACKS_MATCH"
    result = {"schema": SCHEMA, "status": status, "plan_sha256": plan["plan_sha256"],
              "producer_match": roles[plan["producer"]] == {expected},
              "consumer_match": roles[plan["consumer"]] == {expected},
              "unique_observation_count": sum(len(v) for v in roles.values()),
              "observations_sha256": digest({k: sorted(v) for k,v in roles.items()}),
              "identity_authenticated": False, "freshness_authenticated": False,
              "permission_policy_verified": False, "permission_changed": False,
              "safe_for_elevated_execution": False, "independent_qa_verified": False,
              "rights_approved": False, "export_allowed": False, "auto_promoted": False}
    return {**result, "review_sha256": digest(result)}


def source_metadata():
    """Observed public repository metadata and blob identities, not raw bytes."""
    return [
        {"source_id": "repo:python/cpython", "evidence_reference": "pr:118515:8ed546679524140d8282175411fd141fe7df070d",
         "version_scope": "3.15.0", "source_commit": "d220409a13b77de7a6c30abe16ea90db01528edc",
         "source_blobs": {"Modules/posixmodule.c": "0b42b059541d351423bb604586058363f7d0f35f",
                          "Lib/tempfile.py": "d14c187a275a5e1f6f6a9819fe3da16a94565847",
                          "Doc/library/os.rst": "74419ee7f3588f1baec83c85b05716e6388719e3"},
         "merged_at": "2024-05-02T18:43:54Z", "related_report": 157876},
        {"source_id": "repo:git/git", "evidence_reference": "commit:9a2fb147f2c61d0cab52c883e7e26f5b7948e3ed",
         "version_scope": "2.52.0", "source_commit": "9a2fb147f2c61d0cab52c883e7e26f5b7948e3ed",
         "source_blobs": {"Documentation/git-init.adoc": "bab99b9b477ba9b03d43a72e4c48f3e9b71b284c"}},
    ]


def build_editorial_record():
    rows = source_metadata()
    sources = [{"kind": "REUSABLE_SKILL", "source_id": r["source_id"],
                "evidence_reference": r["evidence_reference"], "evidence_sha256": digest(r),
                "purpose_code": TOPIC, "version_scope": r["version_scope"], "dependencies": []} for r in rows]
    ids = [r["source_id"] for r in rows]
    chapters = (
        ("MECHANISM", "CPython private temporary storage and Git explicit shared repository permissions address different access purposes. The UCIE proposal is to bind artifact integrity to observed readback by both the producer and intended consumer, rather than infer delivery from producer success."),
        ("SAFE_PRECONDITIONS", "Use an already authorized artifact and independently established execution contexts. Preserve private scratch isolation. Select a separate approved delivery destination and bind an exact revision, byte count, digest and fresh caller challenge. Do not use consumer-writable content as elevated executable input."),
        ("BOUNDED_APPLICATION", "Observe the exact bytes through each intended reader context, then evaluate the fixed observation contract. Hold missing, inaccessible, changed or conflicting observations. The pure evaluator does not read files, grant permissions or establish that a caller-reported context is authentic."),
        ("COUNTEREXAMPLES", "A producer can read an artifact whose consumer cannot traverse its parent directory. Matching bytes from the wrong context or an earlier challenge do not satisfy a new handoff. Git shared repository settings are not a Windows ACL recipe. Matching content does not establish physical file identity, write exclusion or safe elevated execution."),
        ("VERSION_AND_QA_LIMITATIONS", "CPython source pins refer to 3.15.0 and the earlier OWNER RIGHTS change; Git documentation is pinned to 2.52.0. The related open CPython report is not an accepted fix. Evidence digests cover selected metadata and Git blob identities, not raw upstream bytes. Linux permission trials do not authenticate Windows ACLs. Rights and independent QA remain pending."),
    )
    return {"topic": TOPIC, "draft_version": "0.1.0-draft", "sources": sources,
            "chapters": [{"chapter_id": k, "body": v, "source_ids": list(ids)} for k,v in chapters],
            "machine_contract": {"interface_name": "ACCESS_CONTEXT_READBACK_REVIEW",
                "input_contract": "One exact artifact plan and at most eight declared readback observations, with separate producer and consumer labels.",
                "output_contract": "A deterministic review decision and digest-bound producer and consumer match flags, never an access or release approval.",
                "failure_contract": "Reject malformed or foreign observations; hold absent, failed, mismatched or conflicting readbacks.",
                "limits": "Two megabytes per declared artifact, eight observations. No OS identity attestation, freshness proof, access policy verification, path reader, ACL mutation or execution."},
            "previous_revision": None, "revision_note": "Original access-context handoff review based on UCIE observed evidence-access failure and two pinned public technologies."}


def build_review_handoff():
    from .skillbook_editorial_production_v01 import build_review_handoff as compile_handoff
    return compile_handoff(build_editorial_record())


def build_scoped_handoff_hypothesis():
    from .ucie_v2_b4_typed_mechanism_annotation_v01 import ORIGIN, compare_scoped_draft_annotations
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence
    book = build_editorial_record()
    queue = triage_w02_evidence(book["sources"])["review_queue"]
    annotations = [{"library_item_id": r["library_item_id"], "evidence_sha256": r["evidence_sha256"],
                    "mechanisms": ["CALLER_BOUNDED_SCOPE"],
                    "preconditions": ["EXACT_VERSION_REQUIRED", "CALLER_SCOPE_EXPLICIT", "INPUT_SCHEMA_EXPLICIT", "POSITIVE_NEGATIVE_CONTROL_REQUIRED"],
                    "counterexamples": ["HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY"],
                    "origin": ORIGIN, "status": "REVIEW_ONLY_UNVERIFIED"} for r in queue]
    result = compare_scoped_draft_annotations(book["sources"], annotations)
    if len(result["test_proposals"]) != 1 or len(result["test_proposals"][0]["supporting_scopes"]) != 2:
        raise HandoffError("scoped research parents incomplete")
    payload = {"schema": SCHEMA, "editorial_sha256": digest(book), "scope_review": result,
               "transfer_target": "AUTHORIZED_ARTIFACT_CONSUMER_READBACK", "source_digest_kind": "METADATA_AND_GIT_BLOB_IDENTITIES_NOT_RAW_BYTES",
               "test_contract": book["machine_contract"], "identity_authenticated": False,
               "actual_target_qa_verified": False, "rights_approved": False, "export_allowed": False}
    return {**payload, "review_sha256": digest(payload)}
