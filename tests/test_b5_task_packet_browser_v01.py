"""No-input UCIE B5 fixed task browser contract and HTTP safety checks."""
from __future__ import annotations

from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b5_task_packet_browser_v01 as browser

PY = "UCIE-SKILLBOOK-PY-SCANDIR-001"
GIT = "UCIE-SKILLBOOK-GIT-PORCELAIN-002"


class B5TaskPacketBrowserTests(TestCase):
    def test_home_is_review_only(self):
        code, page = browser.route_b5_task_packet("GET", browser.ROUTE)
        self.assertEqual(code, 200)
        self.assertIn("실제 사람 대상 시험이 아닙니다", page)
        self.assertIn("Python", page)
        self.assertIn("Git", page)

    def test_get_two_cases_and_all_blocks(self):
        for case in (PY, GIT):
            for block in range(1, 13):
                with self.subTest(case=case, block=block):
                    url = browser._link(case, block)
                    code, page = browser.route_b5_task_packet("GET", url)
                    self.assertEqual(code, 200)
                    self.assertIn("현재 " + str(block) + "/12", page)
                    self.assertIn("사람 관측 0건", page)
                    self.assertIn("공식 공개 기술 문서", page)

    def test_participant_cannot_read_answer_code(self):
        code, page = browser.route_b5_task_packet(
            "GET", browser._link(PY, 1))
        self.assertEqual(code, 200)
        self.assertNotIn("CHECK_OS_AND_CALL_ARGUMENT", page)
        self.assertNotIn("진행자용 검수 전용", page)

    def test_facilitator_is_startup_only_not_query_flag(self):
        path = browser._link(GIT, 3)
        code, p = browser.route_b5_task_packet("GET", path, facilitator=True)
        self.assertEqual(code, 200)
        self.assertIn("VERIFY_BOUND_AND_OUTPUT_DISCLOSURE", p)
        self.assertIn("인증이나 비밀 보장 기능이 아니므로", p)
        status, body = browser.route_b5_task_packet("GET", path + "&facilitator=true")
        self.assertEqual(status, 400)
        self.assertFalse(body)

    def test_post_not_allowed(self):
        self.assertEqual(browser.route_b5_task_packet("POST", browser.ROUTE),
                         (405, ""))

    def test_wrong_query_fields_duplicates_and_blocks(self):
        for suffix in ("?case=" + PY, "?block=1",
                       "?case=" + PY + "&block=0",
                       "?case=" + PY + "&block=13",
                       "?case=" + PY + "&block=01",
                       "?case=" + PY + "&block=1&role=FACILITATOR",
                       "?case=" + PY + "&case=" + GIT + "&block=1",
                       "?case=FORGED&block=1",
                       "?case=" + PY + "&block=1&block=2"):
            with self.subTest(suffix=suffix):
                status, page = browser.route_b5_task_packet("GET", browser.ROUTE + suffix)
                self.assertEqual(status, 400)
                self.assertEqual(page, "")

    def test_external_url_and_fragments_rejected(self):
        for uri in ("https://evil.invalid" + browser.ROUTE,
                    browser.ROUTE + "#fragment",
                    browser.ROUTE + "?case=" + PY + "&block=1#fragment",
                    "/not-a-route"):
            status, page = browser.route_b5_task_packet("GET", uri)
            self.assertEqual(status, 404)
            self.assertFalse(page)

    def test_oversize_invalid_types_rejected(self):
        for target in ("x" * 257, None, 17):
            status, page = browser.route_b5_task_packet("GET", target)
            self.assertEqual(status, 400)
            self.assertEqual(page, "")
        status, page = browser.route_b5_task_packet(
            "GET", browser.ROUTE, facilitator="true")
        self.assertEqual((status, page), (400, ""))

    def test_html_escapes_source_text(self):
        original = browser.build_fixed_b5_task_packet
        def injected(*args, **kwargs):
            out = original(*args, **kwargs)
            out["task_title"] = "<img src=x onerror=alert(1)>"
            out["task_question"] = "<script>alert(1)</script>"
            return out
        with patch.object(browser, "build_fixed_b5_task_packet", side_effect=injected):
            code, page = browser.route_b5_task_packet(
                "GET", browser._link(PY, 1))
        self.assertEqual(code, 200)
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;script&gt;", page)

    def test_packet_failure_never_mints_success(self):
        with patch.object(browser, "build_fixed_b5_task_packet",
                          side_effect=browser.B5PacketError("MISMATCH")):
            with self.assertRaises(browser.B5PacketError):
                browser.route_b5_task_packet("GET", browser._link(GIT, 1))
