"""UCIE pre-execution review of four bounded operation contracts.

Accept only explicit public/synthetic metadata. Never run an input command,
read a supplied path, contact a remote, apply a fix, or authorize an action.
This complements the Python source inspector: no attempt to parse arbitrary
shell languages, resolve native filesystem identity or validate entire APIs.
"""
from __future__ import annotations
import json
import re

SCHEMA="UCIE_OPERATION_PREVENTION_REVIEW_V01"
MAX_BYTES=16384
MAX_CASES=16
NO_RISK="NO_LISTED_PATTERN_FOUND_REVIEW_ONLY"
RISK="REVIEW_REQUIRED"
HELD="OUTSIDE_SUPPORTED_CONTRACT_REVIEW_REQUIRED"

# Original review guidance tied to official documentation, not copied code.
SOURCES={
    "git_push": {
        "url":"https://git-scm.com/docs/git-push",
        "scope":"Git push reference and explicit expected-value lease semantics; installed version/config and remote state must be independently checked.",
    },
    "powershell_assignment": {
        "url":"https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables?view=powershell-5.1",
        "scope":"Windows PowerShell 5.1 automatic variables; some are writable but engine-managed. No full script analysis.",
    },
    "windows_child_path": {
        "url":"https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file",
        "scope":"Win32 file namespace and path syntax; lexical subset only, not filesystem identity or access authorization.",
    },
    "mcp_response": {
        "url":"https://modelcontextprotocol.io/specification/2025-11-25/basic",
        "scope":"MCP revision 2025-11-25 response envelope and request correlation, not method result schema or session authentication.",
    },
}
RULES={
    "GIT_TARGET_NOT_BOUND":("Bind a single named remote and full destination branch to the reviewed operation; verify actual repository/remote identity independently.","Wrong remote, wrong destination, implicit and multi-ref push fixtures."),
    "GIT_UNCONDITIONAL_FORCE":("Do not bypass history protection with force or a forced refspec; for an authorized rewrite review an exact destination and expected old object ID.","Stale remote tip rejects a rewrite; new remote work remains unchanged."),
    "GIT_IMPLICIT_OR_CANCELED_LEASE":("A lease without an explicit reviewed old object ID, or a canceled lease, is not sufficient; background fetch may change remote-tracking state.","Compare explicit expected ID against stale and updated tracking state."),
    "GIT_LEASE_MISMATCH":("Recheck the reviewed destination and exact old remote object ID; do not silently update the expected value after rejection.","Wrong target ref, missing observation, mismatched expected object ID."),
    "PS_AUTOMATIC_VARIABLE_ASSIGNMENT":("Use a distinct application variable name; PowerShell automatic variables are engine-managed and some are read-only.","Case variants, scoped names, normal variable and native read-only assignment fixture."),
    "WIN_AMBIGUOUS_PATH":("Require an ordinary fully qualified local drive path; reject drive-relative, UNC/device, dot-segment, stream and ambiguous names in this restricted workflow.","Drive-relative, reserved-device, ADS, traversal, trailing-space/dot controls."),
    "WIN_OUTSIDE_REVIEWED_ROOT":("Compare path components rather than string prefixes; require a strict descendant of the reviewed root and verify real filesystem identity before use.","Sibling prefix, different drive, root itself, valid descendant."),
    "MCP_ENVELOPE_INVALID":("Validate the negotiated protocol version, exact JSON-RPC response envelope and mutually exclusive result/error fields before dispatch.","Missing fields, dual result/error, wrong version, duplicate properties, wrong data types."),
    "MCP_RESPONSE_ID_MISMATCH":("Correlate a response to an outstanding request using the same ID value and type; uncorrelated errors must not complete a request.","String/integer mismatch, boolean/integer alias, null or missing ID, distinct requests."),
    "MCP_ERROR_RESPONSE_NOT_SUCCESS":("Handle an error response separately; do not treat successful transport delivery as successful operation.","Correlated error, success and malformed error controls."),
    "UNSUPPORTED_INPUT_CONTRACT":("Hold the proposed action for separate review; this limited checker cannot establish its semantics.","Reject unknown flags, namespaces, protocol versions or input shapes without execution."),
}
AUTO=frozenset("args consolefilename error event eventargs eventsubscriber executioncontext false foreach home host input lastexitcode matches myinvocation nestedpromptlevel null pid profile psboundparameters pscmdlet pscommandpath psculture psdebugcontext psedition pshome psitem psscriptroot pssenderinfo psuiculture psversiontable pwd sender shellid stacktrace switch this true iscoreclr islinux ismacos iswindows enabledexperimentalfeatures".split()) | {"_","?","$","^"}
REMOTE=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}",re.ASCII)
REF=re.compile(r"refs/heads/[A-Za-z0-9_][A-Za-z0-9_.\-/]{0,127}",re.ASCII)
OID=re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})",re.ASCII)
DEVICE=re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]|CONIN\$|CONOUT\$)(?:\.|$)",re.I|re.ASCII)
SEGMENT=re.compile(r"[A-Za-z0-9_. ()-]{1,120}",re.ASCII)
VAR=re.compile(r"(?:[A-Za-z_][A-Za-z0-9_]{0,63}|[?$_^])",re.ASCII)

