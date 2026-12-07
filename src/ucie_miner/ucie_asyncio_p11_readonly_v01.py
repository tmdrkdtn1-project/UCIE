"""Bounded read-only P11 automatic-matrix projection for asyncio review.

This does not validate the full historical matrix chain. In particular the
private legacy initial observation is not read or reconstructed. The existing
full-history validator, worker, schema, and adoption gates are unchanged.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

SCOPE = "P11_AUTOMATIC_MATRIX_ROWS_ONLY_NOT_FULL_HISTORY"


def read_automatic_matrix_feedback(root: Path) -> dict:
    """Use the original nominal and automatic-receipt validators in one snapshot."""
    from . import experience_application as exp
    from .p11_closed_loop import _paths, enabled

    root = Path(root).absolute()
    if (root != Path(__file__).absolute().parents[2]
            or root != Path(exp.__file__).absolute().parents[2]
            or any(p.is_symlink() or p.is_junction() for p in (root, *root.parents))):
        raise exp.ExperienceApplicationError("dedicated installed UCIE root required")
    db, marker = _paths(root)
    if any(p.is_symlink() or p.is_junction() for p in (root / "runtime", db, marker)):
        raise exp.ExperienceApplicationError("unsafe P11 projection file boundary")
    if not enabled(root):
        return {"status": "P11_FEEDBACK_NOT_ENABLED", "history_projection_scope": SCOPE}
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        feedback = exp._p11_feedback_from_connection(conn, include_records=True)
        n = feedback.get("recorded_experiments")
        items = feedback.get("experience_items")
        if (feedback.get("status") != "P11_EXPERIENCE_REUSE_ADVISORY_NOT_ADOPTED"
                or type(n) is not int or not 0 <= n <= 2400
                or feedback.get("receipt_hash_matches") != n
                or feedback.get("receipt_hash_unmatched") != 0
                or feedback.get("recommendations_available") is not True
                or type(items) is not list or len(items) != n
                or conn.execute("SELECT COUNT(*) FROM leads WHERE reviewed=1").fetchone()[0] != n):
            raise exp.ExperienceApplicationError("nominal P11 linkage held")
        parents = {r["experience_id"]: r for r in items}
        records, seen = [], set()
        if exp._matrix_table_exists(conn):
            rows = conn.execute(
                "SELECT matrix_id,receipt_json,receipt_sha256 FROM " + exp.MATRIX_TABLE
                + " ORDER BY matrix_id LIMIT ?", (len(exp.OPERATION_MATRIX_FAMILIES) + 1,)
            ).fetchall()
            if len(rows) >= len(exp.OPERATION_MATRIX_FAMILIES):
                raise exp.ExperienceApplicationError("automatic matrix receipt capacity exceeded")
            for mid, raw, digest in rows:
                receipt = exp._matrix_decode(raw)
                if (raw != exp._matrix_json(receipt) or exp._r7_digest(receipt) != digest
                        or exp._validate_matrix_receipt(receipt) != mid or mid in seen
                        or receipt["history_receipts"] > n):
                    raise exp.ExperienceApplicationError("automatic matrix receipt linkage held")
                selected = receipt["selected"]
                for parent_id in selected["parent_experience_ids"]:
                    parent = parents.get(parent_id)
                    if (parent is None or parent["purpose_code"] != "SKILL_TEST_AUTOMATION"
                            or parent["public_cue_source_id"] != selected["source_id"]
                            or parent["public_cue_url"] != selected["public_url"]
                            or parent["public_cue_revision"] != selected["public_revision"]):
                        raise exp.ExperienceApplicationError("automatic matrix parent linkage held")
                seen.add(mid)
                records.append({**receipt, "receipt_sha256": digest})
        return {"status": feedback["status"], "recorded_experiments": n,
                "receipt_hash_matches": n, "receipt_hash_unmatched": 0,
                "recommendations_available": True, "history_projection_scope": SCOPE,
                "automatic_operation_matrix_history": {
                    "record_count": len(records), "records": records,
                    "initial_observation_included": False, "full_history_validated": False,
                    "auto_promoted": False, "production_adopted": False}}
