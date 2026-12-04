"""UCIE C1 B-side installed-product self-check: real NEW first-party capability.

This module is deliberately missing from disposable product version A (0.1.0)
and included in disposable B (0.1.1). It performs the existing real UCIE
four-pillar workflows exclusively on synthetic UCIE-owned input; never
inspects project/customer paths, installs packages or approves a customer.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json

from .customer_staging_v01 import PILLARS, run_four_pillar_staging

SCHEMA = "UCIE_C1_INSTALLED_FOUR_PILLAR_SELF_CHECK_V01"
TEST_ONLY_B_VERSION = "0.1.1"
PRODUCT_DISTRIBUTION = "ucie-public-only-demo"


class InstalledHealthError(ValueError):
    """No automatic product, policy or customer approval."""


def run_installed_self_check() -> dict:
    """A real B-only product function, not merely an A/B revision marker."""
    try:
        installed_version = version(PRODUCT_DISTRIBUTION)
    except PackageNotFoundError as exc:
        raise InstalledHealthError("first-party wheel is not installed") from exc
    if installed_version != TEST_ONLY_B_VERSION:
        raise InstalledHealthError("disposable B version is not installed")
    observed = run_four_pillar_staging(pillar="all", query="")
    if (type(observed) is not dict
            or observed.get("schema") != "UCIE_FOUR_PILLAR_INSTALLED_STAGING_V01"
            or observed.get("four_pillars_exercised") is not True
            or observed.get("product_capabilities_worked_in_staging") is not True
            or observed.get("customer_distribution_authorized") is not False
            or observed.get("automatic_rule_promotion") is not False
            or observed.get("customer_data_scanned") is not False
            or observed.get("operating_ucie_database_written") is not False
            or observed.get("complete_customer_functional_acceptance") is not False
            or type(observed.get("workflows")) is not dict
            or set(observed["workflows"]) != set(PILLARS)):
        raise InstalledHealthError("one or more installed UCIE pillars failed closed")
    digest = sha256(json.dumps(
        observed, sort_keys=True, ensure_ascii=True,
        separators=(",", ":"),
    ).encode("ascii")).hexdigest()
    return {
        "schema": SCHEMA,
        "status": "B_ONLY_REAL_INSTALLED_SYNTHETIC_HEALTH_NOT_CUSTOMER_APPROVED",
        "installed_distribution": PRODUCT_DISTRIBUTION,
        "installed_version": installed_version,
        "new_in_functional_version_b": True,
        "four_pillars": list(PILLARS),
        "four_pillar_synthetic_workflow_sha256": digest,
        "installed_four_pillar_workflows_checked": True,
        "customer_code_read": False,
        "customer_directory_scanned": False,
        "external_network_requests": 0,
        "operating_database_writes": 0,
        "auto_promoted": False,
        "independent_customer_acceptance": False,
        "customer_distribution_authorized": False,
    }



V2_PREVIEW_SCHEMA = "UCIE_C1_INSTALLED_V2_PREVIEW_CHECK_V01"


def run_installed_v2_preview_check() -> dict:
    """Check the V2 surface of a QA B wheel without a live service or user data.

    Works for an installed B wheel or a verified B wheel on an isolated import
    path; package metadata alone does not attest installer execution.
    """
    from .ucie_v2_local_readonly_preview_v01 import (
        render_beginner_start_page, render_all_cases_page,
    )
    from .ucie_v2_revision_impact_v01 import build_expanded_review_graph
    from .ucie_v2_transfer_knowledge_evolution_v01 import search_technical_review_assets
    from .customer_component_lifecycle_v01 import exercise_v2_review_store_recovery
    try:
        installed_version = version(PRODUCT_DISTRIBUTION)
    except PackageNotFoundError as exc:
        raise InstalledHealthError("first-party wheel is not installed") from exc
    if installed_version != TEST_ONLY_B_VERSION:
        raise InstalledHealthError("V2 preview requires disposable B wheel metadata")
    graph = build_expanded_review_graph()
    shelf = search_technical_review_assets()
    if (len(graph["assets"]) != 11 or graph["source_coverage_complete"] is not False
            or shelf["total_assets"] != 6 or shelf["matched_count"] != 6
            or shelf["release_authorized"] is not False
            or any(row["export_allowed"] is not False for row in shelf["assets"])):
        raise InstalledHealthError("V2 graph or library authority drift")
    beginner = render_beginner_start_page()
    review = render_all_cases_page()
    ids = ("start", "solve", "try", "learn", "case-python-env",
           "case-powershell-command", "case-git-repository", "case-mcp-prompts")
    if (any(beginner.count('id="' + name + '"') != 1 for name in ids)
            or any(token in beginner for token in ("<script", "<form", "<iframe",
                                                   "b5-current-three-arm-study"))
            or any(review.count('id="' + name + '"') != 1 for name in (
                "technical-review", "integrated-asset-impact", "b5-current-three-arm-study"))
            or "<script" in review or "<form" in review):
        raise InstalledHealthError("V2 preview scope drift")
    recovery = exercise_v2_review_store_recovery()
    if (recovery["latest_backup_byte_and_semantic_restore_verified"] is not True
            or recovery["destructive_rollback_rejected"] is not True
            or recovery["disposable_tree_removed"] is not True
            or recovery["customer_distribution_authorized"] is not False):
        raise InstalledHealthError("V2 review data recovery failed")
    return {
        "schema": V2_PREVIEW_SCHEMA,
        "status": "V2_WHEEL_PREVIEW_FUNCTIONAL_CHECK_CUSTOMER_NO_GO",
        "version": TEST_ONLY_B_VERSION,
        "beginner_html_sha256": sha256(beginner.encode("utf-8")).hexdigest(),
        "review_html_sha256": sha256(review.encode("utf-8")).hexdigest(),
        "beginner_case_count": 4, "review_graph_assets": len(graph["assets"]),
        "review_shelf_assets": shelf["matched_count"],
        "restored_history_entries": recovery["restored_history_entries"],
        "restored_execution_assets": recovery["restored_execution_assets"],
        "disposable_recovery_verified": True,
        "source_coverage_complete": False,
        "installer_execution_attested_by_check": False,
        "browser_visual_qa": False,
        "customer_distribution_authorized": False,
        "operating_database_writes": 0, "network_requests": 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="UCIE disposable B-only installed four-pillar health check"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-check", action="store_true")
    mode.add_argument("--v2-preview-check", action="store_true")
    args = parser.parse_args(argv)
    try:
        receipt = (run_installed_v2_preview_check() if args.v2_preview_check
                   else run_installed_self_check())
    except (InstalledHealthError, ValueError, RuntimeError):
        print(json.dumps({
            "schema": SCHEMA,
            "status": "UCIE_C1_B_ONLY_SELF_CHECK_FAIL_CLOSED",
            "customer_distribution_authorized": False,
        }, sort_keys=True))
        return 2
    print(json.dumps(receipt, sort_keys=True, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
