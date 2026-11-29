"""UCIE B5 owner-visible preview: exact GET, source and privacy regressions."""
from __future__ import annotations

from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from ucie_miner.b5_three_arm_study_v02 import (
    ARMS, OPTIONS, b5_arm_order, build_b5_study_plan,
)
from ucie_miner.b5_owner_review_preview_v01 import (
    HOST, ROUTE, B5OwnerReviewError, OwnerReviewHandler,
    _plan, route_b5_owner_review,
)


class B5OwnerReviewPreviewTests(unittest.TestCase):
    def test_start_is_two_pinned_cases_and_zero_user_outcomes(self):
        status, page = route_b5_owner_review("GET", ROUTE)
        self.assertEqual(status, 200)
        self.assertEqual(page.count("공식 문서로 직접 찾기"), 0)
        self.assertIn("Python · 폴더 탐색 조건 확인", page)
        self.assertIn("Git · 상태 정보 노출 범위", page)
        self.assertIn("사람의 사용 성과는 아직 측정하지 않았습니다", page)
        self.assertIn("일반 도구 이름·버전이 확정되지 않아", page)
        for forbidden in ("<form", "<input", "<script", "localStorage",
                          "자동으로 고쳤습니다", "비공개 코드 업로드"):
            self.assertNotIn(forbidden, page)
        self.assertIn('href="/v2/b5-review?case=', page)

    def test_each_case_uses_exact_precommitted_order_and_truth_route(self):
        for case in OPTIONS:
            with self.subTest(case=case):
                block = 1
                target = ROUTE + "?" + urlencode({"case": case, "block": block})
                status, page = route_b5_owner_review("GET", target)
                self.assertEqual(status, 200)
                self.assertIn("실제 사람 관측 0건", page)
                self.assertIn("실제 비교 보류", page)
                self.assertIn("기술 확인 기록:", page)
                self.assertIn("공식 자료 SHA-256:", page)
                self.assertIn("/v2/truth?case=", page)
                self.assertIn("이 화면은 답을 전송하거나 저장하지 않습니다", page)
                self.assertTrue(
                    all(k in page for k in ("운영체제", "os.scandir"))
                    if "SCANDIR" in case else "입력 크기 제한" in page)
                labels = {
                    "OFFICIAL_DOCUMENTS_MANUAL": "공식 문서로 직접 찾기",
                    "NORMAL_TOOLS_REFERENCE": "평소 사용하는 일반 도구",
                    "UCIE_V2_ISOLATED_GUIDANCE": "UCIE V2 근거 안내",
                }
                indices = [page.index("차: " + labels[x]) for x in b5_arm_order(case, 1)]
                self.assertEqual(indices, sorted(indices))
                self.assertTrue("<form" not in page and "<script" not in page)

    def test_all_twelve_blocks_follow_existing_scoring_contract(self):
        for case in OPTIONS:
            for block in range(1, 13):
                target = ROUTE + "?" + urlencode({"case": case, "block": block})
                status, page = route_b5_owner_review("GET", target)
                self.assertEqual(status, 200)
                self.assertIn(f"현재 {block}/12", page)
                indices = [
                    page.index("차: " + {
                        ARMS[0]: "공식 문서로 직접 찾기",
                        ARMS[1]: "평소 사용하는 일반 도구",
                        ARMS[2]: "UCIE V2 근거 안내",
                    }[x]) for x in b5_arm_order(case, block)
                ]
                self.assertEqual(indices, sorted(indices))

    def test_reject_unknown_duplicate_mutating_and_malformed_targets(self):
        valid_case = next(iter(OPTIONS))
        targets = (
            ROUTE + "?case=UNAPPROVED&block=1",
            ROUTE + "?case=" + valid_case + "&block=0",
            ROUTE + "?case=" + valid_case + "&block=13",
            ROUTE + "?case=" + valid_case + "&block=01",
            ROUTE + "?case=" + valid_case + "&block=1&case=" + valid_case,
            ROUTE + "?case=" + valid_case + "&block=1&any=token",
            ROUTE + "?case=" + valid_case,
            ROUTE + "#fragment",
            "https://example.net" + ROUTE,
            ROUTE + "?" + "X" * 400,
        )
        for target in targets:
            with self.subTest(target=target):
                status, page = route_b5_owner_review("GET", target)
                self.assertIn(status, (400, 404))
                self.assertEqual(page, "")
        self.assertEqual(route_b5_owner_review("POST", ROUTE), (405, ""))
        self.assertEqual(route_b5_owner_review("GET", "/local/ask"), (404, ""))

    def test_pinned_sources_are_exact_allowlist_and_injection_fails_closed(self):
        known = _plan()
        self.assertEqual(len(known["tasks"]), 2)
        for task in known["tasks"]:
            self.assertTrue(task["official_reference"].startswith("https://"))
            self.assertEqual(len(task["source_document_sha256"]), 64)
        altered = {**known, "tasks": [dict(x) for x in known["tasks"]]}
        altered["tasks"][0]["official_reference"] = "https://evil.example/steal"
        with patch("ucie_miner.b5_owner_review_preview_v01.build_b5_study_plan",
                   return_value=altered):
            with self.assertRaises(B5OwnerReviewError):
                route_b5_owner_review("GET", ROUTE)

    def test_truth_details_delegate_exact_existing_b2_without_trials(self):
        case = next(iter(OPTIONS))
        target = "/v2/truth?" + urlencode({"case": case})
        with patch(
                "ucie_miner.b5_owner_review_preview_v01.route_truth_request",
                wraps=route_b5_owner_review.__globals__["route_truth_request"]
        ) as real:
            status, page = route_b5_owner_review("GET", target)
        self.assertEqual(status, 200)
        self.assertIn("사용 중인 PC를 진단한 결과가 아닙니다", page)
        self.assertEqual(real.call_args.kwargs, {"receipts": None})

    def test_real_loopback_host_and_post_security(self):
        with ThreadingHTTPServer((HOST, 0), OwnerReviewHandler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_port
            conn = HTTPConnection(HOST, port, timeout=5)
            try:
                conn.request("GET", ROUTE)
                res = conn.getresponse()
                body = res.read().decode("utf-8")
                self.assertEqual(res.status, 200)
                self.assertIn("첫 사용자 검수", body)
                self.assertEqual(res.getheader("Cache-Control"), "no-store")
                self.assertEqual(res.getheader("X-Frame-Options"), "DENY")
                self.assertIn("default-src 'none'",
                              res.getheader("Content-Security-Policy"))
                conn.request("POST", ROUTE, body="private=should_not_be_read")
                denied = conn.getresponse()
                denied.read()
                self.assertEqual(denied.status, 405)
                conn.request("GET", ROUTE, headers={"Host": "evil.example"})
                denied = conn.getresponse()
                denied.read()
                self.assertEqual(denied.status, 403)
            finally:
                conn.close()
            server.shutdown()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
