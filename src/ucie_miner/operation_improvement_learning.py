"""Bounded UCIE-owned compositional improvement experiments.

Generate new factor combinations from reviewed contexts, compare a fixed
first-party transformation against V03 and an independently defined
factor oracle, and keep both positive and negative observations. No
external source, arbitrary code generation, real commands, paths or API
calls. A candidate is never the default reviewer or an approved rule.
"""
from __future__ import annotations

from itertools import product
from pathlib import Path
from hashlib import sha256
from contextlib import closing
import json
import sqlite3

from . import operation_prevention as base
from . import operation_prevention_review_v02 as v2
from . import operation_prevention_review_v03 as v3

SCHEMA="UCIE_COMPOSITIONAL_IMPROVEMENT_TRIAL_V01"
POLICY="INDEPENDENT_FINDING_RETENTION_V01"
DOMAINS=("mcp","windows","git","powershell")
BASELINE_SHA="c3e154ce71c6736a2e26255588b9cae669013660af567365b2535d7a65c5e0eb"
COMPARISON_SHA="9a5c15f685e4e0993b3662cc56d885beebe0cefe8cda3bc909f809b8167b8fc3"
FOLLOWUP_SCHEMA="UCIE_COMPOSITIONAL_FOLLOWUP_TRIAL_V02"
FOLLOWUP_SHA="cee48cc6ce4b77c030ebc451c643c962fb3b22ae623e73a196e1386727497ed7"
MAX_HISTORY=9
TABLE="operation_improvement_experience_v01"
DDL=("CREATE TABLE "+TABLE+" (hypothesis_id TEXT PRIMARY KEY NOT NULL, "
     "receipt_json TEXT NOT NULL, receipt_sha256 TEXT NOT NULL)")
HOLD="UNSUPPORTED_INPUT_CONTRACT"
MCP_ERR="MCP_TOOL_EXECUTION_ERROR"
MCP_INVALID="MCP_TOOL_RESULT_INVALID"
WIN_REPARSE="WIN_PATH_REPARSE_REVIEW"
WIN_CASE="WIN_PATH_CASE_SENSITIVITY_REVIEW"
GIT_REPO="GIT_REPOSITORY_NOT_BOUND"
GIT_ENDPOINT="GIT_PUSH_ENDPOINT_NOT_BOUND"
GIT_TARGET="GIT_TARGET_NOT_BOUND"
GIT_FORCE="GIT_UNCONDITIONAL_FORCE"
PS_AUTO="PS_AUTOMATIC_VARIABLE_ASSIGNMENT"
PS_FORCE="PS_FORCE_VARIABLE_WRITE_REVIEW"

class LearningError(ValueError):
    pass

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)

def digest(value):
    return sha256(canonical(value).encode("ascii")).hexdigest()

