"""UCIE B3-B5 review cycle CLI: opt-in only, no upstream fetch or external code.

Source changes are untrusted declarations; fictional --synthetic scenarios do
NOT mean official publisher revisions were observed. Existing UCIE recipes
are exercised only when --run-synthetic-probes is explicitly supplied.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import sys

from ucie_miner.b3_b5_first_party_retest_cycle_v01 import (
    RetestCycleError, review_first_party_retest_cycle,
)
from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis

MAX_STDIN_BYTES = 8192
SCHEMA = "UCIE_V2_B3_B5_RETEST_CLI_V01"
SCENARIOS = ("python-tag", "git-digest", "both-digest")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_FIELD")
        result[key] = value
    return result


def _reject_nonfinite(_value):
    raise ValueError("NON_FINITE_JSON")


def _synthetic(scenario: str) -> list[dict]:
    # Reconstruct only the two explicitly pinned source IDs. All changes are
    # authored fiction; this function makes no network request.
    parents = {p["source_id"]: p for p in
               build_transfer_hypothesis()["parent_source_refs"]}
    reports = []
    for source_id in ("doc:python/cpython", "doc:git/git"):
        if (scenario == "python-tag" and source_id != "doc:python/cpython"
                or scenario == "git-digest" and source_id != "doc:git/git"):
            continue
        pinned = parents[source_id]
        reports.append({
            "source_id": source_id,
            "expected_sha256": pinned["sha256"],
            "observed_sha256": (
                pinned["sha256"] if scenario == "python-tag" else
                sha256(("UCIE_FICTIONAL_REVISION_" + source_id)
                       .encode("ascii")).hexdigest()),
            "observed_tag": (
                "UCIE_SYNTHETIC_NOT_UPSTREAM"
                if scenario == "python-tag" else pinned["tag"]),
            "independently_verified": False,
        })
    return reports


def main(argv: list[str] | None = None, *, stdin=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--synthetic", choices=SCENARIOS)
    modes.add_argument("--stdin", action="store_true")
    parser.add_argument("--run-synthetic-probes", action="store_true",
                        help="Explicitly run only UCIE-owned safe temporary/in-memory tests")
    args = parser.parse_args(argv)
    try:
        if args.stdin:
            stream = stdin if stdin is not None else sys.stdin.buffer
            raw = stream.read(MAX_STDIN_BYTES + 1)
            if not 1 <= len(raw) <= MAX_STDIN_BYTES:
                raise ValueError("INPUT_BYTE_BUDGET")
            changes = json.loads(raw.decode("utf-8", "strict"),
                                 object_pairs_hook=_unique,
                                 parse_constant=_reject_nonfinite)
        elif args.synthetic:
            changes = _synthetic(args.synthetic)
        else:
            changes = None
        result = review_first_party_retest_cycle(
            changes, run_synthetic=args.run_synthetic_probes)
        envelope = {
            "schema": SCHEMA,
            "input_basis": (
                "UCIE_AUTHORED_FICTIONAL_NOT_REAL_UPSTREAM"
                if args.synthetic else
                "UNAUTHENTICATED_STDIN_DECLARATION" if args.stdin else
                "NO_SOURCE_OBSERVATION"),
            "scenario": args.synthetic,
            "review": result,
        }
        print(json.dumps(envelope, sort_keys=True, ensure_ascii=True))
        return (2 if result["status"] ==
                "FIRST_PARTY_SYNTHETIC_REGRESSION_HOLD" else 0)
    except (ValueError, TypeError, UnicodeError, RetestCycleError, KeyError):
        # Do not echo private-looking payloads or exception/path details.
        print(json.dumps({
            "schema": SCHEMA,
            "status": "FAIL_CLOSED_INVALID_OR_UNTRUSTED_INPUT",
            "network_requests": 0,
            "operating_database_writes": 0,
            "customer_release_approved": False,
        }, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
