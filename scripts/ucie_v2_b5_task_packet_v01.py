"""UCIE-only B5 fixed review packet to stdout; no file or human input.

From an isolated checkout:
  PYTHONPATH=src python scripts/ucie_v2_b5_task_packet_v01.py --case PYTHON --block 1
  PYTHONPATH=src python scripts/ucie_v2_b5_task_packet_v01.py --case GIT --block 1 --facilitator
"""
from __future__ import annotations

import argparse
import sys

from ucie_miner.b5_fixed_task_packet_v01 import (
    B5PacketError, build_fixed_b5_task_packet, render_fixed_b5_task_markdown,
)

CASES = {
    "PYTHON": "UCIE-SKILLBOOK-PY-SCANDIR-001",
    "GIT": "UCIE-SKILLBOOK-GIT-PORCELAIN-002",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="UCIE-only B5 non-participant preview packet")
    parser.add_argument("--case", choices=tuple(CASES), required=True)
    parser.add_argument("--block", type=int, choices=range(1, 13), required=True)
    parser.add_argument("--facilitator", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = build_fixed_b5_task_packet(
            CASES[args.case], args.block,
            "FACILITATOR_REVIEW" if args.facilitator else "PARTICIPANT_PREVIEW",
        )
        print(render_fixed_b5_task_markdown(result))
        return 0
    except (B5PacketError, ValueError, KeyError, TypeError):
        print("UCIE_B5_HOLD: FIXED_PACKET_CONTRACT_DRIFT", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