class ReviewError(ValueError):
    pass

def _shape(obj,keys):
    return type(obj) is dict and set(obj)==set(keys)

def _text(value,limit=256):
    return type(value) is str and 0<len(value)<=limit and not any(ord(c)<32 or ord(c)==127 for c in value)

def _oid(v):
    return type(v) is str and OID.fullmatch(v) is not None and set(v)!={"0"}

def _ref(v):
    if type(v) is not str or REF.fullmatch(v) is None or ".." in v or v.endswith("."):
        return False
    return all(p and not p.startswith(".") and not p.endswith(".lock") for p in v.split("/"))

def _git(case):
    if not _shape(case,("kind","argv","reviewed_remote","reviewed_destination","observed_old_oid")):
        return [("UNSUPPORTED_INPUT_CONTRACT","INVALID_CASE_SHAPE")]
    argv=case["argv"]
    if (type(argv) is not list or not 4<=len(argv)<=10
            or not all(_text(v) for v in argv) or argv[:2]!=["git","push"]):
        return [("UNSUPPORTED_INPUT_CONTRACT","ONLY_LITERAL_GIT_PUSH_ARGV")]
    remote=case["reviewed_remote"]
    dst=case["reviewed_destination"]
    old=case["observed_old_oid"]
    if not _text(remote,64) or REMOTE.fullmatch(remote) is None or not _ref(dst) or (old is not None and not _oid(old)):
        return [("UNSUPPORTED_INPUT_CONTRACT","INVALID_REVIEWED_IDENTITY")]
    issues=[]
    flags=argv[2:-2]
    target,refspec=argv[-2:]
    if any(not f.startswith("-") for f in flags):
        return [("UNSUPPORTED_INPUT_CONTRACT","OPTIONS_MUST_PRECEDE_TARGET")]
    if target!=remote:
        issues.append(("GIT_TARGET_NOT_BOUND","REMOTE_NAME_MISMATCH"))
    forced=refspec.startswith("+")
    refspec=refspec[1:] if forced else refspec
    parts=refspec.split(":")
    if len(parts)!=2 or not all(_ref(p) for p in parts) or parts[1]!=dst:
        issues.append(("GIT_TARGET_NOT_BOUND","EXPLICIT_SINGLE_BRANCH_REFSPEC_REQUIRED"))
    if forced or any(f in ("--force","-f") for f in flags):
        issues.append(("GIT_UNCONDITIONAL_FORCE","UNCONDITIONAL_FORCE_PRESENT"))
    leases=[]
    for flag in flags:
        if flag in ("--force","-f"):
            continue
        if flag in ("--force-with-lease","--no-force-with-lease"):
            issues.append(("GIT_IMPLICIT_OR_CANCELED_LEASE","IMPLICIT_OR_CANCELED_LEASE"))
        elif flag.startswith("--force-with-lease="):
            lease=flag.split("=",1)[1]
            parts=lease.split(":")
            if len(parts)!=2 or not _oid(parts[1]):
                issues.append(("GIT_IMPLICIT_OR_CANCELED_LEASE","EXPLICIT_NONZERO_OID_REQUIRED"))
            else:
                leases.append(parts)
        else:
            issues.append(("UNSUPPORTED_INPUT_CONTRACT","UNSUPPORTED_GIT_OPTION"))
    if len(leases)>1:
        issues.append(("UNSUPPORTED_INPUT_CONTRACT","MULTIPLE_LEASES"))
    if any(ref!=dst or old is None or oid!=old for ref,oid in leases):
        issues.append(("GIT_LEASE_MISMATCH","LEASE_NOT_BOUND_TO_REVIEWED_OBSERVATION"))
    return issues

