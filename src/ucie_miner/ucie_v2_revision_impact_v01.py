"""UCIE V2 B3: bounded, source-linked, affected-only retest proposals.

This is an inert review engine. It never fetches new evidence, executes a test,
modifies an operating DB, automatically promotes a skill, or schedules work.
An incoming candidate digest is an UNVERIFIED signal, never an authenticated
official revision. Real source identity must be checked separately before QA.
"""
from __future__ import annotations

from hashlib import sha256
import json
import re

SCHEMA = "UCIE_V2_REVISION_IMPACT_REVIEW_V01"
MAX_SIGNALS = 8
# Source identity pins come from the exact existing UCIE authored products.
# A changed source contract requires a reviewed update, not silent adoption.
PINS = {
    "repo:modelcontextprotocol/python-sdk":
        "754254c08fe1c3eda18b69da3d336106fe8d72d6",
    "doc:python/cpython":
        "9d78f43c4d521c1adfe339731628feadc834728ff09112c29e63ebc09406c45a",
    "doc:git/git":
        "1cdd1c7339dfc64093687b6e072d59feee584b8639c0203ece0a1150ce23d325",
}
MCP_ASSET = "UCIE-CAPSULE-MCP-PROMPTS-GET-20261126-01"
MCP_SKILLBOOK = "UCIE-SKILLBOOK-MCP-PROMPTS-003"
PY_BOOK = "UCIE-SKILLBOOK-PY-SCANDIR-001"
GIT_BOOK = "UCIE-SKILLBOOK-GIT-PORCELAIN-002"
PRINCIPLE = "UCIE-PRINCIPLE-PYTHON-GIT-BOUNDED-METADATA-001"
# Explicit whitelisted test names. No signal is ever allowed to choose
# a filename, command, executable, path or additional network endpoint.
ASSETS = {
    MCP_ASSET: {
        "sources": ("repo:modelcontextprotocol/python-sdk",),
        "depends_on": (),
        "tests": ("test_ucie_v2_capsule_v01.py",),
    },
    MCP_SKILLBOOK: {
        "sources": ("repo:modelcontextprotocol/python-sdk",),
        "depends_on": (),
        "tests": ("test_ucie_mcp_guide_local_reader_v01.py",
                  "test_ucie_mcp_prompt_regression_v01.py"),
    },
    PY_BOOK: {
        "sources": ("doc:python/cpython",),
        "depends_on": (),
        "tests": ("test_ucie_skillbook_product_v01.py",),
    },
    GIT_BOOK: {
        "sources": ("doc:git/git",),
        "depends_on": (),
        "tests": ("test_ucie_skillbook_002_git_porcelain_v01.py",),
    },
    PRINCIPLE: {
        "sources": (),
        "depends_on": (PY_BOOK, GIT_BOOK),
        "tests": ("test_ucie_skillbook_principle_composer_v01.py",),
    },
}
HEX_PIN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


class RevisionImpactError(ValueError):
    """Invalid input or drift: no output/scheduling and no source-text echo."""


def _exact(actual: object, expected: object) -> bool:
    return type(actual) is type(expected) and actual == expected


