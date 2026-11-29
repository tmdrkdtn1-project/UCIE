"""UCIE V2 B5 owner review: isolated, GET-only, truthful three-arm preview.

A local review of fixed B1/B2/B5 evidence, not an instrument for taking
participant answers. Never edits V04, operating SQLite, tasks, or customer files.
"""
from __future__ import annotations

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .b2_truth_preview_server_v01 import (
    HOST, _shell, route_truth_request,
)
from .b5_three_arm_study_v02 import (
    ARMS, COHORTS, OPTIONS, b5_arm_order, build_b5_study_plan,
)
from .local_v1_priority_v01 import require_local_work

SCHEMA = "UCIE_V2_B5_OWNER_READONLY_REVIEW_V01"
ROUTE = "/v2/b5-review"
TRUTH_ROUTE = "/v2/truth"
TITLES = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": "Python · 폴더 탐색 조건 확인",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": "Git · 상태 정보 노출 범위",
}
TASK_PROMPTS = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": (
        "Python 3.15에서 폴더를 살펴볼 때, 가장 먼저 확인할 조건은 무엇일까요?"
    ),
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": (
        "Git 상태 정보를 확인할 때, 어떤 정보까지 공개해도 되는지 먼저 판단해 보세요."
    ),
}
CHOICE_LABELS = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": (
        "운영체제와 os.scandir 호출 인자를 먼저 살펴본다",
        "어떤 운영체제든 같은 오류라고 가정한다",
        "프로그램 내용을 보지 않고 코드를 자동으로 바꾼다",
    ),
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": (
        "입력 크기 제한과 출력할 정보의 범위를 확인한다",
        "파일명 전체를 공개해도 안전하다고 가정한다",
        "알 수 없는 저장소의 코드를 실행해서 확인한다",
    ),
}
REFERENCE_HOSTS = {
    "UCIE-SKILLBOOK-PY-SCANDIR-001": "docs.python.org",
    "UCIE-SKILLBOOK-GIT-PORCELAIN-002": "git-scm.com",
}
LABELS = {
    "OFFICIAL_DOCUMENTS_MANUAL": "공식 문서로 직접 찾기",
    "NORMAL_TOOLS_REFERENCE": "평소 사용하는 일반 도구",
    "UCIE_V2_ISOLATED_GUIDANCE": "UCIE V2 근거 안내",
}


class B5OwnerReviewError(ValueError):
    pass


def _href(case_id: str, block: int) -> str:
    return ROUTE + "?" + urlencode({"case": case_id, "block": str(block)})


def _plan() -> dict:
    plan = build_b5_study_plan()
    tasks = plan["tasks"]
    if (plan["status"] != "TRIAL_INSTRUMENT_ONLY_NO_HUMAN_OUTCOMES"
            or plan["actual_human_observations"] != 0
            or plan["product_release_approved"] is not False
            or plan["owner_acceptance"] is not False
            or len(tasks) != 2
            or {t["case_id"] for t in tasks} != set(TITLES)
            or tuple(plan["arms"]) != ARMS
            or tuple(plan["cohorts"]) != COHORTS):
        raise B5OwnerReviewError("B5_PLAN_OR_TRUTH_DRIFT")
    for task in tasks:
        case = task["case_id"]
        url = urlsplit(task["official_reference"])
        if (url.scheme != "https" or url.hostname != REFERENCE_HOSTS[case]
                or url.username or url.password or url.port
                or not url.path.startswith("/")
                or len(task["source_document_sha256"]) != 64
                or not task["capsule_id"] or not task["source_tag"]):
            raise B5OwnerReviewError("PINNED_REFERENCE_OR_CAPSULE_DRIFT")
    return plan


