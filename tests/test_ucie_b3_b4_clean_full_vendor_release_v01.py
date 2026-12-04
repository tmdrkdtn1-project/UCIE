"""B3/B4 full-vendor clean Windows CI scope and exact offline resolver contract."""
from __future__ import annotations
import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

# CI test runner exists as a first-party tests/ script, never invokes its main.
MODULE = Path(__file__).with_name("runtime_ucie_b3_b4_clean_full_vendor_release_v01.py")
spec = importlib.util.spec_from_file_location("_ucie_full_vendor_qa", MODULE)
assert spec is not None and spec.loader is not None
full_ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(full_ci)


class B3B4CleanVendorRecipientPolicyTests(unittest.TestCase):
    def test_no_ci_identity_cannot_access_vendor_or_install(self):
        with TemporaryDirectory(prefix="UCIE_B3_B4_SCOPE_DENY_") as folder:
            root = Path(folder) / "UCIE"
            root.mkdir()
            (root / ".git").mkdir()
            with self.assertRaises(full_ci.FullRecipientQAFailure):
                full_ci._scope(root, {})
            with patch.object(full_ci.vendor, "_pypi_index",
                              side_effect=AssertionError("network attempted")):
                with self.assertRaises(full_ci.FullRecipientQAFailure):
                    full_ci.run_clean_vendor_recipient(root, {})
            self.assertEqual(list(root.iterdir()), [root / ".git"])

    def test_owner_D_drive_literal_is_not_a_disposable_ci_checkout(self):
        root = Path("D:/UCIE")
        with self.assertRaises(full_ci.FullRecipientQAFailure):
            full_ci._scope(root, {
                "CI": "true", "GITHUB_ACTIONS": "true",
                "RUNNER_OS": "Windows", "GITHUB_REPOSITORY": "tmdrkdtn1-project/UCIE",
                full_ci.REQUIRED_ENV: "1",
            })

    def test_vendor_download_command_cannot_use_other_project_index_or_sdist(self):
        with TemporaryDirectory(prefix="UCIE_B3_B4_ARGS_") as folder:
            python = Path(folder) / "python.exe"
            dest = Path(folder) / "wheels"
            cmd = full_ci._pinned_download_command(python, dest)
            self.assertEqual(cmd[:5], [
                str(python), "-I", "-B", "-m", "pip"])
            self.assertIn("--isolated", cmd)
            self.assertIn("--only-binary=:all:", cmd)
            self.assertIn("--no-deps", cmd)
            self.assertIn("--index-url", cmd)
            self.assertIn("https://pypi.org/simple", cmd)
            self.assertEqual(cmd[-3:], [
                "cryptography==50.0.2", "cffi==2.1.1", "pycparser==3.12"])
            self.assertNotIn("--extra-index-url", cmd)
            self.assertNotIn("--pre", cmd)
            self.assertNotIn("git+https://", " ".join(cmd))

    def test_release_gate_is_not_auto_customer_license_or_approval(self):
        from ucie_miner import customer_private_entitlement_v01 as ent
        self.assertIn(b"PRIVATE_FOUR_PILLAR_CUSTOMER_ENTITLEMENT", ent.DOMAIN)
        self.assertNotEqual(ent.DOMAIN, (
            b"UCIE_C3_OWNER_PUBLIC_PR_METADATA_V01\x00"))
        self.assertEqual(full_ci.PASS.endswith("CUSTOMER_NO_GO"), True)

    def test_child_scripts_do_not_create_real_owner_key_or_accept_different_customer(self):
        src = full_ci.ENTITLEMENT_CHILD
        self.assertIn("Ed25519PrivateKey.generate()", src)
        self.assertIn("UCIE-FICTITIOUS-LICENSED-RECIPIENT-CI-ONLY", src)
        self.assertIn('"expected_recipient_token_sha256":"f"*64', src)
        self.assertIn('"expected_vendor_wheels_sha256":dict(vendor_hashes,cffi="f"*64)', src)
        self.assertIn('customer_distribution_authorized', src)
        self.assertNotIn("D:/UCIE/.build_keys", src)
        self.assertNotIn("D:\\UCIE\\.build_keys", src)

    def test_embedded_native_windows_child_scripts_compile_before_vendor_download(self):
        # Prevent an embedded multiline CI-script indentation regression from
        # wasting a full native Windows wheel installation job.
        for name in ("ENTITLEMENT_UNIT_CHILD","PRIVATE_SLOTS_CHILD","EXTRA_UI_CHILD"):
            with self.subTest(child=name):
                payload=getattr(full_ci,name)
                self.assertIsInstance(payload,str)
                compile(payload,name+".py","exec")

    def test_real_native_and_four_pillar_checks_reused_not_fabricated_flags(self):
        import inspect
        source = inspect.getsource(full_ci.run_clean_vendor_recipient)
        for required in (
            "vendor.validate_candidate", "full._install_cmd",
            "full._check_native", "full._check_four_pillars",
            "full._check_ui", "ab._uninstall",
            "actual_owner_c1_captured_wheels_used",
        ):
            self.assertIn(required, source)
        self.assertIn("customer_release_or_distribution_authorized", source)