def _ps(case):
    if not _shape(case,("kind","variable")) or not _text(case["variable"],96):
        return [("UNSUPPORTED_INPUT_CONTRACT","INVALID_VARIABLE_FIELD")]
    name=case["variable"]
    if name.startswith("\u0024"):
        name=name[1:]
    if name.startswith("{") and name.endswith("}"):
        name=name[1:-1]
    if ":" in name:
        scope,name=name.split(":",1)
        if scope.casefold() not in ("local","script","global","private"):
            return [("UNSUPPORTED_INPUT_CONTRACT","PROVIDER_OR_UNKNOWN_SCOPE")]
    if VAR.fullmatch(name) is None:
        return [("UNSUPPORTED_INPUT_CONTRACT","ONLY_LITERAL_VARIABLE_ASSIGNMENT")]
    if name.casefold() in AUTO:
        return [("PS_AUTOMATIC_VARIABLE_ASSIGNMENT","ENGINE_MANAGED_NAME")]
    return []

def _path_parts(value):
    if not _text(value,240) or not value.isascii():
        raise ReviewError("restricted local path syntax")
    s=value.replace("/","\\")
    if re.match(r"^[A-Za-z]:\\",s) is None:
        raise ReviewError("not fully qualified drive path")
    rest=s[3:]
    if not rest:
        return (s[:2].lower(),)
    parts=rest.split("\\")
    for part in parts:
        if (SEGMENT.fullmatch(part) is None or part in (".","..")
                or part.endswith((" ",".")) or part.startswith(" ")
                or DEVICE.match(part.split(".",1)[0].rstrip(" .")) or "~" in part):
            raise ReviewError("ambiguous component")
    return (s[:2].lower(),*(p.lower() for p in parts))

def _win(case):
    if not _shape(case,("kind","root","path")):
        return [("UNSUPPORTED_INPUT_CONTRACT","INVALID_CASE_SHAPE")]
    try:
        root=_path_parts(case["root"])
        path=_path_parts(case["path"])
    except ReviewError:
        return [("WIN_AMBIGUOUS_PATH","UNSUPPORTED_OR_AMBIGUOUS_LOCAL_PATH")]
    if len(path)<=len(root) or path[:len(root)]!=root:
        return [("WIN_OUTSIDE_REVIEWED_ROOT","NOT_STRICT_LEXICAL_DESCENDANT")]
    return []

def _id(v):
    return ((type(v) is int and -(2**53-1)<=v<=2**53-1)
            or _text(v,128))

def _mcp(case):
    if not _shape(case,("kind","protocol_version","request_id","response")):
        return [("UNSUPPORTED_INPUT_CONTRACT","INVALID_CASE_SHAPE")]
    if case["protocol_version"]!="2025-11-25":
        return [("UNSUPPORTED_INPUT_CONTRACT","UNREVIEWED_PROTOCOL_REVISION")]
    expected=case["request_id"]
    r=case["response"]
    if not _id(expected) or type(r) is not dict or r.get("jsonrpc")!="2.0":
        return [("MCP_ENVELOPE_INVALID","INVALID_VERSION_OR_REQUEST_ID")]
    if set(r) not in ({"jsonrpc","id","result"},{"jsonrpc","id","error"}):
        return [("MCP_ENVELOPE_INVALID","EXACT_RESULT_OR_ERROR_ENVELOPE_REQUIRED")]
    if not _id(r["id"]) or type(r["id"]) is not type(expected) or r["id"]!=expected:
        return [("MCP_RESPONSE_ID_MISMATCH","UNMATCHED_OR_UNCORRELATED_RESPONSE")]
    if "result" in r:
        if type(r["result"]) is not dict:
            return [("MCP_ENVELOPE_INVALID","RESULT_OBJECT_REQUIRED")]
        return []
    e=r["error"]
    if (type(e) is not dict or set(e) not in ({"code","message"},{"code","message","data"})
            or type(e["code"]) is not int or not -(2**53-1)<=e["code"]<=2**53-1
            or type(e["message"]) is not str):
        return [("MCP_ENVELOPE_INVALID","MALFORMED_ERROR_OBJECT")]
    return [("MCP_ERROR_RESPONSE_NOT_SUCCESS","CORRELATED_PROTOCOL_ERROR")]

