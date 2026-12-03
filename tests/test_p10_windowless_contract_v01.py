"""Windowless P10 launch contract; never start a real worker."""
import os
import subprocess
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from ucie_miner import runtime_pipeline as p10
from ucie_miner import p10_owner_single_live_rearm_v02 as owner


class WindowlessP10Tests(TestCase):
    def test_worker_spawn_uses_platform_flag_and_preserves_contract(self):
        root = Path("D:/UCIE")
        with patch.object(p10.subprocess, "Popen") as launch:
            p10._spawn(root, {"job_id": 1, "lease_token": "synthetic"})
        args, kwargs = launch.call_args
        self.assertEqual(kwargs["creationflags"],
                         subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
        self.assertNotIn("shell", kwargs)
        self.assertIn("--worker", args[0])

    def test_both_worker_layers_use_no_window(self):
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(p10))
        launches = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "Popen"]
        self.assertEqual(len(launches), 2)
        for call in launches:
            flags = next(k.value for k in call.keywords if k.arg == "creationflags")
            self.assertIn("CREATE_NO_WINDOW", ast.unparse(flags))
            self.assertIn("os.name", ast.unparse(flags))

    def test_owner_check_retains_exact_action_and_identity(self):
        text = owner.OWNER_TASK_PS
        for token in ("python.exe", "pythonw.exe", "internal_minute_tick.py",
                      "WorkingDirectory", "IgnoreNew", "PT1M", "Interactive",
                      "Limited", "LastTaskResult"):
            self.assertIn(token, text)
        self.assertIn("$actions.Count -eq 1", text)
        self.assertIn("CREATE_NO_WINDOW", __import__("inspect").getsource(owner._attest_windows_owner))


    def test_native_windows_background_parent_and_child_no_console(self):
        import json
        import sys
        import tempfile
        if os.name != "nt":
            self.skipTest("Windows-native console check")
        python = Path(sys.executable)
        pythonw = python.with_name("pythonw.exe")
        self.assertTrue(pythonw.is_file(), "sibling windowless interpreter required")
        # Both children are fixed UCIE-owned probes. No Task Scheduler, no
        # dispatch, no runtime ledger and no customer's program execution.
        probe = (
            "import ctypes,sys\n"
            "print(int(bool(ctypes.windll.kernel32.GetConsoleWindow())))\n"
            "sys.exit(int(sys.argv[1]))\n"
        )
        parent = (
            "import ctypes,json,pathlib,subprocess,sys\n"
            "results=[]\n"
            "for code in ('0','7'):\n"
            "    child=subprocess.run([sys.argv[1],'-B','-I','-X','utf8','-c',sys.argv[3],code],"
            "capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)\n"
            "    results.append({'code':child.returncode,'console':child.stdout.decode('ascii').strip(),"
            "'stderr_empty':child.stderr==b''})\n"
            "pathlib.Path(sys.argv[2]).write_text(json.dumps({'parent_console':"
            "bool(ctypes.windll.kernel32.GetConsoleWindow()),'children':results}),encoding='ascii')\n"
        )
        with tempfile.TemporaryDirectory(prefix="UCIE_P10_NATIVE_CONSOLE_FIXTURE_") as tmp:
            receipt = Path(tmp) / "result.json"
            run = subprocess.run([str(pythonw), "-B", "-I", "-X", "utf8", "-c", parent,
                                  str(python), str(receipt), probe],
                                 cwd=tmp, timeout=40, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(run.returncode, 0)
            self.assertTrue(receipt.is_file(), "native parent receipt absent")
            observed = json.loads(receipt.read_text("ascii"))
            self.assertEqual(observed, {"parent_console": False, "children": [
                {"code": 0, "console": "0", "stderr_empty": True},
                {"code": 7, "console": "0", "stderr_empty": True},
            ]})
            print("UCIE_NATIVE_CONSOLE_FIXTURE=" + json.dumps(observed, sort_keys=True))
