"""B6/P10 windowless and portability regression: synthetic runtime only."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ucie_miner import runtime_pipeline

STAGE = Path(__file__).resolve().parents[1] / "scripts"


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, STAGE / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class P10B6MergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "UCIE_PROJECT" / "UCIE"
        (self.root / "runtime").mkdir(parents=True)
        self.mod = load("ucie_merged_tick_test", "internal_minute_tick.py")
        self.gate = load("ucie_merged_root_gate_test", "ucie_owner_root_gate_v01.py")
        self.mod.ROOT = self.root
        self.fake_sys = SimpleNamespace(
            argv=["tick"], executable="python.exe", stdout=None, path=[])
        self.mod.sys = self.fake_sys

    def test_legacy_root_and_indirect_path(self):
        with patch.object(self.mod, "os", SimpleNamespace(name="nt")), \
             patch.object(self.mod, "Path") as path:
            path.return_value.resolve.return_value = self.root
            with patch.object(self.mod, "_linked", return_value=False):
                self.assertTrue(self.mod._root_valid())
                path.assert_called_with("D:/UCIE")
            with patch.object(self.mod, "_linked", return_value=True):
                self.assertFalse(self.mod._root_valid())
                with patch.object(runtime_pipeline, "dispatch_tick") as work:
                    self.assertEqual(self.mod.main(), 2)
                    work.assert_not_called()
            with patch.object(self.mod, "ROOT", self.root / "wrong"):
                self.assertFalse(self.mod._root_valid())

    def test_unknown_arguments_no_log_or_dispatch(self):
        self.fake_sys.argv = ["tick", "--unexpected"]
        self.fake_sys.executable = "pythonw.exe"
        with patch.object(self.mod, "_root_valid") as root, \
             patch.object(runtime_pipeline, "dispatch_tick") as work:
            self.assertEqual(self.mod.main(), 2)
            root.assert_not_called()
            work.assert_not_called()
        self.assertEqual(list((self.root / "runtime").iterdir()), [])

    def test_relocation_exact_policy(self):
        self.assertEqual(self.gate.classify_root(
            r"D:\UCIE_PROJECT\UCIE", platform="nt", relocated=True),
            "RELOCATED_CONDITIONALLY")
        for root, flag in [(r"D:\UCIE_PROJECT\UCIE", False),
                           (r"D:\UCIE", True), (r"D:\OTHER", True)]:
            with self.assertRaises(self.gate.OwnerRootError):
                self.gate.classify_root(root, platform="nt", relocated=flag)
        with self.assertRaises(self.gate.OwnerRootError):
            self.gate.classify_root("/tmp/UCIE", platform="posix", relocated=True)

    def test_relocated_gate_required_before_dispatch(self):
        self.fake_sys.argv = ["tick", "--owner-relocated-runtime"]
        with patch.dict(sys.modules, {"ucie_owner_root_gate_v01": self.gate}), \
             patch.object(self.mod, "os", SimpleNamespace(name="nt")), \
             patch.object(self.gate, "require_owner_runtime_root",
                          side_effect=self.gate.OwnerRootError("missing marker")) as gate, \
             patch.object(runtime_pipeline, "dispatch_tick") as work, \
             patch.object(self.mod, "_emit") as emit:
            self.assertEqual(self.mod.main(), 2)
            gate.assert_called_once_with(self.root, relocated=True, platform="nt")
            work.assert_not_called()
            emit.assert_not_called()
            self.assertEqual(self.fake_sys.path, [])

    def test_relocated_authorized_dispatch_is_preserved(self):
        self.fake_sys.argv = ["tick", "--owner-relocated-runtime"]
        result = {"status":"SYNTHETIC_DISPATCH_ONLY"}
        with patch.dict(sys.modules, {"ucie_owner_root_gate_v01": self.gate}), \
             patch.object(self.mod, "os", SimpleNamespace(name="nt")), \
             patch.object(self.gate, "require_owner_runtime_root",
                          return_value="RELOCATED_CONDITIONALLY") as gate, \
             patch.object(runtime_pipeline, "dispatch_tick", return_value=result) as work, \
             patch.object(self.mod, "_emit") as emit:
            self.assertEqual(self.mod.main(), 0)
            gate.assert_called_once_with(self.root, relocated=True, platform="nt")
            work.assert_called_once_with(self.root)
            emit.assert_called_once_with(result)
            self.assertEqual(self.fake_sys.path, [str(self.root / "src")])

    def test_windowless_log_and_rotation(self):
        self.fake_sys.executable = "pythonw.exe"
        self.mod.MAX_LOG_BYTES = 512
        target = self.root / "runtime" / self.mod.LOG_NAME
        old = b"x" * 500
        target.write_bytes(old)
        self.mod._emit({"status":"SYNTHETIC_TICK"})
        self.assertEqual((target.parent / (target.name+".1")).read_bytes(), old)
        row = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(row["status"], "SYNTHETIC_TICK")
        self.assertIn("observed_utc", row)
        self.assertLessEqual(target.stat().st_size, self.mod.MAX_LOG_BYTES)

    def test_windowless_self_test_does_not_dispatch_in_console(self):
        self.fake_sys.argv = ["tick", "--windowless-self-test"]
        with patch.object(self.mod, "_root_valid", return_value=True), \
             patch.object(runtime_pipeline, "dispatch_tick") as work, \
             patch.object(self.mod.subprocess, "run") as child:
            self.assertEqual(self.mod.main(), 2)
            work.assert_not_called()
            child.assert_not_called()

    def test_installer_preserves_stage_preview_before_runtime_checks(self):
        src = (STAGE / "install_internal_minute_task.ps1").read_text(encoding="utf-8")
        self.assertIn("param([switch]$Install, [switch]$StagePreview)", src)
        self.assertIn("UCIE_STAGE_PREVIEW_MUTATING_ACTION_DENIED", src)
        self.assertIn("UCIE_STAGE_PREVIEW_INDIRECT_PATH_DENIED", src)
        self.assertIn("UCIE_STAGE_PREVIEW_ONLY_NO_SETUP_OR_TASK_MUTATION", src)
        self.assertIn("LIVE_ROOT_CUTOVER_AUTHORIZED=FALSE", src)
        self.assertLess(src.index("if ($StagePreview)"), src.index("$pyWindowless ="))
        self.assertLess(src.index("if ($StagePreview)"), src.index("Get-ScheduledTask"))
        self.assertIn("New-ScheduledTaskAction -Execute $pyWindowless", src)
        self.assertIn("MultipleInstances IgnoreNew", src)
        self.assertIn("UCIE_P10_EXISTING_TASK_REFUSE_OVERWRITE", src)
        self.assertNotIn("UCIE-PublicMiner-Hourly", src)

    @unittest.skipUnless(os.name == "nt", "native PowerShell test requires Windows")
    def test_native_stage_preview_never_requires_runtime(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        script = scripts / "install_internal_minute_task.ps1"
        shutil.copyfile(STAGE / script.name, script)
        exe = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        args = [str(exe), "-NoProfile", "-NonInteractive", "-File", str(script)]
        result = subprocess.run(args+["-StagePreview"], capture_output=True,
                                text=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"UCIE_STAGE_PREVIEW_ONLY_NO_SETUP_OR_TASK_MUTATION", result.stdout)
        self.assertIn(b"LIVE_ROOT_CUTOVER_AUTHORIZED=FALSE", result.stdout)
        self.assertFalse((self.root / ".venv").exists())
        self.assertEqual(list((self.root / "runtime").iterdir()), [])
        denied = subprocess.run(args+["-StagePreview","-Install"], capture_output=True,
                                text=False, timeout=20)
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn(b"UCIE_STAGE_PREVIEW_MUTATING_ACTION_DENIED", denied.stderr)
        self.assertEqual(list((self.root / "runtime").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