class SignedV2SlotIntegrationTests(unittest.TestCase):
    def test_current_signed_B_preselection_checks_exact_installed_bytes(self):
        from hashlib import sha256
        from zipfile import ZipFile
        from ucie_miner import customer_private_offline_lifecycle_v01 as life
        from ucie_miner import customer_functional_ab_lifecycle_v01 as ab
        name = "ucie_miner/ucie_v2_local_readonly_preview_v01.py"
        health = "ucie_miner/customer_installed_health_v01.py"
        with TemporaryDirectory(prefix="UCIE_SIGNED_V2_INERT_TEST_") as tmp:
            folder = Path(tmp).resolve()
            copied = folder / life.RELEASE_NAME
            wheels = copied / "wheels"
            wheels.mkdir(parents=True)
            wheel = wheels / life.PRODUCT_NAMES[ab.B_VERSION]
            source = {name: b"# inert preview", health: b"# inert health"}
            with ZipFile(wheel, "w") as z:
                for member, raw in source.items():
                    z.writestr(member, raw)
            verified = {"product_version": ab.B_VERSION,
                        "product_sha256": sha256(wheel.read_bytes()).hexdigest()}
            site = folder / "venv" / "Lib" / "site-packages"
            for member, raw in source.items():
                path = site / member
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            child = folder / "venv" / "Scripts" / "python.exe"
            with patch.object(life.full, "_run", return_value="fixture") as run, patch.object(
                    life.full, "_check_native", return_value={"versions": dict(life.vendor.PINNED)}
            ), patch.object(ab, "_smoke_v2_preview", return_value={"fixture": True}) as smoke:
                result = life._check_v2_signed_slot(child, copied, folder, verified)
                self.assertEqual(result["installed_source_files_verified"], 2)
                self.assertEqual(result["product_sha256"], verified["product_sha256"])
                self.assertFalse(result["customer_distribution_authorized"])
                run.assert_called_once()
                smoke.assert_called_once()
            (site / name).write_bytes(b"# altered")
            with patch.object(life.full, "_run", side_effect=AssertionError("bad bytes executed")):
                with self.assertRaises(life.OfflineProductLifecycleError):
                    life._check_v2_signed_slot(child, copied, folder, verified)
                with self.assertRaises(life.OfflineProductLifecycleError):
                    life._check_v2_signed_slot(child, copied, folder,
                        dict(verified, product_sha256="0"*64))
                self.assertIsNone(life._check_v2_signed_slot(child, copied, folder,
                    {"product_version": ab.A_VERSION}))

    def test_signed_slot_gate_precedes_activation_and_ci_requires_real_B(self):
        import inspect
        from ucie_miner import customer_private_offline_lifecycle_v01 as life
        source = inspect.getsource(life.install_or_update)
        self.assertLess(source.index("_check_v2_signed_slot("),
                        source.index("_pointer(root,slot,"))
        self.assertIn("v2_technical_smoke_sha256", source)
        self.assertIn('UCIE_STAGE_V2_SIGNED_B_SMOKE_PASS', full_ci.PRIVATE_SLOTS_CHILD)
        self.assertIn('after==v2["preview"]', full_ci.PRIVATE_SLOTS_CHILD)
        self.assertIn('signed_B_v2_preselection_and_forward_check',
                      inspect.getsource(full_ci.run_clean_vendor_recipient))
        compile(full_ci.PRIVATE_SLOTS_CHILD, "signed_slot_child", "exec")


if __name__ == "__main__":
    unittest.main()
