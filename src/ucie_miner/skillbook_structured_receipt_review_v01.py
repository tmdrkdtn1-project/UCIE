"""First-party editorial input for the existing W01/W02 SkillBook compiler.

Evidence digests cover selected public merged-PR metadata, not source bytes.
This draft does not grant new fetch routes, independent QA or export rights.
"""
from hashlib import sha256
import json

TOPIC = "STRUCTURED_PROCESS_RECEIPT_REVIEW"
VERSION = "0.1.0-draft"
PURPOSE = "MACHINE_RECEIPT_TRANSPORT_REVIEW"


def source_metadata():
    return [
        {"source_id": "repo:python/cpython", "pr": 133712,
         "merge_sha": "c89a66feb12110e68e63a6293e3ed9c9fd180412",
         "merged_at": "2025-07-15T09:45:41Z",
         "title": "GH-133711: Enable UTF-8 mode by default (PEP 686)",
         "version_scope": "3.15.0"},
        {"source_id": "repo:PowerShell/PowerShell", "pr": 17857,
         "merge_sha": "2424ad83aa4d44fe9e8f507485744e00c66cde58",
         "merged_at": "2023-04-28T00:17:32Z",
         "title": "Preserve stdout byte stream for native commands",
         "version_scope": "7.4"},
    ]


def metadata_sha256(row):
    """Fingerprint selected metadata; does not authenticate upstream content."""
    return sha256(json.dumps(row, sort_keys=True, ensure_ascii=True,
                             separators=(",", ":")).encode("ascii")).hexdigest()


def build_editorial_record():
    rows = source_metadata()
    sources = [{"kind": "REUSABLE_SKILL", "source_id": r["source_id"],
                "evidence_reference": f"pr:{r['pr']}:{r['merge_sha']}",
                "evidence_sha256": metadata_sha256(r),
                "purpose_code": PURPOSE, "version_scope": r["version_scope"],
                "dependencies": []} for r in rows]
    source_ids = [r["source_id"] for r in rows]
    chapters = (
        ("MECHANISM", "Python 3.15 changed the default text encoding to UTF-8. PowerShell 7.4 preserves bytes in specified native pipelines. These are distinct mechanisms. UCIE proposes explicit binary capture followed by strict machine-receipt validation."),
        ("SAFE_PRECONDITIONS", "Use this candidate only for a known machine-only producer whose contract requires one UTF-8 JSON object and empty stderr. Fix the producer identity, version, output shape and separate source-digest validation."),
        ("BOUNDED_APPLICATION", "Capture stdout and stderr as bytes. Check exit status and diagnostics before decoding. Reject duplicate keys, nonfinite numbers and over-budget JSON. Keep application schema and source provenance checks separate."),
        ("COUNTEREXAMPLES", "A producer may legitimately write progress to stderr, return a JSON array, or return boolean text. Neither Python UTF-8 mode nor PowerShell byte-pipe support establishes a universal empty-stderr rule. Merged stderr invalidates the separate-stream assumption."),
        ("VERSION_AND_QA_LIMITATIONS", "PR fingerprints cover selected public metadata only, not raw source. Prior UCIE isolated helper and consumer trials are first-party evidence, not native Windows or independent QA. Windows PowerShell 5.1 is not PowerShell 7.4; test its producer separately. Rights and release remain pending."),
    )
    return {"topic": TOPIC, "draft_version": VERSION, "sources": sources,
            "chapters": [{"chapter_id": key, "body": body,
                          "source_ids": list(source_ids)} for key, body in chapters],
            "machine_contract": {
                "interface_name": "STRICT_MACHINE_RECEIPT_REVIEW",
                "input_contract": "Exact integer exit status and independent raw stdout and stderr bytes from an authorized machine-only producer.",
                "output_contract": "One strict UTF-8 JSON object with optional UTF-8 BOM; semantic schema and digest are checked separately.",
                "failure_contract": "Hold nonzero exit, any stderr, malformed encoding or JSON, duplicate keys, nonfinite numbers or unexpected output shape.",
                "limits": "196608 stdout bytes and 64 nested containers. Parse budget only, not a capture-memory bound or security sandbox.",
            }, "previous_revision": None,
            "revision_note": "First editorial review of an original UCIE receipt-transport candidate; no approval inferred."}


def build_review_handoff():
    from .skillbook_editorial_production_v01 import build_review_handoff as compile_handoff
    return compile_handoff(build_editorial_record())


def _review_digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                             separators=(",", ":"), allow_nan=False
                             ).encode("ascii")).hexdigest()


