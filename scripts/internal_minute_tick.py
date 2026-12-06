"""Exact-root P10 task entrypoint; background output stays in a bounded local log."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOG_NAME = "ucie_p10_windowless_tick.jsonl"
MAX_LOG_BYTES = 256 * 1024


def _linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def _root_valid(relocated: bool = False) -> bool:
    if os.name != "nt":
        return not relocated
    if relocated:
        # Preserve B6's explicit owner relocation contract. No new opt-in,
        # task registration or runtime move is performed here.
        from ucie_owner_root_gate_v01 import (
            OwnerRootError, require_owner_runtime_root,
        )
        try:
            require_owner_runtime_root(ROOT, relocated=True, platform=os.name)
            return True
        except OwnerRootError:
            return False
    expected = Path("D:/UCIE").resolve()
    return ROOT == expected and not _linked(ROOT)


def _emit(receipt: dict) -> None:
    if Path(sys.executable).name.casefold() != "pythonw.exe":
        print(json.dumps(receipt, sort_keys=True))
        return
    runtime = ROOT / "runtime"
    if not runtime.is_dir() or _linked(runtime):
        raise RuntimeError("P10_WINDOWLESS_LOG_DIR_REQUIRED")
    target = runtime / LOG_NAME
    backup = runtime / (LOG_NAME + ".1")
    for path in (target, backup):
        if _linked(path) or (path.exists() and
                (not path.is_file() or path.stat().st_nlink != 1)):
            raise RuntimeError("P10_WINDOWLESS_LOG_PATH_UNSAFE")
    row = {"observed_utc": datetime.now(timezone.utc).isoformat(), **receipt}
    raw = (json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    if len(raw) > MAX_LOG_BYTES:
        raise RuntimeError("P10_WINDOWLESS_LOG_ROW_LIMIT")
    if target.exists() and target.stat().st_size + len(raw) > MAX_LOG_BYTES:
        os.replace(target, backup)
    with target.open("ab") as handle:
        handle.write(raw)
        handle.flush()


def _deny(status: str) -> int:
    # A rejected root must never create or append a local log.
    if sys.stdout is not None:
        print(json.dumps({"status": status}, sort_keys=True))
    return 2


def main() -> int:
    args = sys.argv[1:]
    if args not in ([], ["--owner-relocated-runtime"], ["--windowless-self-test"]):
        return _deny("P10_UNKNOWN_LAUNCH_ARGUMENTS_FAIL_CLOSED")
    relocated = args == ["--owner-relocated-runtime"]
    if not _root_valid(relocated=relocated):
        return _deny("P10_WRONG_LOCAL_ROOT_FAIL_CLOSED")
    sys.path.insert(0, str(ROOT / "src"))
    if args == ["--windowless-self-test"]:
        if os.name != "nt" or Path(sys.executable).name.casefold() != "pythonw.exe":
            return 2
        import ctypes
        console = bool(ctypes.windll.kernel32.GetConsoleWindow())
        child = subprocess.run(
            [str(ROOT / ".venv" / "Scripts" / "python.exe"), "-B", "-I", "-c",
             "import ctypes,sys;sys.exit(1 if ctypes.windll.kernel32.GetConsoleWindow() else 0)"],
            creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            check=False)
        ok = not console and child.returncode == 0
        _emit({"schema": "UCIE_P10_WINDOWLESS_SELF_TEST_V01",
               "status": "NO_CONSOLE_SELF_TEST_OK" if ok else "NO_CONSOLE_SELF_TEST_FAILED",
               "parent_console_present": console, "child_exit_code": child.returncode,
               "dispatch_executed": False})
        return 0 if ok else 2
    try:
        from ucie_miner.runtime_pipeline import dispatch_tick
        out = dispatch_tick(ROOT)
    except Exception as exc:
        _emit({"schema": "UCIE_P10_INDEPENDENT_NONBLOCKING_DISPATCH_V1",
               "status": "P10_TICK_FAIL_CLOSED",
               "error_type": type(exc).__name__,
               "operating_db_writes": 0,
               "existing_hourly_miner_modified": False, "auto_promoted": False})
        return 2
    _emit(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