def _fixture_cases(domain):
    """Independent expectations from authored factors, never scanner output.

    All sixteen cases per domain are deterministic and unique. Existing
    comparison receipts select the context, not executable input or labels.
    """
    rows=[]
    for bits in product((False,True),repeat=4):
        a,b,c,d=bits
        expected=set()
        if domain=="mcp":
            factors=dict(tool_error=a,missing_content=b,invalid_structured=c,wrong_id=d)
            payload={"isError":a}
            if not b:
                payload["content"]=[]
            if c:
                payload["structuredContent"]=[]
            case={"kind":"mcp_tool_response","protocol_version":"2025-11-25",
                  "request_id":1,"response":{"jsonrpc":"2.0","id":"1" if d else 1,"result":payload}}
            if d:
                expected.add("MCP_RESPONSE_ID_MISMATCH")
            else:
                if b or c:
                    expected.add(MCP_INVALID)
                if a:
                    expected.add(MCP_ERR)
        elif domain=="windows":
            factors=dict(ancestor_reparse=a,ancestor_case_sensitive=b,unknown_later_directory=c,leaf_reparse=d)
            paths=("C:/","C:/UCIE_FIXTURE","C:/UCIE_FIXTURE/review","C:/UCIE_FIXTURE/review/item.txt")
            observations=[{"path":p,"is_directory":i!=3,"reparse_point":a if i==1 else d if i==3 else False,
                           "case_sensitive":(b if i==1 else None if i==2 and c else False) if i!=3 else None}
                          for i,p in enumerate(paths)]
            case={"kind":"windows_observed_child_path","root":paths[2],"path":paths[3],"observations":observations}
            if a: expected.add(WIN_REPARSE)
            if b: expected.add(WIN_CASE)
            if c: expected.add(HOLD)
            elif d: expected.add(WIN_REPARSE)
        elif domain=="git":
            factors=dict(malformed_refspec=a,wrong_repository=b,wrong_endpoint=c,force=d)
            ref="refs/heads/fixture"
            oid="a"*40
            case={"kind":"git_pinned_push","argv":["git","push",*(["--force"] if d else []),
                 "origin",oid if a else oid+":"+ref],"reviewed_remote":"origin",
                 "reviewed_destination":ref,"observed_old_oid":"b"*40,"reviewed_source_oid":oid,
                 "reviewed_repository_sha256":"c"*64,"observed_repository_sha256":("d" if b else "c")*64,
                 "reviewed_push_endpoint_sha256":"e"*64,"observed_push_endpoint_sha256s":[("f" if c else "e")*64]}
            if a: expected.add(GIT_TARGET)
            if b: expected.add(GIT_REPO)
            if c: expected.add(GIT_ENDPOINT)
            if d: expected.add(GIT_FORCE)
        elif domain=="powershell":
            factors=dict(engine_name=a,force=b,duplicate_name=c,unsupported_scope=d)
            name="Host" if a else "ucieFixture"
            case={"kind":"powershell_variable_command","command":"Set-Variable",
                  "names":[name,name.upper()] if c else [name],"scope":"env" if d else "Local","force":b}
            if c or d: expected.add(HOLD)
            if not d:
                if a: expected.add(PS_AUTO)
                if b: expected.add(PS_FORCE)
        else:
            raise LearningError("unreviewed experiment domain")
        rows.append({"factors":factors,"case":case,"expected":sorted(expected)})
    if len({digest(r["case"]) for r in rows})!=16:
        raise LearningError("duplicate generated cases")
    return rows

def hypothesis_id(domain):
    return digest([SCHEMA,POLICY,BASELINE_SHA,COMPARISON_SHA,domain,_fixture_cases(domain)])

