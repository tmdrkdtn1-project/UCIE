"""Explicit unsigned candidate for two bounded operation contexts.

The unchanged V1 review remains the default, including P11. This module
extends literal metadata only; it does not parse PowerShell commands, infer
cmdlet binding, validate all MCP result schemas, or authorize execution.
No submitted input is executed, echoed, persisted, or sent.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

from . import operation_prevention as base

SCHEMA = "UCIE_OPERATION_PREVENTION_CANDIDATE_V02"
BASE_SHA = "ebb4955767d7e4846ea5139be1c2eb03aec26c8c51c4a6ceaa9c621f547099de"
PS_KIND = "powershell_variable_command"
MCP_KIND = "mcp_tool_response"
PS_SOURCE = {
    "url": "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/set-variable?view=powershell-5.1",
    "scope": "Windows PowerShell 5.1 literal Set-Variable name/scope/Force metadata; actual binding, scope existence and variable options not resolved.",
}
MCP_SOURCE = {
    "url": "https://modelcontextprotocol.io/specification/2025-11-25/server/tools",
    "scope": "Explicit non-task tools/call context; envelope, result error flag and restricted text content shape only. No authentication or outputSchema validation.",
}
NEW_RULES = {
    "PS_FORCE_VARIABLE_WRITE_REVIEW": (
        "Review actual variable options and scope before considering any forced write. Do not use Force as a blanket fix for variable collisions.",
        "Compare ordinary, read-only and constant fixture variables in a disposable process.",
    ),
    "MCP_TOOL_RESULT_INVALID": (
        "Validate the tool result error flag and supported content shape before treating the result as a successful tool completion.",
        "Check omitted/boolean/invalid isError, required content, structuredContent and metadata types.",
    ),
    "MCP_TOOL_EXECUTION_ERROR": (
        "Treat a correlated tool result with isError true as an execution error, separate from a protocol error. Review the operation and its state before any retry.",
        "Compare a normal tool result, tool-level failure and JSON-RPC error; never infer successful side effects from a valid envelope.",
    ),
}
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}", re.ASCII)
SCOPES = frozenset(("local", "script", "global", "private", *map(str, range(10))))


def _held(reason):
    return [("UNSUPPORTED_INPUT_CONTRACT", reason)]


def _ps_command(case):
    if not base._shape(case, ("kind", "command", "names", "scope", "force")):
        return _held("EXPLICIT_CMDLET_METADATA_REQUIRED")
    cmd, names, scope, force = (case[k] for k in ("command", "names", "scope", "force"))
    if (type(cmd) is not str or not cmd.isascii() or cmd.casefold() != "set-variable"
            or type(scope) is not str or not scope.isascii() or scope.casefold() not in SCOPES
            or type(force) is not bool or type(names) is not list or not 1 <= len(names) <= 8
            or any(type(n) is not str or NAME.fullmatch(n) is None for n in names)
            or len({n.casefold() for n in names}) != len(names)):
        return _held("ONLY_DISTINCT_LITERAL_NAMES_AND_REVIEWED_SCOPE")
    issues = []
    if any(n.casefold() in base.AUTO for n in names):
        issues.append(("PS_AUTOMATIC_VARIABLE_ASSIGNMENT", "CMDLET_TARGETS_ENGINE_MANAGED_NAME"))
    if force:
        issues.append(("PS_FORCE_VARIABLE_WRITE_REVIEW", "FORCE_REQUIRES_ACTUAL_OPTIONS_REVIEW"))
    return issues


def _mcp_tool(case):
    if not base._shape(case, ("kind", "protocol_version", "request_id", "response")):
        return _held("EXPLICIT_TOOL_RESPONSE_CONTEXT_REQUIRED")
    # Never infer tools/call from arbitrary result data. This distinct kind is
    # caller-provided context, not proof of an authenticated request binding.
    issues = base._mcp({**case, "kind": "mcp_response"})
    if issues:
        return issues
    payload = case["response"]["result"]
    flag = payload.get("isError", False)
    if (type(flag) is not bool or type(payload.get("content")) is not list
            or ("structuredContent" in payload and type(payload["structuredContent"]) is not dict)
            or ("_meta" in payload and type(payload["_meta"]) is not dict)):
        return [("MCP_TOOL_RESULT_INVALID", "INVALID_TOOL_RESULT_FIELD_TYPE")]
    error = [("MCP_TOOL_EXECUTION_ERROR", "CORRELATED_TOOL_EXECUTION_ERROR")] if flag else []
    if set(payload) - {"content", "isError", "structuredContent", "_meta"}:
        return error + _held("UNREVIEWED_TOOL_RESULT_EXTENSION")
    for block in payload["content"]:
        if type(block) is not dict or type(block.get("type")) is not str:
            return error + [("MCP_TOOL_RESULT_INVALID", "INVALID_CONTENT_BLOCK")]
        if block["type"] != "text":
            return error + _held("NON_TEXT_CONTENT_OUTSIDE_REVIEWED_SUBSET")
        if (type(block.get("text")) is not str
                or any(k in block and type(block[k]) is not dict for k in ("annotations", "_meta"))):
            return error + [("MCP_TOOL_RESULT_INVALID", "INVALID_TEXT_CONTENT_SHAPE")]
        if set(block) - {"type", "text", "annotations", "_meta"}:
            return error + _held("UNREVIEWED_TEXT_CONTENT_EXTENSION")
    return error


def _row(i, kind, issues, source):
    findings = []
    for code, reason in dict.fromkeys(issues):
        guidance, plan = (NEW_RULES[code] if code in NEW_RULES else base.RULES[code])
        findings.append({"rule_code": code, "reason_code": reason,
                         "safe_review_guidance": guidance, "regression_test_plan": plan,
                         "status": "UNVERIFIED_REVIEW_CANDIDATE_ONLY"})
    status = (base.HELD if any(f["rule_code"] == "UNSUPPORTED_INPUT_CONTRACT" for f in findings)
              else base.RISK if findings else base.NO_RISK)
    return {"case_index": i, "kind": kind, "status": status, "findings": findings,
            "source": source, "runtime_validated": False, "operation_authorized": False,
            "executable_command": None}


def review_operations(cases):
    # Apply the original V1 bounds to the whole array, not per case only.
    base._bounded_json_tree(cases)
    if type(cases) is not list or not 1 <= len(cases) <= base.MAX_CASES:
        raise base.ReviewError("bounded case array required")
    if len(json.dumps(cases, ensure_ascii=True, allow_nan=False).encode("ascii")) > base.MAX_BYTES:
        raise base.ReviewError("serialized input bound")
    results = []
    for i, case in enumerate(cases, 1):
        kind = case.get("kind") if type(case) is dict else None
        if kind == PS_KIND:
            result = _row(i, kind, _ps_command(case), PS_SOURCE.copy())
        elif kind == MCP_KIND:
            result = _row(i, kind, _mcp_tool(case), MCP_SOURCE.copy())
        else:
            # Keep existing four reviewed contracts and unknown-kind behavior.
            result = base.review_operations([case])["results"][0]
            result["case_index"] = i
        results.append(result)
    return {"schema": SCHEMA, "status": "EXPLICIT_UNSIGNED_REVIEW_CANDIDATE_ONLY",
            "case_count": len(results), "review_required_count": sum(r["status"] != base.NO_RISK for r in results),
            "results": results, "input_retained": False, "input_echoed": False,
            "commands_executed": 0, "filesystem_paths_accessed": 0, "network_requests": 0,
            "operating_database_writes": 0, "new_approved_rules": 0, "auto_promoted": False,
            "production_approved": False, "baseline_source_sha256": BASE_SHA,
            "full_mcp_schema_validated": False, "powershell_binding_verified": False}


def _failure(reason):
    return {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason_code": reason,
            "results": [], "commands_executed": 0, "filesystem_paths_accessed": 0,
            "network_requests": 0, "operating_database_writes": 0, "auto_promoted": False,
            "production_approved": False, "input_echoed": False}


def review_stdin(raw):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise base.ReviewError("duplicate JSON property")
            result[k] = v
        return result
    def nonfinite(_):
        raise base.ReviewError("nonfinite JSON value")
    try:
        if type(raw) is not bytes or not 1 <= len(raw) <= base.MAX_BYTES:
            raise base.ReviewError("input size bound")
        return review_operations(json.loads(raw.decode("utf-8-sig"),
                                 object_pairs_hook=unique, parse_constant=nonfinite))
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        return _failure("INVALID_OR_OVERSIZED_REVIEW_INPUT")


def main():
    # Explicit standalone opt-in, not referenced by the default CLI or P11.
    # Read only the fixed first-party dependency, never an input path.
    if len(sys.argv) != 1:
        result = _failure("NO_COMMAND_LINE_ARGUMENTS_SUPPORTED")
    else:
        try:
            path = Path(__file__).resolve().with_name("operation_prevention.py")
            if (path != Path(base.__file__).resolve() or not path.is_file()
                    or path.is_symlink() or path.is_junction()
                    or path.stat().st_size > 128000
                    or hashlib.sha256(path.read_bytes()).hexdigest() != BASE_SHA):
                raise ValueError("baseline drift")
            result = review_stdin(sys.stdin.buffer.read(base.MAX_BYTES + 1))
        except (OSError, ValueError):
            result = _failure("BASELINE_SOURCE_HELD")
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "FAIL_CLOSED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
