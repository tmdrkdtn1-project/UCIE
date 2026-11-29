"""UCIE B5 isolated GET-only fixed task packet browser preview.

Role is a LOCAL STARTUP DISPLAY MODE, never a login/authentication boundary.
No actual participants, data submission, metrics, cookies, persistence or V04.
"""
from __future__ import annotations

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .b2_truth_preview_server_v01 import HOST, _shell
from .b5_fixed_task_packet_v01 import (
    B5PacketError, build_fixed_b5_task_packet,
)
from .b5_three_arm_study_v02 import OPTIONS
from .local_v1_priority_v01 import require_local_work

ROUTE = "/v2/b5-task-packet"
MAX_TARGET = 256


def _link(case: str, block: int) -> str:
    return ROUTE + "?" + urlencode({"case": case, "block": str(block)})


def route_b5_task_packet(
    method: str, target: str, *, facilitator: bool = False,
) -> tuple[int, str]:
    """Pure GET router. Facilitator rendering never switchable by URL query."""
    if method != "GET":
        return 405, ""
    if (type(target) is not str or len(target) > MAX_TARGET
            or type(facilitator) is not bool):
        return 400, ""
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or parts.fragment or parts.path != ROUTE:
        return 404, ""
    if not parts.query:
        items = "".join(
            '<li><a href="' + escape(_link(case, 1), quote=True) + '">' +
            escape("Python · os.scandir" if case.endswith("001")
                   else "Git · porcelain v1 -z") + "</a></li>"
            for case in sorted(OPTIONS)
        )
        return 200, _shell(
            '<section class="panel"><h1>UCIE B5 · 과제 검수 미리보기</h1>'
            '<p><strong>실제 사람 대상 시험이 아닙니다.</strong> '
            '정확한 일반 도구·버전, 동의, 독립 검수는 미완료입니다.</p>'
            '<p>고정된 두 사례 중 하나를 선택하세요. 답변을 제출하거나 '
            '저장할 수 없습니다.</p><ol>' + items + "</ol></section>"
        )
    try:
        args = parse_qs(parts.query, strict_parsing=True,
                        keep_blank_values=True, max_num_fields=2)
    except (ValueError, UnicodeError):
        return 400, ""
    if (set(args) != {"case", "block"}
            or any(len(v) != 1 for v in args.values())):
        return 400, ""
    case, block_str = args["case"][0], args["block"][0]
    if (case not in OPTIONS or block_str not in
            {str(n) for n in range(1, 13)}):
        return 400, ""
    block = int(block_str)
    packet = build_fixed_b5_task_packet(
        case, block, "FACILITATOR_REVIEW" if facilitator
        else "PARTICIPANT_PREVIEW")
    if packet["real_trial_enabled"] is not False or packet["human_observations"] != 0:
        raise B5PacketError("REAL_TRIAL_OR_OBSERVATION_CLAIM")
    choices = "".join("<li>" + escape(option) + "</li>"
                      for option in packet["safe_action_options"])
    arms = "".join("<li>" + escape(item["label"]) + "</li>"
                   for item in packet["arms_in_fixed_order"])
    prev = ('<a href="' + escape(_link(case, block - 1), quote=True) +
            '">이전 블록</a> · ') if block > 1 else ""
    following = (' · <a href="' +
                 escape(_link(case, block + 1), quote=True) +
                 '">다음 블록</a>') if block < 12 else ""
    role_text = (
        '<section class="panel"><h2>진행자용 검수 전용</h2>'
        '<p>이 화면은 별도 서버 시작 옵션에서만 활성화됩니다. '
        '인증이나 비밀 보장 기능이 아니므로 실제 참여자에게 공개하지 마세요.</p>'
        '<p>안전한 정답 코드: <code>' +
        escape(packet["grading_answer_or_action_code"]) + '</code></p><ul>' +
        "".join("<li>" + escape(x) + "</li>"
                for x in packet["facilitator_instructions"]) + "</ul></section>"
        if facilitator else ""
    )
    body = (
        '<a href="' + ROUTE + '">다른 사례 선택</a>'
        '<section class="panel"><h1>' + escape(packet["task_title"]) + '</h1>'
        '<p><strong>검수 미리보기:</strong> 실제 사용자 평가가 아닙니다. '
        '사람 관측 0건, 일반 도구 기준 미정, 결과 미측정.</p>'
        '<h2>과제 질문</h2><p>' + escape(packet["task_question"]) + '</p>'
        '<h2>가능한 첫 행동</h2><ol>' + choices + '</ol>'
        '<p>정답을 입력하거나 제출하는 화면이 아닙니다.</p>'
        '<h2>3방식의 고정 비교 순서 · 블록 ' + str(block) + '/12</h2>'
        '<ol>' + arms + '</ol><p>' + prev + "현재 " + str(block) + "/12" +
        following + '</p>'
        '<details><summary>이 과제의 공식 근거 확인</summary>'
        '<p>Capsule: <code>' + escape(packet["capsule_id"]) + '</code></p>'
        '<p>원본 문서 버전: <code>' +
        escape(packet["official_document_version"]) + '</code></p>'
        '<p>문서 SHA-256: <code>' +
        escape(packet["official_document_sha256"]) + '</code></p>'
        '<p><a target="_blank" rel="noopener noreferrer" href="' +
        escape(packet["official_reference"], quote=True) +
        '">공식 공개 기술 문서 (사용자가 직접 열기)</a></p></details>'
        '</section>' + role_text
    )
    return 200, _shell(body)


class B5PacketHandler(BaseHTTPRequestHandler):
    facilitator_mode = False

    def do_GET(self):
        self._respond("GET")

    def do_POST(self):
        self._respond("POST")

    def _respond(self, method: str):
        expected_host = HOST + ":" + str(self.server.server_port)
        if self.headers.get_all("Host", []) != [expected_host]:
            status, page = 403, ""
        else:
            try:
                status, page = route_b5_task_packet(
                    method, self.path, facilitator=self.facilitator_mode)
            except (B5PacketError, ValueError, TypeError, KeyError):
                status, page = 500, ""
        data = page.encode("utf-8")
        self.send_response(status)
        for key, value in (
            ("Content-Type", "text/html; charset=utf-8"),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
            ("X-Frame-Options", "DENY"),
            ("Content-Security-Policy",
             "default-src 'none'; style-src 'unsafe-inline'; "
             "base-uri 'none'; form-action 'none'"),
            ("Content-Length", str(len(data))),
        ):
            self.send_header(key, value)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def log_message(self, *_args):
        return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UCIE B5 fixed task local preview")
    parser.add_argument("--facilitator", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    if type(args.port) is not int or (args.port != 0 and
                                      not 1024 <= args.port <= 65535):
        raise ValueError("INVALID_PORT")
    require_local_work("VIRTUAL_LIBRARY")
    # Ensure all fixed source/contract pins are intact before binding.
    build_fixed_b5_task_packet(
        "UCIE-SKILLBOOK-PY-SCANDIR-001", 1,
        "FACILITATOR_REVIEW" if args.facilitator else "PARTICIPANT_PREVIEW")
    # Avoid mutating global Handler mode when multiple test servers coexist.
    class ModeHandler(B5PacketHandler):
        facilitator_mode = args.facilitator
    with ThreadingHTTPServer((HOST, args.port), ModeHandler) as server:
        print("UCIE_B5_TASK_PACKET_PREVIEW_READY http://" + HOST + ":" +
              str(server.server_port) + ROUTE, flush=True)
        server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