def _independent_witnesses(case):
    """Construct a typed compositional alternative, not oracle-driven labels.

    Retain only independently interpretable facts from the original input.
    Do not infer across a wrong response correlation, unknown path prefix,
    unsupported scope or invalid Git identity shape.
    """
    kind=case.get("kind") if type(case) is dict else None
    if kind=="mcp_tool_response":
        if (base._shape(case,("kind","protocol_version","request_id","response"))
                and not base._mcp({**case,"kind":"mcp_response"})
                and case["response"]["result"].get("isError") is True):
            return [(MCP_ERR,"CORRELATED_TOOL_EXECUTION_ERROR")]
    elif kind=="windows_observed_child_path":
        if not base._shape(case,("kind","root","path","observations")):
            return []
        if base._win({"kind":"windows_child_path","root":case["root"],"path":case["path"]}):
            return []
        parts=case["path"].replace(chr(92),"/").split("/")
        prefixes=[parts[0]+"/"]+["/".join(parts[:i]) for i in range(2,len(parts)+1)]
        observations=case["observations"]
        if type(observations) is not list or len(prefixes)>16 or len(observations)!=len(prefixes):
            return []
        retained=[]
        for i,(row,prefix) in enumerate(zip(observations,prefixes,strict=True)):
            if (not base._shape(row,("path","is_directory","reparse_point","case_sensitive"))
                    or not base._text(row["path"],240) or row["path"].replace(chr(92),"/")!=prefix
                    or type(row["is_directory"]) is not bool or type(row["reparse_point"]) is not bool
                    or row["case_sensitive"] is not None and type(row["case_sensitive"]) is not bool):
                break
            if row["reparse_point"]:
                retained.append((WIN_REPARSE,"OBSERVED_REPARSE_POINT"))
            if not row["is_directory"]:
                if i<len(prefixes)-1:
                    retained.append(("WIN_PATH_ANCESTOR_NOT_DIRECTORY","OBSERVED_NON_DIRECTORY_ANCESTOR"))
                    break
                if row["case_sensitive"] is not None:
                    break
            elif row["case_sensitive"] is True:
                retained.append((WIN_CASE,"OBSERVED_CASE_SENSITIVE_DIRECTORY"))
            elif row["case_sensitive"] is None:
                break
        return retained
    elif kind=="git_pinned_push":
        if not base._shape(case,("kind","argv","reviewed_remote","reviewed_destination","observed_old_oid",
            "reviewed_source_oid","reviewed_repository_sha256","observed_repository_sha256",
            "reviewed_push_endpoint_sha256","observed_push_endpoint_sha256s")):
            return []
        argv=case["argv"]
        source,old=case["reviewed_source_oid"],case["observed_old_oid"]
        endpoints=case["observed_push_endpoint_sha256s"]
        if (type(argv) is not list or not 4<=len(argv)<=10 or argv[:2]!=["git","push"]
                or not all(base._text(x) for x in argv) or not base._oid(source)
                or old is not None and (not base._oid(old) or len(old)!=len(source))
                or not base._ref(case["reviewed_destination"])
                or not base._text(case["reviewed_remote"],64)
                or base.REMOTE.fullmatch(case["reviewed_remote"]) is None
                or any(not v3._hash(case[k]) for k in ("reviewed_repository_sha256",
                       "observed_repository_sha256","reviewed_push_endpoint_sha256"))
                or type(endpoints) is not list or len(endpoints)>8 or any(not v3._hash(x) for x in endpoints)):
            return []
        retained=[]
        if case["reviewed_repository_sha256"]!=case["observed_repository_sha256"]:
            retained.append((GIT_REPO,"REPOSITORY_IDENTITY_MISMATCH"))
        if endpoints!=[case["reviewed_push_endpoint_sha256"]]:
            retained.append((GIT_ENDPOINT,"NOT_SINGLE_REVIEWED_PUSH_ENDPOINT"))
        # Explicit force remains a review fact even if refspec is malformed.
        if argv[-1].startswith("+") or any(f in ("--force","-f") for f in argv[2:-2]):
            retained.append((GIT_FORCE,"UNCONDITIONAL_FORCE_PRESENT"))
        return retained
    elif kind=="powershell_variable_command":
        if not base._shape(case,("kind","command","names","scope","force")):
            return []
        cmd,names,scope,force=(case[k] for k in ("command","names","scope","force"))
        if (type(cmd) is not str or not cmd.isascii() or cmd.casefold()!="set-variable"
                or type(scope) is not str or not scope.isascii() or scope.casefold() not in v2.SCOPES
                or type(force) is not bool or type(names) is not list or not 1<=len(names)<=8
                or any(type(n) is not str or v2.NAME.fullmatch(n) is None for n in names)):
            return []
        # Only deduplicate already literal names for independent warnings.
        # Original hold remains, and the duplicate input is not authorized.
        dedup=list({n.casefold():n for n in names}.values())
        return v2._ps_command({**case,"names":dedup})
    return []

def _compose(case,row):
    result={**row,"findings":[dict(x) for x in row["findings"]]}
    for code,reason in _independent_witnesses(case):
        if any(x["rule_code"]==code for x in result["findings"]):
            continue
        rules=v3.RULES if code in v3.RULES else v2.NEW_RULES if code in v2.NEW_RULES else base.RULES
        guidance,plan=rules[code]
        result["findings"].append({"rule_code":code,"reason_code":reason,"safe_review_guidance":guidance,
            "regression_test_plan":plan,"status":"UNVERIFIED_REVIEW_CANDIDATE_ONLY"})
    if result["status"]==base.NO_RISK and result["findings"]:
        result["status"]=base.RISK
    return result

def review_candidate(cases):
    """Explicit first-party alternative; not wired into default inspection."""
    out=v3.review_operations(cases)
    results=[_compose(case,row) for case,row in zip(cases,out["results"],strict=True)]
    return {**out,"schema":"UCIE_COMPOSITIONAL_REVIEW_CANDIDATE_V01","results":results,
            "review_required_count":sum(r["status"]!=base.NO_RISK for r in results),
            "production_approved":False,"auto_promoted":False}

def _codes(row):
    if (row["operation_authorized"] is not False or row["runtime_validated"] is not False
            or row["executable_command"] is not None):
        raise LearningError("unsafe reviewer result")
    return sorted({f["rule_code"] for f in row["findings"]})