def build_current_graph() -> dict:
    """Read *actual* UCIE authored contracts, check their frozen source pins."""
    from .source_registry import get_source, SourceRegistryError, ACTIVE
    from .ucie_v2_capsule_v01 import build_from_existing_ucie
    from .skillbook_product_v01 import build_skillbook as build_py
    from .skillbook_git_porcelain_product_v01 import build_skillbook as build_git
    from .skillbook_principle_composer_v01 import (
        compose_bounded_metadata_principle,
    )
    try:
        for sid in PINS:
            record = get_source(sid)
            if (record.get("status") != ACTIVE or
                    record.get("fetch_authorized_by_this_registry") is not False):
                raise RevisionImpactError("approved registry drift")
        capsule, py, git, principle = (
            build_from_existing_ucie(), build_py(), build_git(),
            compose_bounded_metadata_principle(),
        )
    except (SourceRegistryError, KeyError, TypeError, ValueError) as exc:
        raise RevisionImpactError("existing UCIE source/asset contracts unavailable") from exc
    if (capsule.capsule_id != MCP_ASSET
            or capsule.skillbook_id != MCP_SKILLBOOK
            or capsule.fixed_commit != PINS["repo:modelcontextprotocol/python-sdk"]
            or capsule.independent_qa != "NOT_VERIFIED"
            or capsule.rights != "NOT_APPROVED"
            or capsule.customer_release != "NOT_AUTHORIZED"):
        raise RevisionImpactError("B1 capsule source or authority drift")
    for book, identifier, sid in (
        (py, PY_BOOK, "doc:python/cpython"),
        (git, GIT_BOOK, "doc:git/git"),
    ):
        entry = book.get("library_entry")
        src = book.get("source_evidence")
        if (type(entry) is not dict or type(src) is not dict
                or book.get("skillbook_id") != identifier
                or entry.get("source_id") != sid
                or entry.get("evidence_sha256") != PINS[sid]
                or src.get("source_document_sha256") != PINS[sid]
                or entry.get("approval_status") != "NOT_APPROVED"
                or entry.get("export_allowed") is not False
                or book.get("export_allowed") is not False
                or book.get("status") != "FIRST_PARTY_DRAFT_NOT_APPROVED"):
            raise RevisionImpactError("SkillBook source or rights drift")
    if (principle.get("principle_id") != PRINCIPLE
            or principle.get("generalization_method") !=
                    "FIRST_PARTY_CURATED_EXPLICIT_COMPARISON"
            or principle.get("status") !=
                    "UCIE_CURATED_CROSS_SOURCE_CHAPTER_DRAFT_NO_GO"
            or principle.get("export_allowed") is not False
            or principle.get("automatic_promotion") is not False
            or principle.get("model_trained") is not False
            or principle.get("independent_qa_verified") is not False):
        raise RevisionImpactError("curated cross-source principle drift")
    rows = principle.get("sources")
    if (type(rows) is not list or len(rows) != 2
            or {r.get("skillbook_id") for r in rows if type(r) is dict}
                    != {PY_BOOK, GIT_BOOK}):
        raise RevisionImpactError("principle lineage missing")
    if any(row.get("source_id") not in PINS
           or row.get("document_sha256") != PINS[row["source_id"]]
           for row in rows):
        raise RevisionImpactError("principle source pin mismatch")
    if (set(ASSETS) != {MCP_ASSET, MCP_SKILLBOOK, PY_BOOK, GIT_BOOK, PRINCIPLE}
            or any((set(v["sources"]) - set(PINS)
                    or set(v["depends_on"]) - set(ASSETS)
                    or not v["tests"]) for v in ASSETS.values())):
        raise RevisionImpactError("unreviewed asset graph")
    return {
        "schema": SCHEMA,
        "status": "READ_ONLY_SOURCE_AND_SKILLBOOK_GRAPH_REVIEW",
        "source_pins": dict(sorted(PINS.items())),
        "assets": tuple(sorted(ASSETS)),
        "first_party_curated_principle_only": True,
        "autonomous_generalization_verified": False,
        "source_network_requests": 0,
        "operating_database_writes": 0,
        "graph_scope": "FIRST_FIVE_PINNED_ASSETS_ONLY",
        "global_asset_coverage_verified": False,
    }


def assess_revision_impacts(signals: tuple[dict, ...]) -> dict:
    """Plan only affected tests, validating ALL input before generating advice.

    Signal fields: source_id, previous_pin, candidate_pin.
    candidate_pin is a claimed SHA, not authenticated/newly fetched evidence.
    Unlinked approved sources do not spuriously schedule unrelated testing.
    """
    graph = build_current_graph()
    return _assess_graph(signals, graph, PINS, ASSETS)


