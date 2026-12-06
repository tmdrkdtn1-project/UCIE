"""Versioned, bounded follow-ups to actual P11 improvement observations.

One Python alias-ownership hypothesis and four literal-variation transfer
cohorts. The latter verify transfer, not a new algorithm. No input code,
commands, files or remote endpoints are executed. Historical V1 receipts
are never changed, and held parents are not reclassified as successful.
"""
from __future__ import annotations
from copy import deepcopy
from itertools import product
from hashlib import sha256
from pathlib import Path
from . import operation_improvement_learning_v01 as old
from . import static_concurrency_review_v02 as py_base
from . import static_concurrency_review_v03 as py_candidate

SCHEMA="UCIE_COMPOSITIONAL_FOLLOWUP_TRIAL_V02"
PY_POLICY="PYTHON_BOUND_METHOD_ALIAS_V01"
TRANSFER_POLICY="LITERAL_VARIATION_TRANSFER_V01"
V1_SHA="e6d902cb6fa3cd3a5605b35070c02a5298c1af79413a34213d17cd3892d24386"
PY_BASE_SHA="9289c96f4455ab36b413bafdafcf1f3fc5d8262e8efde2fcb92cff152a2dd1fd"
PY_CANDIDATE_SHA="e9c889a755801d9f19156115737bdc4597d0e477e629213264d0a99f1476ecae"
PY_COMPARISON="05ffd582a0c784269e87be037df968426005a53335bb74d96fb8466e6e5c7193"
PY_PARENT="640c2b19b99172695c1467374220e740985e30c0393f4c9776ca5b4861b0d19e"
PY_FIXTURE_SHA="dc90fdd71034e6f69e5b59d5cf131ca84681eb34099850097a9530d65f705f51"
PY_RULE="PY_SCANDIR_SHARED_ITERATOR_RACE"
PY_PARENT_OUTCOME="HISTORICAL_MATRIX_AND_COMPARISON_REVIEW_ONLY"
MAX_HISTORY=9
DOMAINS=old.DOMAINS+("python",)

def python_cases():
    rows=[]
    for raw,bound,copied,thread in product((False,True),repeat=4):
        source="import os, threading\ndef run(path,pool,other):\n"
        source+="    it = "+("os.scandir(path)" if raw else "other")+"\n"
        source+="    op = it.close"+("" if bound else "()")+"\n"
        if copied:
            source+="    copied = op\n"
        value="copied" if copied else "op"
        source+="    "+("threading.Thread(target="+value+")" if thread else "pool.submit("+value+")")+"\n"
        rows.append({"factors":dict(raw_iterator=raw,bound_callable=bound,copied_alias=copied,thread_target=thread),
                     "source":source,"expected":[PY_RULE] if raw and bound else []})
    if old.digest(rows)!=PY_FIXTURE_SHA:
        raise old.LearningError("Python fixed cohort identity changed")
    return rows

def transfer_cases(domain):
    """Deterministic label-preserving changes to reviewed literal fixtures."""
    previous=old._fixture_cases(domain)
    rows=deepcopy(previous)
    for row in rows:
        c=row["case"]
        if domain=="mcp":
            c["request_id"]="ucie-transfer"
            c["response"]["id"]=2 if row["factors"]["wrong_id"] else "ucie-transfer"
        elif domain=="windows":
            def rename(path):
                return "E:/"+path[3:].replace("UCIE_FIXTURE","UCIE_TRANSFER")
            c["root"],c["path"]=rename(c["root"]),rename(c["path"])
            for obs in c["observations"]:
                obs["path"]=rename(obs["path"])
        elif domain=="git":
            c["argv"][-2]="transferRemote"
            c["argv"][-1]=c["argv"][-1].replace("a"*40,"1"*40).replace("refs/heads/fixture","refs/heads/transfer")
            c["reviewed_remote"]="transferRemote"
            c["reviewed_destination"]="refs/heads/transfer"
            c["reviewed_source_oid"]="1"*40
            c["observed_old_oid"]="2"*40
            c["reviewed_repository_sha256"]="3"*64
            c["observed_repository_sha256"]=("4" if row["factors"]["wrong_repository"] else "3")*64
            c["reviewed_push_endpoint_sha256"]="5"*64
            c["observed_push_endpoint_sha256s"]=[("6" if row["factors"]["wrong_endpoint"] else "5")*64]
        elif domain=="powershell":
            name="PID" if row["factors"]["engine_name"] else "ucieTransfer"
            # Use a different literal spelling for duplicate names.
            c["names"]=[name,name.lower() if name.isupper() else name.upper()] if row["factors"]["duplicate_name"] else [name]
            c["scope"]="env" if row["factors"]["unsupported_scope"] else "Script"
        else:
            raise old.LearningError("unknown transfer domain")
    new={old.digest(r["case"]) for r in rows}
    if len(new)!=16 or new & {old.digest(r["case"]) for r in previous}:
        raise old.LearningError("transfer cohort duplicates")
    return rows

