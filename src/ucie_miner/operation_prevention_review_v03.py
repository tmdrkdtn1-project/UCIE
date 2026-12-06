"""Combined unsigned operation-contract review (four new explicit contexts).

V1/V2 remain immutable. All endpoint, repository and filesystem observations
are caller-supplied metadata, never native attestation or execution authority.
No supplied operation, path, command, or URL is executed, opened or contacted.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

from . import operation_prevention as base
from . import operation_prevention_review_v02 as prior

SCHEMA="UCIE_OPERATION_PREVENTION_CANDIDATE_V03"
BASE_SHA="ebb4955767d7e4846ea5139be1c2eb03aec26c8c51c4a6ceaa9c621f547099de"
PRIOR_SHA="336002fa58ade6043cb0c4f4eb089f5f112f468ddd4b47ac2404dec2545d5898"
GIT_KIND="git_pinned_push"
WIN_KIND="windows_observed_child_path"
GIT_SOURCE={"url":"https://git-scm.com/docs/git-push",
            "scope":"Full source commit OID and single reviewed branch, repository and push endpoint identity claims; no native config, object-type, remote or transport validation."}
WIN_SOURCE={"url":"https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points",
            "scope":"Lexical local path plus explicit observation of each existing ancestor; no filesystem access, handle identity, ACL or race-free resolution."}
RULES={
    "GIT_SOURCE_OBJECT_NOT_BOUND":(
        "Use the reviewed full source commit object ID rather than a mutable branch or abbreviated ID. Independently verify its existence, type and repository before execution.",
        "Compare a fixed object ID against moved source refs, shortened IDs and different full IDs."),
    "GIT_PUSH_ENDPOINT_NOT_BOUND":(
        "Review every effective push endpoint, including rewritten URLs, and require the one expected endpoint in this single-target workflow.",
        "Compare single, missing, changed and multiple effective push destinations."),
    "GIT_REPOSITORY_NOT_BOUND":(
        "Recheck the actual repository identity before reviewing or changing its references.",
        "Compare the expected repository against an independently observed different checkout."),
    "WIN_PATH_REPARSE_REVIEW":(
        "Do not rely on lexical containment across reparse points. Hold the operation until actual handle-based target and ownership checks are complete.",
        "Review reparse observations on ancestors, root and leaf separately."),
    "WIN_PATH_CASE_SENSITIVITY_REVIEW":(
        "Case-insensitive string comparison is insufficient in a case-sensitive directory. Review exact resolved identity.",
        "Compare case-sensitive directory observations and the ordinary case-insensitive control."),
    "WIN_PATH_ANCESTOR_NOT_DIRECTORY":(
        "An existing ancestor must be a directory. Re-observe the full path before using it.",
        "Review a file in an ancestor position and a complete directory chain."),
}

def _hash(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}",value) is not None and value!="0"*64

def _git(case):
    keys=("kind","argv","reviewed_remote","reviewed_destination","observed_old_oid",
          "reviewed_source_oid","reviewed_repository_sha256","observed_repository_sha256",
          "reviewed_push_endpoint_sha256","observed_push_endpoint_sha256s")
    if not base._shape(case,keys):
        return prior._held("EXPLICIT_PINNED_PUSH_METADATA_REQUIRED")
    argv=case["argv"]
    source=case["reviewed_source_oid"]
    old=case["observed_old_oid"]
    endpoints=case["observed_push_endpoint_sha256s"]
    if (type(argv) is not list or not 4<=len(argv)<=10 or argv[:2]!=["git","push"]
            or not all(base._text(x) for x in argv)
            or not base._oid(source) or old is not None and
               (not base._oid(old) or len(old)!=len(source))
            or any(not _hash(case[k]) for k in ("reviewed_repository_sha256",
                  "observed_repository_sha256","reviewed_push_endpoint_sha256"))
            or type(endpoints) is not list or len(endpoints)>8
            or any(not _hash(x) for x in endpoints)):
        return prior._held("INVALID_PINNED_PUSH_OBSERVATION")
    spec=argv[-1]
    forced=spec.startswith("+")
    parts=(spec[1:] if forced else spec).split(":")
    if len(parts)!=2:
        return [("GIT_TARGET_NOT_BOUND","EXPLICIT_SINGLE_BRANCH_REFSPEC_REQUIRED")]
    src,dst=parts
    # V1 reviews flags, remote and destination. Adapt only the source field
    # to a fixed inert branch placeholder, never pass this argv to Git.
    mapped={k:case[k] for k in ("reviewed_remote","reviewed_destination","observed_old_oid")}
    mapped.update(kind="git_push",argv=argv[:-1]+[
        ("+" if forced else "")+"refs/heads/ucie_fixture:"+dst])
    issues=base._git(mapped)
    if not base._oid(src) or src!=source:
        issues.append(("GIT_SOURCE_OBJECT_NOT_BOUND","SOURCE_OID_NOT_EXACTLY_REVIEWED"))
    if case["observed_repository_sha256"]!=case["reviewed_repository_sha256"]:
        issues.append(("GIT_REPOSITORY_NOT_BOUND","REPOSITORY_IDENTITY_MISMATCH"))
    if endpoints!=[case["reviewed_push_endpoint_sha256"]]:
        issues.append(("GIT_PUSH_ENDPOINT_NOT_BOUND","NOT_SINGLE_REVIEWED_PUSH_ENDPOINT"))
    return issues

def _win(case):
    if not base._shape(case,("kind","root","path","observations")):
        return prior._held("EXPLICIT_PATH_CHAIN_OBSERVATION_REQUIRED")
    issues=base._win({k:case[k] for k in ("root","path")}|{"kind":"windows_child_path"})
    if issues:
        return issues
    path=case["path"].replace("\\","/")
    components=path.split("/")
    prefixes=[components[0]+"/"]+["/".join(components[:i]) for i in range(2,len(components)+1)]
    observations=case["observations"]
    if (type(observations) is not list or len(prefixes)>16
            or len(observations)!=len(prefixes)):
        return prior._held("FULL_EXISTING_PATH_CHAIN_REQUIRED")
    for i,(row,prefix) in enumerate(zip(observations,prefixes,strict=True)):
        if (not base._shape(row,("path","is_directory","reparse_point","case_sensitive"))
                or not base._text(row["path"],240)
                or row["path"].replace("\\","/")!=prefix
                or type(row["is_directory"]) is not bool
                or type(row["reparse_point"]) is not bool
                or row["case_sensitive"] is not None and type(row["case_sensitive"]) is not bool):
            return prior._held("PATH_COMPONENT_OBSERVATION_UNBOUND")
        if row["reparse_point"]:
            issues.append(("WIN_PATH_REPARSE_REVIEW","OBSERVED_REPARSE_POINT"))
        if not row["is_directory"]:
            if i<len(prefixes)-1:
                issues.append(("WIN_PATH_ANCESTOR_NOT_DIRECTORY","OBSERVED_NON_DIRECTORY_ANCESTOR"))
            if row["case_sensitive"] is not None:
                return prior._held("CASE_SENSITIVITY_OBSERVATION_NOT_DIRECTORY")
        elif row["case_sensitive"] is True:
            issues.append(("WIN_PATH_CASE_SENSITIVITY_REVIEW","OBSERVED_CASE_SENSITIVE_DIRECTORY"))
        elif row["case_sensitive"] is None:
            return prior._held("DIRECTORY_CASE_SENSITIVITY_UNOBSERVED")
    return issues

def _row(index,kind,issues,source):
    findings=[]
    for code,reason in dict.fromkeys(issues):
        guidance,plan=RULES[code] if code in RULES else base.RULES[code]
        findings.append({"rule_code":code,"reason_code":reason,"safe_review_guidance":guidance,
                         "regression_test_plan":plan,"status":"UNVERIFIED_REVIEW_CANDIDATE_ONLY"})
    return {"case_index":index,"kind":kind,
            "status":base.HELD if any(x["rule_code"]=="UNSUPPORTED_INPUT_CONTRACT" for x in findings)
                     else base.RISK if findings else base.NO_RISK,
            "findings":findings,"source":source.copy(),"runtime_validated":False,
            "operation_authorized":False,"executable_command":None}

def review_operations(cases):
    # V2 performs whole-array bounds and JSON structure validation before
    # any dispatch. Only replace the two explicitly new kinds.
    out=prior.review_operations(cases)
    for index,case in enumerate(cases):
        kind=case.get("kind") if type(case) is dict else None
        if kind==GIT_KIND:
            out["results"][index]=_row(index+1,kind,_git(case),GIT_SOURCE)
        elif kind==WIN_KIND:
            out["results"][index]=_row(index+1,kind,_win(case),WIN_SOURCE)
    out.update(schema=SCHEMA,prior_candidate_sha256=PRIOR_SHA,
               review_required_count=sum(x["status"]!=base.NO_RISK for x in out["results"]),
               repository_identity_verified=False,push_endpoint_verified=False,
               filesystem_identity_verified=False,observation_freshness_verified=False)
    return out

def _failure(reason):
    return {**prior._failure(reason),"schema":SCHEMA}

def review_stdin(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise base.ReviewError("duplicate JSON property")
            result[key]=value
        return result
    def nonfinite(_):
        raise base.ReviewError("nonfinite JSON value")
    try:
        if type(raw) is not bytes or not 1<=len(raw)<=base.MAX_BYTES:
            raise base.ReviewError("input size bound")
        return review_operations(json.loads(raw.decode("utf-8-sig"),
                         object_pairs_hook=unique,parse_constant=nonfinite))
    except (ValueError,UnicodeError,RecursionError,OverflowError):
        return _failure("INVALID_OR_OVERSIZED_REVIEW_INPUT")

def main():
    if len(sys.argv)!=1:
        result=_failure("NO_COMMAND_LINE_ARGUMENTS_SUPPORTED")
    else:
        try:
            directory=Path(__file__).resolve().parent
            for module,filename,pin in ((base,"operation_prevention.py",BASE_SHA),
                                        (prior,"operation_prevention_review_v02.py",PRIOR_SHA)):
                path=directory/filename
                if (Path(module.__file__).resolve()!=path or not path.is_file()
                        or path.is_symlink() or path.is_junction() or path.stat().st_size>128000
                        or hashlib.sha256(path.read_bytes()).hexdigest()!=pin):
                    raise ValueError("reviewed dependency drift")
            result=review_stdin(sys.stdin.buffer.read(base.MAX_BYTES+1))
        except (OSError,ValueError):
            result=_failure("REVIEWED_DEPENDENCY_HELD")
    print(json.dumps(result,sort_keys=True))
    return 2 if result["status"]=="FAIL_CLOSED" else 0

if __name__=="__main__":
    raise SystemExit(main())