def _summarize(rows):
    def exact(row,phase):
        return row[phase]==row["expected"] and row[phase+"_status"]==row["expected_status"]
    corrected=sum(not exact(r,"baseline") and exact(r,"candidate") for r in rows)
    regressions=sum(exact(r,"baseline") and not exact(r,"candidate") for r in rows)
    removed=sum(not set(r["baseline"])<=set(r["candidate"]) for r in rows)
    weakened=sum(r["baseline_status"]==base.HELD and r["candidate_status"]!=base.HELD
                 or r["baseline_status"]==base.RISK and r["candidate_status"]==base.NO_RISK for r in rows)
    old=sum(r["baseline"]==r["expected"] and r["baseline_status"]==r["expected_status"] for r in rows)
    new=sum(r["candidate"]==r["expected"] and r["candidate_status"]==r["expected_status"] for r in rows)
    status=("NEW_COMPOSITIONAL_IMPROVEMENT_REVIEW_ONLY" if corrected and new==len(rows)
            and not regressions and not removed and not weakened else
            "COMPOSITIONAL_HYPOTHESIS_HELD_NO_IMPROVEMENT")
    return {"case_count":len(rows),"baseline_exact":old,"candidate_exact":new,
            "corrected_cases":corrected,"regressions":regressions,"removed_finding_cases":removed,
            "weakened_hold_cases":weakened,"status":status}

def evaluate(domain):
    fixtures=_fixture_cases(domain)
    observations=[]
    # One bounded review call per case avoids global batch size coupling.
    for fixture in fixtures:
        case=fixture["case"]
        old=v3.review_operations([case])
        new=review_candidate([case])
        for report in (old,new):
            if (report["case_count"]!=1 or report["production_approved"] is not False
                    or report["auto_promoted"] is not False or any(report[k]!=0 for k in (
                       "commands_executed","filesystem_paths_accessed","network_requests",
                       "operating_database_writes","new_approved_rules"))):
                raise LearningError("unsafe trial result")
        a,b=old["results"][0],new["results"][0]
        expected=fixture["expected"]
        observations.append({"factors":fixture["factors"],"expected":expected,"baseline":_codes(a),
            "candidate":_codes(b),"baseline_status":a["status"],"candidate_status":b["status"],
            "expected_status":base.HELD if HOLD in expected else base.RISK if expected else base.NO_RISK})
    return {"observations":observations,**_summarize(observations)}