def fixtures(domain):
    return python_cases() if domain=="python" else transfer_cases(domain)

def _selection(domain,parent):
    if domain=="python":
        if parent is not None:
            raise old.LearningError("Python parent must be fixed matrix")
        parent_sha,parent_outcome=PY_PARENT,PY_PARENT_OUTCOME
        policy,comparison,baseline,candidate=PY_POLICY,PY_COMPARISON,PY_BASE_SHA,PY_CANDIDATE_SHA
    else:
        if (parent is None or parent["domain"]!=domain or parent["schema"]!=old.SCHEMA
                or parent["implementation_sha256"]!=V1_SHA):
            raise old.LearningError("transfer parent not exact reviewed V1")
        raw={k:v for k,v in parent.items() if k!="receipt_sha256"}
        if old._validate_receipt(raw)!=parent["hypothesis_id"] or old.digest(raw)!=parent["receipt_sha256"]:
            raise old.LearningError("transfer parent digest held")
        parent_sha,parent_outcome=parent["receipt_sha256"],parent["trial"]["status"]
        policy,comparison,baseline,candidate=TRANSFER_POLICY,old.COMPARISON_SHA,old.BASELINE_SHA,V1_SHA
    fields={"domain":domain,"policy":policy,"parent_receipt_sha256":parent_sha,"parent_outcome":parent_outcome,
            "comparison_sha256":comparison,"baseline_sha256":baseline,"candidate_sha256":candidate}
    hid=old.digest([SCHEMA,fields,fixtures(domain)])
    return {**fields,"hypothesis_id":hid}

def plan(comparison,python_review,records):
    """Held candidate parents get priority; a transfer never clears a hold."""
    seen={r["hypothesis_id"] for r in records}
    candidates=[]
    if (comparison.get("status")=="OPERATION_COMPARISON_REVIEW_READY_NOT_ADOPTED"
            and comparison.get("recommended_candidate_sha256")==old.BASELINE_SHA):
        for parent in records:
            if parent.get("schema")!=old.SCHEMA or parent.get("implementation_sha256")!=V1_SHA:
                continue
            if parent["trial"]["baseline_exact"]==16 and parent["trial"]["candidate_exact"]==16:
                continue
            sel=_selection(parent["domain"],parent)
            if sel["hypothesis_id"] in seen:
                continue
            failed=16-parent["trial"]["candidate_exact"]
            # Prefer actual failed candidate cases, then prior baseline gaps.
            candidates.append(((0 if failed else 2,-failed,
                 parent["trial"]["baseline_exact"],parent["domain"]),sel))
    if (python_review.get("status")=="PREVENTION_COMPARISON_REVIEW_READY_NOT_ADOPTED"
            and python_review.get("parent_matrix_receipt_linked") is True
            and python_review.get("recommended_candidate_sha256")==PY_BASE_SHA
            and python_review["items"][-1]["receipt_sha256"]==PY_COMPARISON):
        sel=_selection("python",None)
        if sel["hypothesis_id"] not in seen:
            candidates.append(((1,0,0,"python"),sel))
    return min(candidates,key=lambda x:x[0])[1] if candidates else None

def _py_observation(scanner,source):
    result=scanner.inspect_python_scandir_source(source)
    if (result["source_sha256"]!=sha256(source.encode("utf-8")).hexdigest()
            or result["parser_executed_supplied_code"] is not False
            or result["production_approved"] is not False
            or any(result[k]!=0 for k in ("approved_rules","source_files_read","persistent_writes"))
            or result["finding_count"]!=len(result["findings"])
            or any(f["pattern_code"]!=PY_RULE or f["runtime_bug_reproduced"] is not False
                   for f in result["findings"])):
        raise old.LearningError("unsafe Python scan receipt")
    codes=sorted({f["pattern_code"] for f in result["findings"]})
    return codes,old.base.RISK if codes else old.base.NO_RISK

def evaluate(domain):
    observations=[]
    for row in fixtures(domain):
        if domain=="python":
            a,astatus=_py_observation(py_base,row["source"])
            b,bstatus=_py_observation(py_candidate,row["source"])
        else:
            case=row["case"]
            results=(old.v3.review_operations([case]),old.review_candidate([case]))
            for result in results:
                if (result["case_count"]!=1 or result["production_approved"] is not False
                        or result["auto_promoted"] is not False or any(result[k]!=0 for k in
                        ("commands_executed","filesystem_paths_accessed","network_requests",
                         "operating_database_writes","new_approved_rules"))):
                    raise old.LearningError("unsafe transfer receipt")
            a,b=(old._codes(r["results"][0]) for r in results)
            astatus,bstatus=(r["results"][0]["status"] for r in results)
        expected=row["expected"]
        observations.append({"factors":row["factors"],"expected":expected,"baseline":a,"candidate":b,
            "baseline_status":astatus,"candidate_status":bstatus,
            "expected_status":old.base.HELD if old.HOLD in expected else old.base.RISK if expected else old.base.NO_RISK})
    return {"observations":observations,**old._summarize(observations)}