def _assess_graph(signals: tuple[dict, ...], graph: dict,
                  pins: dict, assets: dict) -> dict:
    """Shared bounded closure; callers supply only internally built graphs."""
    from .source_registry import get_source, SourceRegistryError, ACTIVE
    if type(signals) is not tuple or len(signals) > MAX_SIGNALS:
        raise RevisionImpactError("bounded tuple of source signals required")
    seen = set()
    changed, unlinked, unchanged = set(), set(), set()
    for signal in signals:
        if type(signal) is not dict or set(signal) != {
                "source_id", "previous_pin", "candidate_pin"}:
            raise RevisionImpactError("invalid source signal fields")
        sid, previous, candidate = (
            signal["source_id"], signal["previous_pin"], signal["candidate_pin"])
        if type(sid) is not str or sid in seen:
            raise RevisionImpactError("duplicate or invalid source")
        seen.add(sid)
        try:
            source = get_source(sid)
        except SourceRegistryError as exc:
            raise RevisionImpactError("unapproved or unknown source") from exc
        if source.get("status") != ACTIVE:
            raise RevisionImpactError("research-only source rejected")
        known = pins.get(sid)
        if (known is None and previous is not None or
                known is not None and not _exact(previous, known)):
            raise RevisionImpactError("missing or stale original source pin")
        if (type(candidate) is not str or HEX_PIN.fullmatch(candidate) is None
                or known is not None and len(candidate) != len(known)):
            raise RevisionImpactError("candidate pin must be a bounded digest")
        if known is None:
            unlinked.add(sid)
        elif candidate == known:
            unchanged.add(sid)
        else:
            changed.add(sid)
    impacted = {
        asset_id for asset_id, definition in assets.items()
        if set(definition["sources"]) & changed
    }
    # Bounded dependency closure, with no whole-repository fallback.
    for _ in range(len(assets)):
        next_impacted = set(impacted)
        for asset_id, definition in assets.items():
            if set(definition["depends_on"]) & impacted:
                next_impacted.add(asset_id)
        if next_impacted == impacted:
            break
        impacted = next_impacted
    files = sorted({name for key in impacted for name in assets[key]["tests"]})
    return {
        "schema": SCHEMA,
        "status": ("REVIEW_ONLY_AFFECTED_RETEST_PROPOSAL"
                   if impacted else "NO_LINKED_RETEST_IN_BOUNDED_GRAPH"),
        "affected_assets": sorted(impacted),
        "unaffected_assets": sorted(set(assets) - impacted),
        "candidate_changed_source_ids": sorted(changed),
        "unlinked_approved_source_ids": sorted(unlinked),
        "unchanged_source_ids": sorted(unchanged),
        "proposed_test_files": files,
        "candidate_pin_independently_authenticated": False,
        "tests_executed": False,
        "independent_qa_verified": False,
        "customer_release_authorized": False,
        "automatic_scheduling": False,
        "auto_promoted": False,
        "model_trained": False,
        "network_requests": 0,
        "operating_database_writes": 0,
        "graph_asset_count": len(graph["assets"]),
        "graph_scope": graph["graph_scope"],
        "global_asset_coverage_verified": False,
    }


# Additive integration: do not mutate the historical five-asset contract.
INTEGRATED_SCHEMA = "UCIE_V2_B3_B4_INTEGRATED_IMPACT_REVIEW_V01"
VERSION_ENGINE = "UCIE-B4-VERSION-ENGINE"
VERSION_BOOK = "UCIE-B4-VERSION-SKILLBOOK"
VERSION_LESSON = "UCIE-B4-VERSION-NEGATIVE_LESSON"


def _digest(value: object) -> str:
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False)
                  .encode("utf-8")).hexdigest()


