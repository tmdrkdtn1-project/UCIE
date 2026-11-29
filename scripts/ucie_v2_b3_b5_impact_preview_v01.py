"""UCIE B3-B5 inert revision-impact preview: baseline, synthetic, or stdin only.

No network, external source import, file writes, actual test runs or promotion.
A declared revision is untrusted; a synthetic scenario is NOT upstream news.
"""
from __future__ import annotations

from hashlib import sha256
from io import BufferedReader
import argparse
import json
import sys

from ucie_miner.b3_b4_b5_impact_chain_v01 import (
    ImpactChainError, plan_pinned_impact_chain,
)
from ucie_miner.b4_transfer_boundary_v01 import build_transfer_hypothesis

MAX_STDIN_BYTES = 8192
SYNTHETIC_SCENARIOS = ("python-tag", "git-digest", "both-digest")


def _unique(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _finite(_value: str):
    raise ValueError("NONFINITE_JSON_NOT_ALLOWED")


def _synthetic(scenario: str) -> list[dict]:
    """Use exact pinned UCIE parents with fabricated changes clearly labeled."""
    parents = {p["source_id"]: p for p in
               build_transfer_hypothesis()["parent_source_refs"]}
    output = []
    for source_id in ("doc:python/cpython", "doc:git/git"):
        item = parents[source_id]
        if scenario == "python-tag" and source_id != "doc:python/cpython":
            continue
        if scenario == "git-digest" and source_id != "doc:git/git":
            continue
        row = {
            "source_id": source_id,
            "expected_sha256": item["sha256"],
            "observed_sha256": (
                item["sha256"] if scenario == "python-tag" else
                sha256(("UCIE_SYNTHETIC_NOT_UPSTREAM_" + source_id).encode("ascii")
                       ).hexdigest()),
            "observed_tag": (
                "UCIE_SIM_NOT_UPSTREAM" if scenario == "python-tag" else
                item["tag"]),
            "independently_verified": False,
        }
        output.append(row)
    return output


def main(argv: list[str] | None = None, *, stdin=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--stdin", action="store_true",
                       help="Bounded JSON list of UNVERIFIED declarations")
    modes.add_argument("--synthetic", choices=SYNTHETIC_SCENARIOS,
                       help="Run UCIE-authored fixed fictional revision")
    args = parser.parse_args(argv)
    try:
        if args.stdin:
            stream = stdin if stdin is not None else sys.stdin.buffer
            raw = stream.read(MAX_STDIN_BYTES + 1)
            if not 1 <= len(raw) <= MAX_STDIN_BYTES:
                raise ValueError("MISSING_OR_OVERSIZE_INPUT")
            changes = json.loads(raw.decode("utf-8", "strict"),
                                 object_pairs_hook=_unique,
                                 parse_constant=_finite)
        elif args.synthetic:
            changes = _synthetic(args.synthetic)
        else:
            changes = None
        review = plan_pinned_impact_chain(changes)
    except (ValueError, TypeError, UnicodeError, ImpactChainError) as exc:
        # Do not emit raw input values, filenames or malicious source strings.
        print(json.dumps({
            "schema": "UCIE_V2_B3_B5_IMPACT_CLI_V01",
            "status": "FAIL_CLOSED",
            "reason": "INVALID_OR_UNAUTHENTICATED_DECLARATION",
            "network_requests": 0,
            "operating_database_writes": 0,
            "owner_approved": False,
        }, sort_keys=True), file=sys.stderr)
        return 2
    result = {
        "schema": "UCIE_V2_B3_B5_IMPACT_CLI_V01",
        "input_kind": ("UCIE_AUTHORED_SYNTHETIC_NOT_REAL_UPSTREAM"
                       if args.synthetic else
                       "UNATTESTED_STDIN_DECLARATION" if args.stdin else
                       "NO_SOURCE_OBSERVATION"),
        "synthetic_scenario": args.synthetic if args.synthetic else None,
        "review": review,
        "customer_release_approved": False,
    }
    print(json.dumps(result, ensure_ascii=True, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