def validate(receipt,parents,implementation_sha):
    from . import p11_closed_loop as p11
    from . import experience_application as exp
    domain=receipt.get("domain")
    if domain not in DOMAINS:
        raise old.LearningError("unreviewed follow-up domain")
    parent=None if domain=="python" else next((r for r in parents
        if r.get("schema")==old.SCHEMA and r.get("receipt_sha256")==receipt.get("parent_receipt_sha256")),None)
    selection=_selection(domain,parent)
    keys=set(selection)|{"schema","runtime_identity","implementation_sha256","observed_utc",
        "history_identity_sha256","trial","auto_promoted","production_adopted","independent_qa",
        "upstream_fix_verified","network_requests"}
    if (set(receipt)!=keys or receipt["schema"]!=SCHEMA
            or any(receipt[k]!=v for k,v in selection.items())
            or receipt["runtime_identity"]!=exp._REVIEWED_MATRIX_RUNTIME
            or receipt["implementation_sha256"]!=implementation_sha
            or not exp._matrix_hex(receipt["history_identity_sha256"])
            or any(receipt[k] is not False for k in ("auto_promoted","production_adopted","independent_qa","upstream_fix_verified"))
            or type(receipt["network_requests"]) is not int or receipt["network_requests"]!=0):
        raise old.LearningError("invalid follow-up receipt")
    p11._parse(receipt["observed_utc"])
    rows=receipt["trial"]["observations"]
    allowed={PY_RULE} if domain=="python" else {
        old.HOLD,old.MCP_ERR,old.MCP_INVALID,"MCP_RESPONSE_ID_MISMATCH","MCP_ENVELOPE_INVALID",
        "MCP_ERROR_RESPONSE_NOT_SUCCESS",old.WIN_REPARSE,old.WIN_CASE,"WIN_PATH_ANCESTOR_NOT_DIRECTORY",
        "WIN_AMBIGUOUS_PATH","WIN_OUTSIDE_REVIEWED_ROOT",old.GIT_REPO,old.GIT_ENDPOINT,old.GIT_TARGET,old.GIT_FORCE,
        "GIT_SOURCE_OBJECT_NOT_BOUND","GIT_IMPLICIT_OR_CANCELED_LEASE","GIT_LEASE_MISMATCH",old.PS_AUTO,old.PS_FORCE}
    if type(rows) is not list or len(rows)!=16:
        raise old.LearningError("invalid follow-up observations")
    for row,fixture in zip(rows,fixtures(domain),strict=True):
        expected=fixture["expected"]
        if (set(row)!={"factors","expected","baseline","candidate","baseline_status","candidate_status","expected_status"}
                or row["factors"]!=fixture["factors"] or row["expected"]!=expected
                or row["expected_status"]!=(old.base.HELD if old.HOLD in expected else old.base.RISK if expected else old.base.NO_RISK)):
            raise old.LearningError("follow-up factors changed")
        for key in ("baseline","candidate"):
            codes=row[key]
            if (type(codes) is not list or any(type(x) is not str or x not in allowed for x in codes)
                    or codes!=sorted(set(codes)) or row[key+"_status"] not in (old.base.HELD,old.base.RISK,old.base.NO_RISK)):
                raise old.LearningError("invalid follow-up classification")
    if receipt["trial"]!={"observations":rows,**old._summarize(rows)}:
        raise old.LearningError("follow-up totals changed")
    return selection["hypothesis_id"]

def source_context(root,implementation_sha):
    from . import experience_application as exp
    for module,filename,pin in ((old,"operation_improvement_learning_v01.py",V1_SHA),
            (py_base,"static_concurrency_review_v02.py",PY_BASE_SHA),
            (py_candidate,"static_concurrency_review_v03.py",PY_CANDIDATE_SHA)):
        path=root/"src/ucie_miner"/filename
        if (Path(module.__file__).resolve()!=path or not path.is_file()
                or any(p.is_symlink() or p.is_junction() for p in (root,root/"src",root/"src/ucie_miner",path))
                or not 1<=path.stat().st_size<=128000 or sha256(path.read_bytes()).hexdigest()!=pin):
            raise old.LearningError("follow-up source drift")
    here=root/"src/ucie_miner/operation_followup_learning.py"
    if (Path(__file__).resolve()!=here or here.is_symlink() or here.is_junction()
            or not 1<=here.stat().st_size<=128000 or sha256(here.read_bytes()).hexdigest()!=implementation_sha):
        raise old.LearningError("follow-up implementation drift")
    old._source_context(root)
    if exp._matrix_runtime_identity()!=exp._REVIEWED_MATRIX_RUNTIME:
        raise old.LearningError("follow-up runtime changed")