def build_integrated_review_graph() -> dict:
    """Join validated existing assets with the generated version review shelf.

    Document pins and repository revision hints are distinct dependencies.
    The latter remain unverified W02 metadata; the Git-labelled synthetic
    transfer case must not add a Git source dependency to this engine.
    """
    from .ucie_v2_transfer_knowledge_evolution_v01 import (
        search_version_review_assets, VERSION_TEST_FILE,
    )
    old = build_current_graph()
    shelf = search_version_review_assets()
    rows = shelf["assets"]
    if (shelf["release_authorized"] is not False
            or shelf["total_assets"] != 3 or len(rows) != 3
            or {r["asset_id"] for r in rows} != {
                VERSION_ENGINE, VERSION_BOOK, VERSION_LESSON}
            or any(r.get("export_allowed") is not False
                   or r.get("rights_approved") is not False
                   or r.get("independent_qa_verified") is not False
                   or r.get("review_sha256") != shelf["review_sha256"]
                   or r.get("test_module") != VERSION_TEST_FILE
                   or r.get("source_lineage") != shelf["source_lineage"]
                   or r.get("content_sha256") != _digest({
                       k: v for k, v in r.items() if k != "content_sha256"})
                   for r in rows)):
        raise RevisionImpactError("version asset evidence or authority drift")
    lineage = shelf["source_lineage"]
    if (len(lineage) != 2 or {r["source_id"] for r in lineage} != {
            "repo:python/cpython", "repo:PowerShell/PowerShell"}
            or any(r.get("source_authenticated") is not False
                   or type(r.get("revision_hint")) is not str
                   or len(r["revision_hint"]) != 40
                   or HEX_PIN.fullmatch(r["revision_hint"]) is None
                   for r in lineage)):
        raise RevisionImpactError("version asset parent pin drift")
    version_pins = {r["source_id"]: r["revision_hint"] for r in lineage}
    if set(version_pins) & set(PINS):
        raise RevisionImpactError("ambiguous source pin identity")
    pins = {**PINS, **version_pins}
    assets = {key: dict(value) for key, value in ASSETS.items()}
    assets[VERSION_ENGINE] = {
        "sources": tuple(sorted(version_pins)), "depends_on": (),
        "tests": (VERSION_TEST_FILE,),
    }
    for key in (VERSION_BOOK, VERSION_LESSON):
        assets[key] = {"sources": (), "depends_on": (VERSION_ENGINE,),
                       "tests": (VERSION_TEST_FILE,)}
    graph = {
        "schema": INTEGRATED_SCHEMA,
        "graph_scope": "FIRST_FIVE_PINNED_PLUS_THREE_VERSION_REVIEW_ASSETS",
        "assets": tuple(sorted(assets)), "dependencies": assets,
        "source_pins": dict(sorted(pins.items())),
        "source_pin_kinds": {
            sid: ("UNAUTHENTICATED_REVIEW_REVISION_HINT" if sid in version_pins
                  else "HISTORICAL_DOCUMENT_DIGEST" if sid.startswith("doc:")
                  else "HISTORICAL_SOURCE_COMMIT")
            for sid in sorted(pins)
        },
        "version_asset_revision_hashes": {
            r["asset_id"]: r["content_sha256"] for r in rows},
        "version_review_sha256": shelf["review_sha256"],
        "legacy_graph_sha256": _digest(old),
        "global_asset_coverage_verified": False,
        "source_revision_authenticated": False,
        "customer_release_authorized": False,
    }
    return {**graph, "graph_sha256": _digest(graph)}


