"""P8 bridge: inspect real UCIE experience and test a better query on *real UCIE public ledgers*.

This module bridges the first P8 saved experiment to a meaningful next
question: does the UCIE-authored composite hash lookup preserve exact answers
and reduce work on W04's already source-linked public review metadata?

It is read-only. It DOES NOT benchmark the full W04 substring search API,
apply an index to production, reclassify public leads as verified skills,
import any private project information, use a remote API, or write to the
operating database. No P8 experiment is automatically repeated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from .verification_handoff import _checked_handoff
from .experience_evolution import (
    _load_events, _workload_id, WORKLOADS, GENESIS,
    OWNER_OBSERVED_REFERENCE, EvolutionError,
)
from .public_candidate_staging import MAX_ROWS
from .library_entry import build_library_entry
from .verification_handoff import prepare_verification_handoff

SCHEMA = "UCIE_P8_EXPERIENCE_TO_REAL_CATALOG_BRIDGE_V1"
MAX_CATALOG_ROWS = MAX_ROWS
MIN_QUERIES, MAX_QUERIES = 8, 96
MAX_REPEATS = 5
MISSING_PURPOSE = "P8_SYNTHETIC_MISSING_EXACT_KEY"


class ExperienceApplicationError(ValueError):
    pass


def experience_library_preview(root: Path) -> dict:
    """Read and verify the original P8 hash chain; do not re-run experiments."""
    events = _load_events(root)
    entries = []
    for event in events:
        receipt = event["receipt"]
        baseline = receipt["baseline_operations"]
        candidate = receipt["candidate_operations"]
        entries.append({
            "library_item_id": event["event_sha256"],
            "kind": "UCIE_EXPERIENCE",
            "experiment_id": receipt["experiment_id"],
            "workload_id": _workload_id(receipt["rows"], receipt["queries"]),
            "dataset_sha256": receipt["dataset_sha256"],
            "source": "UCIE_FIRST_PARTY_SYNTHETIC_EXECUTION",
            "sequence": event["seq"],
            "prev_hash": event["prev_hash"],
            "baseline_operations": baseline,
            "index_build_and_lookup_operations": candidate,
            "operation_reduction_percent": round(
                100.0 * (baseline - candidate) / baseline, 3),
            "baseline_median_ns": receipt["baseline_median_ns"],
            "candidate_median_ns": receipt["candidate_median_ns"],
            "same_workload_runtime_ratio_diagnostic": round(
                receipt["baseline_median_ns"] / receipt["candidate_median_ns"], 3)
                if receipt["candidate_median_ns"] > 0 else None,
            "exact_results_equivalent": receipt["result_equivalent"],
            "decision": receipt["decision"],
            "provenance": "LOCAL_P8_HASH_CHAIN_NOT_THIRD_PARTY_ATTESTATION",
            "real_library_benefit_verified": False,
            "independent_qa": False,
            "production_adopted": False,
        })
    used = {(e["receipt"]["rows"], e["receipt"]["queries"]) for e in events}
    next_case = next((x for x in WORKLOADS if x not in used), None)
    hold = bool(events) and events[-1]["receipt"]["decision"] != (
        "SYNTHETIC_CANDIDATE_WORTH_MORE_TESTING")
    next_case = None if hold else next_case
    return {
        "schema": SCHEMA,
        "status": ("EXPERIENCE_REQUIRES_REVIEW_NO_GO" if hold else
                   "P8_HASH_CHAIN_EXPERIENCE_SEARCHABLE_NO_GO"),
        "shelf": "UCIE_EXPERIENCE",
        "recorded_experiments": len(entries),
        "last_event_sha256": events[-1]["event_sha256"] if events else GENESIS,
        "items": entries,
        "next_unexecuted_workload": (
            {"rows": next_case[0], "queries": next_case[1]}
            if next_case else None),
        "owner_observed_reference": OWNER_OBSERVED_REFERENCE,
        "historical_w08_reference_counted_as_recorded": False,
        "time_samples_comparable_only_within_same_workload": True,
        "source_ledger_modified": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "other_projects_accessed": False,
        "auto_promoted": False,
        "v1_accepted": False,
    }


def _normalized_catalog_tasks(handoff: dict) -> tuple[tuple[str, str, str, str, str], ...]:
    """Use exactly the same source-linkage validator and W02 contract as W04."""
    complete, tasks = _checked_handoff(handoff)
    if not complete:
        return ()
    if len(tasks) > MAX_CATALOG_ROWS:
        raise ExperienceApplicationError("unbounded public review candidate count")
    rows = []
    for task in tasks:
        if (type(task) is not dict or type(task.get("source")) is not str
                or type(task.get("reference")) is not str
                or type(task.get("pattern_code")) is not str
                or type(task.get("evidence_sha256")) is not str):
            raise ExperienceApplicationError("incomplete public source-linked task")
        kind = ("PREVENTION_RULE" if task.get("stage6_candidate") is not None
                else "PUBLIC_TECHNICAL_EVIDENCE")
        entry = build_library_entry({
            "kind": kind,
            "source_id": "repo:" + task["source"],
            "evidence_reference": task["reference"],
            "evidence_sha256": task["evidence_sha256"],
            "purpose_code": task["pattern_code"],
            "version_scope": "UNDETERMINED",
            "dependencies": [],
        })
        if task.get("skill_id") != entry["skill_profile"]:
            raise ExperienceApplicationError("source skill profile mismatch")
        rows.append((
            entry["source_id"], entry["domain"], entry["kind"],
            entry["purpose_code"], entry["library_item_id"],
        ))
    rows.sort()
    return tuple(rows)


def benchmark_linked_public_catalog(handoff: dict, *,
                                    queries: int = 32,
                                    repeats: int = 3) -> dict:
    """Compare baseline and index for the SAME exact-key public W04 metadata.

    Does not modify the P8 synthetic ledger or run public source code. Index
    creation is INCLUDED in measured operations and elapsed time.
    """
    if (type(queries) is not int or not MIN_QUERIES <= queries <= MAX_QUERIES
            or type(repeats) is not int or not 1 <= repeats <= MAX_REPEATS):
        raise ExperienceApplicationError("unbounded catalog workload")
    catalog = _normalized_catalog_tasks(handoff)
    if not catalog:
        return {
            "schema": SCHEMA,
            "status": "NO_COMPLETE_SOURCE_LINKED_PUBLIC_CATALOG_NO_GO",
            "real_public_catalog_items": 0,
            "experiments_run": 0, "network_requests": 0,
            "operating_database_writes": 0,
            "production_index_applied": False, "v1_accepted": False,
        }
    # Fixed UCIE-created test keys. All successful keys come from the
    # *already approved metadata contract*, never arbitrary upstream text.
    keys = tuple(sorted({row[:4] for row in catalog}))
    requests = []
    for i in range(queries):
        key = keys[i % len(keys)]
        if i % 7 == 0:
            key = (*key[:3], MISSING_PURPOSE)
        requests.append(key)
    baseline_times = []
    candidate_times = []
    mismatch_count = 0
    hits = 0
    for repeat in range(repeats):
        start = perf_counter_ns()
        expected = [
            tuple(row[4] for row in catalog if row[:4] == key)
            for key in requests
        ]
        baseline_times.append(max(0, perf_counter_ns() - start))
        start = perf_counter_ns()
        index = {}
        for row in catalog:
            index.setdefault(row[:4], []).append(row[4])
        actual = [
            tuple(index.get(key, ()))
            for key in requests
        ]
        candidate_times.append(max(0, perf_counter_ns() - start))
        mismatch_count += sum(a != b for a, b in zip(expected, actual))
        if repeat == 0:
            hits = sum(bool(item) for item in expected)
    op_baseline = len(catalog) * queries
    op_indexed = len(catalog) + queries
    digest = hashlib.sha256(json.dumps(
        catalog, ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")).hexdigest()
    return {
        "schema": SCHEMA,
        "status": ("REAL_PUBLIC_METADATA_EXACT_QUERY_EQUIVALENT_UNAPPROVED"
                   if mismatch_count == 0 else
                   "REAL_PUBLIC_METADATA_QUERY_MISMATCH_HOLD"),
        "test_kind": "EXISTING_UCIE_APPROVED_PUBLIC_REVIEW_METADATA_ONLY",
        "public_catalog_sha256": digest,
        "real_public_catalog_items": len(catalog),
        "unique_exact_keys": len(keys),
        "query_count": queries,
        "matched_query_count": hits,
        "missing_query_count": queries - hits,
        "repetitions": repeats,
        "mismatched_query_results": mismatch_count,
        "baseline_scan_operations": op_baseline,
        "candidate_index_build_and_lookup_operations": op_indexed,
        "operation_reduction": op_baseline - op_indexed,
        "baseline_median_ns": int(median(baseline_times)),
        "candidate_median_ns": int(median(candidate_times)),
        "time_guaranteed_faster": False,
        "full_w04_substring_search_benchmarked": False,
        "limited_to_exact_source_domain_kind_purpose_queries": True,
        "upstream_code_executed": False,
        "approved_or_exportable_items": 0,
        "production_index_applied": False,
        "automatic_learning_or_promotion": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "experience_ledger_writes": 0,
        "v1_accepted": False,
    }


def benchmark_existing_ucie_public_catalog(root: Path, *,
                                           queries: int = 32,
                                           repeats: int = 3) -> dict:
    """Re-use the current W04 Stage10/12/15 validated read-only handoff."""
    if (not isinstance(root, Path) or root.name.casefold() != "ucie"
            or root.is_symlink() or not root.is_dir()):
        raise ExperienceApplicationError("only dedicated UCIE root allowed")
    handoff = prepare_verification_handoff(root)
    return benchmark_linked_public_catalog(handoff, queries=queries, repeats=repeats)


def summarize_p11_feedback(history: list[dict]) -> dict:
    """Turn existing P11 synthetic observations into useful next-test choices.

    The existing gate validates metrics and preserves any failed recipe's hold.
    Unlike the legacy modulo-of-successes policy, an advisory choice covers an
    unobserved nominal workload before repeating one. A covered matrix calls
    for a transfer/new hypothesis, not an invented upstream improvement.
    Historical records have no recipe-source hash, so equal nominal workloads
    are not claimed to be identical binaries or independently validated trials.
    """
    from .capability_trials import RECIPES
    from .p11_closed_loop import WORKLOADS as sizes
    from .p11_improvement_gate import classify_existing, GOOD

    successes, held = classify_existing(history)
    counts = {recipe: {size: 0 for size in sizes} for recipe in RECIPES}
    accepted = {recipe: set() for recipe in RECIPES}
    for row in history:
        recipe, size = row["recipe"], row["workload"]
        counts[recipe][size] += 1
        if row["hypothesis_status"] == GOOD:
            accepted[recipe].add(size)
    recipes = []
    for recipe, (_, recipe_id) in RECIPES.items():
        completed = sorted(accepted[recipe])
        missing = [size for size in sizes if size not in completed]
        legacy = sizes[successes[recipe] % len(sizes)]
        if recipe in held:
            action, next_size = "REVIEW_FAILED_TRIAL_BEFORE_RETEST", None
        elif missing:
            action, next_size = "TEST_UNOBSERVED_NOMINAL_WORKLOAD", missing[0]
        else:
            action, next_size = "SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER", None
        observed = sum(counts[recipe].values())
        distinct = sum(bool(n) for n in counts[recipe].values())
        recipes.append({
            "purpose_code": recipe, "recipe_id": recipe_id,
            "recorded_experiments": observed,
            "distinct_nominal_workloads": distinct,
            "additional_observations_same_nominal_workload": observed - distinct,
            "positive_nominal_workloads": completed,
            "unobserved_positive_workloads": missing,
            "held_by_existing_gate": recipe in held,
            "legacy_next_workload_if_not_held": None if recipe in held else legacy,
            "legacy_choice_repeats_positive_workload": recipe not in held and legacy in completed,
            "recommended_next_action": action, "recommended_workload": next_size,
        })
    # A failed recipe is not eligible for a positive recommendation; other
    # recipes can still be evaluated. Transfer is already an existing engine.
    covered = [r for r in recipes if r["recommended_next_action"] ==
               "SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER"]
    return {
        "schema": SCHEMA, "feedback_scope": "P11_LOCAL_SYNTHETIC_HISTORY_ONLY",
        "status": "P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED",
        "recorded_experiments": len(history),
        "distinct_nominal_workload_cells": sum(r["distinct_nominal_workloads"] for r in recipes),
        "possible_nominal_workload_cells": len(RECIPES) * len(sizes),
        "additional_observations_same_nominal_workload": sum(
            r["additional_observations_same_nominal_workload"] for r in recipes),
        "legacy_repeated_workload_choices": sum(r["legacy_choice_repeats_positive_workload"] for r in recipes),
        "advisory_repeated_positive_workload_choices": 0,
        "recipes": recipes,
        "existing_real_catalog_transfer_available": any(
            r["purpose_code"] == "SKILL_TEST_AUTOMATION" for r in covered),
        "workload_identity_scope": "RECIPE_LABEL_AND_ROW_COUNT_FIXED_P11_24_QUERIES_2_REPEATS",
        "historical_recipe_source_version_attested": False,
        "historical_trials_rerun": 0, "worker_policy_changed": False,
        "upstream_fix_verified": False, "production_adopted": False,
        "network_requests": 0, "operating_database_writes": 0,
        "experience_ledger_writes": 0, "auto_promoted": False,
        "v1_accepted": False,
    }


def p11_feedback_preview(root: Path, *, include_records: bool = False,
                         include_operation_matrices: bool = False,
                         include_compositional_trials: bool = False) -> dict:
    """Use ONE existing P11 read-only SQLite snapshot, never a new trial.

    Verify joined public identity and the original deterministic P11 receipt
    hash where it can be reconstructed. The digest is not an independent
    attestation and cannot establish historical executable source identity.
    """
    from contextlib import closing
    import re
    import sqlite3
    from .capability_trials import RECIPES
    from .p11_closed_loop import (
        _paths, enabled, _parse, MAX_LEADS, SOURCES, PRIORITIES, RECIPES as routes,
    )
    from .public_discovery import CATEGORIES
    from .p11_improvement_gate import classify_existing

    if any(type(x) is not bool for x in (include_records,include_operation_matrices,include_compositional_trials)):
        raise ExperienceApplicationError("explicit bounded record projection flag required")
    root = Path(root)
    if root.resolve() != Path(__file__).resolve().parents[2]:
        raise ExperienceApplicationError("dedicated current UCIE installation required")
    db, marker = _paths(root)
    if any(p.is_symlink() or p.is_junction() for p in (root, root/"runtime", db, marker)):
        raise ExperienceApplicationError("unsafe P11 feedback file boundary")
    if not enabled(root):
        return {**summarize_p11_feedback([]), "status": "P11_FEEDBACK_NOT_ENABLED",
                "recipes": [], "receipt_hash_matches": 0, "receipt_hash_unmatched": 0,
                "recommendations_available": False}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=1)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        result=_p11_feedback_from_connection(conn,include_records=include_records)
        if include_operation_matrices:
            try:
                result["operation_matrix_history"]=_matrix_summary(_matrix_history(conn))
            except (ValueError,OSError,sqlite3.Error,KeyError,TypeError):
                result["operation_matrix_history"]=None
                result["operation_matrix_history_status"]="MATRIX_RECEIPT_LINKAGE_HELD"
        if include_compositional_trials:
            try:
                from .operation_improvement_learning import history
                result["compositional_trial_history"]=history(conn)
            except (ValueError,OSError,sqlite3.Error,KeyError,TypeError):
                result["compositional_trial_history"]=None
        return result


def _p11_feedback_from_connection(conn, *, include_records: bool = False) -> dict:
    """Same P11 receipt validation for reader and proposed learner.

    Caller owns a consistent SQLite transaction. No transaction or writes
    are opened here; the operating-root reader retains its original guard.
    """
    import re
    from .capability_trials import RECIPES
    from .p11_closed_loop import _parse, MAX_LEADS, SOURCES, PRIORITIES, RECIPES as routes
    from .public_discovery import CATEGORIES
    from .p11_improvement_gate import classify_existing
    if type(include_records) is not bool:
        raise ExperienceApplicationError("invalid record projection")
    for table in ("leads", "experience"):
        found=conn.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchone()
        if found is None or found[0] != "table":
            raise ExperienceApplicationError("P11 feedback requires existing tables")
    if conn.execute("SELECT COUNT(*) FROM experience").fetchone()[0] > MAX_LEADS:
        raise ExperienceApplicationError("P11 feedback exceeds history bound")
    records = conn.execute("""
        SELECT e.source,e.pr_number,e.recipe,e.workload,e.baseline_ops,
               e.candidate_ops,e.exact_equal,e.hypothesis_status,e.observed_at,
               e.receipt_sha256,l.commit_sha,l.title_sha256,l.tags,l.reviewed,
               l.observed_at AS lead_observed
        FROM experience e LEFT JOIN leads l
          ON e.source=l.source AND e.pr_number=l.pr_number
        ORDER BY e.source,e.pr_number
    """).fetchall()
    fields = ("recipe","workload","baseline_ops","candidate_ops","exact_equal","hypothesis_status")
    history = [{key:r[key] for key in fields} for r in records]
    classify_existing(history)
    matching = 0
    seen = set()
    items = []
    for r in records:
        identity = (r["source"],r["pr_number"])
        if (r["source"] not in SOURCES or type(r["pr_number"]) is not int
                or r["pr_number"] < 1 or identity in seen or r["reviewed"] != 1
                or type(r["commit_sha"]) is not str
                or re.fullmatch("[0-9a-f]{40}",r["commit_sha"]) is None
                or any(type(r[k]) is not str or re.fullmatch("[0-9a-f]{64}",r[k]) is None
                       for k in ("title_sha256","receipt_sha256"))
                or type(r["tags"]) is not str or len(r["tags"]) > 300
                or _parse(r["observed_at"]) < _parse(r["lead_observed"])):
            raise ExperienceApplicationError("unlinked P11 feedback identity")
        seen.add(identity)
        tags=json.loads(r["tags"])
        if (type(tags) is not list or any(type(t) is not str or t not in CATEGORIES for t in tags)
                or len(tags)!=len(set(tags))
                or next((routes[t] for t in PRIORITIES if t in tags),None)!=r["recipe"]):
            raise ExperienceApplicationError("P11 feedback recipe attribution mismatch")
        workload_hash=hashlib.sha256(json.dumps(
            ["UCIE_SYNTHETIC_RECIPE_V1",r["recipe"],r["workload"],24],
            separators=(",",":")).encode("ascii")).hexdigest()
        receipt={
            "source":r["source"],"pr_number":r["pr_number"],
            "merge_sha":r["commit_sha"],"title_sha256":r["title_sha256"],
            "recipe_id":RECIPES[r["recipe"]][1],"workload_sha256":workload_hash,
            "exact_equal":bool(r["exact_equal"]),"baseline_ops":r["baseline_ops"],
            "candidate_ops":r["candidate_ops"],"review_status":r["hypothesis_status"],
        }
        digest=hashlib.sha256(json.dumps(receipt,sort_keys=True,
            separators=(",",":"),ensure_ascii=True).encode("ascii")).hexdigest()
        matching += digest==r["receipt_sha256"]
        if include_records and digest==r["receipt_sha256"]:
            items.append({
                "experience_id": digest,
                "kind": "UCIE_FIRST_PARTY_EXPERIENCE",
                "purpose_code": r["recipe"],
                "recipe_id": RECIPES[r["recipe"]][1],
                "public_cue_source_id": "repo:"+r["source"],
                "public_cue_url": f"https://github.com/{r['source']}/pull/{r['pr_number']}",
                "public_cue_revision": r["commit_sha"],
                "public_cue_reference": f"pr:{r['pr_number']}:{r['commit_sha']}",
                "observed_utc": r["observed_at"],
                "workload_sha256": workload_hash,
                "synthetic_rows": r["workload"], "queries": 24, "repetitions": 2,
                "baseline_operations": r["baseline_ops"],
                "candidate_operations_including_setup": r["candidate_ops"],
                "exact_result_equivalence": bool(r["exact_equal"]),
                "historical_status": r["hypothesis_status"],
                "test_scope": "UCIE_AUTHORED_SYNTHETIC_WORKLOAD_ONLY",
                "historical_executable_source_version": "NOT_ATTESTED",
                "public_source_rights": "NOT_INDEPENDENTLY_VERIFIED",
                "independent_qa": False, "upstream_fix_verified": False,
                "human_approved": False, "export_allowed": False,
            })
    # Never use a non-matching historical receipt to decide a new workload.
    if matching != len(records):
        return {**summarize_p11_feedback([]), "status":"P11_FEEDBACK_RECEIPT_LINKAGE_HELD",
                "recorded_experiments":len(records),"recipes":[],
                "receipt_hash_matches":matching,"receipt_hash_unmatched":len(records)-matching,
                "recommendations_available":False}
    return {**summarize_p11_feedback(history),
            "receipt_hash_matches":matching,"receipt_hash_unmatched":0,
            "recommendations_available":True,
            **({"experience_items":items} if include_records else {})}


def search_p11_experience_library(root: Path, *, query: str = "", source: str = "",
                                  limit: int = 10, offset: int = 0,
                                  include_transfer_observation: bool = False,
                                  include_operation_matrices: bool = False,
                                  include_prevention_comparisons: bool = False,
                                  include_operation_comparisons: bool = False,
                                  include_compositional_trials: bool = False) -> dict:
    """Existing Local V1 library projection of validated P11 history.

    Exact receipt identity, recipe identity or curated search words only.
    Public PR references are cues for the first-party experiment; they are
    not evidence that the experiment reproduced or fixed that upstream PR.
    No new database, source fetch or experiment is performed.
    """
    import re
    from .capability_trials import RECIPES
    from .p11_closed_loop import SOURCES, MAX_LEADS
    if (type(query) is not str or re.fullmatch(r"[\w .-]{0,80}",query) is None
            or type(source) is not str or source not in ("",*SOURCES)
            or type(limit) is not int or not 1<=limit<=20
            or type(offset) is not int or not 0<=offset<=MAX_LEADS):
        raise ExperienceApplicationError("bounded local experience lookup required")
    labels={
        "ENGINE_INCREMENTAL_BUILD":("incremental build","engine","증분 빌드","빌드"),
        "SKILL_TEST_AUTOMATION":("test lookup","skill","테스트 탐색","테스트"),
        "LEARNING_FEEDBACK_LOOP":("feedback","learning","피드백","학습"),
    }
    q=query.strip().casefold()
    if any(type(flag) is not bool for flag in (include_operation_matrices,
            include_prevention_comparisons,include_operation_comparisons,include_compositional_trials)):
        raise ExperienceApplicationError("explicit matrix and comparison projection flags required")
    if include_compositional_trials:
        report=p11_feedback_preview(root,include_records=True,include_operation_matrices=True,
                                    include_compositional_trials=True)
    else:
        report=p11_feedback_preview(root,include_records=True,
                                    include_operation_matrices=True) if (include_operation_matrices or include_prevention_comparisons or include_operation_comparisons) else p11_feedback_preview(root,include_records=True)
    out={
        "schema":SCHEMA,"status":report["status"],"total_matches":0,
        "returned_count":0,"items":[],"recipe_summaries":[],
        "recorded_experiments":report["recorded_experiments"],
        "receipt_hash_matches":report["receipt_hash_matches"],
        "source_filter":source,"query":q,"offset":offset,
        "historical_trials_rerun":0,"network_requests":0,
        "operating_database_writes":0,"experience_ledger_writes":0,
        "auto_promoted":False,"human_approved":False,"export_allowed":False,
    }
    if type(include_transfer_observation) is not bool:
        raise ExperienceApplicationError("explicit observation flag required")
    if include_transfer_observation:
        try:
            out["historical_transfer_observation"]=search_transfer_observation(
                root,report,query=query,source=source) if offset==0 else None
        except (ValueError,OSError,KeyError,TypeError):
            out["historical_transfer_observation"]=None
            out["transfer_observation_status"]="PINNED_OBSERVATION_HELD"
    if include_transfer_observation:
        try:
            out["historical_revision_observation"]=search_revision_observation(
                root,report,query=query,source=source) if offset==0 else None
        except (ValueError,OSError,KeyError,TypeError):
            out["historical_revision_observation"]=None
            out["revision_observation_status"]="PINNED_OBSERVATION_HELD"
    if include_operation_matrices:
        history=report.get("operation_matrix_history")
        out["operation_matrix_history_status"]=("MATRIX_HISTORY_READ_ONLY" if history is not None
                                                  else report.get("operation_matrix_history_status","MATRIX_HISTORY_NOT_AVAILABLE"))
        out["operation_matrix_count"]=0 if history is None else history["record_count"]
        out["operation_matrix_items"]=[]
        out["operation_matrix_version_review"]={} if history is None else history["version_review"]
        if history is not None and offset==0:
            for record in history["records"]:
                item=record["selected"]
                if source and item["source_id"]!="repo:"+source:
                    continue
                aliases={"","experience","경험","ucie experience","skill","테스트","학습",
                         "operation matrix","matrix","조합 검증","자동 학습",
                         item["family"].casefold(),item["matrix_id"],record["receipt_sha256"],
                         item["public_revision"],item["source_id"].split("/")[-1].casefold(),
                         *item["parent_experience_ids"]}
                if q in aliases:
                    out["operation_matrix_items"].append(record)
    if include_prevention_comparisons:
        review=review_prevention_comparisons(root,report)
        out["prevention_comparison_status"]=review["status"]
        out["prevention_comparison_count"]=len(review["items"])
        out["prevention_comparison_items"]=[]
        if offset==0 and source in ("","python/cpython"):
            for item in review["items"]:
                aliases={"","experience","경험","ucie experience","학습","skill","테스트",
                         "prevention","prevention comparison","scandir","python","cpython",
                         "검증기 개선","오류 예방","조합 검증",PY_SCANDIR_RULE.casefold(),
                         PY_SCANDIR_MATRIX.casefold(),SCANDIR_PARENT_MATRIX_ID,
                         item["receipt_sha256"],item["candidate_sha256"],
                         item["baseline_sha256"],SCANDIR_PARENT_RECEIPT,SCANDIR_PUBLIC_REVISION}
                if q in aliases:
                    out["prevention_comparison_items"].append(item)
    if include_operation_comparisons:
        operation_review=review_operation_comparisons(root,report)
        out["operation_comparison_status"]=operation_review["status"]
        out["operation_comparison_count"]=int(operation_review["record"] is not None)
        out["operation_comparison_item"]=None
        # These observations are official-document based, not new repository
        # records. Keep them out of repository-specific source filters.
        record=operation_review["record"]
        if record is not None and offset==0 and not source:
            common={"","experience","경험","ucie experience","학습","skill","테스트",
                    "prevention","prevention comparison","operation review","검증기 개선",
                    "오류 예방","조합 검증",record["receipt_sha256"],
                    record["prior_comparison_sha256"],record["candidate_sha256"],
                    record["baseline_sha256"],record["prior_candidate_sha256"]}
            domains=[d for d in record["domains"] if q in common or q in OPERATION_REVIEW_ALIASES[d["domain"]]
                     or (d["related_matrix"] is not None and q in
                          (d["related_matrix"]["matrix_id"],d["related_matrix"]["receipt_sha256"]))]
            if domains:
                out["operation_comparison_item"]={**record,"domains":domains}
    if include_compositional_trials:
        records=report.get("compositional_trial_history")
        out["compositional_trial_count"]=0 if records is None else len(records)
        out["compositional_trial_status"]="COMPOSITIONAL_HISTORY_HELD" if records is None else "COMPOSITIONAL_HISTORY_READ_ONLY"
        out["compositional_trial_items"]=[]
        if records is not None and offset==0 and not source:
            for record in records:
                aliases={"","experience","경험","ucie experience","학습","skill","테스트","오류 예방",
                         "검증기 개선","조합 검증","개선 가설","compositional improvement",
                         record["hypothesis_id"],record["receipt_sha256"],record["comparison_sha256"],
                         *OPERATION_REVIEW_ALIASES.get(record["domain"],("python","cpython","scandir","파이썬"))}
                if record.get("schema")=="UCIE_COMPOSITIONAL_FOLLOWUP_TRIAL_V02":
                    aliases.update((record["parent_receipt_sha256"],record["candidate_sha256"],
                                    "후속 검증","transfer","bound method alias"))
                if q in aliases:
                    out["compositional_trial_items"].append(record)
    if report["status"]!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED":
        return out
    rows=report["experience_items"]
    if len(rows)!=report["recorded_experiments"] or len({r["experience_id"] for r in rows})!=len(rows):
        raise ExperienceApplicationError("experience identity collision")
    def matches(row):
        code=row["purpose_code"]
        aliases=("", "experience","경험","ucie experience", code.casefold(),
                 RECIPES[code][1].casefold(),*labels[code],
                 row["experience_id"],row["public_cue_revision"],
                 row["public_cue_source_id"][5:].casefold().split("/")[-1])
        return (not source or row["public_cue_source_id"]=="repo:"+source) and q in aliases
    matched=sorted((row for row in rows if matches(row)),
                   key=lambda row:(row["observed_utc"],row["experience_id"]),reverse=True)
    relevant={row["purpose_code"] for row in matched}
    out.update(total_matches=len(matched),returned_count=len(matched[offset:offset+limit]),
               items=matched[offset:offset+limit],
               recipe_summaries=[r for r in report["recipes"] if r["purpose_code"] in relevant])
    return out


# R7: one historical R6 observation, linked to the existing P11/library.
# Preserve the experiment's original executable bytes and identity. This
# is not a newly recorded P11 experience or a live trial result.
TRANSFER_OBSERVATION_PATH = "docs/UCIE_R6_FEEDBACK_TRANSFER_OBSERVATION_20261125.json"
TRANSFER_OBSERVATION_SHA = "51740534b643cc9591a03863f96c6f2f31a315d766cc8027d3e4b3afe0bbc058"
TRANSFER_SOURCE_PATH = "tests/ucie_r6_transfer_stage_20261125/experience_application.py"
TRANSFER_SOURCE_SHA = "91dbc68a40f2a4e851ae5061061e1c085559250ab03f4b3c057c4cf589a44852"
TRANSFER_TEST_PATH = "tests/test_ucie_r6_feedback_transfer_20261125.py"
TRANSFER_TEST_SHA = "e9bcf6924c81e7c0d515626c45e2d70eee2009b7e402f3e876a39ae64387d0f6"
TRANSFER_HYPOTHESIS = "INCREMENTAL_PUBLIC_CATALOG_MEMBERSHIP_AGGREGATE_V1"
NEXT_REVISION_HYPOTHESIS = "PUBLIC_REVISION_GROUP_REFERENCE_COUNT_V1"
TRANSFER_PARENT = "LEARNING_FEEDBACK_LOOP"
REVISION_OBSERVATION_PATH = "docs/UCIE_R8_REVISION_TRANSFER_OBSERVATION_20261125.json"
REVISION_OBSERVATION_SHA = "9ad4de792479242afa1fce336b6890f2f42d16d6da6b455a2fa51264eb4b29c3"
REVISION_TEST_PATH = "tests/test_ucie_r8_revision_group_transfer_20261125.py"
REVISION_TEST_SHA = "f3dacd1969a527848f15049243a74aa45b07d44f9d6f6ba3b6eb682b4f522cf6"
REVISION_PARENT_PATH = "tests/ucie_r7_experience_stage_20261125/experience_application.py"
REVISION_PARENT_SHA = "cb196f09731e16da9fe33f90f9599a6a64bdae608363518ccaec5ed94989d35c"


def _r7_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,
        separators=(",",":")).encode("ascii")).hexdigest()


def _r7_pinned_read(root,relative,digest):
    # Only fixed historical UCIE observation and source files may be read.
    from . import p11_closed_loop
    allowed={TRANSFER_OBSERVATION_PATH:TRANSFER_OBSERVATION_SHA,
             TRANSFER_SOURCE_PATH:TRANSFER_SOURCE_SHA,
             TRANSFER_TEST_PATH:TRANSFER_TEST_SHA,
             REVISION_OBSERVATION_PATH:REVISION_OBSERVATION_SHA,
             REVISION_TEST_PATH:REVISION_TEST_SHA,
             REVISION_PARENT_PATH:REVISION_PARENT_SHA,
             INITIAL_MATRIX_PATH:INITIAL_MATRIX_SHA,
             INITIAL_PLANNER_PATH:INITIAL_PLANNER_SHA,
             INITIAL_TEST_PATH:INITIAL_TEST_SHA,**SCANDIR_COMPARISON_PINS,**OPERATION_REVIEW_PINS}
    if allowed.get(relative)!=digest or (not isinstance(root,Path)
            or root.resolve()!=Path(p11_closed_loop.__file__).resolve().parents[2]):
        raise ExperienceApplicationError("dedicated UCIE observation root required")
    p=root/relative
    for part in (p,*p.parents):
        if part.is_symlink() or part.is_junction():
            raise ExperienceApplicationError("unsafe observation path")
        if part==root:
            break
    else:
        raise ExperienceApplicationError("observation path outside root")
    if not p.is_file() or p.stat().st_size>128_000:
        raise ExperienceApplicationError("missing or unbounded pinned observation")
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ExperienceApplicationError("historical observation or source drift")
    return raw


def _r7_observation(root):
    """Read and verify historical receipt; no upstream, trial or DB mutation."""
    import re
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:
                raise ExperienceApplicationError("duplicate observation field")
            out[key]=value
        return out
    obs=json.loads(_r7_pinned_read(root,TRANSFER_OBSERVATION_PATH,TRANSFER_OBSERVATION_SHA),
                   object_pairs_hook=unique)
    _r7_pinned_read(root,TRANSFER_SOURCE_PATH,TRANSFER_SOURCE_SHA)
    _r7_pinned_read(root,TRANSFER_TEST_PATH,TRANSFER_TEST_SHA)
    if (obs.get("schema")!="UCIE_R6_FIRST_PARTY_TRANSFER_OBSERVATION_V01"
            or obs.get("status")!="R6_REAL_METADATA_TRANSFER_PROMISING_NOT_ADOPTED"
            or obs.get("hypothesis_id")!=TRANSFER_HYPOTHESIS
            or obs.get("parent_purpose_code")!=TRANSFER_PARENT
            or obs.get("implementation_sha256")!=TRANSFER_SOURCE_SHA
            or obs.get("test_sha256")!=TRANSFER_TEST_SHA
            or obs.get("test_count")!=5 or obs.get("test_exit_code")!=0
            or any(obs.get(k) is not False for k in (
                "independent_qa","upstream_fix_verified","production_adopted",
                "auto_promoted","export_allowed","historical_executable_source_version_attested",
                "total_elapsed_time_improvement_verified"))
            or any(obs.get(k)!=0 for k in ("historical_trials_rerun",
                "operating_database_writes","network_requests","mismatched_states"))
            or obs.get("controlled_in_memory_membership_changes_only") is not True
            or obs.get("initial_state_equal") is not True
            or obs.get("final_membership_restored") is not True):
        raise ExperienceApplicationError("historical transfer observation contract violated")
    for name in ("trial_id","workload_sha256","public_catalog_sha256",
                 "history_identity_sha256","parent_experience_id"):
        if type(obs.get(name)) is not str or re.fullmatch("[0-9a-f]{64}",obs[name]) is None:
            raise ExperienceApplicationError("invalid historical identity")
    if obs["trial_id"]!=_r7_digest([TRANSFER_HYPOTHESIS,TRANSFER_SOURCE_SHA,obs["workload_sha256"]]):
        raise ExperienceApplicationError("historical trial identity mismatch")
    n=obs["public_catalog_records"]
    states=obs["states"]
    if (type(n) is not int or not 8<=n<=MAX_CATALOG_ROWS
            or type(states) is not list or len(states)!=obs["controlled_delta_batches"]
            or not 1<=len(states)<=32):
        raise ExperienceApplicationError("invalid historical workload")
    for state in states:
        if (type(state) is not dict or state.get("exact_equal") is not True
                or any(type(state.get(k)) is not int for k in ("active_records","active_groups","delta_records"))
                or not 0<=state["active_groups"]<=state["active_records"]<=n
                or not 0<=state["delta_records"]<=32):
            raise ExperienceApplicationError("invalid historical state")
    full=n+sum(state["active_records"] for state in states)
    changes=sum(state["delta_records"] for state in states)
    if (states[-1]["active_records"]!=n or changes!=obs["changed_memberships"]
            or full!=obs["full_recount_group_contributions"]
            or n+changes!=obs["incremental_group_contributions_including_setup"]
            or full-(n+changes)!=obs["modeled_group_contribution_reduction"]
            or full<=n+changes):
        raise ExperienceApplicationError("historical comparison metric mismatch")
    return obs


def _r7_parent_link(obs,feedback):
    if (type(feedback) is not dict
            or feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
            or feedback.get("recommendations_available") is not True
            or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
            or feedback.get("receipt_hash_unmatched")!=0
            or type(feedback.get("experience_items")) is not list
            or len(feedback["experience_items"])!=feedback["recorded_experiments"]):
        return False,False
    found=[row for row in feedback["experience_items"]
           if row.get("experience_id")==obs["parent_experience_id"]]
    if len(found)!=1:
        return False,False
    row=found[0]
    from .p11_improvement_gate import GOOD
    linked=(row.get("purpose_code")==TRANSFER_PARENT
            and row.get("recipe_id")==obs["parent_recipe_id"]
            and row.get("public_cue_source_id")==obs["parent_public_source_id"]
            and row.get("public_cue_url")==obs["parent_public_url"]
            and row.get("public_cue_revision")==obs["parent_public_revision"]
            and row.get("historical_status")==GOOD
            and row.get("exact_result_equivalence") is True
            and row.get("upstream_fix_verified") is False
            and row.get("human_approved") is False
            and row.get("export_allowed") is False)
    advice=[item for item in feedback["recipes"] if item["purpose_code"]==TRANSFER_PARENT]
    ready=(len(advice)==1 and advice[0]["held_by_existing_gate"] is False
            and advice[0]["recommended_next_action"]=="SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER")
    return linked,ready


def search_transfer_observation(root: Path, feedback, *, query="", source=""):
    """Separate historical observation shelf, not part of the P11 count."""
    import re
    from .p11_closed_loop import SOURCES
    if (type(query) is not str or re.fullmatch(r"[\w .-]{0,80}",query) is None
            or type(source) is not str or source not in ("",*SOURCES)):
        raise ExperienceApplicationError("bounded observation lookup required")
    obs=_r7_observation(root)
    aliases={"","experience","경험","ucie experience","feedback","learning","학습","피드백",
             "transfer","전이","실제 자료",TRANSFER_HYPOTHESIS.casefold(),
             TRANSFER_PARENT.casefold(),obs["parent_recipe_id"].casefold(),
             obs["trial_id"],obs["parent_experience_id"],obs["parent_public_revision"],
             obs["parent_public_source_id"].split("/")[-1].casefold()}
    if query.strip().casefold() not in aliases or (source and
            obs["parent_public_source_id"]!="repo:"+source):
        return None
    linked,ready=_r7_parent_link(obs,feedback)
    return {**obs,"record_kind":"HISTORICAL_FIRST_PARTY_TRANSFER_OBSERVATION",
            "observation_sha256":TRANSFER_OBSERVATION_SHA,
            "current_parent_receipt_linked":linked,
            "current_parent_eligible_for_new_review":linked and ready,
            "current_catalog_snapshot_matches_historical":"NOT_CHECKED_ON_LIBRARY_READ",
            "new_transfer_trials":0,"independent_approval":False}


def _r8_observation(root, parent):
    """Validate historical R8 trial bytes and the complete modeled result.

    This is an archived first-party experiment, not an independently
    authenticated signature or a claim of current live catalog performance.
    """
    import re
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:
                raise ExperienceApplicationError("duplicate revision observation field")
            out[k]=v
        return out
    obs=json.loads(_r7_pinned_read(root,REVISION_OBSERVATION_PATH,REVISION_OBSERVATION_SHA),
                   object_pairs_hook=unique)
    _r7_pinned_read(root,REVISION_TEST_PATH,REVISION_TEST_SHA)
    _r7_pinned_read(root,REVISION_PARENT_PATH,REVISION_PARENT_SHA)
    if (obs.get("schema")!="UCIE_R8_REVISION_TRANSFER_OBSERVATION_V01"
            or obs.get("status")!="R8_REFERENCE_COUNT_TRANSFER_PROMISING_NOT_ADOPTED"
            or obs.get("hypothesis_id")!=NEXT_REVISION_HYPOTHESIS
            or obs.get("parent_r6_trial_id")!=parent["trial_id"]
            or obs.get("implementation_and_test_sha256")!=REVISION_TEST_SHA
            or obs.get("original_r7_source_sha256")!=REVISION_PARENT_SHA
            or obs.get("test_count")!=2 or obs.get("test_exit_code")!=0
            or any(obs.get(k) is not False for k in ("production_adopted","auto_promoted",
                "upstream_fix_verified","independent_qa","export_allowed","elapsed_time_improvement_verified"))
            or any(obs.get(k)!=0 for k in ("network_requests","operating_database_writes",
                "experience_ledger_writes","historical_trials_rerun","mismatched_states"))
            or any(obs.get(k) is not True for k in ("controlled_in_memory_only",
                "final_membership_restored","naive_set_removal_negative_detected"))):
        raise ExperienceApplicationError("historical revision observation contract violated")
    for k in ("trial_id","proposal_id","workload_sha256","public_snapshot_sha256"):
        if type(obs.get(k)) is not str or re.fullmatch("[0-9a-f]{64}",obs[k]) is None:
            raise ExperienceApplicationError("invalid revision trial identity")
    evidence=obs["evidence_sha256s"]
    from .p11_closed_loop import SOURCES
    key=(obs["source_id"],obs["public_url"],obs["public_revision"])
    if (key[0] not in {"repo:"+src for src in SOURCES}
            or re.fullmatch(re.escape("https://github.com/"+key[0][5:]+"/pull/")+r"[1-9][0-9]*",key[1]) is None
            or re.fullmatch("[0-9a-f]{40}",key[2]) is None
            or type(evidence) is not list or len(evidence)!=2
            or any(type(x) is not str or re.fullmatch("[0-9a-f]{64}",x) is None for x in evidence)
            or evidence!=sorted(set(evidence))
            or obs["proposal_id"]!=_r7_digest([NEXT_REVISION_HYPOTHESIS,key,evidence])):
        raise ExperienceApplicationError("invalid revision proposal identity")
    workload=_r7_digest([NEXT_REVISION_HYPOTHESIS,obs["proposal_id"],obs["public_snapshot_sha256"],
                        "REMOVE_EACH_RESTORE_EACH_NOOP_REMOVE_BOTH_RESTORE_BOTH"])
    if (obs["workload_sha256"]!=workload or obs["trial_id"]!=
            _r7_digest([NEXT_REVISION_HYPOTHESIS,REVISION_TEST_SHA,workload])):
        raise ExperienceApplicationError("revision workload identity mismatch")
    n=obs["distinct_pr_revision_evidence_memberships"]
    g=obs["initial_revision_groups"]
    states=obs["states"]
    if (type(n) is not int or type(g) is not int
            or not 1<=g<n<=MAX_CATALOG_ROWS
            or type(obs["source_linked_public_records"]) is not int
            or not n<=obs["source_linked_public_records"]<=MAX_CATALOG_ROWS
            or type(states) is not list or len(states)!=7):
        raise ExperienceApplicationError("invalid revision comparison bounds")
    for state,count,delta in zip(states,(1,0,1,2,2,0,2),(1,1,1,1,0,2,2),strict=True):
        if state!={"selected_refcount":count,"active_groups":g-int(count==0),
                  "active_evidence":n-2+count,"delta_records":delta,"exact_equal":True}:
            raise ExperienceApplicationError("revision state mismatch")
    full=n+sum(x["active_evidence"] for x in states)
    inc=n+sum(x["delta_records"] for x in states)
    if (full!=obs["full_recount_group_contributions"]
            or inc!=obs["incremental_group_contributions_including_setup"] or full<=inc):
        raise ExperienceApplicationError("revision comparison arithmetic mismatch")
    return obs


def search_revision_observation(root: Path, feedback, *, query="",source=""):
    import re
    from .p11_closed_loop import SOURCES
    if (type(query) is not str or re.fullmatch(r"[\w .-]{0,80}",query) is None
            or type(source) is not str or source not in ("",*SOURCES)):
        raise ExperienceApplicationError("bounded revision observation lookup required")
    parent=_r7_observation(root)
    obs=_r8_observation(root,parent)
    aliases={"","experience","경험","ucie experience","feedback","learning","학습","피드백",
             "transfer","전이","revision","리비전",TRANSFER_PARENT.casefold(),
             NEXT_REVISION_HYPOTHESIS.casefold(),obs["trial_id"],obs["proposal_id"],
             obs["parent_r6_trial_id"],obs["public_revision"],parent["parent_experience_id"],
             obs["source_id"].split("/")[-1].casefold()}
    if query.strip().casefold() not in aliases or (source and obs["source_id"]!="repo:"+source):
        return None
    linked,ready=_r7_parent_link(parent,feedback)
    return {**obs,"record_kind":"HISTORICAL_FIRST_PARTY_REVISION_TRANSFER",
            "observation_sha256":REVISION_OBSERVATION_SHA,
            "current_parent_receipt_linked":linked,
            "current_parent_eligible_for_new_review":linked and ready,
            "current_catalog_snapshot_matches_historical":"NOT_CHECKED_ON_LIBRARY_READ",
            "new_transfer_trials":0,"independent_approval":False}


def select_reviewed_transfer_hypothesis(root: Path, feedback=None):
    """All currently reviewed transfer families have historical observations.

    Reuse the source-pinned R6 and R8 results without running a trial or
    rescanning the W04 corpus merely because it grows. A new reviewed
    hypothesis is needed before further automatic execution is warranted.
    """
    parent=_r7_observation(root)
    obs=_r8_observation(root,parent)
    if feedback is None:
        feedback=p11_feedback_preview(root,include_records=True)
    linked,ready=_r7_parent_link(parent,feedback)
    return {"schema":SCHEMA,
         "status":("R8_REVIEWED_TRANSFER_FAMILIES_COVERED_NO_NEW_REVIEWED_HYPOTHESIS"
                   if linked and ready else "R7_PARENT_LINK_OR_GATE_HELD"),
         "historical_trial_id":parent["trial_id"],
         "historical_revision_trial_id":obs["trial_id"],
         "historical_hypothesis_id":TRANSFER_HYPOTHESIS,
         "covered_hypotheses":[TRANSFER_HYPOTHESIS,NEXT_REVISION_HYPOTHESIS],
         "repeated_hypothesis_selected":False,"historical_parent_receipt_linked":linked,
         "current_public_snapshot_rechecked":False,
         "new_hypothesis":None,"new_trials_executed":0,"execution_ready":False,
         "worker_policy_changed":False,"production_adopted":False,"auto_promoted":False,
         "network_requests":0,"operating_database_writes":0,"experience_ledger_writes":0}


# Bounded automatic learning: choose a first-party contract test from
# source-linked signals, then construct a controlled interaction matrix.
# Public metadata selects a topic only, never supplies executable input.
OPERATION_MATRIX_SCHEMA = "UCIE_AUTONOMOUS_OPERATION_MATRIX_V01"
OPERATION_MATRIX_CONTRACT_SHA = "ebb4955767d7e4846ea5139be1c2eb03aec26c8c51c4a6ceaa9c621f547099de"
# Frozen V1 expectation vocabulary; historical receipts must not depend
# on whichever detector revision is currently imported.
_MATRIX_RISK="REVIEW_REQUIRED"
_MATRIX_NO_RISK="NO_LISTED_PATTERN_FOUND_REVIEW_ONLY"
_MATRIX_HELD="OUTSIDE_SUPPORTED_CONTRACT_REVIEW_REQUIRED"
_MATRIX_V1_RULE_CODES=frozenset((
    "GIT_TARGET_NOT_BOUND","GIT_UNCONDITIONAL_FORCE","GIT_IMPLICIT_OR_CANCELED_LEASE",
    "GIT_LEASE_MISMATCH","PS_AUTOMATIC_VARIABLE_ASSIGNMENT","WIN_AMBIGUOUS_PATH",
    "WIN_OUTSIDE_REVIEWED_ROOT","MCP_ENVELOPE_INVALID","MCP_RESPONSE_ID_MISMATCH",
    "MCP_ERROR_RESPONSE_NOT_SUCCESS","UNSUPPORTED_INPUT_CONTRACT"))
PY_SCANDIR_MATRIX="PY_SCANDIR_THREAD_BOUNDARY_INTERACTION"
PY_ASYNCIO_MATRIX="PY_ASYNCIO_FACTORY_CLEANUP_INTERACTION"
PY_SCANDIR_RULE="PY_SCANDIR_SHARED_ITERATOR_RACE"
PY_ASYNCIO_RULE="PY_ASYNCIO_PROTOCOL_FACTORY_PRETRANSPORT_LEAK"
# Reuse the existing fixed detector/reference identities. An exact W04
# source/revision match is mandatory; generic Python tags alone cannot
# dispatch these Python-specific fixtures.
_PY_MATRIX_CONTRACTS={
    PY_SCANDIR_MATRIX:("static_concurrency.py",
        "f9a6ceb93a5844a4ee3ebaad4d10d30a9ed8a35bd9277a1ef9db90de99a69123",
        "153462","999a046b24cff4ba0e72b574196721f66bd08237",PY_SCANDIR_RULE),
    PY_ASYNCIO_MATRIX:("static_asyncio_resource.py",
        "a070e11d3bedfa44fe822e81370c5c7db3d6a2401aecee38dd58e0799b466d3b",
        "156401","ba4a0790aa8438ccd847e86910f71c9823849d05",PY_ASYNCIO_RULE),
}
_REVIEWED_MATRIX_RUNTIME={"implementation":"cpython","version":"3.15.0","platform":"win32"}
OPERATION_MATRIX_FAMILIES = {
    "GIT_LEASE_TARGET_FORCE_INTERACTION": (
        "git/git", ("SECURITY","API_CONTRACT","CONCURRENCY","REGRESSION","COMPATIBILITY")),
    "PS_SCOPE_CASE_BRACE_INTERACTION": (
        "PowerShell/PowerShell", ("API_CONTRACT","SECURITY","REGRESSION","VERSION_COMPAT","COMPATIBILITY")),
    "WIN_PATH_BOUNDARY_INTERACTION": (
        "actions/runner-images", ("SECURITY","API_CONTRACT","REGRESSION","COMPATIBILITY","VERSION_COMPAT")),
    "MCP_CORRELATION_ENVELOPE_INTERACTION": (
        "modelcontextprotocol/python-sdk", ("API_CONTRACT","SECURITY","REGRESSION","EXCEPTION_HANDLING","VERSION_COMPAT")),
    PY_SCANDIR_MATRIX:("python/cpython",(PY_SCANDIR_RULE,)),
    PY_ASYNCIO_MATRIX:("python/cpython",("EXCEPTION_HANDLING","API_CONTRACT","TEST_REGRESSION")),
}


def _matrix_contract_sha(family):
    return (_PY_MATRIX_CONTRACTS[family][1] if family in _PY_MATRIX_CONTRACTS
            else OPERATION_MATRIX_CONTRACT_SHA)


def _matrix_runtime_identity():
    import sys
    return {"implementation":sys.implementation.name,"version":sys.version.split()[0],
            "platform":sys.platform}


def _matrix_current_contract(family):
    """Check fixed local source bytes, not arbitrary paths from a receipt."""
    if family not in OPERATION_MATRIX_FAMILIES:
        raise ExperienceApplicationError("unknown matrix family")
    filename=(_PY_MATRIX_CONTRACTS[family][0] if family in _PY_MATRIX_CONTRACTS
              else "operation_prevention.py")
    root=Path(__file__).resolve().parents[2]
    path=root/"src/ucie_miner"/filename
    try:
        if (not path.is_file() or not 1<=path.stat().st_size<=128_000
                or any(p.is_symlink() or p.is_junction()
                       for p in (root,root/"src",root/"src/ucie_miner",path))):
            return "DETECTOR_SOURCE_UNAVAILABLE_REVIEW_REQUIRED"
        if hashlib.sha256(path.read_bytes()).hexdigest()!=_matrix_contract_sha(family):
            return "DETECTOR_SOURCE_CHANGED_REVIEW_REQUIRED"
    except OSError:
        return "DETECTOR_SOURCE_UNAVAILABLE_REVIEW_REQUIRED"
    if _matrix_runtime_identity()!=_REVIEWED_MATRIX_RUNTIME:
        return "RUNTIME_CHANGED_REVIEW_REQUIRED"
    return "REVIEWED_CONTEXT_MATCHED"


def _matrix_version_review(record):
    family=record["selected"]["family"]
    state=_matrix_current_contract(family)
    observed=record.get("runtime_identity")
    if state=="REVIEWED_CONTEXT_MATCHED":
        if observed is None:
            state="HISTORICAL_RUNTIME_UNATTESTED_REVIEW_REQUIRED"
        elif observed!=_matrix_runtime_identity():
            state="RUNTIME_CHANGED_REVIEW_REQUIRED"
        elif record["trial"]["mismatched_cases"]:
            state="PRIOR_REGRESSION_HELD"
        else:
            state="MATCHED_CONTEXT_HISTORICAL_OBSERVATION_ONLY"
    return {"status":state,"historical_runtime":observed,
            "current_runtime":_matrix_runtime_identity(),
            "historical_result_is_current_pass":False,
            "automatic_retest_authorized":False,
            "historical_mismatched_cases":record["trial"]["mismatched_cases"]}


def _operation_matrix(family):
    """Generate cases from independent reviewed factors and expected invariants.

    All cases are authored fixture metadata, including argv/path strings.
    The detector is never used to derive the expected classifications.
    No filesystem or actual command/API execution is requested.
    """
    from itertools import product
    cases=[]
    def add(factors,case,expected):
        cases.append({"factors":factors,"case":case,"expected_rule_codes":sorted(expected)})
    if family=="GIT_LEASE_TARGET_FORCE_INTERACTION":
        ref="refs/heads/fixture"
        for wrong,stale,force in product((False,True),repeat=3):
            flags=["--force-with-lease="+ref+":"+("b" if stale else "a")*40]
            if force:
                flags.append("--force")
            expected=[]
            if wrong:
                expected.append("GIT_TARGET_NOT_BOUND")
            if stale:
                expected.append("GIT_LEASE_MISMATCH")
            if force:
                expected.append("GIT_UNCONDITIONAL_FORCE")
            add({"wrong_target":wrong,"stale_lease":stale,"unconditional_force":force},
                {"kind":"git_push","argv":["git","push",*flags,
                     "other" if wrong else "origin",ref+":"+ref],
                 "reviewed_remote":"origin","reviewed_destination":ref,"observed_old_oid":"a"*40},
                expected)
    elif family=="PS_SCOPE_CASE_BRACE_INTERACTION":
        for protected,scope,braces,upper in product((False,True),("global","script"),(False,True),(False,True)):
            name="Host" if protected else "ucieFixtureVariable"
            name=name.upper() if upper else name.lower()
            name=scope+":"+name
            name="$"+"{"+name+"}" if braces else "$"+name
            add({"protected_name":protected,"scope":scope,"braces":braces,"uppercase":upper},
                {"kind":"powershell_assignment","variable":name},
                ["PS_AUTOMATIC_VARIABLE_ASSIGNMENT"] if protected else [])
    elif family=="WIN_PATH_BOUNDARY_INTERACTION":
        for outside_drive,sibling,ambiguous in product((False,True),repeat=3):
            path=("D:" if outside_drive else "C:")+"/UCIE_FIXTURE/"+(
                "review_other" if sibling else "review")+"/child"+("." if ambiguous else ".txt")
            expected=(["WIN_AMBIGUOUS_PATH"] if ambiguous else
                      ["WIN_OUTSIDE_REVIEWED_ROOT"] if outside_drive or sibling else [])
            add({"other_drive":outside_drive,"sibling_prefix":sibling,"trailing_dot":ambiguous},
                {"kind":"windows_child_path","root":"C:/UCIE_FIXTURE/review","path":path},expected)
    elif family=="MCP_CORRELATION_ENVELOPE_INTERACTION":
        for error,text_id,wrong,dual in product((False,True),repeat=4):
            rid="7" if text_id else 7
            other=7 if text_id else "7"
            response={"jsonrpc":"2.0","id":other if wrong else rid}
            if error or dual:
                response["error"]={"code":-32602,"message":"synthetic fixture"}
            if not error or dual:
                response["result"]={}
            expected=(["MCP_ENVELOPE_INVALID"] if dual else
                      ["MCP_RESPONSE_ID_MISMATCH"] if wrong else
                      ["MCP_ERROR_RESPONSE_NOT_SUCCESS"] if error else [])
            add({"error_response":error,"text_request_id":text_id,
                 "wrong_id_type":wrong,"dual_payload":dual},
                {"kind":"mcp_response","protocol_version":"2025-11-25",
                 "request_id":rid,"response":response},expected)
    elif family==PY_SCANDIR_MATRIX:
        for raw,alias,thread,reachable in product((False,True),repeat=4):
            module="fs" if alias else "os"
            imported="import os as fs" if alias else "import os"
            value=module+".scandir(directory)"
            if not raw:
                # AST-only materialized snapshot control, not a proof of
                # directory lifetime or external worker safety.
                value="list("+value+")"
            call=("threading.Thread(target=worker, args=(iterator,))" if thread
                  else "pool.submit(worker, iterator)")
            source=(imported+"\nimport threading\ndef run(directory, pool, worker):\n"
                    "    iterator = "+value+"\n    if "+str(reachable)+":\n"
                    "        "+call+"\n")
            add({"raw_iterator":raw,"aliased_import":alias,"thread_boundary":thread,
                 "reachable":reachable},{"kind":"python_scandir_ast","source":source},
                [PY_SCANDIR_RULE] if raw and reachable else [])
    elif family==PY_ASYNCIO_MATRIX:
        targets=(("create_datagram_endpoint","_make_datagram_transport","sock"),
                 ("connect_read_pipe","_make_read_pipe_transport","pipe"),
                 ("connect_write_pipe","_make_write_pipe_transport","pipe"))
        for (method,constructor,resource),cleanup in product(targets,
                ("NONE","EXCEPTION_ONLY","BASE_EXCEPTION_CLOSE","CONDITIONAL_CLOSE")):
            source="async def "+method+"(self, protocol_factory, "+resource+"):\n"
            if cleanup=="NONE":
                source+="    protocol = protocol_factory()\n"
            else:
                source+="    try:\n        protocol = protocol_factory()\n"
                source+="    except "+("Exception" if cleanup=="EXCEPTION_ONLY" else "BaseException")+":\n"
                if cleanup=="CONDITIONAL_CLOSE":
                    source+="        if False:\n            "+resource+".close()\n"
                else:
                    source+="        "+resource+".close()\n"
                source+="        raise\n"
            source+="    return self."+constructor+"("+resource+", protocol)\n"
            add({"method":method,"cleanup":cleanup},{"kind":"python_asyncio_ast","source":source},
                [] if cleanup=="BASE_EXCEPTION_CLOSE" else [PY_ASYNCIO_RULE])
    else:
        raise ExperienceApplicationError("unknown reviewed operation matrix")
    return cases


def _operation_matrix_identity(family):
    return _r7_digest([OPERATION_MATRIX_SCHEMA,_matrix_contract_sha(family),
                       family,_operation_matrix(family)])


def _operation_matrix_base():
    return {"schema":OPERATION_MATRIX_SCHEMA,"status":"NO_JUSTIFIED_UNOBSERVED_MATRIX",
            "selected":None,"eligible_families":[],"new_trials_executed":0,
            "public_cues_are_topic_signals_only":True,
            "prior_ids_are_suppression_only_not_pass_proof":True,
            "upstream_fix_verified":False,"production_adopted":False,
            "auto_promoted":False,"network_requests":0,
            "operating_database_writes":0,"experience_ledger_writes":0,
            "worker_policy_changed":False}


def plan_operation_matrix(handoff,source_rows,feedback,*,prior_matrix_ids=()):
    """Rank distinct public revision support and select one uncovered matrix.

    Same matrix identity stays covered when unrelated public metadata changes.
    A known failed matrix must be reviewed rather than blindly repeated;
    supplied prior IDs can only suppress, never validate or promote a trial.
    The existing P11 skill gate and existing W04 source-signal validator
    remain authoritative. No model-generated code or title interpretation.
    """
    import re
    from .library_search import _source_signal_index
    from .verification_handoff import PR_REF,FIX_PR_REF
    if (type(prior_matrix_ids) is not tuple or len(prior_matrix_ids)>64
            or any(type(x) is not str or re.fullmatch("[0-9a-f]{64}",x) is None for x in prior_matrix_ids)):
        raise ExperienceApplicationError("bounded previously observed matrix identities required")
    out=_operation_matrix_base()
    if (type(feedback) is not dict
            or feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
            or feedback.get("recommendations_available") is not True
            or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
            or feedback.get("receipt_hash_unmatched")!=0):
        out["status"]="P11_HISTORY_HELD_NO_MATRIX"
        return out
    history=feedback.get("experience_items")
    if type(history) is not list or len(history)!=feedback["recorded_experiments"]:
        raise ExperienceApplicationError("existing P11 identity projection required")
    rows=[{"recipe":r["purpose_code"],"workload":r["synthetic_rows"],
           "baseline_ops":r["baseline_operations"],
           "candidate_ops":r["candidate_operations_including_setup"],
           "exact_equal":int(r["exact_result_equivalence"]),
           "hypothesis_status":r["historical_status"]} for r in history]
    advice=summarize_p11_feedback(rows)
    if advice["recipes"]!=feedback["recipes"]:
        raise ExperienceApplicationError("P11 coverage summary disagrees with history")
    skill=next(r for r in advice["recipes"] if r["purpose_code"]=="SKILL_TEST_AUTOMATION")
    if skill["held_by_existing_gate"] or skill["recommended_next_action"]!="SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER":
        out["status"]="P11_SKILL_GATE_HELD_NO_MATRIX"
        return out
    complete,tasks=_checked_handoff(handoff)
    if not complete:
        out["status"]="PUBLIC_SOURCE_LINKAGE_HELD_NO_MATRIX"
        return out
    signals=_source_signal_index(handoff,tasks,source_rows)
    if signals is None:
        out["status"]="PUBLIC_SOURCE_SNAPSHOT_CHANGED_NO_MATRIX"
        return out
    support={family:{} for family in OPERATION_MATRIX_FAMILIES}
    parent_ids={}
    for row in history:
        if row["purpose_code"]=="SKILL_TEST_AUTOMATION":
            k=(row["public_cue_source_id"],row["public_cue_url"],row["public_cue_revision"])
            parent_ids.setdefault(k,set()).add(row["experience_id"])
    from .public_review_triage import GIT_REF
    for task in tasks:
        ref=PR_REF.fullmatch(task["reference"]) or FIX_PR_REF.fullmatch(task["reference"])
        git_commit=(task["source"]=="git/git" and GIT_REF.fullmatch(task["reference"]))
        if ref is None and not git_commit:
            continue
        for family,(source,relevant) in OPERATION_MATRIX_FAMILIES.items():
            if task["source"]!=source:
                continue
            if family in _PY_MATRIX_CONTRACTS:
                _,_,number,revision,_=_PY_MATRIX_CONTRACTS[family]
                if ref is None or (ref.group(1),ref.group(2))!=(number,revision):
                    continue
            labels=set(relevant)&signals[task["candidate_id_sha256"]]
            if not labels:
                continue
            entry=build_library_entry({"kind":"PREVENTION_RULE" if task.get("stage6_candidate") is not None
                else "PUBLIC_TECHNICAL_EVIDENCE","source_id":"repo:"+source,
                "evidence_reference":task["reference"],"evidence_sha256":task["evidence_sha256"],
                "purpose_code":task["pattern_code"],"version_scope":"UNDETERMINED","dependencies":[]})
            if entry["skill_profile"]!=task["skill_id"]:
                raise ExperienceApplicationError("source skill classifier mismatch")
            key=(entry["source_id"],entry["public_url"],entry["revision_hint"])
            record=support[family].setdefault(key,{"labels":set(),"evidence":set()})
            record["labels"].update(labels)
            record["evidence"].add(entry["evidence_sha256"])
    eligible=[]
    dispositions=[]
    for family,groups in sorted(support.items()):
        matrix_id=_operation_matrix_identity(family)
        security=sum("SECURITY" in g["labels"] for g in groups.values())
        linked=sum(key in parent_ids for key in groups)
        current_contract=_matrix_current_contract(family)
        status=(current_contract if current_contract!="REVIEWED_CONTEXT_MATCHED" else
                "PREVIOUSLY_LISTED_NO_RETEST" if matrix_id in prior_matrix_ids else
                ("NO_EXACT_PUBLIC_RULE_SUPPORT" if family in _PY_MATRIX_CONTRACTS
                 else "NO_PUBLIC_TOPIC_SUPPORT") if not groups else "ELIGIBLE")
        info={"family":family,"matrix_id":matrix_id,"distinct_public_revision_groups":len(groups),
              "security_signal_revision_groups":security,"parent_skill_linked_revision_groups":linked,
              "disposition":status,"fixture_count":len(_operation_matrix(family))}
        dispositions.append(info)
        if status=="ELIGIBLE":
            # Higher priority for security-signaled groups; total distinct
            # supporting revisions and parent linkage break ties. Duplicated
            # fingerprints never inflate the group score.
            eligible.append(((-security,-len(groups),-linked,family),info,groups))
    out.update(public_evidence_records=len(tasks),history_receipts=len(history),
               family_dispositions=dispositions,
               eligible_families=[item[1]["family"] for item in sorted(eligible,key=lambda x:x[0])])
    if not eligible:
        return out
    _,info,groups=min(eligible,key=lambda item:item[0])
    key=min(groups,key=lambda k:("SECURITY" not in groups[k]["labels"],k not in parent_ids,k))
    cue=groups[key]
    matrix=_operation_matrix(info["family"])
    out.update(status="REVIEWED_MATRIX_SELECTED_FOR_ISOLATED_TRIAL",
        selected={**info,"source_id":key[0],"public_url":key[1],"public_revision":key[2],
                  "source_signals":sorted(cue["labels"]),
                  "evidence_sha256s":sorted(cue["evidence"])[:4],
                  "parent_experience_ids":sorted(parent_ids.get(key,()))[:4],
                  "factor_names":list(matrix[0]["factors"]),
                  "expected_clean_cases":sum(not m["expected_rule_codes"] for m in matrix),
                  "expected_risk_cases":sum(bool(m["expected_rule_codes"]) for m in matrix),
                  "scope":"UCIE_AUTHORED_INTERACTION_MATRIX_NOT_UPSTREAM_REPRODUCTION",
                  "contract_source_sha256":_matrix_contract_sha(info["family"])})
    return out


def _evaluate_operation_matrix(family,expected_identity):
    """Execute only internal bounded fixture data through existing pure review."""
    if _matrix_current_contract(family)!="REVIEWED_CONTEXT_MATCHED":
        raise ExperienceApplicationError("reviewed detector or runtime changed")
    if family in _PY_MATRIX_CONTRACTS:
        return _evaluate_python_matrix(family,expected_identity)
    from . import operation_prevention as detector
    if hashlib.sha256(Path(detector.__file__).read_bytes()).hexdigest()!=OPERATION_MATRIX_CONTRACT_SHA:
        raise ExperienceApplicationError("reviewed detector revision changed")
    matrix=_operation_matrix(family)
    if expected_identity!=_operation_matrix_identity(family):
        raise ExperienceApplicationError("matrix identity changed")
    out=detector.review_operations([m["case"] for m in matrix])
    if (out.get("schema")!=detector.SCHEMA or out.get("case_count")!=len(matrix)
            or type(out.get("results")) is not list or len(out["results"])!=len(matrix)
            or any(out.get(k)!=0 for k in ("commands_executed","filesystem_paths_accessed",
                "network_requests","operating_database_writes","new_approved_rules"))
            or out.get("auto_promoted") is not False or out.get("production_approved") is not False):
        raise ExperienceApplicationError("unexpected review result contract")
    failures=[]
    for i,(fixture,got) in enumerate(zip(matrix,out["results"],strict=True),1):
        expected=fixture["expected_rule_codes"]
        actual=sorted(f["rule_code"] for f in got["findings"])
        wanted=detector.RISK if expected else detector.NO_RISK
        if (got["case_index"]!=i or got["operation_authorized"] is not False
                or got["runtime_validated"] is not False or got["executable_command"] is not None):
            raise ExperienceApplicationError("review attempted execution or authorization")
        if expected!=actual or got["status"]!=wanted:
            failures.append({"case_index":i,"factors":fixture["factors"],
                             "expected_rule_codes":expected,"observed_rule_codes":actual,
                             "expected_status":wanted,"observed_status":got["status"]})
    return {"matrix_id":expected_identity,"case_count":len(matrix),
            "matched_cases":len(matrix)-len(failures),"mismatched_cases":len(failures),
            "failure_examples":failures[:8],
            "status":"FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED" if not failures
                     else "FIRST_PARTY_MATRIX_REGRESSION_HELD",
            "commands_executed":0,"filesystem_paths_accessed":0,
            "runtime_fix_verified":False}


def _evaluate_python_matrix(family,expected_identity):
    """Static source classification only; never compile/execute fixture code."""
    if _matrix_current_contract(family)!="REVIEWED_CONTEXT_MATCHED":
        raise ExperienceApplicationError("Python matrix version review required")
    if family==PY_SCANDIR_MATRIX:
        from . import static_concurrency as detector
        scan=detector.inspect_python_scandir_source
        schema="UCIE_PYTHON_SCANDIR_STATIC_CANDIDATES_V1"
        key,count_key,code_key="findings","finding_count","pattern_code"
    elif family==PY_ASYNCIO_MATRIX:
        from . import static_asyncio_resource as detector
        scan=detector.inspect_asyncio_protocol_factory_source
        schema="UCIE_FIFTH_ASYNCIO_RESOURCE_CANDIDATE_V1"
        key,count_key,code_key="candidates","candidate_count","rule_id"
    else:
        raise ExperienceApplicationError("unknown Python matrix")
    if (hashlib.sha256(Path(detector.__file__).read_bytes()).hexdigest()!=_matrix_contract_sha(family)
            or expected_identity!=_operation_matrix_identity(family)):
        raise ExperienceApplicationError("Python matrix source identity changed")
    matrix=_operation_matrix(family)
    failures=[]
    rule=_PY_MATRIX_CONTRACTS[family][4]
    for index,fixture in enumerate(matrix,1):
        source=fixture["case"]["source"]
        result=scan(source)
        if (result.get("schema")!=schema or result.get("source_sha256")!=
                hashlib.sha256(source.encode("utf-8")).hexdigest()
                or type(result.get(key)) is not list or result.get(count_key)!=len(result[key])
                or result.get("source_files_read")!=0 or result.get("persistent_writes")!=0):
            raise ExperienceApplicationError("unexpected inert Python detector receipt")
        if family==PY_SCANDIR_MATRIX:
            safe=(result.get("parser_executed_supplied_code") is False
                  and result.get("production_approved") is False and result.get("approved_rules")==0)
        else:
            safe=(result.get("source_executed") is False and result.get("auto_promoted") is False
                  and result.get("auto_fix") is False and result.get("owner_signed") is False)
        if not safe or any(x.get(code_key)!=rule for x in result[key]):
            raise ExperienceApplicationError("unsafe Python detector result")
        actual=sorted(x[code_key] for x in result[key])
        expected=fixture["expected_rule_codes"]
        if actual!=expected:
            failures.append({"case_index":index,"factors":fixture["factors"],
                 "expected_rule_codes":expected,"observed_rule_codes":actual,
                 "expected_status":_MATRIX_RISK if expected else _MATRIX_NO_RISK,
                 "observed_status":_MATRIX_RISK if actual else _MATRIX_NO_RISK})
    return {"matrix_id":expected_identity,"case_count":len(matrix),
            "matched_cases":len(matrix)-len(failures),"mismatched_cases":len(failures),
            "failure_examples":failures[:8],
            "status":"FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED" if not failures
                     else "FIRST_PARTY_MATRIX_REGRESSION_HELD",
            "commands_executed":0,"filesystem_paths_accessed":0,"runtime_fix_verified":False}


def discover_operation_matrix(root: Path, *, prior_matrix_ids=(), run_trial=False):
    """One existing UCIE read-only discovery, optional in-process fixture trial.

    The scheduler and live learner are intentionally not changed by this
    candidate. Durable receipt integration is a separate activation step.
    """
    from .p11_closed_loop import __file__ as p11_file
    from .public_candidate_learning import _rows_from_stage10,_rows_from_stage15
    if (not isinstance(root,Path) or root.resolve()!=Path(p11_file).resolve().parents[2]
            or root.is_symlink() or root.is_junction() or type(run_trial) is not bool):
        raise ExperienceApplicationError("dedicated UCIE root and explicit trial flag required")
    feedback=p11_feedback_preview(root,include_records=True)
    handoff=prepare_verification_handoff(root)
    rows=_rows_from_stage10(root)+_rows_from_stage15(root)
    out=plan_operation_matrix(handoff,rows,feedback,prior_matrix_ids=prior_matrix_ids)
    if run_trial and out["selected"] is not None:
        selected=out["selected"]
        out["trial"]=_evaluate_operation_matrix(selected["family"],selected["matrix_id"])
        out["new_trials_executed"]=1
        out["status"]=out["trial"]["status"]
    return out


# Persist operation matrix outcomes separately from nominal P11 workloads.
# The same existing P11 SQLite database is used, without marking public
# leads reviewed or inventing nominal performance measurements.
MATRIX_TABLE = "operation_matrix_experience_v01"
MATRIX_DDL = ("CREATE TABLE "+MATRIX_TABLE+" (matrix_id TEXT PRIMARY KEY NOT NULL, "
              "receipt_json TEXT NOT NULL, receipt_sha256 TEXT NOT NULL)")
MATRIX_RECEIPT_SCHEMA = "UCIE_P11_OPERATION_MATRIX_RECEIPT_V01"
MATRIX_RECEIPT_SCHEMA_V2 = "UCIE_P11_OPERATION_MATRIX_RECEIPT_V02"
INITIAL_MATRIX_PATH = "docs/UCIE_AUTONOMOUS_MATRIX_INITIAL_OBSERVATION_20261125.json"
INITIAL_MATRIX_SHA = "a8f005d4d4404855c6bccf36627a25e724b6bda1297990899aaa2dc077f46053"
INITIAL_PLANNER_PATH = "tests/ucie_autonomous_learning_stage_20261125/experience_application.py"
INITIAL_PLANNER_SHA = "50ef180afdc788a6771c5c167a7994500cb4a556e848b675ab91605c297fcd93"
INITIAL_TEST_PATH = "tests/test_ucie_autonomous_operation_matrix_20261125.py"
INITIAL_TEST_SHA = "477d191f592bc6ca74447e9b6f639e6d278cb0cf710d69e71ecdb2c7b71fbfe8"


def _matrix_json(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False)


def _matrix_decode(raw):
    def pairs(values):
        result={}
        for k,v in values:
            if k in result:
                raise ExperienceApplicationError("duplicate matrix receipt field")
            result[k]=v
        return result
    if type(raw) is not str or not 1<=len(raw)<=32_000:
        raise ExperienceApplicationError("invalid matrix receipt size")
    return json.loads(raw,object_pairs_hook=pairs)


def _matrix_hex(value,n=64):
    import re
    return type(value) is str and re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is not None


def _matrix_selected(selected):
    keys=("family","matrix_id","source_id","public_url","public_revision",
          "source_signals","evidence_sha256s","parent_experience_ids",
          "contract_source_sha256","fixture_count","expected_clean_cases","expected_risk_cases")
    return {k:selected[k] for k in keys}


def _validate_matrix_outcome(selected,trial):
    import re
    if type(selected) is not dict or selected!=_matrix_selected(selected):
        raise ExperienceApplicationError("unexpected matrix selection fields")
    family=selected["family"]
    if family not in OPERATION_MATRIX_FAMILIES:
        raise ExperienceApplicationError("unknown recorded matrix family")
    source,labels=OPERATION_MATRIX_FAMILIES[family]
    cases=_operation_matrix(family)
    expected_count=len(cases)
    clean=sum(not x["expected_rule_codes"] for x in cases)
    mid=_operation_matrix_identity(family)
    url=selected["public_url"]
    revision=selected["public_revision"]
    if (selected["matrix_id"]!=mid or selected["source_id"]!="repo:"+source
            or selected["contract_source_sha256"]!=_matrix_contract_sha(family)
            or not _matrix_hex(revision,40) or type(url) is not str
            or not (re.fullmatch(re.escape("https://github.com/"+source+"/pull/")+r"[1-9][0-9]*",url)
                or source=="git/git" and url=="https://github.com/git/git/commit/"+revision)
            or type(selected["source_signals"]) is not list
            or not selected["source_signals"]
            or selected["source_signals"]!=sorted(set(selected["source_signals"]))
            or not set(selected["source_signals"])<=set(labels)
            or type(selected["fixture_count"]) is not int or selected["fixture_count"]!=expected_count
            or type(selected["expected_clean_cases"]) is not int or selected["expected_clean_cases"]!=clean
            or type(selected["expected_risk_cases"]) is not int or selected["expected_risk_cases"]!=expected_count-clean):
        raise ExperienceApplicationError("invalid matrix selection identity")
    if family in _PY_MATRIX_CONTRACTS:
        _,_,number,expected_revision,_=_PY_MATRIX_CONTRACTS[family]
        if url!="https://github.com/python/cpython/pull/"+number or revision!=expected_revision:
            raise ExperienceApplicationError("Python matrix exact public revision required")
    rule_codes=({_PY_MATRIX_CONTRACTS[family][4]} if family in _PY_MATRIX_CONTRACTS else _MATRIX_V1_RULE_CODES)
    for key in ("evidence_sha256s","parent_experience_ids"):
        vals=selected[key]
        if (type(vals) is not list or len(vals)>4
                or any(not _matrix_hex(x) for x in vals) or vals!=sorted(set(vals))):
            raise ExperienceApplicationError("invalid matrix evidence identity")
    if not selected["evidence_sha256s"]:
        raise ExperienceApplicationError("matrix evidence required")
    fields={"matrix_id","case_count","matched_cases","mismatched_cases","failure_examples",
            "status","commands_executed","filesystem_paths_accessed","runtime_fix_verified"}
    if type(trial) is not dict or set(trial)!=fields:
        raise ExperienceApplicationError("invalid matrix result fields")
    count=trial["mismatched_cases"]
    if (trial["matrix_id"]!=mid or type(count) is not int or not 0<=count<=expected_count
            or type(trial["case_count"]) is not int or trial["case_count"]!=expected_count
            or type(trial["matched_cases"]) is not int or trial["matched_cases"]!=expected_count-count
            or trial["status"]!=("FIRST_PARTY_MATRIX_REGRESSION_HELD" if count else
                                "FIRST_PARTY_MATRIX_EXPECTATIONS_MATCH_NOT_ADOPTED")
            or any(type(trial[k]) is not int or trial[k]!=0 for k in
                   ("commands_executed","filesystem_paths_accessed"))
            or trial["runtime_fix_verified"] is not False
            or type(trial["failure_examples"]) is not list
            or len(trial["failure_examples"])!=min(8,count)):
        raise ExperienceApplicationError("invalid matrix trial outcome")
    seen=set()
    for failure in trial["failure_examples"]:
        if (type(failure) is not dict or set(failure)!={"case_index","factors",
                "expected_rule_codes","observed_rule_codes","expected_status","observed_status"}):
            raise ExperienceApplicationError("invalid failure example")
        i=failure["case_index"]
        if type(i) is not int or not 1<=i<=expected_count or i in seen:
            raise ExperienceApplicationError("invalid failure index")
        seen.add(i)
        fixture=cases[i-1]
        want=_MATRIX_RISK if fixture["expected_rule_codes"] else _MATRIX_NO_RISK
        actual=failure["observed_rule_codes"]
        if (failure["factors"]!=fixture["factors"]
                or failure["expected_rule_codes"]!=fixture["expected_rule_codes"]
                or failure["expected_status"]!=want or type(actual) is not list
                or any(type(code) is not str or code not in rule_codes for code in actual)
                or failure["observed_status"] not in (_MATRIX_NO_RISK,_MATRIX_RISK,_MATRIX_HELD)
                or actual==fixture["expected_rule_codes"] and failure["observed_status"]==want):
            raise ExperienceApplicationError("matrix failure evidence mismatch")
    return mid


def _matrix_initial_observation():
    # The prior native trial is retained as a historical observation, not
    # inserted as a new automatic execution or independently authenticated.
    root=Path(__file__).resolve().parents[2]
    raw=_r7_pinned_read(root,INITIAL_MATRIX_PATH,INITIAL_MATRIX_SHA)
    _r7_pinned_read(root,INITIAL_PLANNER_PATH,INITIAL_PLANNER_SHA)
    _r7_pinned_read(root,INITIAL_TEST_PATH,INITIAL_TEST_SHA)
    obs=_matrix_decode(raw.decode("utf-8"))
    if (obs.get("schema")!="UCIE_OPERATION_MATRIX_INITIAL_OBSERVATION_V01"
            or obs.get("origin")!="FIRST_PARTY_NATIVE_TEST_OUTPUT_RECONSTRUCTED"
            or obs.get("planner_source_sha256")!=INITIAL_PLANNER_SHA
            or obs.get("test_sha256")!=INITIAL_TEST_SHA or obs.get("test_count")!=8
            or obs.get("test_exit_code")!=0
            or any(obs.get(k) is not False for k in ("auto_promoted","production_adopted",
                       "upstream_fix_verified","independent_qa","export_allowed"))
            or any(obs.get(k)!=0 for k in ("network_requests","operating_database_writes"))):
        raise ExperienceApplicationError("initial observation contract violated")
    _validate_matrix_outcome(obs["selected"],obs["trial"])
    return {**obs,"receipt_sha256":INITIAL_MATRIX_SHA}


def _matrix_table_exists(conn):
    found=conn.execute("SELECT type,sql FROM sqlite_master WHERE name=?",(MATRIX_TABLE,)).fetchone()
    if found is None:
        return False
    if (found[0]!="table" or found[1]!=MATRIX_DDL
            or conn.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND tbl_name=?",
                            (MATRIX_TABLE,)).fetchone() is not None):
        raise ExperienceApplicationError("unexpected matrix ledger schema")
    return True


def _validate_matrix_receipt(receipt):
    from .p11_closed_loop import _parse
    keys={"schema","origin","observed_utc","selected","trial","history_identity_sha256",
          "public_snapshot_sha256","implementation_sha256","history_receipts",
          "public_evidence_records","auto_promoted","production_adopted","upstream_fix_verified",
          "independent_qa","export_allowed","network_requests"}
    if type(receipt) is not dict:
        raise ExperienceApplicationError("matrix receipt required")
    version=receipt.get("schema")
    if version==MATRIX_RECEIPT_SCHEMA_V2:
        keys.add("runtime_identity")
        if receipt.get("runtime_identity")!=_REVIEWED_MATRIX_RUNTIME:
            raise ExperienceApplicationError("unreviewed recorded runtime")
    elif version==MATRIX_RECEIPT_SCHEMA:
        if receipt.get("selected",{}).get("family") in _PY_MATRIX_CONTRACTS:
            raise ExperienceApplicationError("Python matrix requires runtime receipt")
    else:
        raise ExperienceApplicationError("unknown matrix receipt version")
    if (set(receipt)!=keys
            or receipt["origin"]!="P11_AUTOMATIC_FIRST_PARTY_TRIAL"
            or any(receipt[k] is not False for k in ("auto_promoted","production_adopted",
                   "upstream_fix_verified","independent_qa","export_allowed"))
            or type(receipt["network_requests"]) is not int or receipt["network_requests"]!=0
            or any(not _matrix_hex(receipt[k]) for k in ("history_identity_sha256",
                   "public_snapshot_sha256","implementation_sha256"))
            or type(receipt["history_receipts"]) is not int
            or not 1<=receipt["history_receipts"]<=2400
            or type(receipt["public_evidence_records"]) is not int
            or not 1<=receipt["public_evidence_records"]<=MAX_CATALOG_ROWS):
        raise ExperienceApplicationError("matrix receipt contract violated")
    _parse(receipt["observed_utc"])
    return _validate_matrix_outcome(receipt["selected"],receipt["trial"])


def _matrix_history(conn):
    """Verify all retained records; never rerun a fixture to validate a receipt."""
    initial=_matrix_initial_observation()
    records=[initial]
    seen={initial["selected"]["matrix_id"]}
    if _matrix_table_exists(conn):
        rows=conn.execute("SELECT matrix_id,receipt_json,receipt_sha256 FROM "+MATRIX_TABLE+
                          " ORDER BY matrix_id LIMIT ?",(len(OPERATION_MATRIX_FAMILIES)+1,)).fetchall()
        if len(rows)>=len(OPERATION_MATRIX_FAMILIES):
            raise ExperienceApplicationError("matrix receipt capacity exceeded")
        for mid,raw,sha in rows:
            receipt=_matrix_decode(raw)
            if (raw!=_matrix_json(receipt) or _r7_digest(receipt)!=sha
                    or _validate_matrix_receipt(receipt)!=mid or mid in seen):
                raise ExperienceApplicationError("matrix receipt linkage held")
            seen.add(mid)
            records.append({**receipt,"receipt_sha256":sha})
    return records


def _matrix_skill_ready(feedback):
    if (feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
            or feedback.get("recommendations_available") is not True
            or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
            or feedback.get("receipt_hash_unmatched")!=0):
        return False
    skill=[r for r in feedback["recipes"] if r["purpose_code"]=="SKILL_TEST_AUTOMATION"]
    return (len(skill)==1 and skill[0]["held_by_existing_gate"] is False
            and skill[0]["recommended_next_action"]=="SEEK_NEW_HYPOTHESIS_OR_REAL_METADATA_TRANSFER")


def _matrix_ids(records):
    return tuple(sorted(r["selected"]["matrix_id"] for r in records))


def _matrix_history_fingerprint(feedback,records):
    return _r7_digest([sorted(r["experience_id"] for r in feedback["experience_items"]),
                       sorted(r["receipt_sha256"] for r in records)])


def _matrix_summary(records):
    return {"record_count":len(records),
            "automatic_trial_count":sum(r["origin"]=="P11_AUTOMATIC_FIRST_PARTY_TRIAL" for r in records),
            "historical_observation_count":sum(r["origin"]!="P11_AUTOMATIC_FIRST_PARTY_TRIAL" for r in records),
            "matched_matrix_count":sum(r["trial"]["mismatched_cases"]==0 for r in records),
            "held_matrix_count":sum(r["trial"]["mismatched_cases"]>0 for r in records),
            "covered_matrix_ids":list(_matrix_ids(records)),
            "version_review":{r["selected"]["matrix_id"]:_matrix_version_review(r) for r in records},
            "records":records,"auto_promoted":False,"production_adopted":False}


def read_operation_matrix_history(root: Path):
    from contextlib import closing
    import sqlite3
    from .p11_closed_loop import _paths,enabled
    root=Path(root)
    if root.resolve()!=Path(__file__).resolve().parents[2]:
        raise ExperienceApplicationError("dedicated UCIE matrix history root required")
    db,marker=_paths(root)
    if any(p.is_symlink() or p.is_junction() for p in (root,root/"runtime",db,marker)):
        raise ExperienceApplicationError("unsafe matrix history root")
    if not enabled(root):
        return _matrix_summary([])
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=1)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        return _matrix_summary(_matrix_history(conn))


def run_one_operation_matrix(root: Path, *, now):
    """Fallback to one reviewed novel matrix after the R5 nominal queue.

    Recheck history under BEGIN IMMEDIATE before executing a bounded pure
    fixture. Store exact outcomes including failures atomically; an aborted
    transaction is not evidence. W04 snapshot is a separate read observation.
    """
    from contextlib import closing
    from . import p11_closed_loop as p11
    from .public_candidate_learning import _rows_from_stage10,_rows_from_stage15
    root=Path(root)
    db,marker=p11._paths(root)
    if any(p.is_symlink() or p.is_junction() for p in (root,root/"runtime",db,marker)):
        raise ExperienceApplicationError("unsafe matrix learner root")
    moment=p11._stamp(now)
    with closing(p11._conn(root)) as conn:
        conn.execute("BEGIN")
        feedback=_p11_feedback_from_connection(conn,include_records=True)
        if not _matrix_skill_ready(feedback):
            return None
        records=_matrix_history(conn)
        if len(records)==len(OPERATION_MATRIX_FAMILIES):
            return None
        before=_matrix_history_fingerprint(feedback,records)
        conn.execute("COMMIT")
    handoff=prepare_verification_handoff(root)
    rows=_rows_from_stage10(root)+_rows_from_stage15(root)
    plan=plan_operation_matrix(handoff,rows,feedback,prior_matrix_ids=_matrix_ids(records))
    if plan["selected"] is None:
        return None
    selected=_matrix_selected(plan["selected"])
    snapshot=_r7_digest(sorted((src,ref,skill,evidence,sorted(tags),hint)
                               for src,ref,skill,evidence,tags,hint in rows))
    # No network, no arbitrary execution, at most 16 fixtures under lock.
    with closing(p11._conn(root)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        current=_p11_feedback_from_connection(conn,include_records=True)
        current_records=_matrix_history(conn)
        if (not _matrix_skill_ready(current)
                or before!=_matrix_history_fingerprint(current,current_records)
                or selected["matrix_id"] in _matrix_ids(current_records)):
            return None
        # Do not displace a newly eligible original R5 nominal workload.
        nominal=p11._learning_selection(conn)
        if nominal is not None and nominal["best"] is not None:
            return None
        trial=_evaluate_operation_matrix(selected["family"],selected["matrix_id"])
        receipt={"schema":MATRIX_RECEIPT_SCHEMA_V2,"origin":"P11_AUTOMATIC_FIRST_PARTY_TRIAL",
                 "runtime_identity":_matrix_runtime_identity(),
                 "observed_utc":moment,"selected":selected,"trial":trial,
                 "history_identity_sha256":before,"public_snapshot_sha256":snapshot,
                 "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 "history_receipts":current["recorded_experiments"],
                 "public_evidence_records":plan["public_evidence_records"],
                 "auto_promoted":False,"production_adopted":False,"upstream_fix_verified":False,
                 "independent_qa":False,"export_allowed":False,"network_requests":0}
        mid=_validate_matrix_receipt(receipt)
        sha=_r7_digest(receipt)
        if not _matrix_table_exists(conn):
            conn.execute(MATRIX_DDL)
        conn.execute("INSERT INTO "+MATRIX_TABLE+" VALUES(?,?,?)",(mid,_matrix_json(receipt),sha))
        conn.execute("COMMIT")
    return {**receipt,"receipt_sha256":sha}


# Read-only reuse of the two source-pinned first-party detector comparisons.
# These are historical test observations, separate from P11 trial counts.
SCANDIR_PARENT_RECEIPT="640c2b19b99172695c1467374220e740985e30c0393f4c9776ca5b4861b0d19e"
SCANDIR_PARENT_MATRIX_ID="0904df0f0c3b32be2a03876f26f35422e5adebe98b5280675e401fc450663dc7"
SCANDIR_PUBLIC_REVISION="999a046b24cff4ba0e72b574196721f66bd08237"
SCANDIR_PUBLIC_EVIDENCE_SHA="14c75317fd64ec34b5595baf92f22b88d39820e65c1eb1661dce054b05566299"
SCANDIR_PUBLIC_URL="https://github.com/python/cpython/pull/153462"
SCANDIR_BASELINE_ARCHIVE="tests/ucie_scandir_review_stage_20261125/static_concurrency_baseline.py"
SCANDIR_BASELINE_SHA="f9a6ceb93a5844a4ee3ebaad4d10d30a9ed8a35bd9277a1ef9db90de99a69123"
SCANDIR_DISPATCH_RECEIPT="docs/UCIE_SCANDIR_DISPATCH_COMPARISON_20261125.json"
SCANDIR_DISPATCH_SHA="e851df878cc4f803c9fdaca508140d5ef7f7769c169b7ba3c829a7c31266f6d0"
SCANDIR_TEMP_RECEIPT="docs/UCIE_SCANDIR_TEMPORARY_COMPARISON_20261125.json"
SCANDIR_TEMP_SHA="05ffd582a0c784269e87be037df968426005a53335bb74d96fb8466e6e5c7193"
SCANDIR_DISPATCH_SOURCE="tests/ucie_scandir_dispatch_stage_20261125/static_concurrency.py"
SCANDIR_DISPATCH_SOURCE_SHA="e97fba8a2dd210c288a397da69605c7b345747453148093c25d2e4da4e44561a"
SCANDIR_TEMP_SOURCE="tests/ucie_scandir_review_stage_20261125/static_concurrency.py"
SCANDIR_TEMP_SOURCE_SHA="9289c96f4455ab36b413bafdafcf1f3fc5d8262e8efde2fcb92cff152a2dd1fd"
SCANDIR_DISPATCH_FIXTURE="tests/test_ucie_scandir_dispatch_baseline_20261125.py"
SCANDIR_DISPATCH_FIXTURE_SHA="af6916de0ee579e44d0584ac46495f83670c61bd0a4d0a4f03a3c65bf60d94bb"
SCANDIR_DISPATCH_TEST="tests/test_ucie_scandir_dispatch_challenger_20261125.py"
SCANDIR_DISPATCH_TEST_SHA="6f937610fc546afe5d65d1090d5abe37f27ddc413f377d962b530920105ad5c6"
SCANDIR_TEMP_FIXTURE="tests/test_ucie_scandir_temporary_baseline_20261125.py"
SCANDIR_TEMP_FIXTURE_SHA="503f952f2355db4f356e3941d00485e457935f8e3e974d002b0b813f6c7c57d5"
SCANDIR_TEMP_TEST="tests/test_ucie_scandir_temporary_challenger_20261125.py"
SCANDIR_TEMP_TEST_SHA="9bc2131851d008c150d576bbfe4403cc83a03a7912b29f713d2cbc5195151aa9"
SCANDIR_COMPARISON_PINS={
    SCANDIR_BASELINE_ARCHIVE:SCANDIR_BASELINE_SHA,
    SCANDIR_DISPATCH_RECEIPT:SCANDIR_DISPATCH_SHA,
    SCANDIR_TEMP_RECEIPT:SCANDIR_TEMP_SHA,
    SCANDIR_DISPATCH_SOURCE:SCANDIR_DISPATCH_SOURCE_SHA,
    SCANDIR_TEMP_SOURCE:SCANDIR_TEMP_SOURCE_SHA,
    SCANDIR_DISPATCH_FIXTURE:SCANDIR_DISPATCH_FIXTURE_SHA,
    SCANDIR_DISPATCH_TEST:SCANDIR_DISPATCH_TEST_SHA,
    SCANDIR_TEMP_FIXTURE:SCANDIR_TEMP_FIXTURE_SHA,
    SCANDIR_TEMP_TEST:SCANDIR_TEMP_TEST_SHA,
}


def _scandir_historical_parent_link(feedback):
    if (feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
            or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
            or feedback.get("receipt_hash_unmatched")!=0):
        return False
    history=feedback.get("operation_matrix_history")
    if type(history) is not dict or type(history.get("records")) is not list:
        return False
    matches=[r for r in history["records"] if r.get("receipt_sha256")==SCANDIR_PARENT_RECEIPT]
    if len(matches)!=1:
        return False
    r=matches[0]
    selected,trial=r["selected"],r["trial"]
    # The real caller obtains these records from the existing validated
    # SQLite snapshot; a separately supplied dict is not an attestation.
    raw={k:v for k,v in r.items() if k!="receipt_sha256"}
    return (_validate_matrix_receipt(raw)==SCANDIR_PARENT_MATRIX_ID
            and _r7_digest(raw)==SCANDIR_PARENT_RECEIPT
            and r["schema"]==MATRIX_RECEIPT_SCHEMA_V2
            and r["runtime_identity"]==_REVIEWED_MATRIX_RUNTIME
            and selected["family"]==PY_SCANDIR_MATRIX
            and selected["public_url"]==SCANDIR_PUBLIC_URL
            and selected["public_revision"]==SCANDIR_PUBLIC_REVISION
            and SCANDIR_PUBLIC_EVIDENCE_SHA in selected["evidence_sha256s"]
            and selected["contract_source_sha256"]==SCANDIR_BASELINE_SHA
            and trial["matched_cases"]==16 and trial["mismatched_cases"]==0)


def _comparison_counts(value,positive,negative):
    if (type(value) is not dict or any(type(value.get(k)) is not int or value[k]<0
                                     for k in ("tp","tn","fp","fn"))
            or value["tp"]+value["fn"]!=positive or value["tn"]+value["fp"]!=negative):
        raise ExperienceApplicationError("comparison counts disagree with fixed labels")
    return {k:value[k] for k in ("tp","tn","fp","fn")}


def _scandir_comparison(root,stage,previous=None):
    if stage==1:
        path,pin=SCANDIR_DISPATCH_RECEIPT,SCANDIR_DISPATCH_SHA
        artifact_pins=(SCANDIR_BASELINE_ARCHIVE,SCANDIR_DISPATCH_SOURCE,
                       SCANDIR_DISPATCH_FIXTURE,SCANDIR_DISPATCH_TEST)
        expected_schema="UCIE_FIRST_PARTY_SCANDIR_DISPATCH_COMPARISON_V01"
        fixture_count,test_count=32,47
        source_sha=SCANDIR_DISPATCH_SOURCE_SHA
    elif stage==2 and previous is not None:
        path,pin=SCANDIR_TEMP_RECEIPT,SCANDIR_TEMP_SHA
        artifact_pins=(SCANDIR_BASELINE_ARCHIVE,SCANDIR_DISPATCH_SOURCE,
                       SCANDIR_TEMP_SOURCE,SCANDIR_TEMP_FIXTURE,SCANDIR_TEMP_TEST)
        expected_schema="UCIE_SCANDIR_TEMPORARY_COMPARISON_V01"
        fixture_count,test_count=56,45
        source_sha=SCANDIR_TEMP_SOURCE_SHA
    else:
        raise ExperienceApplicationError("comparison chain incomplete")
    obs=_matrix_decode(_r7_pinned_read(root,path,pin).decode("utf-8"))
    for relative in artifact_pins:
        _r7_pinned_read(root,relative,SCANDIR_COMPARISON_PINS[relative])
    if (obs.get("schema")!=expected_schema
            or obs.get("status")!="SCOPED_SYNTHETIC_IMPROVEMENT_NOT_ADOPTED"
            or obs.get("runtime")!=_REVIEWED_MATRIX_RUNTIME
            or obs.get("evidence_origin")!="RECONSTRUCTED_FROM_NATIVE_TEST_OUTPUT_NOT_SIGNED"
            or any(obs.get(k) is not False for k in (
                "real_world_accuracy_verified","upstream_fix_verified","independent_qa","source_executed",
                "auto_promoted","production_approved","production_adopted","operating_db_modified",
                "worker_policy_changed","signed_rulepack_modified"))
            or obs["tests"]["final_count"]!=test_count or obs["tests"]["exit_code"]!=0
            or obs["tests"]["existing_p11_matrix_cases"]!=16
            or obs["tests"]["existing_p11_exact_result_mismatches"]!=0
            or obs["fixtures"]["fixed_before_challenger"] is not True
            or obs["fixtures"]["independent_labels"] is not False
            or obs["comparison"]["fixture_count"]!=fixture_count
            or obs["comparison"]["new_misclassifications"]!=0
            or obs["candidate"]["sha256"]!=source_sha):
        raise ExperienceApplicationError("historical comparison contract violated")
    half=fixture_count//2
    if stage==1:
        parent=obs["parent"]
        if (parent["automatic_matrix_receipt_sha256"]!=SCANDIR_PARENT_RECEIPT
                or parent["source_id"]!="repo:python/cpython"
                or parent["public_url"]!=SCANDIR_PUBLIC_URL or parent["revision"]!=SCANDIR_PUBLIC_REVISION
                or parent["evidence_sha256"]!=SCANDIR_PUBLIC_EVIDENCE_SHA
                or parent["matched_cases"]!=16 or obs["baseline"]["sha256"]!=SCANDIR_BASELINE_SHA
                or obs["fixtures"]["sha256"]!=SCANDIR_DISPATCH_FIXTURE_SHA
                or obs["tests"]["sha256"]!=SCANDIR_DISPATCH_TEST_SHA):
            raise ExperienceApplicationError("first comparison source linkage mismatch")
        totals=obs["comparison"]["total"]
        old=_comparison_counts(totals["baseline"],half,half)
        new=_comparison_counts(totals["candidate"],half,half)
        older=None
    else:
        if (obs["prior_comparison_sha256"]!=previous["receipt_sha256"]
                or obs["parent_matrix_receipt_sha256"]!=SCANDIR_PARENT_RECEIPT
                or obs["source_id"]!="repo:python/cpython" or obs["public_url"]!=SCANDIR_PUBLIC_URL
                or obs["public_revision"]!=SCANDIR_PUBLIC_REVISION
                or obs["operating_baseline"]["sha256"]!=SCANDIR_BASELINE_SHA
                or obs["prior_candidate"]["sha256"]!=previous["candidate_sha256"]
                or obs["fixtures"]["sha256"]!=SCANDIR_TEMP_FIXTURE_SHA
                or obs["tests"]["sha256"]!=SCANDIR_TEMP_TEST_SHA
                or obs["comparison"]["new_fixture_count"]!=24
                or obs["comparison"]["previous_32_observations_exactly_equal"] is not True):
            raise ExperienceApplicationError("second comparison source linkage mismatch")
        totals=obs["comparison"]["totals"]
        old=_comparison_counts(totals["operating"],half,half)
        new=_comparison_counts(totals["candidate"],half,half)
        older=_comparison_counts(totals["prior_candidate"],half,half)
        if (older["fp"]!=previous["candidate"]["fp"] or older["fn"]!=previous["candidate"]["fn"]+12
                or old["fp"]!=previous["baseline"]["fp"] or old["fn"]!=previous["baseline"]["fn"]+12):
            raise ExperienceApplicationError("comparison cohort extension mismatch")
    if new["fp"] or new["fn"] or not (old["fp"] or old["fn"]):
        raise ExperienceApplicationError("comparison improvement not supported")
    return {"record_kind":"HISTORICAL_FIRST_PARTY_PREVENTION_COMPARISON",
            "stage":stage,"receipt_sha256":pin,"candidate_sha256":source_sha,
            "baseline_sha256":SCANDIR_BASELINE_SHA,"parent_matrix_receipt_sha256":SCANDIR_PARENT_RECEIPT,
            "previous_comparison_sha256":None if previous is None else previous["receipt_sha256"],
            "source_id":"repo:python/cpython","public_url":SCANDIR_PUBLIC_URL,
            "public_revision":SCANDIR_PUBLIC_REVISION,"fixture_count":fixture_count,
            "baseline":old,"candidate":new,"prior_candidate":older,
            "test_count":test_count,"observed_runtime":obs["runtime"],
            "historical_result_is_current_pass":False,"independent_qa":False,
            "upstream_fix_verified":False,"automatic_retest_authorized":False,
            "production_adopted":False,"auto_promoted":False,"export_allowed":False}


def review_prevention_comparisons(root: Path,feedback=None):
    """Read fixed evidence chain; never import or execute a candidate scanner."""
    if feedback is None:
        feedback=p11_feedback_preview(root,include_records=True,include_operation_matrices=True)
    result={"schema":"UCIE_PREVENTION_COMPARISON_REVIEW_V01",
            "status":"PREVENTION_COMPARISON_REVIEW_HELD","items":[],
            "parent_matrix_receipt_linked":False,"recommended_candidate_sha256":None,
            "current_baseline_context":"NOT_CHECKED","new_trials_executed":0,
            "worker_policy_changed":False,"production_adopted":False,"auto_promoted":False}
    try:
        first=_scandir_comparison(root,1)
        result["items"].append(first)
        second=_scandir_comparison(root,2,first)
        result["items"].append(second)
        linked=_scandir_historical_parent_link(feedback)
        current=_matrix_current_contract(PY_SCANDIR_MATRIX)
        result.update(parent_matrix_receipt_linked=linked,current_baseline_context=current)
        if linked and current=="REVIEWED_CONTEXT_MATCHED":
            result.update(status="PREVENTION_COMPARISON_REVIEW_READY_NOT_ADOPTED",
                          recommended_candidate_sha256=second["candidate_sha256"])
    except (ValueError,OSError,KeyError,TypeError):
        pass
    return result


# Official-document based operation comparison. Keep original PS/MCP and
# combined four-domain receipts immutable, separate from P11 learning counts.
OPERATION_REVIEW_RECEIPT="docs/UCIE_FOUR_DOMAIN_OPERATION_COMPARISON_20261125.json"
OPERATION_REVIEW_SHA="9a5c15f685e4e0993b3662cc56d885beebe0cefe8cda3bc909f809b8167b8fc3"
OPERATION_PRIOR_RECEIPT="docs/UCIE_OPERATION_CONTRACT_COMPARISON_20261125.json"
OPERATION_PRIOR_SHA="1b73bfce4bf85d8cc831ebb331171c93814d3f398b09bbf47e40c1f4375158d5"
OPERATION_BASE_PATH="src/ucie_miner/operation_prevention.py"
OPERATION_PRIOR_PATH="src/ucie_miner/operation_prevention_review_v02.py"
OPERATION_PRIOR_SOURCE_SHA="336002fa58ade6043cb0c4f4eb089f5f112f468ddd4b47ac2404dec2545d5898"
OPERATION_REVIEW_PATH="src/ucie_miner/operation_prevention_review_v03.py"
OPERATION_REVIEW_SOURCE_SHA="c3e154ce71c6736a2e26255588b9cae669013660af567365b2535d7a65c5e0eb"
OPERATION_PRIOR_FIXTURE="tests/test_ucie_operation_contract_extension_baseline_20261125.py"
OPERATION_PRIOR_TEST="tests/test_ucie_operation_contract_extension_20261125.py"
OPERATION_REVIEW_FIXTURE="tests/test_ucie_git_windows_contract_baseline_20261125.py"
OPERATION_REVIEW_TEST="tests/test_ucie_operation_review_bundle_20261125.py"
OPERATION_REVIEW_PINS={
    OPERATION_REVIEW_RECEIPT:OPERATION_REVIEW_SHA,
    OPERATION_PRIOR_RECEIPT:OPERATION_PRIOR_SHA,
    OPERATION_BASE_PATH:OPERATION_MATRIX_CONTRACT_SHA,
    OPERATION_PRIOR_PATH:OPERATION_PRIOR_SOURCE_SHA,
    OPERATION_REVIEW_PATH:OPERATION_REVIEW_SOURCE_SHA,
    OPERATION_PRIOR_FIXTURE:"9aad4c8433b3b4f8b01dcffcbf6a9775ccd90334c5db16a2dba15ed4cc9fa951",
    OPERATION_PRIOR_TEST:"b7b659977a4a0c64bc9ad2ea1ff2427fc308d1375fcef726b86969477b67f442",
    OPERATION_REVIEW_FIXTURE:"c152eb4a03ccbf0f4a262f9dba742df30920e0d1c4e2d0cda7e9d59941018f5a",
    OPERATION_REVIEW_TEST:"142775201580274d6622963d8af011a124c074d55624e37a510eb3e34b2f8e17",
}
OPERATION_REVIEW_ALIASES={
    "powershell":("powershell","ps","파워셸","set-variable"),
    "mcp":("mcp","api","mcp api","iserror"),
    "git":("git","깃","git push","lease"),
    "windows":("windows","윈도우","windows path","경로","reparse"),
}
_OPERATION_REVIEW_FAMILIES={
    "powershell":"PS_SCOPE_CASE_BRACE_INTERACTION",
    "mcp":"MCP_CORRELATION_ENVELOPE_INTERACTION",
    "git":"GIT_LEASE_TARGET_FORCE_INTERACTION",
    "windows":"WIN_PATH_BOUNDARY_INTERACTION",
}
_OPERATION_REVIEW_DOCS={
    "powershell":("https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/set-variable?view=powershell-5.1",
                  "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables?view=powershell-5.1"),
    "mcp":("https://modelcontextprotocol.io/specification/2025-11-25/server/tools",
           "https://modelcontextprotocol.io/specification/2025-11-25/schema"),
    "git":("https://git-scm.com/docs/git-push","https://git-scm.com/docs/git-remote"),
    "windows":("https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points",
               "https://learn.microsoft.com/en-us/windows/wsl/case-sensitivity"),
}


def _operation_comparison_counts(raw):
    fields={"exact","held","no_listed_pattern","missed_required_review"}
    if (type(raw) is not dict or set(raw)!=fields
            or any(type(x) is not int or not 0<=x<=16 for x in raw.values())
            or raw["held"]+raw["no_listed_pattern"]>16
            or raw["missed_required_review"]>raw["no_listed_pattern"]):
        raise ExperienceApplicationError("invalid operation comparison counts")
    return dict(raw)


def _operation_comparison_observation(root):
    def read(path):
        return _r7_pinned_read(root,path,OPERATION_REVIEW_PINS[path])
    parent=_matrix_decode(read(OPERATION_PRIOR_RECEIPT).decode("utf-8"))
    obs=_matrix_decode(read(OPERATION_REVIEW_RECEIPT).decode("utf-8"))
    for path in (OPERATION_PRIOR_FIXTURE,OPERATION_PRIOR_TEST,OPERATION_REVIEW_FIXTURE,OPERATION_REVIEW_TEST):
        read(path)
    for record,schema,count,fixture,test in (
            (parent,"UCIE_OPERATION_CONTRACT_COMPARISON_V01",8,OPERATION_PRIOR_FIXTURE,OPERATION_PRIOR_TEST),
            (obs,"UCIE_FOUR_DOMAIN_COMPARISON_V01",9,OPERATION_REVIEW_FIXTURE,OPERATION_REVIEW_TEST)):
        if (record["schema"]!=schema or record["status"]!="SCOPED_FIRST_PARTY_EXTENSION_NOT_ADOPTED"
                or record["origin"]!="RECONSTRUCTED_FROM_NATIVE_TEST_OUTPUT_NOT_SIGNED"
                or record["baseline"]["sha256"]!=OPERATION_MATRIX_CONTRACT_SHA
                or record["test"]["count"]!=count or record["test"]["exit_code"]!=0
                or record["test"]["path"]!=test or record["test"]["sha256"]!=OPERATION_REVIEW_PINS[test]
                or record["fixtures"]["path"]!=fixture or record["fixtures"]["sha256"]!=OPERATION_REVIEW_PINS[fixture]
                or record["fixtures"]["fixed_before_candidate"] is not True
                or record["fixtures"]["independent_labels"] is not False
                or any(record.get(k) is not False for k in (
                    "production_adopted","auto_promoted","independent_qa","upstream_fix_verified",
                    "live_api_called","operating_db_modified","worker_policy_changed",
                    "default_scanner_changed","signed_rulepack_modified","source_revision_attested"))
                or record["comparison"]["existing_p11"]!={"cases":48,"exact_row_mismatches":0,
                                                          "learning_trials_executed":0}):
            raise ExperienceApplicationError("historical operation observation contract held")
    if (obs["parent_comparison"]!={"path":OPERATION_PRIOR_RECEIPT,"sha256":OPERATION_PRIOR_SHA}
            or parent["candidate"]["sha256"]!=OPERATION_PRIOR_SOURCE_SHA
            or obs["prior"]["sha256"]!=OPERATION_PRIOR_SOURCE_SHA
            or obs["candidate"]["sha256"]!=OPERATION_REVIEW_SOURCE_SHA
            or obs["runtime"]!=_REVIEWED_MATRIX_RUNTIME
            or obs["fixtures"]["total_distinct_cases"]!=64
            or obs["fixtures"]["new_case_count"]!=32
            or parent["fixtures"]["case_count"]!=32
            or obs["fixtures"]["prior_cohort_sha256"]!=parent["fixtures"]["cohort_sha256"]
            or obs["comparison"]["prior_candidate_conditions"]!=32
            or obs["comparison"]["prior_candidate_exact_row_mismatches"]!=0
            or set(x["url"] for x in parent["public_sources"])!=
                set(_OPERATION_REVIEW_DOCS["powershell"]+_OPERATION_REVIEW_DOCS["mcp"])
            or set(x["url"] for x in obs["public_sources"])!=
                set(_OPERATION_REVIEW_DOCS["git"]+_OPERATION_REVIEW_DOCS["windows"])):
        raise ExperienceApplicationError("operation comparison chain held")
    domains=[]
    for domain,docs in _OPERATION_REVIEW_DOCS.items():
        row=obs["comparison"][domain]
        if row["cases"]!=16:
            raise ExperienceApplicationError("unexpected operation fixture count")
        before=_operation_comparison_counts(row["baseline"])
        after=_operation_comparison_counts(row["candidate"])
        if after["exact"]!=16 or after["missed_required_review"]!=0 or before["exact"]>=16:
            raise ExperienceApplicationError("operation comparison not supported")
        if domain in ("powershell","mcp"):
            p=parent["comparison"][domain]
            if (p["cases"],p["baseline"],p["candidate"])!=(16,before,after):
                raise ExperienceApplicationError("prior operation observations disagree")
        domains.append({"domain":domain,"fixture_count":16,"baseline":before,"candidate":after,
                        "official_document_urls":list(docs),"related_matrix":None})
    return {"record_kind":"HISTORICAL_FIRST_PARTY_OPERATION_COMPARISON",
            "receipt_sha256":OPERATION_REVIEW_SHA,"prior_comparison_sha256":OPERATION_PRIOR_SHA,
            "baseline_sha256":OPERATION_MATRIX_CONTRACT_SHA,"prior_candidate_sha256":OPERATION_PRIOR_SOURCE_SHA,
            "candidate_sha256":OPERATION_REVIEW_SOURCE_SHA,"domains":domains,"fixture_count":64,
            "existing_p11_conditions":48,"prior_candidate_conditions":32,"test_count":9,
            "runtime":obs["runtime"],"source_kind":"OFFICIAL_DOCUMENTATION_NOT_REPOSITORY_REVISION",
            "historical_result_is_current_pass":False,"independent_qa":False,
            "upstream_fix_verified":False,"automatic_retest_authorized":False,
            "production_adopted":False,"auto_promoted":False,"export_allowed":False}


def review_operation_comparisons(root: Path,feedback=None):
    """Reuse fixed comparison receipts without rerunning or importing candidates."""
    result={"schema":"UCIE_OPERATION_COMPARISON_REVIEW_V01",
            "status":"OPERATION_COMPARISON_REVIEW_HELD","record":None,
            "recommended_candidate_sha256":None,"current_context":"NOT_CHECKED",
            "new_trials_executed":0,"production_adopted":False,"auto_promoted":False}
    try:
        record=_operation_comparison_observation(root)
        result["record"]=record
        if feedback is None:
            feedback=p11_feedback_preview(root,include_records=True,include_operation_matrices=True)
        # Related operating matrix receipts are topic context only: not the
        # source of the new official-document fixtures, and not approval.
        history=feedback.get("operation_matrix_history")
        if (feedback.get("status")!="P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
                or feedback.get("receipt_hash_matches")!=feedback.get("recorded_experiments")
                or feedback.get("receipt_hash_unmatched")!=0
                or type(history) is not dict or type(history.get("records")) is not list):
            result["current_context"]="EXISTING_HISTORY_HELD"
            return result
        for domain in record["domains"]:
            family=_OPERATION_REVIEW_FAMILIES[domain["domain"]]
            matches=[r for r in history["records"] if r["selected"]["family"]==family]
            if len(matches)>1:
                raise ExperienceApplicationError("related operation history identity collision")
            if matches:
                row=matches[0]
                mid=row["selected"]["matrix_id"]
                raw={k:v for k,v in row.items() if k!="receipt_sha256"}
                valid=(row["receipt_sha256"]==INITIAL_MATRIX_SHA and row==_matrix_initial_observation()
                       if row["origin"]=="FIRST_PARTY_NATIVE_TEST_OUTPUT_RECONSTRUCTED"
                       else _validate_matrix_receipt(raw)==mid and _r7_digest(raw)==row["receipt_sha256"])
                if not valid:
                    raise ExperienceApplicationError("related operation history held")
                domain["related_matrix"]={"matrix_id":mid,"receipt_sha256":row["receipt_sha256"],
                                            "relation":"RELATED_SCOPE_NOT_APPROVAL_OR_PARENT_EVIDENCE"}
        # Preserve the historical receipt projection on current source drift.
        current=_matrix_current_contract("PS_SCOPE_CASE_BRACE_INTERACTION")
        result["current_context"]=current
        if current!="REVIEWED_CONTEXT_MATCHED":
            return result
        for path in (OPERATION_PRIOR_PATH,OPERATION_REVIEW_PATH):
            _r7_pinned_read(root,path,OPERATION_REVIEW_PINS[path])
        result.update(status="OPERATION_COMPARISON_REVIEW_READY_NOT_ADOPTED",
                      recommended_candidate_sha256=OPERATION_REVIEW_SOURCE_SHA)
    except (ValueError,OSError,KeyError,TypeError):
        if result["record"] is not None:
            result["current_context"]="SOURCE_OR_RELATED_HISTORY_REVIEW_REQUIRED"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="UCIE P8 experience and real-public-metadata read-only evaluation")
    parser.add_argument("--ucie-root", type=Path, required=True)
    parser.add_argument("--mode", choices=("experience", "real-catalog", "hypothesis-review", "operation-matrix-preview", "operation-matrix-history"), default="experience")
    parser.add_argument("--queries", type=int, default=32)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    try:
        if args.mode=="operation-matrix-history":
            result=read_operation_matrix_history(args.ucie_root)
            result["status"]="P11_OPERATION_MATRIX_HISTORY_READ_ONLY"
        elif args.mode=="operation-matrix-preview":
            history=read_operation_matrix_history(args.ucie_root)
            result=discover_operation_matrix(args.ucie_root,prior_matrix_ids=tuple(history["covered_matrix_ids"]))
        elif args.mode=="hypothesis-review":
            result=select_reviewed_transfer_hypothesis(args.ucie_root)
        else:
            result = (experience_library_preview(args.ucie_root)
                      if args.mode == "experience" else
                      benchmark_existing_ucie_public_catalog(
                          args.ucie_root, queries=args.queries, repeats=args.repeats))
    except (ValueError, OSError) as exc:
        print(json.dumps({
            "schema": SCHEMA, "status": "FAIL_CLOSED",
            "error_type": type(exc).__name__,
            "network_requests": 0, "operating_database_writes": 0,
            "v1_accepted": False,
        }, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    return 0 if result["status"] not in (
        "REAL_PUBLIC_METADATA_QUERY_MISMATCH_HOLD", "FIRST_PARTY_MATRIX_REGRESSION_HELD", "FAIL_CLOSED") else 3


if __name__ == "__main__":
    raise SystemExit(main())
