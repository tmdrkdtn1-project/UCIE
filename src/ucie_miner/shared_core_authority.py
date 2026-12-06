"""Explicit owner opt-in for dependent collector integration.

No marker is created by this module. The pre-existing Stage10/P11 marker is
not authorization to revive an old failure or to expand the BASE pilot.
"""
from pathlib import Path
import json
import re

MARKER = "ucie_shared_core_dependents_opt_in_v01.json"
SCHEMA = "UCIE_SHARED_CORE_DEPENDENTS_OPT_IN_V01"
OP_RECEIPT = "public_miner_base_recovery_once_v01.json"


def owner_runtime_requires_authority(root):
    """Protect both existing B6 owner launch roots; grant no relocation."""
    resolved = Path(root).resolve()
    return resolved in (
        Path("D:/UCIE").resolve(),
        Path("D:/UCIE_PROJECT/UCIE").resolve(),
    )


def approved(root, role):
    root = Path(root)
    runtime = root / "runtime"
    marker = runtime / MARKER
    if role not in ("stage10", "p11"):
        raise ValueError("invalid dependent authority role")
    if (root.name.casefold() != "ucie" or not runtime.is_dir()
            or any(p.is_symlink() or p.is_junction()
                   for p in (root, runtime, marker))):
        raise ValueError("unsafe dependent authority root")
    if not marker.exists():
        return False
    prior = runtime / OP_RECEIPT
    if (not marker.is_file() or not 10 <= marker.stat().st_size <= 1024
            or prior.is_symlink() or prior.is_junction()
            or not prior.is_file() or not 10 <= prior.stat().st_size <= 4096):
        raise ValueError("dependent authority receipt invalid")
    def unique(pairs):
        out = {}
        for k,v in pairs:
            if k in out:
                raise ValueError("duplicate authority field")
            out[k] = v
        return out
    cfg = json.loads(marker.read_text(encoding="ascii"), object_pairs_hook=unique)
    op = json.loads(prior.read_text(encoding="ascii"), object_pairs_hook=unique)
    if type(cfg) is not dict or type(op) is not dict:
        raise ValueError("invalid dependent authority object")
    sha = cfg.get("owner_recovery_operation_sha256")
    if (set(cfg) != {
            "schema","owner_recovery_operation_sha256","stage10","p11"}
            or cfg.get("schema") != SCHEMA
            or type(cfg.get("stage10")) is not bool
            or type(cfg.get("p11")) is not bool
            or type(sha) is not str or re.fullmatch("[0-9a-f]{64}",sha) is None
            or op.get("schema") != "UCIE_OWNER_BASE_RECOVERY_AFTER_STAGE10_V01"
            or op.get("state") != "SUCCESS" or op.get("operation_sha256") != sha
            or op.get("stage10_held") is not True
            or op.get("p11_rearmed") is not False
            or op.get("auto_promoted") is not False):
        raise ValueError("dependent owner operation identity drift")
    return cfg[role]
