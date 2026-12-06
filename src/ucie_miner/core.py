"""Small, constrained public GitHub fix miner. NEVER uses user GitHub credentials.

Only two immutable, independently owned upstream sources are examined.
Upstream text is untrusted; never executed, stored as private telemetry, or published.
Knowledge entries generated here are UNVERIFIED_CANDIDATE_ONLY.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Callable

PUBLIC_SOURCES = ("python/cpython", "PowerShell/PowerShell")
FIX_TERMS = re.compile(r"\b(fix|fixed|bug|regression|correct|repair|crash|exception)\b", re.I)
KST = timezone(timedelta(hours=9))
MAX_BODY = 1_000_000
MAX_FILES = 30


class MiningError(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise MiningError("external API redirect rejected")


def _api_url(source: str, endpoint: str) -> str:
    if source not in PUBLIC_SOURCES:
        raise MiningError("source outside immutable third-party allowlist")
    if not re.fullmatch(r"(?:pulls\?state=closed&sort=updated&direction=desc&per_page=20|pulls/[1-9][0-9]*/files\?per_page=30)", endpoint):
        raise MiningError("endpoint outside limited read-only GitHub API")
    return "https://api.github.com/repos/" + source + "/" + endpoint


def fetch_public_json(
    url: str, *, core_quota=None, reviewed_first_get: bool = False
) -> object:
    """Exact approved GitHub GET, optionally guarded by durable CORE quota.

    The normal legacy caller is unchanged. Only a separate owner-approved
    BASE pilot supplies core_quota; reserve happens BEFORE the actual opener.
    A crash after reservation remains sticky INFLIGHT, not a free retry.
    """
    if not isinstance(url, str) or not any(re.fullmatch(
            r"https://api\.github\.com/repos/" + re.escape(source) +
            r"/(?:pulls\?state=closed&sort=updated&direction=desc&per_page=20|"
            r"pulls/[1-9][0-9]*/files\?per_page=30|pulls/[1-9][0-9]*)", url)
            for source in PUBLIC_SOURCES):
        raise MiningError("request outside approved exact public API routes")
    if type(reviewed_first_get) is not bool:
        raise MiningError("invalid owner CORE bootstrap flag")
    lease = None
    if core_quota is not None:
        from .shared_core_quota import SharedCoreQuota, CoreQuotaHold
        if not isinstance(core_quota, SharedCoreQuota):
            raise MiningError("invalid CORE budget authority")
        try:
            lease = core_quota.reserve(
                url, reviewed_bootstrap=reviewed_first_get)
        except CoreQuotaHold as exc:
            raise MiningError("CORE quota denied new public GET") from exc
    elif reviewed_first_get:
        raise MiningError("owner bootstrap requires shared CORE quota")
    status_for_ledger = None
    headers_for_ledger = None
    try:
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": "UCIE-PUBLIC-READ-ONLY/0.2"},
            method="GET",
        )
        # No project token or Authorization header; never redirect.
        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open(request, timeout=12) as response:
                if response.status != 200:
                    raise MiningError("public API returned non-200")
                if "application/json" not in response.headers.get(
                        "Content-Type", ""):
                    raise MiningError("unexpected API content type")
                data = response.read(MAX_BODY + 1)
                if len(data) > MAX_BODY:
                    raise MiningError("API response exceeded hard size limit")
                if lease is not None:
                    from .shared_core_quota import FIELDS
                    headers_for_ledger = {
                        k: response.headers.get(k) for k in FIELDS
                    }
        except urllib.error.HTTPError as exc:
            status_for_ledger = int(exc.code) if type(exc.code) is int else None
            raise MiningError("upstream HTTP error " + str(exc.code)) from exc
        except urllib.error.URLError as exc:
            raise MiningError("upstream communication error") from exc
        try:
            value = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise MiningError("invalid API JSON") from exc
        # Only a valid complete JSON response can establish a new quota state.
        status_for_ledger = 200
        return value
    finally:
        if lease is not None:
            try:
                final_quota = core_quota.complete(
                    lease, status_code=status_for_ledger,
                    headers=headers_for_ledger if status_for_ledger == 200
                    else None,
                )
                # A 200 JSON body with invalid/low CORE budget is still
                # an unsafe admission: never let mine_once commit candidates.
                if (status_for_ledger == 200
                        and final_quota.get("phase") != "READY"):
                    raise MiningError("CORE response quota unsafe; owner review")
            except CoreQuotaHold as exc:
                # A failure to finalize leaves INFLIGHT, never a free GET.
                raise MiningError("CORE quota finalize unsafe; owner review") from exc

def _db(repo_root: Path) -> sqlite3.Connection:
    """Only local UCIE runtime data; never an external path or user-project database."""
    runtime = repo_root / "runtime"
    if runtime.is_symlink():
        raise MiningError("runtime symlinks forbidden")
    if runtime.exists() and not runtime.is_dir():
        raise MiningError("runtime is not a directory")
    runtime.mkdir(exist_ok=True)
    target = runtime / "public_miner.sqlite3"
    if target.is_symlink():
        raise MiningError("database symlinks forbidden")
    conn = sqlite3.connect(str(target), timeout=10)
    conn.execute("""CREATE TABLE IF NOT EXISTS candidates (
        source TEXT NOT NULL,
        pr_number INTEGER NOT NULL,
        public_url TEXT NOT NULL,
        merged_at TEXT NOT NULL,
        evidence_sha256 TEXT NOT NULL,
        tags_json TEXT NOT NULL,
        observed_at TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status = 'UNVERIFIED_CANDIDATE_ONLY'),
        PRIMARY KEY(source, pr_number)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS runs (
        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
        at_utc TEXT NOT NULL,
        sources_count INTEGER NOT NULL,
        added_candidates INTEGER NOT NULL,
        status TEXT NOT NULL
    )""")
    conn.commit()
    return conn


def _classify_changes(files: object) -> tuple[str, list[str]]:
    if not isinstance(files, list) or not 0 < len(files) <= MAX_FILES:
        raise MiningError("malformed or excessive files response")
    tags: set[str] = set()
    hashes = hashlib.sha256()
    for file in files:
        if not isinstance(file, dict):
            raise MiningError("invalid file metadata")
        filename, patch = file.get("filename"), file.get("patch", "")
        if not isinstance(filename, str) or len(filename) > 300:
            raise MiningError("invalid filename")
        if not isinstance(patch, str) or len(patch) > 50000:
            raise MiningError("oversized or malformed patch")
        hashes.update(hashlib.sha256(patch.encode("utf-8")).digest())
        lower = filename.lower().replace("\\", "/")
        if lower.endswith(".py"):
            tags.add("PYTHON_CHANGE")
        if lower.endswith((".ps1", ".psm1", ".psd1")):
            tags.add("POWERSHELL_CHANGE")
        if re.search(r"(?:^|/)(test|tests|testing)(?:/|_|\.|$)", lower):
            tags.add("TEST_CHANGE")
        plus_minus = [line for line in patch.splitlines() if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
        if any(re.search(r"\b(?:except|finally|catch|throw|raise|erroraction)\b", line, re.I) for line in plus_minus):
            tags.add("ERROR_HANDLING_CHANGE")
        if any(re.search(r"^[+-]\s*(?:async\s+)?(?:def |function )", line) for line in plus_minus):
            tags.add("FUNCTION_SIGNATURE_CHANGE")
        if any(re.search(r"^[+-]\s*(?:import |from |using |require)", line) for line in plus_minus):
            tags.add("IMPORT_DEPENDENCY_CHANGE")
    if not tags:
        tags.add("UNCLASSIFIED_FIX")
    return hashes.hexdigest(), sorted(tags)


def mine_once(
    repo_root: Path,
    *,
    fetch: Callable[[str], object] = fetch_public_json,
    sources: tuple[str, ...] = PUBLIC_SOURCES,
    max_new_per_source: int = 2,
    crosscheck_origin: bool = False,
    read_workers: int = 1,
) -> dict:
    if type(crosscheck_origin) is not bool:
        raise MiningError("invalid provenance crosscheck flag")
    if any(source not in PUBLIC_SOURCES for source in sources) or not sources:
        raise MiningError("unapproved source")
    if type(max_new_per_source) is not int or not 1 <= max_new_per_source <= 5:
        raise MiningError("candidate cap outside 1..5")
    # SPEED V1.2 L1: operating/scheduled callers retain read_workers=1.
    # Only explicit, synthetic/offline approval may enable the two-source
    # list-GET overlap; independent GETs ONLY, never SQLite/ACK/PR files.
    if type(read_workers) is not int or read_workers not in (1, 2):
        raise MiningError("unapproved read worker count")
    if read_workers == 2 and sources != PUBLIC_SOURCES:
        raise MiningError("parallel list reads require exact two public sources")
    conn = _db(repo_root)
    observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    added = 0
    incomplete_provenance = 0
    public_pr_crosschecked = 0
    rejected_count = 0
    rejected_source = None
    active_source = None
    operation = "START"
    try:
        with conn:
            # Lists can be fetched independently; every DB read/write,
            # provenance check and dependent PR-files GET remains serial.
            # No 429 retries, extra endpoints or automatic mode switches.
            # The scheduled miner invokes the default single-worker path.
            prefetched_lists = {}
            endpoint = "pulls?state=closed&sort=updated&direction=desc&per_page=20"
            if read_workers == 2:
                with ThreadPoolExecutor(max_workers=2, thread_name_prefix="ucie-public-list") as pool:
                    pending = {
                        source: pool.submit(fetch, _api_url(source, endpoint))
                        for source in sources
                    }
                    for source in sources:
                        prefetched_lists[source] = pending[source].result()
            for source in sources:
                active_source = source
                operation = "FETCH_PR_LIST"
                results = (prefetched_lists[source] if read_workers == 2
                           else fetch(_api_url(source, endpoint)))
                operation = "VALIDATE_PR_LIST"
                if not isinstance(results, list) or len(results) > 20:
                    raise MiningError("malformed pull list")
                # No persistent suppression list or trust change: a bounded,
                # deterministic UTC-hour window gives later public PRs a turn.
                from .stage3_public_window import rotating_public_pr_rows
                results = rotating_public_pr_rows(
                    results,
                    hour_index=int(datetime.fromisoformat(observed_at).timestamp() // 3600),
                    limit=max_new_per_source,
                )
                per_source = 0
                attempted_source = 0
                for item in results:
                    operation = "VALIDATE_PR_ROW"
                    if not isinstance(item, dict):
                        raise MiningError("invalid pull record")
                    number = item.get("number")
                    title = item.get("title")
                    merged_at = item.get("merged_at")
                    if type(number) is not int or number < 1 or not isinstance(title, str) or len(title) > 1000:
                        raise MiningError("unexpected public pull record")
                    if not isinstance(merged_at, str) or not merged_at or not FIX_TERMS.search(title):
                        continue
                    if conn.execute("SELECT 1 FROM candidates WHERE source=? AND pr_number=?",
                                    (source, number)).fetchone():
                        continue
                    attempted_source += 1
                    operation = "FETCH_PR_FILES"
                    files = fetch(_api_url(source, "pulls/" + str(number) + "/files?per_page=30"))
                    operation = "VALIDATE_PR_FILES"
                    # Local-only metadata gate. Never treats missing upstream facts as PASS.
                    from .adapter import inspect_collected_pr
                    evidence = inspect_collected_pr(source, item, files)
                    if evidence["status"] == "INCOMPLETE_PROVENANCE":
                        incomplete_provenance += 1
                    if crosscheck_origin:
                        from .public_provenance import crosscheck_pr_metadata
                        crosscheck_pr_metadata(source, item, fetch=fetch)
                        public_pr_crosschecked += 1
                    try:
                        digest, tags = _classify_changes(files)
                    except MiningError as exc:
                        # Oversized or absent public patch text is not approved evidence.
                        # Do not increase size limits, persist this PR or hide a partial result.
                        if str(exc) != "oversized or malformed patch":
                            raise
                        rejected_count += 1
                        if rejected_source is None:
                            rejected_source = source
                        if attempted_source >= max_new_per_source:
                            break
                        continue
                    operation = "RECORD_PR"
                    conn.execute(
                        "INSERT INTO candidates VALUES (?,?,?,?,?,?,?,?)",
                        (source, number, "https://github.com/" + source + "/pull/" + str(number),
                         merged_at, digest, json.dumps(tags), observed_at, "UNVERIFIED_CANDIDATE_ONLY"))
                    added += 1
                    per_source += 1
                    if attempted_source >= max_new_per_source:
                        break
            active_source = None
            operation = "RECORD_RUN"
            collection_status = ("COLLECTED_UNVERIFIED_PARTIAL_NO_GO"
                                 if rejected_count else "COLLECTED_UNVERIFIED")
            conn.execute(
                "INSERT INTO runs (at_utc, sources_count, added_candidates, status) VALUES (?,?,?,?)",
                (observed_at, len(sources), added, collection_status))
    except MiningError as exc:
        # Only allowlisted source identity and UCIE-owned operation label.
        # Never add upstream text, raw URLs or exception messages to receipts.
        if active_source in PUBLIC_SOURCES:
            exc.ucie_public_source = active_source
        if operation in ("FETCH_PR_LIST", "VALIDATE_PR_LIST",
                         "VALIDATE_PR_ROW", "FETCH_PR_FILES",
                         "VALIDATE_PR_FILES", "RECORD_PR", "RECORD_RUN"):
            exc.ucie_public_operation = operation
        raise
    finally:
        conn.close()
    result = {"status": collection_status, "sources_checked": len(sources),
              "new_candidates": added, "incomplete_provenance": incomplete_provenance,
              "public_pr_crosschecked": public_pr_crosschecked,
              "verification_pass": 0, "production_approved": False}
    if rejected_count:
        result.update(rejected_public_pr_count=rejected_count,
                      rejected_public_source=rejected_source,
                      rejected_public_reason_code="PUBLIC_PATCH_METADATA_REJECTED")
    return result


def report(repo_root: Path) -> Path:
    conn = _db(repo_root)
    try:
        total = conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
        group = conn.execute("SELECT source, COUNT(*) FROM candidates GROUP BY source ORDER BY source").fetchall()
        last = conn.execute("SELECT at_utc, added_candidates, status FROM runs ORDER BY run_id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    now = datetime.now(KST)
    directory = repo_root / "runtime" / "reports"
    if directory.is_symlink():
        raise MiningError("report directory symlink forbidden")
    directory.mkdir(exist_ok=True)
    path = directory / (now.date().isoformat() + ".md")
    if path.is_symlink():
        raise MiningError("report symlink forbidden")
    lines = [
        "# UCIE public-source miner daily snapshot",
        "", "Date (KST): " + now.date().isoformat(),
        "Source class: independently owned public third-party repositories ONLY",
        "Validation status: UNVERIFIED_CANDIDATE_ONLY",
        "Promoted knowledge rules: 0",
        "Independent runtime tests of collected patches: 0",
        "Total candidate PRs (all time): " + str(total),
        "",
        "## Candidates per public source",
    ]
    lines.extend("- " + source + ": " + str(count) for source, count in group)
    lines += ["", "## Latest run",
              "No run yet" if last is None else "Time UTC: " + last[0] + "; newly observed: " + str(last[1]) + "; status: " + last[2],
              "", "No user projects, code, logs, credentials, or private data are read by this collector.",
              "No data is sent from any recipient project back to UCIE.",
              ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