def build_scoped_transport_hypothesis():
    """Link this original chapter to the existing B4 scoped review mechanism."""
    from .ucie_v2_b4_typed_mechanism_annotation_v01 import (
        ORIGIN, compare_scoped_draft_annotations,
    )
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence

    record = build_editorial_record()
    queue = triage_w02_evidence(record["sources"])["review_queue"]
    annotations = [{
        "library_item_id": row["library_item_id"],
        "evidence_sha256": row["evidence_sha256"],
        # UCIE's proposed abstraction, not a claim that either upstream PR
        # implements our decoder or prescribes an empty-stderr policy.
        "mechanisms": ["OUTPUT_CONTRACT_VALIDATION"],
        "preconditions": ["EXACT_VERSION_REQUIRED", "CALLER_SCOPE_EXPLICIT",
                          "INPUT_SCHEMA_EXPLICIT", "POSITIVE_NEGATIVE_CONTROL_REQUIRED"],
        "counterexamples": ["DIFFERENT_OUTPUT_SHAPES",
                            "HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY"],
        "origin": ORIGIN, "status": "REVIEW_ONLY_UNVERIFIED",
    } for row in queue]
    review = compare_scoped_draft_annotations(record["sources"], annotations)
    proposals = review["test_proposals"]
    if len(proposals) != 1 or len(proposals[0]["supporting_scopes"]) != 2:
        raise ValueError("SCOPED_TRANSPORT_SOURCE_HOLD")
    payload = {
        "schema": "UCIE_B4_SCOPED_MACHINE_RECEIPT_HYPOTHESIS_V01",
        "topic": TOPIC,
        "editorial_record_sha256": _review_digest(record),
        "source_digest_kind": "SELECTED_PR_METADATA_NOT_UPSTREAM_BYTES",
        "scope_review": review,
        "hypothesis_id": proposals[0]["hypothesis_id"],
        "transfer_target": "KNOWN_MACHINE_ONLY_UTF8_JSON_OBJECT_PRODUCER",
        "transfer_preconditions": ["INDEPENDENT_BINARY_STREAMS", "EMPTY_STDERR_REQUIRED",
                                   "JSON_OBJECT_REQUIRED", "SEPARATE_SEMANTIC_SCHEMA_AND_DIGEST"],
        "machine_contract": record["machine_contract"],
        "test_recipe": {"positive": "KNOWN_OBJECT_CONTROL",
                        "negative": "MALFORMED_STRICT_OBJECT",
                        "nontransferable": ["DECLARED_ARRAY", "DECLARED_BOOLEAN", "DECLARED_DIAGNOSTIC_OBJECT"]},
        "actual_upstream_runtime_verified": False,
        "independent_qa_verified": False,
        "rights_approved": False,
        "export_allowed": False,
    }
    return {**payload, "content_sha256": _review_digest(payload)}


def run_scoped_transport_trials():
    """Falsify universal decoder transfer using fixed UCIE byte fixtures.

    No subprocess, SDK, upstream source, DB or supplied user code executes.
    Alternative shape checks are fixture-specific, not replacement decoders.
    """
    from .structured_process_receipt_v01 import decode_machine_receipt, ProcessReceiptError

    hypothesis = build_scoped_transport_hypothesis()
    cases = (
        ("KNOWN_OBJECT_CONTROL", b'{"ok":true}', b'', "STRICT_OBJECT", True),
        ("MALFORMED_STRICT_OBJECT", b'{"ok":true,"ok":false}', b'', "STRICT_OBJECT", False),
        ("DECLARED_ARRAY", b'[1,2]', b'', "ARRAY", False),
        ("DECLARED_BOOLEAN", b'True', b'', "BOOLEAN_TEXT", False),
        ("DECLARED_DIAGNOSTIC_OBJECT", b'{"ok":true}', b'progress', "OBJECT_WITH_DIAGNOSTICS", False),
    )
    rows = []
    for case_id, stdout, stderr, profile, expected in cases:
        try:
            decode_machine_receipt(0, stdout, stderr)
            accepted, reason = True, None
        except ProcessReceiptError as exc:
            accepted, reason = False, str(exc)
        # Establish why a non-target fixture is legitimate under its own
        # explicitly authored contract, not by assuming JSON means success.
        if profile == "ARRAY":
            valid_alternative = type(json.loads(stdout)) is list and not stderr
        elif profile == "BOOLEAN_TEXT":
            valid_alternative = stdout in (b'True', b'False') and not stderr
        elif profile == "OBJECT_WITH_DIAGNOSTICS":
            valid_alternative = type(json.loads(stdout)) is dict and stderr == b'progress'
        else:
            valid_alternative = None
        rows.append({
            "case_id": case_id, "declared_fixture_profile": profile,
            "fixture_sha256": _review_digest([stdout.hex(), stderr.hex(), profile]),
            "strict_helper_accepted": accepted, "expected_strict_acceptance": expected,
            "alternative_fixture_valid": valid_alternative, "diagnostic": reason,
            "passed": accepted is expected and (profile == "STRICT_OBJECT" or valid_alternative is True),
        })
    passed = all(row["passed"] for row in rows)
    payload = {
        "schema": "UCIE_B4_SCOPED_MACHINE_RECEIPT_FIRST_PARTY_TRIAL_V01",
        "hypothesis_id": hypothesis["hypothesis_id"],
        "hypothesis_review_sha256": hypothesis["content_sha256"],
        "status": "REVIEW_ONLY_BOUNDED_TRANSFER_SUPPORTED" if passed else "HOLD_TRIAL_MISMATCH",
        "cases": rows, "passed_count": sum(row["passed"] for row in rows),
        "first_party_pure_python_executed": True,
        "universal_transfer_rejected": passed,
        "actual_upstream_runtime_verified": False,
        "independent_qa_verified": False,
        "rights_approved": False, "auto_promoted": False, "export_allowed": False,
        "network_requests": 0, "operating_database_writes": 0,
    }
    return {**payload, "content_sha256": _review_digest(payload)}
