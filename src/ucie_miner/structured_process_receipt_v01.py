"""Strict machine-receipt transport for callers whose stderr must be empty.

Pure validation of already-captured bytes; no child execution or I/O. A valid
JSON transport is not proof of the receipt's schema, provenance or authority.
The output limit is a parse budget, not a subprocess capture-memory limit.
"""
from __future__ import annotations

import json
import math

MAX_STDOUT_BYTES = 196608
MAX_CONTAINER_DEPTH = 64


class ProcessReceiptError(ValueError):
    """A fixed diagnostic code, never raw child output."""


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ProcessReceiptError("RECEIPT_DUPLICATE_KEY")
        result[name] = value
    return result


def _reject_constant(_value):
    raise ProcessReceiptError("RECEIPT_NONFINITE_NUMBER")


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ProcessReceiptError("RECEIPT_NONFINITE_NUMBER")
    return parsed


def _check_depth(value):
    pending = [(value, 1)]
    while pending:
        node, depth = pending.pop()
        if depth > MAX_CONTAINER_DEPTH:
            raise ProcessReceiptError("RECEIPT_DEPTH_INVALID")
        children = node.values() if type(node) is dict else node
        pending.extend((child, depth + 1) for child in children
                       if type(child) in (dict, list))


def decode_machine_receipt(returncode: int, stdout: bytes, stderr: bytes) -> dict:
    """Accept one UTF-8 JSON object only on exit 0 with no stderr bytes."""
    if type(returncode) is not int or type(stdout) is not bytes or type(stderr) is not bytes:
        raise ProcessReceiptError("RECEIPT_BINARY_CAPTURE_REQUIRED")
    if returncode != 0:
        raise ProcessReceiptError("RECEIPT_CHILD_FAILED")
    if stderr:
        raise ProcessReceiptError("RECEIPT_STDERR_PRESENT")
    if not 0 < len(stdout) <= MAX_STDOUT_BYTES:
        raise ProcessReceiptError("RECEIPT_SIZE_INVALID")
    try:
        result = json.loads(stdout.decode("utf-8-sig", errors="strict"),
                            object_pairs_hook=_unique_object,
                            parse_constant=_reject_constant,
                            parse_float=_finite_float)
    except ProcessReceiptError:
        raise
    except (ValueError, RecursionError):
        raise ProcessReceiptError("RECEIPT_JSON_INVALID") from None
    if type(result) is not dict:
        raise ProcessReceiptError("RECEIPT_OBJECT_REQUIRED")
    _check_depth(result)
    return result
