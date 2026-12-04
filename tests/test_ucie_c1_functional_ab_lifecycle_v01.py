"""UCIE C1 functional A/B first-party tests; NEVER real vendor pip in CI.

Real UCIE-owned inert wheels, SHA and atomic scratch selectors are exercised.
Child installs, native vendor execution and local HTTP are fully mocked.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ucie_miner import customer_functional_ab_lifecycle_v01 as ab
from ucie_miner import customer_installed_health_v01 as health
from ucie_miner import customer_full_product_offline_rehearsal_v01 as full
from ucie_miner import customer_component_lifecycle_v01 as comp
from ucie_miner import customer_runtime_closure_v01 as runtime
from ucie_miner import customer_owner_wheelhouse_acquire_v01 as vendor
from ucie_miner.customer_staging_v01 import PILLARS


PROJECT = """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
[project]
name = "ucie-public-only-demo"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = ["cryptography>=50.0.2,<51"]
"""
HASHES = {"cryptography": "a"*64, "cffi": "b"*64, "pycparser": "c"*64}


class UCIEFunctionalABLifecycleV01Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="UCIE_C1_AB_TEST_")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "UCIE"
        self.root.mkdir()
        (self.root / ".git").mkdir()
        (self.root / ".gitignore").write_text("downloaded/\n", encoding="utf-8")
        (self.root / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
        self.snapshot = {name: b"# UCIE inert C0 first-party\n" for name in comp.FILES}
        self.snapshot.update({
            "src/ucie_miner/__init__.py": b"# UCIE inert package\n",
            "src/ucie_public/__init__.py": b"# UCIE inert public package\n",
            "src/ucie_miner/local_v1_app_v01.py": b"# UCIE inert local V04\n",
            "src/ucie_miner/customer_staging_v01.py": b"# UCIE inert four pillars\n",
            "src/ucie_miner/customer_portable_preview_v01.py":
                b'REVISION = "UCIE_C1_DISPOSABLE_GENERATION_A"\n',
            ab.B_SOURCE: (
                b"TEST_ONLY_B_VERSION = '0.1.1'\n"
                b"def run_installed_self_check():\n"
                b"    return {'customer_distribution_authorized': False}\n"
            ),
        })

    def test_readonly_preview_fails_closed_before_owner_full_receipt(self):
        with patch("subprocess.run", side_effect=AssertionError("NO PIP")), patch(
            "urllib.request.urlopen", side_effect=AssertionError("NO NETWORK")
        ):
            result = ab.preview(self.root)
        self.assertEqual(result["readiness"], "PREVIOUS_FULL_PRODUCT_RECEIPT_PENDING")
        self.assertFalse(result["prior_owner_product_verified"])
        self.assertEqual(result["subprocesses_executed"], 0)
        self.assertFalse(result["customer_distribution_authorized"])

    def test_preview_ready_only_with_prior_verified_full_product(self):
        with patch.object(full, "_dependency_evidence", return_value=(HASHES, "e"*64)), patch.object(
            ab, "_previous_full_receipt", return_value="a"*64
        ):
            data = ab.preview(self.root)
        self.assertEqual(data["readiness"], "READY_FOR_OWNER_FUNCTIONAL_AB_CONSENT")
        self.assertTrue(data["prior_owner_product_verified"])
        f = self.root / ab.RECEIPT
        f.parent.mkdir()
        f.write_text("UCIE inert prior receipt", encoding="ascii")
        data = ab.preview(self.root)
        self.assertEqual(data["readiness"], "PREVIOUS_AB_RECEIPT_PRESERVED")
        self.assertFalse(data["prior_owner_product_verified"])

    def test_real_synthetic_A_B_distinct_source_and_features(self):
        a, b = ab._two_sources(self.snapshot)
        self.assertNotIn(ab.B_SOURCE, a)
        self.assertIn(ab.B_SOURCE, b)
        self.assertEqual(len(b), len(a)+1)
        self.assertEqual(a["src/ucie_miner/customer_staging_v01.py"],
                         b["src/ucie_miner/customer_staging_v01.py"])
        with TemporaryDirectory(prefix="UCIE_TWO_WHEELS_") as temp:
            root = Path(temp)
            out_a, out_b = root / "A", root / "B"
            out_a.mkdir()
            out_b.mkdir()
            wheel_a = full._build_first_party_wheel(out_a, a, version=ab.A_VERSION)
            wheel_b = full._build_first_party_wheel(out_b, b, version=ab.B_VERSION)
            digest_a = sha256(wheel_a.read_bytes()).hexdigest()
            digest_b = sha256(wheel_b.read_bytes()).hexdigest()
            self.assertNotEqual(digest_a, digest_b)
            aa = ab._verified_wheel(wheel_a, a, ab.A_VERSION, digest_a)
            bb = ab._verified_wheel(wheel_b, b, ab.B_VERSION, digest_b)
            self.assertEqual(bb["file_count"], aa["file_count"]+1)
            self.assertEqual(bb["version"], "0.1.1")
            with ZipFile(wheel_a) as z:
                self.assertNotIn("ucie_miner/customer_installed_health_v01.py",
                                 z.namelist())
            with ZipFile(wheel_b) as z:
                self.assertIn("ucie_miner/customer_installed_health_v01.py",
                              z.namelist())

    def test_b_wheel_wrong_expected_version_and_corruption_rejected(self):
        a, b = ab._two_sources(self.snapshot)
        with TemporaryDirectory(prefix="UCIE_AB_NEGATIVE_") as temp:
            out = Path(temp)
            wheel = full._build_first_party_wheel(out, b, version=ab.B_VERSION)
            original = sha256(wheel.read_bytes()).hexdigest()
            with self.assertRaises(full.OfflineFullProductError):
                full._inspect_first_party_wheel(wheel, b, version=ab.A_VERSION)
            with self.assertRaises(ab.ABRehearsalError):
                ab._verified_wheel(wheel, b, ab.B_VERSION, "0"*64)
            with wheel.open("ab") as f:
                f.write(b"UCIE inert tamper appended\n")
            with self.assertRaises(ab.ABRehearsalError):
                ab._verified_wheel(wheel, b, ab.B_VERSION, original)

    def test_missing_b_feature_is_not_faked_by_version_marker(self):
        snapshot = dict(self.snapshot)
        snapshot.pop(ab.B_SOURCE)
        with self.assertRaises(ab.ABRehearsalError):
            ab._two_sources(snapshot)
        snapshot[ab.B_SOURCE] = b"REVISION = 'B'\n"
        with self.assertRaises(ab.ABRehearsalError):
            ab._two_sources(snapshot)

    def test_invalid_hashes_version_and_wheel_names_fail_closed(self):
        with TemporaryDirectory(prefix="UCIE_AB_REQ_") as temp:
            p = Path(temp)
            with self.assertRaises(full.OfflineFullProductError):
                full._build_first_party_wheel(p, self.snapshot, version="CUSTOMER_GO")
            with self.assertRaises(full.OfflineFullProductError):
                full._requirements(HASHES, "0"*64, version="CUSTOMER_GO")
            with self.assertRaises(ab.ABRehearsalError):
                ab._verified_wheel(p / "missing.whl", {}, ab.A_VERSION, "1"*64)

    def test_disposable_pointer_A_then_B_then_A_rollback(self):
        with TemporaryDirectory(prefix="UCIE_AB_SELECTOR_") as temp:
            root = Path(temp)
            hashes = {"A": "1"*64, "B": "2"*64}
            ab._select(root, "A", hashes)
            ab._selected(root, "A", hashes)
            ab._select(root, "B", hashes)
            ab._selected(root, "B", hashes)
            ab._select(root, "A", hashes)
            ab._selected(root, "A", hashes)
            with self.assertRaises(ab.ABRehearsalError):
                ab._selected(root, "B", hashes)
            (root / "active-slot.json").write_text(json.dumps(
                {"schema": ab.SCHEMA, "slot": "CUSTOMER_GO"}))
            with self.assertRaises(ab.ABRehearsalError):
                ab._selected(root, "A", hashes)

    def test_b_only_real_installed_self_check_is_functional(self):
        data = {
            "schema": "UCIE_FOUR_PILLAR_INSTALLED_STAGING_V01",
            "four_pillars_exercised": True,
            "product_capabilities_worked_in_staging": True,
            "customer_distribution_authorized": False,
            "automatic_rule_promotion": False,
            "customer_data_scanned": False,
            "operating_ucie_database_written": False,
            "complete_customer_functional_acceptance": False,
            "workflows": {p: {"status": "UCIE synthetic"} for p in PILLARS},
        }
        with patch.object(health, "version", return_value="0.1.1"), patch.object(
            health, "run_four_pillar_staging", return_value=data
        ):
            actual = health.run_installed_self_check()
        self.assertEqual(actual["schema"], health.SCHEMA)
        self.assertEqual(actual["installed_version"], "0.1.1")
        self.assertTrue(actual["installed_four_pillar_workflows_checked"])
        self.assertFalse(actual["customer_distribution_authorized"])
        with patch.object(health, "version", return_value="0.1.0"):
            with self.assertRaises(health.InstalledHealthError):
                health.run_installed_self_check()
        data["customer_distribution_authorized"] = True
        with patch.object(health, "version", return_value="0.1.1"), patch.object(
            health, "run_four_pillar_staging", return_value=data
        ):
            with self.assertRaises(health.InstalledHealthError):
                health.run_installed_self_check()

    def test_installed_version_feature_and_isolation_checked(self):
        path = self.root / "downloaded" / "venv"
        a = {"version": "0.1.0", "b_only_health_present": False,
             "prefix": str(path), "isolated": True, "bits": 64}
        b = dict(a, version="0.1.1", b_only_health_present=True)
        with patch.object(full, "_run", return_value=json.dumps(a)):
            with self.assertRaises(ab.ABRehearsalError):
                ab._install(Path(sys.executable), self.root,
                            self.root, self.root / "missing.whl",
                            "0.1.0", "a"*64, HASHES, {})
        # Unit of installed identity is observed via the mocked complete path.

    def test_owner_apply_child_probes_compile_without_vendor_execution(self):
        for name, source in (
            ("version", ab.VERSION_PROBE),
            ("uninstall", ab.ABSENCE_PROBE),
            ("ui", full.UI_PROBE),
        ):
            with self.subTest(name=name):
                self.assertIsNotNone(compile(source, "<UCIE_C1_INERT>", "exec"))

    def test_post_uninstall_requires_metadata_and_module_both_absent(self):
        child = self.root / "UCIE_FAKE_VENV" / "Scripts" / "python.exe"
        cwd = self.root
        for status in (
            {"installed": True, "ucie_module_still_present": False},
            {"installed": False, "ucie_module_still_present": True},
            ["MALFORMED"],
        ):
            with self.subTest(status=status), patch.object(
                full, "_run", side_effect=[
                    "synthetic pip uninstall", json.dumps(status)
                ]
            ):
                with self.assertRaises(ab.ABRehearsalError):
                    ab._uninstall(child, cwd, {})
        with patch.object(full, "_run", side_effect=[
            "synthetic pip uninstall",
            json.dumps({"installed": False, "ucie_module_still_present": False}),
        ]) as run:
            ab._uninstall(child, cwd, {})
        self.assertEqual(run.call_count, 2)

    def test_b_only_malformed_receipt_rejected_without_runtime_exception(self):
        child = self.root / "UCIE_FAKE_VENV" / "Scripts" / "python.exe"
        for bad in (["UCIE"], {"schema": health.SCHEMA}):
            with self.subTest(bad=bad), patch.object(
                full, "_run", side_effect=[
                    json.dumps({
                        "schema": "UCIE_FOUR_PILLAR_INSTALLED_STAGING_V01",
                        "four_pillars_exercised": True,
                        "product_capabilities_worked_in_staging": True,
                        "customer_distribution_authorized": False,
                        "operating_ucie_database_written": False,
                        "customer_data_scanned": False,
                        "automatic_rule_promotion": False,
                        "pillars_exercised": list(PILLARS),
                        "workflows": {p: {"status": "synthetic"} for p in PILLARS},
                    }),
                    json.dumps({
                        "schema": "UCIE_C1_PORTABLE_LOCALHOST_PREVIEW_V01",
                        "loopback_http_routes_checked": 5,
                        "negative_post_checked": True,
                        "bound_host": "127.0.0.1",
                        "task_scheduler_modified": False,
                        "customer_distribution_authorized": False,
                    }),
                    json.dumps(bad),
                ]
            ):
                with self.assertRaises(ab.ABRehearsalError):
                    ab._smoke("B", child, self.root, self.root, {})

    def test_bad_owner_gate_or_wrong_consent_never_starts_pip(self):
        with patch("subprocess.run", side_effect=AssertionError("NO PIP")), patch(
            "urllib.request.urlopen", side_effect=AssertionError("NO NETWORK")
        ):
            with self.assertRaises(ab.ABRehearsalError):
                ab._owner_gate(self.root)
            with patch.object(ab, "_owner_gate", side_effect=AssertionError(
                "gate must not run without user consent"
            )):
                with self.assertRaises(ab.ABRehearsalError):
                    ab.run_once(self.root, "WRONG_USER_CONFIRMATION")

    def test_real_source_snapshot_rehearsal_is_mocked_not_vendor_exec(self):
        (self.root / "downloaded").mkdir()
        events = []
        self.snapshot["src/ucie_miner/ucie_v2_local_readonly_preview_v01.py"] = b"# inert V2 test marker\n"
        real_select = ab._select
        def observed_select(scratch, slot, hashes):
            events.append("select " + slot)
            return real_select(scratch, slot, hashes)
        def pretend(args, cwd, env, why):
            events.append(why)
            if why == "A/B new venv":
                child = Path(args[-1]) / "Scripts" / "python.exe"
                child.parent.mkdir(parents=True)
                child.write_bytes(b"UCIE inert fake, never executed")
            if why == "A/B installed version":
                slot_b = "slot_B" in str(cwd)
                return json.dumps({
                    "version": "0.1.1" if slot_b else "0.1.0",
                    "b_only_health_present": slot_b,
                    "prefix": str(Path(cwd) / "recipient_venv"),
                    "isolated": True, "bits": 64,
                })
            if why == "A/B four-pillar installed CLI":
                return json.dumps({
                    "schema": "UCIE_FOUR_PILLAR_INSTALLED_STAGING_V01",
                    "four_pillars_exercised": True,
                    "product_capabilities_worked_in_staging": True,
                    "customer_distribution_authorized": False,
                    "operating_ucie_database_written": False,
                    "customer_data_scanned": False,
                    "automatic_rule_promotion": False,
                    "pillars_exercised": list(PILLARS),
                    "workflows": {p: {"status": "UCIE synthetic"}
                                  for p in PILLARS},
                })
            if why == "A/B installed localhost UI":
                return json.dumps({
                    "schema": "UCIE_C1_PORTABLE_LOCALHOST_PREVIEW_V01",
                    "loopback_http_routes_checked": 5,
                    "negative_post_checked": True, "bound_host": "127.0.0.1",
                    "task_scheduler_modified": False,
                    "customer_distribution_authorized": False
                })
            if why == "B-only installed four-pillar self-check":
                return json.dumps({
                    "schema": "UCIE_C1_INSTALLED_FOUR_PILLAR_SELF_CHECK_V01",
                    "installed_version": "0.1.1",
                    "new_in_functional_version_b": True,
                    "installed_four_pillar_workflows_checked": True,
                    "customer_distribution_authorized": False,
                    "auto_promoted": False,
                    "customer_code_read": False,
                    "four_pillars": list(PILLARS),
                    "four_pillar_synthetic_workflow_sha256": "9"*64,
                })
            if why == "B installed V2 preview check":
                return json.dumps({
                    "schema": health.V2_PREVIEW_SCHEMA,
                    "status": "V2_WHEEL_PREVIEW_FUNCTIONAL_CHECK_CUSTOMER_NO_GO",
                    "version": ab.B_VERSION, "beginner_html_sha256": "1"*64,
                    "review_html_sha256": "2"*64, "beginner_case_count": 4,
                    "review_graph_assets": 11, "review_shelf_assets": 6,
                    "restored_history_entries": 2, "restored_execution_assets": 3,
                    "disposable_recovery_verified": True, "source_coverage_complete": False,
                    "installer_execution_attested_by_check": False, "browser_visual_qa": False,
                    "customer_distribution_authorized": False,
                    "operating_database_writes": 0, "network_requests": 0,
                })
            if why == "confirm UCIE distribution absent":
                return json.dumps({
                    "installed": False, "ucie_module_still_present": False
                })
            return ""
        with patch.object(ab, "_owner_gate", return_value=Path(sys.executable)), patch.object(
            ab, "_previous_full_receipt", return_value="e"*64
        ), patch.object(full, "_dependency_evidence", return_value=(HASHES, "f"*64)), patch.object(
            runtime, "inspect_static_runtime_closure",
            return_value={"missing_first_party_imports": []}
        ), patch.object(runtime, "_copy_payload", return_value=self.snapshot), patch.object(
            full, "_run", side_effect=pretend
        ), patch.object(ab, "_select", side_effect=observed_select), patch(
            "subprocess.run", side_effect=AssertionError("NO REAL PIP")), patch(
            "urllib.request.urlopen", side_effect=AssertionError("NO NETWORK")
        ):
            receipt = ab.run_once(self.root, ab.CONSENT)
        self.assertTrue(receipt["two_first_party_product_wheels_functionally_distinct"])
        self.assertTrue(receipt["A_then_B_activation_then_A_rollback_tested"])
        self.assertTrue(receipt["tampered_B_candidate_rejected_before_activation"])
        self.assertTrue(receipt["two_first_party_pip_uninstalls_confirmed"])
        self.assertTrue(receipt["disposable_venvs_source_and_wheels_removed"])
        self.assertFalse(receipt["customer_distribution_authorized"])
        self.assertIn("B-only installed four-pillar self-check", events)
        self.assertLess(events.index("B installed V2 preview check"), events.index("select B"))
        self.assertEqual(receipt["evidence"]["V2_installed_preview_check"]["review_graph_assets"], 11)
        self.assertEqual(events.count("disposable UCIE product pip uninstall"), 2)
        self.assertEqual(events.count("A/B four-pillar installed CLI"), 3)
        self.assertTrue((self.root / ab.RECEIPT).is_file())
        self.assertEqual(list((self.root / "downloaded").glob(
            "ucie_c1_ab_slots_*")), [])

    def test_readonly_main_does_not_request_consumption_consent(self):
        path = self.root / "src" / "ucie_miner" / "customer_functional_ab_lifecycle_v01.py"
        output = io.StringIO()
        with patch.object(ab, "__file__", str(path)), patch(
            "subprocess.run", side_effect=AssertionError("NO PIP")
        ), redirect_stdout(output):
            rc = ab.main([])
        self.assertEqual(rc, 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["mode"], "OFFLINE_READONLY_PREVIEW")
        self.assertFalse(payload["customer_distribution_authorized"])

    def test_real_complete_ucie_source_inventory_yields_distinct_a_b_wheels(self):
        """Actually package BOTH bounded complete UCIE first-party snapshots.

        Pure standard-library work; no pip, vendor imports, network or owner
        operating data. This proves more than changing the metadata label.
        """
        real = Path(__file__).resolve().parents[1]
        if real.name.casefold() != "ucie" or not (real / ".git").is_dir():
            self.skipTest("exact UCIE checkout required")
        graph = runtime.inspect_static_runtime_closure(real)
        inventory = runtime._copy_payload(real, graph)
        a, b = ab._two_sources(inventory)
        with TemporaryDirectory(prefix="UCIE_REAL_SOURCE_AB_WHEELS_") as tmp:
            root = Path(tmp)
            first, second = root / "A", root / "B"
            first.mkdir()
            second.mkdir()
            aw = full._build_first_party_wheel(first, a, version=ab.A_VERSION)
            bw = full._build_first_party_wheel(second, b, version=ab.B_VERSION)
            x = full._inspect_first_party_wheel(aw, a, version=ab.A_VERSION)
            y = full._inspect_first_party_wheel(bw, b, version=ab.B_VERSION)
            self.assertNotEqual(x["sha256"], y["sha256"])
            self.assertEqual(y["file_count"], x["file_count"] + 1)
            # The owner has extra UCIE-local modules, while public CI is
            # a clean checkout. Verify exact environment-relative closure,
            # not a brittle global count or a claim of identical sources.
            self.assertEqual(x["file_count"] + 1,
                             graph["all_python_modules_indexed"])
            self.assertEqual(y["file_count"],
                             graph["all_python_modules_indexed"])
            print("UCIE_C1_REAL_FULL_SOURCE_AB_MODULES=" +
                  str(x["file_count"]) + "/" + str(y["file_count"]))
            self.assertTrue(x["wheel_record_verified"])
            self.assertTrue(y["wheel_record_verified"])
            self.assertTrue(x["source_code_bytes_match"])
            self.assertTrue(y["source_code_bytes_match"])

    def test_real_ucie_owner_is_preview_only(self):
        root = Path(__file__).resolve().parents[1]
        if root.name.casefold() != "ucie" or not (root / ".git").is_dir():
            self.skipTest("only first-party UCIE checkout")
        state = ab.preview(root)
        print("UCIE_C1_FUNCTIONAL_AB_READINESS=" + state["readiness"])
        self.assertFalse(state["customer_distribution_authorized"])
        self.assertEqual(state["subprocesses_executed"], 0)




class UCIEV2WheelConsumerTests(unittest.TestCase):
    def test_installed_health_cli_dispatch_and_missing_distribution(self):
        for option, selected, unused in (
                ("--self-check", "run_installed_self_check", "run_installed_v2_preview_check"),
                ("--v2-preview-check", "run_installed_v2_preview_check", "run_installed_self_check")):
            out = io.StringIO()
            with patch.object(health, selected, return_value={"mode": option}) as chosen, patch.object(
                    health, unused, side_effect=AssertionError("wrong mode")), redirect_stdout(out):
                self.assertEqual(health.main([option]), 0)
            chosen.assert_called_once_with()
            self.assertEqual(json.loads(out.getvalue()), {"mode": option})
        out = io.StringIO()
        with patch.object(health, "version", side_effect=health.PackageNotFoundError("fixture")), redirect_stdout(out):
            self.assertEqual(health.main(["--v2-preview-check"]), 2)
        self.assertFalse(json.loads(out.getvalue())["customer_distribution_authorized"])

    def test_actual_v2_source_wheel_consumer(self):
        """Real first-party wheel import and offline pip lifecycle, no vendor dependencies."""
        import subprocess
        import os
        import venv
        # Test-owned source root only, not D:/UCIE or an arbitrary input path.
        src = Path(health.__file__).resolve().parents[1]
        self.assertEqual(src.name, "src")
        with TemporaryDirectory(prefix="UCIE_V2_WHEEL_CONSUMER_") as tmp:
            root = Path(tmp).resolve()
            checkout = root / "UCIE"
            (checkout / ".git").mkdir(parents=True)
            (checkout / "src").mkdir()
            count = total = 0
            for pkg in runtime.PACKAGES:
                origin = src / pkg
                self.assertFalse(origin.is_symlink())
                for path in origin.rglob("*.py"):
                    self.assertFalse(any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                                         for p in (path, *path.parents) if p.is_relative_to(origin)))
                    self.assertTrue(path.is_file())
                    size = path.stat().st_size
                    count += 1
                    total += size
                    self.assertLessEqual(count, runtime.MAX_SOURCE_FILES)
                    self.assertLessEqual(total, runtime.MAX_SOURCE_BYTES)
                    self.assertLessEqual(size, runtime.MAX_FILE_BYTES)
                    raw = path.read_bytes()
                    self.assertEqual(len(raw), size)
                    dest = checkout / "src" / path.relative_to(src)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(raw)
            graph = runtime.inspect_static_runtime_closure(checkout)
            source = {name: (checkout / name).read_bytes()
                      for name in graph["all_first_party_python_source_files"]}
            a, b = ab._two_sources(source)
            out = root / "wheel"
            out.mkdir()
            wheel = full._build_first_party_wheel(out, b, version=ab.B_VERSION)
            pin = sha256(wheel.read_bytes()).hexdigest()
            proof = ab._verified_wheel(wheel, b, ab.B_VERSION, pin)
            self.assertTrue(proof["source_code_bytes_match"])
            # Isolated venv without pip. Import the verified wheel directly;
            # no third-party dependencies or package installation are implied.
            isolated = root / "recipient_venv"
            venv.EnvBuilder(with_pip=False, system_site_packages=False,
                            symlinks=False).create(isolated)
            python = isolated / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            runner = (
                "import json,sys,pathlib\n"
                "wheel=sys.argv[1]\n"
                "assert sys.prefix!=sys.base_prefix\n"
                "sys.path.insert(0,wheel)\n"
                "from ucie_miner.customer_installed_health_v01 import run_installed_v2_preview_check\n"
                "result=run_installed_v2_preview_check()\n"
                "for key,module in tuple(sys.modules.items()):\n"
                " if key=='ucie_miner' or key.startswith('ucie_miner.'):\n"
                "  assert pathlib.Path(module.__file__).is_relative_to(pathlib.Path(wheel)), key\n"
                "print(json.dumps(result,sort_keys=True))\n"
            )
            env = {k:v for k,v in os.environ.items()
                   if k in ("PATH", "SystemRoot", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "HOME")}
            p = subprocess.run([str(python), "-I", "-B", "-X", "utf8", "-c", runner, str(wheel)],
                               cwd=root, env=env, capture_output=True, timeout=90,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace")[-3000:])
            report = json.loads(p.stdout)
            self.assertEqual(report["beginner_case_count"], 4)
            self.assertEqual(report["review_graph_assets"], 11)
            self.assertEqual(report["restored_execution_assets"], 3)
            self.assertFalse(report["installer_execution_attested_by_check"])
            self.assertFalse(report["customer_distribution_authorized"])
            with patch.object(full, "_run", return_value=json.dumps(report)):
                self.assertEqual(ab._smoke_v2_preview(python, root, env), report)
            for key, value in (("customer_distribution_authorized", True),
                               ("review_graph_assets", 8),
                               ("beginner_html_sha256", "bad"),
                               ("disposable_recovery_verified", False)):
                with patch.object(full, "_run", return_value=json.dumps({**report, key:value})):
                    with self.assertRaises(ab.ABRehearsalError):
                        ab._smoke_v2_preview(python, root, env)
            self.assertEqual(sha256(wheel.read_bytes()).hexdigest(), pin)
            print("UCIE_V2_WHEEL_CONSUMER=" + json.dumps({
                "wheel_sha256": pin, "source_modules": proof["file_count"],
                "isolated_venv": True, "wheel_import_only": True,
                "report": report}, sort_keys=True))
            # Native first-party-only pip exercise. No external wheelhouse,
            # dependency download, owner venv, scheduler or service operation.
            self._exercise_pip_lifecycle(root, a, b, wheel, pin, env, report)

    def _exercise_pip_lifecycle(self, root, a, b, wheel_b, hash_b, env, direct_report):
        import os
        import subprocess
        import venv
        from ucie_miner import ucie_v2_library_revision_ledger_v01 as ledger
        from ucie_miner import ucie_v2_transfer_knowledge_evolution_v01 as evolution
        out_a = root / "wheel_a"
        out_a.mkdir()
        wheel_a = full._build_first_party_wheel(out_a, a, version=ab.A_VERSION)
        hash_a = sha256(wheel_a.read_bytes()).hexdigest()
        ab._verified_wheel(wheel_a, a, ab.A_VERSION, hash_a)
        self.assertNotEqual(hash_a, hash_b)
        self.assertNotIn(ab.B_SOURCE, a)
        self.assertIn(ab.B_SOURCE, b)
        recipient = root / "pip_recipient"
        # ensurepip uses CPython's bundled local pip. No vendor wheels.
        venv.EnvBuilder(with_pip=True, system_site_packages=False,
                        symlinks=False).create(recipient)
        python = recipient / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.assertTrue(python.is_file())
        env = dict(env)
        env["PIP_CONFIG_FILE"] = os.devnull
        env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

        def run(*args):
            p = subprocess.run([str(python), "-I", "-B", "-X", "utf8", *args],
                               cwd=root, env=env, capture_output=True, timeout=60,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace")[-2500:])
            return p.stdout

        identity = json.loads(run("-c",
            "import json,sys,sysconfig;print(json.dumps([sys.prefix,sys.base_prefix,"
            "sysconfig.get_path('purelib'),sys.flags.isolated]))"))
        self.assertEqual(Path(identity[0]).resolve(), recipient.resolve())
        self.assertNotEqual(identity[0], identity[1])
        self.assertEqual(identity[3], 1)
        site = Path(identity[2]).resolve()
        self.assertTrue(site.is_relative_to(recipient.resolve()))
        store = root / "user_data" / "ucie_v2_review_store"
        store.mkdir(parents=True)
        (store / ledger.STORE_MARKER).write_text(ledger.STORE_MARKER_VALUE, encoding="utf-8")
        initial = ledger.read_paired_review_archive(store)
        current = ledger.attach_execution_asset_snapshot(initial)
        ledger.write_paired_review_archive(store, current,
            expected_previous_sha256=initial["content_sha256"], approve_write=True)
        def data_bytes():
            return {p.name: p.read_bytes() for p in store.iterdir() if p.is_file()}
        before = data_bytes()
        self.assertEqual(ledger.read_paired_review_archive(store), current)
        stages = []

        def verify_data():
            self.assertEqual(data_bytes(), before)
            self.assertEqual(ledger.read_paired_review_archive(store), current)

        def install(label, wheel, pin, payload, version):
            self.assertEqual(sha256(wheel.read_bytes()).hexdigest(), pin)
            req = root / (label + ".txt")
            req.write_text(wheel.as_uri() + " --hash=sha256:" + pin + "\n", encoding="ascii")
            run("-m", "pip", "--isolated", "install", "--no-index", "--no-deps",
                "--require-hashes", "--only-binary=:all:", "--no-cache-dir", "--no-input",
                "--no-compile", "--disable-pip-version-check", "-r", str(req))
            observed = json.loads(run("-c", ab.VERSION_PROBE))
            self.assertEqual(observed["version"], version)
            self.assertEqual(Path(observed["prefix"]).resolve(), recipient.resolve())
            self.assertTrue(observed["isolated"])
            self.assertIs(observed["b_only_health_present"], version == ab.B_VERSION)
            expected = {n[4:]: raw for n, raw in payload.items()
                        if n.startswith(("src/ucie_miner/", "src/ucie_public/")) and n.endswith(".py")}
            actual = {p.relative_to(site).as_posix() for pkg in runtime.PACKAGES
                      for p in (site / pkg).rglob("*.py")}
            self.assertEqual(actual, set(expected))
            for name, raw in expected.items():
                self.assertEqual((site / name).read_bytes(), raw)
            if version == ab.B_VERSION:
                result = json.loads(run("-m", "ucie_miner.customer_installed_health_v01",
                                        "--v2-preview-check"))
                self.assertEqual(result, direct_report)
            else:
                probe = (
                    "import json,pathlib,sysconfig\n"
                    "from hashlib import sha256\n"
                    "from ucie_miner import ucie_v2_local_readonly_preview_v01 as p\n"
                    "assert pathlib.Path(p.__file__).resolve().is_relative_to("
                    "pathlib.Path(sysconfig.get_path('purelib')).resolve())\n"
                    "print(json.dumps({'beginner_html_sha256':sha256("
                    "p.render_beginner_start_page().encode('utf-8')).hexdigest()}))\n"
                )
                result = json.loads(run("-c", probe))
                self.assertEqual(result["beginner_html_sha256"], direct_report["beginner_html_sha256"])
            verify_data()
            stages.append({"stage": label, "version": version,
                           "installed_source_files": len(expected),
                           "wheel_sha256": pin, "review_store_preserved": True})

        install("install_A", wheel_a, hash_a, a, ab.A_VERSION)
        install("upgrade_B", wheel_b, hash_b, b, ab.B_VERSION)
        install("rollback_A", wheel_a, hash_a, a, ab.A_VERSION)
        run("-m", "pip", "--isolated", "uninstall", "--yes", full.FIRST_PARTY_NAME,
            "--disable-pip-version-check")
        absent = json.loads(run("-c", ab.ABSENCE_PROBE))
        self.assertEqual(absent, {"installed": False, "ucie_module_still_present": False})
        self.assertFalse(any((site / pkg).exists() for pkg in runtime.PACKAGES))
        verify_data()
        stages.append({"stage": "uninstall", "distribution_and_packages_absent": True,
                       "review_store_preserved": True})
        install("reinstall_B", wheel_b, hash_b, b, ab.B_VERSION)
        self.assertEqual(ledger.read_paired_review_archive(store)["execution_asset_snapshot"],
                         evolution.build_execution_asset_snapshot())
        print("UCIE_V2_NATIVE_FIRST_PARTY_PIP_LIFECYCLE=" + json.dumps({
            "schema": "UCIE_C1_FIRST_PARTY_PIP_LIFECYCLE_V01",
            "stages": stages, "review_store_sha256": current["content_sha256"],
            "first_party_pip_install_executed": True,
            "external_dependencies_installed": False, "pip_check_attested": False,
            "signed_commit_releases": False, "second_host_verified": False,
            "customer_distribution_authorized": False}, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