DISPATCH={"git_push":_git,"powershell_assignment":_ps,"windows_child_path":_win,"mcp_response":_mcp}

def _bounded_json_tree(obj):
    # Reject excessive nesting, non-JSON objects and non-finite numbers.
    # No serialization of custom objects and no traversal of external files.
    import math
    stack=[(obj,0)]
    count=0
    while stack:
        value,depth=stack.pop()
        count+=1
        if count>2500 or depth>12:
            raise ReviewError("input structure exceeds bound")
        if type(value) is dict:
            if len(value)>128 or any(type(k) is not str or len(k)>256 for k in value):
                raise ReviewError("invalid object keys")
            stack.extend((v,depth+1) for v in value.values())
        elif type(value) is list:
            if len(value)>128:
                raise ReviewError("array bound")
            stack.extend((v,depth+1) for v in value)
        elif type(value) is str:
            if len(value)>4096:
                raise ReviewError("string bound")
        elif type(value) is float:
            if not math.isfinite(value):
                raise ReviewError("nonfinite value")
        elif type(value) is int:
            if value.bit_length()>128:
                raise ReviewError("integer bound")
        elif value is not None and type(value) is not bool:
            raise ReviewError("non JSON input")

def review_operations(cases):
    _bounded_json_tree(cases)
    if type(cases) is not list or not 1<=len(cases)<=MAX_CASES:
        raise ReviewError("bounded case array required")
    if len(json.dumps(cases,ensure_ascii=True,allow_nan=False).encode("ascii"))>MAX_BYTES:
        raise ReviewError("serialized input bound")
    results=[]
    for i,case in enumerate(cases,1):
        kind=case.get("kind") if type(case) is dict else None
        if type(kind) is not str or kind not in DISPATCH:
            kind="unsupported"
            issues=[("UNSUPPORTED_INPUT_CONTRACT","UNKNOWN_OPERATION_KIND")]
        else:
            issues=DISPATCH[kind](case)
        findings=[]
        for code,reason in dict.fromkeys(issues):
            guidance,tests=RULES[code]
            findings.append({"rule_code":code,"reason_code":reason,
                "safe_review_guidance":guidance,"regression_test_plan":tests,
                "status":"UNVERIFIED_REVIEW_CANDIDATE_ONLY"})
        status=(HELD if any(f["rule_code"]=="UNSUPPORTED_INPUT_CONTRACT" for f in findings)
                else RISK if findings else NO_RISK)
        results.append({"case_index":i,"kind":kind,"status":status,"findings":findings,
            "source":SOURCES.get(kind),"runtime_validated":False,
            "operation_authorized":False,"executable_command":None})
    return {"schema":SCHEMA,"status":"REVIEW_ONLY_NOT_EXECUTION_APPROVAL",
        "case_count":len(results),"review_required_count":sum(r["status"]!=NO_RISK for r in results),
        "results":results,"input_retained":False,"input_echoed":False,
        "commands_executed":0,"filesystem_paths_accessed":0,"network_requests":0,
        "operating_database_writes":0,"new_approved_rules":0,"auto_promoted":False,
        "production_approved":False}

def review_stdin(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise ReviewError("duplicate JSON property")
            result[k]=v
        return result
    def nonfinite(_):
        raise ReviewError("nonfinite JSON value")
    try:
        if type(raw) is not bytes or not 1<=len(raw)<=MAX_BYTES:
            raise ReviewError("input size bound")
        data=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique,parse_constant=nonfinite)
        return review_operations(data)
    except (ValueError,UnicodeError,RecursionError,OverflowError):
        return {"schema":SCHEMA,"status":"FAIL_CLOSED","reason_code":"INVALID_OR_OVERSIZED_REVIEW_INPUT",
            "results":[],"commands_executed":0,"filesystem_paths_accessed":0,
            "network_requests":0,"operating_database_writes":0,"auto_promoted":False,
            "production_approved":False,"input_echoed":False}