def _start(plan: dict) -> str:
    items = "".join(
        '<li><a href="' + escape(_href(t["case_id"], 1), quote=True) + '">' +
        escape(TITLES[t["case_id"]]) + '</a></li>' for t in plan["tasks"]
    )
    return _shell(
        '<section class="panel"><h1>UCIE V2 · 첫 사용자 검수</h1>'
        '<p><strong>검수용 화면입니다. 사람의 사용 성과는 아직 측정하지 않았습니다.</strong></p>'
        '<p>기존 B1 기술 확인 기록과 B2 쉬운 설명을 사용해 정해진 두 사례를 '
        '확인합니다. 고객 코드, 파일, 개인 정보를 받거나 저장하지 않습니다.</p>'
        '<h2>1. 검수할 사례 선택</h2>'
        '<ol class="case-choices">' + items + '</ol>'
        '<h2>2. 확인할 내용</h2>'
        '<ol><li>기술 근거와 아직 확인하지 않은 범위가 구분되나요?</li>'
        '<li>공식 문서·일반 도구·UCIE 비교 순서가 이해되나요?</li>'
        '<li>UCIE가 실제 PC를 자동 진단하거나 코드를 고친다고 오해되지 않나요?</li>'
        '<li>휴대폰 너비, 키보드 탭, 200% 확대에서도 내용을 읽을 수 있나요?</li></ol>'
        '<p><strong>진행 보류:</strong> 일반 도구 이름·버전이 확정되지 않아 '
        '실제 3방식 사용자 시험과 성능 비교는 시작하지 않습니다.</p>'
        '<p>사례를 살펴본 뒤 검수 의견을 이 대화에 남겨주세요. '
        '실제 사용자 정보나 고객 코드는 보내지 마세요.</p>'
        '</section>'
    )


def _case(plan: dict, case_id: str, block: int) -> str:
    task = next(t for t in plan["tasks"] if t["case_id"] == case_id)
    order = b5_arm_order(case_id, block)
    if len(order) != 3 or set(order) != set(ARMS):
        raise B5OwnerReviewError("PRECOMMITTED_ARM_ORDER_DRIFT")
    link = TRUTH_ROUTE + "?" + urlencode({"case": case_id})
    steps = []
    for i, arm in enumerate(order, 1):
        if arm == "OFFICIAL_DOCUMENTS_MANUAL":
            action = ('<a href="' +
                      escape(task["official_reference"], quote=True) +
                      '" rel="noopener noreferrer" target="_blank">'
                      '공식 문서 열기</a>')
            note = "공식 기술 문서만 살펴보고 안전한 첫 조치를 선택합니다."
        elif arm == "NORMAL_TOOLS_REFERENCE":
            action = "<strong>도구·버전 미확정 — 실제 비교 보류</strong>"
            note = ("검수자가 일반 도구 이름, 정확한 버전, 허용 입력을 확정하기 "
                    "전에는 사람 대상 3방식 시험으로 인정하지 않습니다.")
        else:
            action = ('<a href="' + escape(link, quote=True) +
                      '">UCIE가 제공하는 근거 안내 보기</a>')
            note = ("UCIE의 고정 사례 근거를 읽습니다. 고객 PC 자동 진단이나 "
                    "실제 사용자 문제 해결을 뜻하지 않습니다.")
        steps.append(
            '<li><strong>' + str(i) + '차: ' + escape(LABELS[arm]) +
            '</strong><p>' + escape(note) + '</p><p>' + action + '</p></li>'
        )
    previous = (
        '<a href="' + escape(_href(case_id, block - 1), quote=True) +
        '">이전 비교 순서</a> · ' if block > 1 else ""
    )
    following = (
        ' · <a href="' + escape(_href(case_id, block + 1), quote=True) +
        '">다음 비교 순서</a>' if block < 12 else ""
    )
    title = TITLES[case_id]
    return _shell(
        '<a class="back" href="' + ROUTE + '">다른 사례 고르기</a>'
        '<section class="panel"><h1>' + escape(title) + '</h1>'
        '<p><strong>평가 과제:</strong> ' + escape(TASK_PROMPTS[case_id]) + '</p>'
        '<p>다음 중 어떤 확인이 가장 안전한 첫 행동인지 생각해 보세요. '
        '이 화면은 답을 전송하거나 저장하지 않습니다.</p>'
        '<ol>' + "".join('<li>' + escape(item) + '</li>'
                         for item in CHOICE_LABELS[case_id]) + '</ol>'
        '<p><strong>익명 비교 블록 ' + str(block) +
        '/12:</strong> 순서는 미리 결정돼 있습니다. 실제 사람 관측 0건.</p>'
        '<p>' + previous + '현재 ' + str(block) + '/12' + following + '</p>'
        '<h2>3가지 방식 비교 순서</h2>'
        '<ol>' + "".join(steps) + '</ol>'
        '<p><strong>중요:</strong> 이는 절차·화면 검수입니다. '
        '일반 도구 버전 미확정, 실제 참가자 시험·성능 결과·권리 승인 모두 보류입니다.</p>'
        '<details><summary>근거 ID와 버전 확인</summary>'
        '<p>사례 ID: <code>' + escape(case_id) + '</code></p>'
        '<p>기술 확인 기록: <code>' + escape(task["capsule_id"]) + '</code></p>'
        '<p>공식 자료 버전: <code>' + escape(task["source_tag"]) + '</code></p>'
        '<p>공식 자료 SHA-256: <code>' +
        escape(task["source_document_sha256"]) + '</code></p>'
        '<p>실제 고객 환경·독립 QA·배포 사용권 확인: 미완료</p></details>'
        '<h2>소유자 검수 질문</h2>'
        '<ol><li>세 방식과 지금 할 일이 명확한가요?</li>'
        '<li>근거/적용 버전/미확인 사실이 쉽게 보이나요?</li>'
        '<li>UCIE 안내 화면으로 이동했다가 돌아올 수 있나요?</li>'
        '<li>불필요하거나 어려운 설명은 어디에 있나요?</li></ol>'
        '<p>의견은 이 대화에 사례와 블록 번호만 적어주시면 됩니다. '
        '시험 결과나 실제 사람 수치를 만들어 입력하지 마세요.</p>'
        '</section>'
    )