def assess_integrated_revision_impacts(signals: tuple[dict, ...]) -> dict:
    """One validated batch, one closure, one deduplicated test proposal.

    This is a deterministic candidate receipt, not an event persisted to a
    ledger or a new upstream observation. Keep historical hashes available.
    """
    graph = build_integrated_review_graph()
    report = _assess_graph(signals, graph, graph["source_pins"],
                           graph["dependencies"])
    affected = set(report["affected_assets"])
    result = {
        **report, "schema": INTEGRATED_SCHEMA,
        "graph_sha256": graph["graph_sha256"],
        "source_signal_sha256": _digest(sorted(signals, key=lambda s: s["source_id"])),
        "asset_review_states": [
            {"asset_id": aid,
             "status": "HOLD_CANDIDATE_CHANGE_RETEST_PROPOSED" if aid in affected
                       else "HISTORIC_EVIDENCE_PRESERVED_NO_NEW_PROOF",
             "previous_review_sha256": graph["version_asset_revision_hashes"].get(aid),
             "export_allowed": False}
            for aid in graph["assets"]
        ],
        "historical_graph_preserved": True,
        "history_persisted": False,
    }
    return {**result, "receipt_sha256": _digest(result)}


# V02 product graph is additive. Historical V01 receipts retain their meaning.
EXPANDED_SCHEMA = "UCIE_V2_B3_B4_EXPANDED_IMPACT_REVIEW_V02"


def build_expanded_review_graph() -> dict:
    from .ucie_v2_transfer_knowledge_evolution_v01 import (
        build_execution_asset_snapshot, EXECUTION_ASSET_IDS,
    )
    old = build_integrated_review_graph()
    snapshot = build_execution_asset_snapshot()
    compile_id, git_id, mcp_id = EXECUTION_ASSET_IDS
    compile_asset, git_asset, mcp_asset = snapshot["assets"]
    if (git_asset["historical_git_document_sha256"] != old["source_pins"]["doc:git/git"]
            or mcp_asset["historical_mcp_commit"] != old["source_pins"]["repo:modelcontextprotocol/python-sdk"]
            or mcp_asset["parent_capsule_id"] != MCP_ASSET):
        raise RevisionImpactError("execution asset historical source mismatch")
    dependencies = dict(old["dependencies"])
    # Compile source URLs lack immutable content pins. Do NOT substitute the
    # unrelated version-token PR hints. Git/MCP have genuine historical parents.
    dependencies[compile_id] = {"sources": (), "depends_on": (),
                                "tests": ("test_ucie_v2_b4_falsification_revision_batch_v01.py",)}
    dependencies[git_id] = {"sources": (), "depends_on": (compile_id, GIT_BOOK),
                            "tests": ("test_ucie_v2_b4_falsification_revision_batch_v01.py",)}
    dependencies[mcp_id] = {"sources": (), "depends_on": (compile_id, git_id, MCP_ASSET),
                            "tests": ("test_ucie_mcp_prompt_regression_v01.py",
                                      "test_ucie_v2_local_readonly_preview_v01.py")}
    core = {**old, "schema": EXPANDED_SCHEMA,
            "graph_scope": "ELEVEN_REVIEW_ASSETS_WITH_EXPLICIT_UNPINNED_BOUNDARY",
            "assets": tuple(sorted(dependencies)), "dependencies": dependencies,
            "execution_asset_revision_hashes": {x["asset_id"]: x["content_sha256"]
                                                for x in snapshot["assets"]},
            "execution_snapshot_sha256": snapshot["content_sha256"],
            "parent_integrated_graph_sha256": old["graph_sha256"],
            "unpinned_direct_reference_asset_ids": [compile_id, mcp_id],
            "source_coverage_complete": False}
    core.pop("graph_sha256")
    return {**core, "graph_sha256": _digest(core)}


def assess_expanded_revision_impacts(signals: tuple[dict, ...]) -> dict:
    graph = build_expanded_review_graph()
    result = _assess_graph(signals, graph, graph["source_pins"], graph["dependencies"])
    # New review assets inherit explicit unresolved reference coverage. An
    # unaffected asset is NOT evidence that all of its sources were checked.
    result.update(schema=EXPANDED_SCHEMA, graph_sha256=graph["graph_sha256"],
                  source_coverage_complete=False,
                  unpinned_direct_reference_asset_ids=graph["unpinned_direct_reference_asset_ids"],
                  history_persisted=False)
    return {**result, "receipt_sha256": _digest(result)}
