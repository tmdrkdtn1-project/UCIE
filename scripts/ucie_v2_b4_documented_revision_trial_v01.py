"""UCIE B4 pinned document-delta review and opt-in synthetic-only trials.

No network, user directory input, Git subprocess, operating database,
persistent journal, source-material execution, or SkillBook file change.
"""
from __future__ import annotations

import argparse
import json

from ucie_miner.b4_documented_revision_boundary_trial_v01 import (
    B4DocumentedTrialError, review_b4_documented_revision_deltas,
)

SCHEMA = "UCIE_V2_B4_DOCUMENTED_REVISION_TRIAL_CLI_V01"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-synthetic-probes", action="store_true",
        help="Explicitly execute bounded UCIE-authored disposable trials only",
    )
    args = parser.parse_args(argv)
    try:
        value = review_b4_documented_revision_deltas(
            run_synthetic=args.run_synthetic_probes)
        result = {
            "schema": SCHEMA,
            "source_ids": [r["source_id"] for r in value["cases"]],
            "affected_case_ids": value["affected_case_ids"],
            "status": value["status"],
            "run_synthetic": args.run_synthetic_probes,
            "synthetic_probe_count": value["synthetic_probe_count"],
            "synthetic_failed_probe_ids": value["synthetic_failed_probe_ids"],
            "receipt_sha256": value["receipt_sha256"],
            "published_new_version_verified": False,
            "native_new_version_tested": False,
            "b4_chapter_modified": False,
            "human_review_required": True,
            "customer_release_approved": False,
        }
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
        return 2 if value["synthetic_failed_count"] else 0
    except (B4DocumentedTrialError, ValueError, TypeError, KeyError):
        print(json.dumps({
            "schema": SCHEMA,
            "status": "FAIL_CLOSED_REVIEW_CONTRACT",
            "customer_release_approved": False,
        }, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
