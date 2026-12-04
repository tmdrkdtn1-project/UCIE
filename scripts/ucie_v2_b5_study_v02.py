"""UCIE-only, stdin-only B5 evaluator assistant; no files, network or uploads.

Run from an isolated UCIE branch with PYTHONPATH=src:
python scripts/ucie_v2_b5_study_v02.py plan
python scripts/ucie_v2_b5_study_v02.py order --case CASE_ID --block 1
python scripts/ucie_v2_b5_study_v02.py score < anonymous_rows.json

All entered rows are evaluator-supplied, never real-user attestations.
No participant identifiers, private code or free-text are permitted.
"""
from __future__ import annotations

import argparse
import json
import sys

from ucie_miner.b5_three_arm_study_v02 import (
    B5StudyError, b5_arm_order, build_b5_study_plan, score_b5_three_arm_study,
)

MAX_STDIN_BYTES = 65536


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _reject_non_json_number(value: str):
    raise ValueError("NON_FINITE_JSON_VALUE")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="UCIE B5 offline study instrument (no human claims)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="Print pinned tasks and pre-registered arms")
    order = sub.add_parser("order", help="Print pre-registered arm sequence")
    order.add_argument("--case", required=True)
    order.add_argument("--block", required=True, type=int)
    sub.add_parser("score", help="Score bounded anonymous JSON list from stdin")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            result = build_b5_study_plan()
        elif args.command == "order":
            result = {
                "case_id": args.case, "block": args.block,
                "order": list(b5_arm_order(args.case, args.block)),
                "status": "PRECOMMITTED_ORDER_NOT_HUMAN_RESULT",
            }
        else:
            raw = sys.stdin.buffer.read(MAX_STDIN_BYTES + 1)
            if not raw or len(raw) > MAX_STDIN_BYTES:
                raise ValueError("MISSING_OR_OVERSIZE_STDIN")
            rows = json.loads(raw.decode("utf-8", "strict"),
                              object_pairs_hook=_no_duplicate_keys,
                              parse_constant=_reject_non_json_number)
            result = score_b5_three_arm_study(rows)
    except (B5StudyError, UnicodeError, ValueError, TypeError) as exc:
        # Never echo untrusted observation values or private text to stderr.
        reason = str(exc)
        safe_reasons = {
            "DUPLICATE_JSON_KEY", "NON_FINITE_JSON_VALUE",
            "MISSING_OR_OVERSIZE_STDIN",
        }
        if isinstance(exc, B5StudyError) or reason in safe_reasons:
            print("UCIE_B5_HOLD: " + reason, file=sys.stderr)
        else:
            print("UCIE_B5_HOLD: INVALID_ANONYMOUS_JSON_INPUT", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
