"""UCIE owner offline witness/journal preview: wholly fictional source bytes.

This demonstrates SOURCE MATERIAL digest vs untrusted new-version claims.
Never reads a user folder, fetches a URL, signs, persists or publishes.
"""
from __future__ import annotations

import argparse
import json

from ucie_miner.b3_b5_source_transition_ledger_v01 import (
    append_transition_review, inspect_unsigned_ledger,
)

SCHEMA = "UCIE_V2_REVISION_WITNESS_CLI_V01"
SAMPLES = {
    "python": ("doc:python/cpython", "v99.0.1",
               b"UCIE_AUTHORED_FICTIONAL_CPYTHON_DOCUMENT_NOT_UPSTREAM\n"),
    "git": ("doc:git/git", "v99.0.1",
            b"UCIE_AUTHORED_FICTIONAL_GIT_DOCUMENT_NOT_UPSTREAM\n"),
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", choices=tuple(SAMPLES), default="python")
    parser.add_argument("--run-synthetic-probes", action="store_true")
    args = parser.parse_args(argv)
    source, tag, fake_raw = SAMPLES[args.sample]
    try:
        ledger, receipt = append_transition_review(
            b"", source, tag, fake_raw,
            run_synthetic=args.run_synthetic_probes)
        inspected = inspect_unsigned_ledger(ledger)
        event = inspected["events"][0]
        result = {
            "schema": SCHEMA,
            "status": "UCIE_FIRST_PARTY_FICTIONAL_REVIEW_ONLY",
            "sample": args.sample,
            "source": source,
            "material_classification": event["classification"],
            "cycle_status": event["cycle_status"],
            "cycle_receipt_sha256": event["cycle_receipt_sha256"],
            "failed_probe_ids": event["failed_probe_ids"],
            "ledger_entry_sha256": receipt["ledger_sha256"],
            "unsigned_log_bytes_in_memory": len(ledger),
            "actual_upstream_revision_observed": False,
            "origin_verified": False,
            "disk_written": False,
            "customer_release_approved": False,
        }
        print(json.dumps(result, sort_keys=True, ensure_ascii=True))
        return 2 if event["failed_probe_ids"] else 0
    except (ValueError, KeyError, TypeError):
        print(json.dumps({
            "schema": SCHEMA, "status": "FAIL_CLOSED",
            "disk_written": False, "customer_release_approved": False,
        }, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