def route_b5_owner_review(method: str, target: str) -> tuple[int, str]:
    """Pure fixed GET router; no scoring, no submissions and no network."""
    if method != "GET":
        return 405, ""
    if type(target) is not str or len(target) > 220:
        return 400, ""
    url = urlsplit(target)
    if url.scheme or url.netloc or url.fragment:
        return 400, ""
    if url.path == TRUTH_ROUTE:
        return route_truth_request("GET", target, receipts=None)
    if url.path != ROUTE:
        return 404, ""
    plan = _plan()
    if not url.query:
        return 200, _start(plan)
    try:
        values = parse_qs(url.query, strict_parsing=True,
                          keep_blank_values=True, max_num_fields=2)
    except (UnicodeError, ValueError):
        return 400, ""
    if set(values) != {"case", "block"}:
        return 400, ""
    if any(len(v) != 1 for v in values.values()):
        return 400, ""
    case_id, block_str = values["case"][0], values["block"][0]
    if (case_id not in OPTIONS
            or block_str not in {str(n) for n in range(1, 13)}):
        return 400, ""
    return 200, _case(plan, case_id, int(block_str))


class OwnerReviewHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._respond("GET")

    def do_POST(self):
        self._respond("POST")

    def _respond(self, method: str):
        expected = HOST + ":" + str(self.server.server_port)
        if self.headers.get_all("Host", []) != [expected]:
            status, page = 403, ""
        else:
            try:
                status, page = route_b5_owner_review(method, self.path)
            except (B5OwnerReviewError, ValueError, KeyError, TypeError):
                status, page = 500, ""
        data = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; "
                         "base-uri 'none'; form-action 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def log_message(self, *_args):
        return  # Never log incoming URL, case selection or visitor data.


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UCIE B5 owner visual QA")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args(argv)
    if (type(args.port) is not int or args.port != 0
            and not 1024 <= args.port <= 65535):
        raise ValueError("PORT_OUT_OF_RANGE")
    require_local_work("VIRTUAL_LIBRARY")
    _plan()  # Fail before binding the socket if pinned evidence has drifted.
    with ThreadingHTTPServer((HOST, args.port), OwnerReviewHandler) as server:
        uri = "http://" + HOST + ":" + str(server.server_port) + ROUTE
        print("UCIE_B5_OWNER_REVIEW_READY " + uri, flush=True)
        if args.open_browser:
            import webbrowser
            webbrowser.open(uri, new=2)
        server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