def _history_exists(conn):
    row=conn.execute("SELECT type,sql FROM sqlite_master WHERE name=?",(TABLE,)).fetchone()
    if row is None:
        return False
    if (row[0]!="table" or row[1]!=DDL or conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND tbl_name=?",(TABLE,)).fetchone()):
        raise LearningError("unexpected improvement ledger schema")
    return True

def _validate_receipt(receipt):
    from . import p11_closed_loop as p11
    from . import experience_application as exp
    keys={"schema","domain","hypothesis_id","policy","comparison_sha256","baseline_sha256",
          "runtime_identity","implementation_sha256","observed_utc","history_identity_sha256",
          "trial","auto_promoted","production_adopted","independent_qa","upstream_fix_verified","network_requests"}
    if (type(receipt) is not dict or set(receipt)!=keys or receipt["schema"]!=SCHEMA
            or receipt["domain"] not in DOMAINS or receipt["policy"]!=POLICY
            or receipt["comparison_sha256"]!=COMPARISON_SHA or receipt["baseline_sha256"]!=BASELINE_SHA
            or receipt["runtime_identity"]!=exp._REVIEWED_MATRIX_RUNTIME
            or any(not exp._matrix_hex(receipt[k]) for k in ("implementation_sha256","history_identity_sha256"))
            or any(receipt[k] is not False for k in ("auto_promoted","production_adopted","independent_qa","upstream_fix_verified"))
            or type(receipt["network_requests"]) is not int or receipt["network_requests"]!=0):
        raise LearningError("invalid improvement receipt")
    p11._parse(receipt["observed_utc"])
    domain=receipt["domain"]
    if receipt["hypothesis_id"]!=hypothesis_id(domain):
        raise LearningError("changed hypothesis identity")
    trial=receipt["trial"]
    rows=trial["observations"]
    fixtures=_fixture_cases(domain)
    # Frozen vocabulary for this version of the authored fixture families.
    allowed={HOLD,MCP_ERR,MCP_INVALID,"MCP_RESPONSE_ID_MISMATCH","MCP_ENVELOPE_INVALID",
             "MCP_ERROR_RESPONSE_NOT_SUCCESS",WIN_REPARSE,WIN_CASE,"WIN_PATH_ANCESTOR_NOT_DIRECTORY",
             "WIN_AMBIGUOUS_PATH","WIN_OUTSIDE_REVIEWED_ROOT",GIT_REPO,GIT_ENDPOINT,GIT_TARGET,GIT_FORCE,
             "GIT_SOURCE_OBJECT_NOT_BOUND","GIT_IMPLICIT_OR_CANCELED_LEASE","GIT_LEASE_MISMATCH",
             PS_AUTO,PS_FORCE}
    if type(rows) is not list or len(rows)!=16:
        raise LearningError("invalid observation count")
    for row,fixture in zip(rows,fixtures,strict=True):
        if (set(row)!={"factors","expected","baseline","candidate","baseline_status","candidate_status","expected_status"}
                or row["factors"]!=fixture["factors"] or row["expected"]!=fixture["expected"]
                or row["expected_status"]!=(base.HELD if HOLD in fixture["expected"] else
                                           base.RISK if fixture["expected"] else base.NO_RISK)):
            raise LearningError("observation factor mismatch")
        for key in ("baseline","candidate"):
            codes=row[key]
            if (type(codes) is not list or any(type(x) is not str or x not in allowed for x in codes)
                    or codes!=sorted(set(codes)) or row[key+"_status"] not in (base.HELD,base.RISK,base.NO_RISK)):
                raise LearningError("invalid observed rule result")
    if trial!={"observations":rows,**_summarize(rows)}:
        raise LearningError("inconsistent trial arithmetic")
    return receipt["hypothesis_id"]

def history(conn):
    from . import experience_application as exp
    if not _history_exists(conn):
        return []
    rows=conn.execute("SELECT hypothesis_id,receipt_json,receipt_sha256 FROM "+TABLE+
                      " ORDER BY hypothesis_id LIMIT 10").fetchall()
    if len(rows)>MAX_HISTORY:
        raise LearningError("improvement receipt bound exceeded")
    out=[]
    v1=[]
    v2_records=[]
    for hid,raw,sha in rows:
        r=exp._matrix_decode(raw)
        if raw!=canonical(r) or digest(r)!=sha or r.get("hypothesis_id")!=hid:
            raise LearningError("improvement receipt linkage held")
        item={**r,"receipt_sha256":sha}
        if r.get("schema")==SCHEMA:
            if _validate_receipt(r)!=hid:
                raise LearningError("V1 receipt identity held")
            v1.append(item)
        elif r.get("schema")==FOLLOWUP_SCHEMA:
            v2_records.append((hid,r,item))
        else:
            raise LearningError("unknown improvement receipt version")
        out.append(item)
    if len(v1)>4 or len({r["domain"] for r in v1})!=len(v1) or len(v2_records)>5:
        raise LearningError("improvement family bound exceeded")
    if v2_records:
        from . import operation_followup_learning as followup
        for hid,r,item in v2_records:
            if followup.validate(r,v1,FOLLOWUP_SHA)!=hid:
                raise LearningError("follow-up receipt identity held")
        if len({r["domain"] for _,r,_ in v2_records})!=len(v2_records):
            raise LearningError("duplicate follow-up family")
        if any(r["domain"]=="python" for _,r,_ in v2_records):
            matrices=exp._matrix_history(conn)
            if not any(r["receipt_sha256"]==followup.PY_PARENT for r in matrices):
                raise LearningError("historical Python matrix parent held")
    return out

def next_plan(root,comparison,python_review,records):
    """Keep the original plan API and existing family identities intact."""
    original=plan(comparison,records)
    if original is not None:
        return original
    from . import operation_followup_learning as followup
    selected=followup.plan(comparison,python_review,records)
    if selected is not None:
        try:
            followup.source_context(root,FOLLOWUP_SHA)
        except (ValueError,OSError,KeyError,TypeError):
            return None
    return selected


def plan(comparison,records):
    """Use validated prior comparison's observed gaps to order new trials.

    A recorded failure consumes its identity too. New public metadata or
    ordering cannot make an already observed hypothesis novel again.
    """
    if (comparison.get("status")!="OPERATION_COMPARISON_REVIEW_READY_NOT_ADOPTED"
            or comparison.get("recommended_candidate_sha256")!=BASELINE_SHA):
        return None
    rec=comparison["record"]
    if rec["receipt_sha256"]!=COMPARISON_SHA:
        raise LearningError("comparison identity drift")
    seen={r["hypothesis_id"] for r in records}
    candidates=[]
    for row in rec["domains"]:
        domain=row["domain"]
        if domain not in DOMAINS:
            raise LearningError("unknown comparison domain")
        hid=hypothesis_id(domain)
        if hid in seen:
            continue
        # Existing missed-review conditions and then held conditions
        # prioritize domains, not proof of severity or real-world frequency.
        old=row["baseline"]
        candidates.append(((-old["missed_required_review"],-row["candidate"]["held"],domain),
                           {"domain":domain,"hypothesis_id":hid,"policy":POLICY,
                            "prior_missed_review":old["missed_required_review"],
                            "prior_held_conditions":row["candidate"]["held"],"case_count":16}))
    return min(candidates,key=lambda x:x[0])[1] if candidates else None

def _source_context(root):
    from . import experience_application as exp
    # The existing comparison review already verifies the historical files;
    # ensure fixed local module identities before invoking the experiment.
    for module,relative,pin in ((base,exp.OPERATION_BASE_PATH,exp.OPERATION_MATRIX_CONTRACT_SHA),
                                (v2,exp.OPERATION_PRIOR_PATH,exp.OPERATION_PRIOR_SOURCE_SHA),
                                (v3,exp.OPERATION_REVIEW_PATH,BASELINE_SHA)):
        path=root/relative
        if Path(module.__file__).resolve()!=path or any(p.is_symlink() or p.is_junction() for p in
                (root,root/"src",root/"src/ucie_miner",path)):
            raise LearningError("review module identity held")
        if not path.is_file() or path.stat().st_size>128000 or sha256(path.read_bytes()).hexdigest()!=pin:
            raise LearningError("review module source held")
    if exp._matrix_runtime_identity()!=exp._REVIEWED_MATRIX_RUNTIME:
        raise LearningError("runtime review required")

def run_one(root: Path, *, now):
    """One new bounded comparison after existing nominal/matrix work.

    Only the authorized existing P11 DB is used. Lock, validate receipt
    identities, compare one family, then atomically append the exact result.
    The installed reviewer and scheduled task remain unchanged.
    """
    from . import p11_closed_loop as p11
    from . import experience_application as exp
    root=Path(root)
    if root!=root.resolve() or root!=Path(__file__).resolve().parents[2]:
        raise LearningError("exact UCIE installation required")
    db,marker=p11._paths(root)
    if any(p.is_symlink() or p.is_junction() for p in (root,root/"runtime",db,marker)):
        raise LearningError("unsafe P11 boundary")
    with closing(p11._conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        nominal=p11._learning_selection(conn)
        if nominal is not None and nominal["best"] is not None:
            return None
        feedback=exp._p11_feedback_from_connection(conn,include_records=True)
        if not exp._matrix_skill_ready(feedback):
            return None
        matrices=exp._matrix_history(conn)
        records=history(conn)
        if len(records)>=MAX_HISTORY:
            return None
        feedback["operation_matrix_history"]=exp._matrix_summary(matrices)
        review=exp.review_operation_comparisons(root,feedback)
        python_review=exp.review_prevention_comparisons(root,feedback)
        selected=next_plan(root,review,python_review,records)
        if selected is None:
            return None
        _source_context(root)
        domain=selected["domain"]
        shared={"runtime_identity":exp._matrix_runtime_identity(),
                "observed_utc":p11._stamp(now),"history_identity_sha256":digest([
                   exp._matrix_history_fingerprint(feedback,matrices),sorted(r["receipt_sha256"] for r in records)]),
                "auto_promoted":False,"production_adopted":False,
                "independent_qa":False,"upstream_fix_verified":False,"network_requests":0}
        if selected["policy"]==POLICY:
            receipt={"schema":SCHEMA,"domain":domain,"hypothesis_id":selected["hypothesis_id"],
                     "policy":POLICY,"comparison_sha256":COMPARISON_SHA,"baseline_sha256":BASELINE_SHA,
                     "implementation_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
                     "trial":evaluate(domain),**shared}
            hid=_validate_receipt(receipt)
        else:
            from . import operation_followup_learning as followup
            followup.source_context(root,FOLLOWUP_SHA)
            receipt={"schema":FOLLOWUP_SCHEMA,**selected,
                     "implementation_sha256":FOLLOWUP_SHA,"trial":followup.evaluate(domain),**shared}
            hid=followup.validate(receipt,[r for r in records if r["schema"]==SCHEMA],FOLLOWUP_SHA)
        sha=digest(receipt)
        if not _history_exists(conn):
            conn.execute(DDL)
        conn.execute("INSERT INTO "+TABLE+" VALUES(?,?,?)",(hid,canonical(receipt),sha))
        conn.execute("COMMIT")
    return {**receipt,"receipt_sha256":sha}
