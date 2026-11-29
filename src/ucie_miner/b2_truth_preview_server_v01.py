"""UCIE V2 isolated B2 evidence-truth browser preview (GET-only, loopback).

This does not register routes on frozen owner V04. It never executes a trial
from HTTP, imports customer files or reads/changes any operating service.
"""
from __future__ import annotations

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .b1_b4_skillbook_capsule_link_v01 import build_pinned_b1_capsules
from .b4_skillbook_draft_v01 import build_b4_skillbook
from .b2_receipt_truth_view_v01 import render_b2_receipt_truth_view
from .b1_b2_b3_truth_journey_v01 import build_truth_journey
from .b3_documented_scandir_315_delta_v01 import evaluate_documented_scandir_delta
from .b3_first_party_callsite_audit_v01 import audit_trusted_scandir_recipe
from .b4_python315_revision_addendum_v01 import build_python315_revision_addendum
from .v2_b1_b4_explorer_v01 import STYLES
from .local_v1_priority_v01 import require_local_work

SCHEMA = "UCIE_V2_ISOLATED_B2_RECEIPT_PREVIEW_V01"
ROUTE = "/v2/truth"
HOST = "127.0.0.1"

# Scoped preview-only accessibility adjustments; no frozen V04 CSS changes.
PREVIEW_STYLES = """
.skip-link{position:absolute;left:12px;top:-100px;padding:12px;
background:#73d6d0;color:#10212b;z-index:20}
.skip-link:focus{top:12px}
summary:focus-visible,.back:focus-visible{outline:3px solid #d5ff62;outline-offset:4px}
main{max-width:760px}main p,main li,main dd{overflow-wrap:anywhere}
main a{display:inline-block;max-width:100%;overflow-wrap:anywhere}
main ol{padding-inline-start:1.75rem;margin:1rem 0}
main ol li{padding:.25rem 0;line-height:1.55}
main ol li>a{display:block;width:100%;max-width:100%;
min-width:0;overflow-wrap:break-word;word-break:keep-all;
padding:.5rem 0;min-height:44px}
main ol li::marker{color:#dbe9f6;font-variant-numeric:tabular-nums}
main section{min-width:0}main details{max-width:100%}
.preview-steps{color:#c6d5e5;padding:0 0 0 1.5rem;margin:16px 0 20px}
.preview-steps li{padding:5px 0}
.case-choices{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;
margin:18px 0 0;padding:0;list-style:none;counter-reset:ucie-case}
.case-choices li{counter-increment:ucie-case;padding:0;min-width:0;position:relative}
.case-choices li>a{position:relative;box-sizing:border-box;display:block;
min-height:60px;padding:16px 15px 16px 48px;border:1px solid #53687e;
border-radius:12px;text-decoration:none;color:#b1e5ff;
font-weight:650;line-height:1.55;word-break:keep-all;overflow-wrap:anywhere}
.case-choices li>a::before{content:counter(ucie-case);
position:absolute;top:15px;left:15px;color:#dbe9f6;font-weight:750}
.case-choices li>a:hover{background:#23384b;border-color:#73d6d0}
.case-choices li>a:focus-visible{outline:3px solid #d5ff62;outline-offset:3px}
.preview-boundary{font-size:13px;margin:22px 0 0}
@media(max-width:390px){main{margin:18px auto 36px;padding:0 12px}
.panel{padding:16px}header{padding:16px 12px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important}}
"""


def _shell(content: str) -> str:
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="referrer" content="no-referrer">'
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; style-src \'unsafe-inline\'; '
        'base-uri \'none\'; form-action \'none\'">'
        '<title>기술 확인 안내 · UCIE</title><style>' + STYLES + PREVIEW_STYLES + '</style>'
        '</head><body><a class="skip-link" href="#main">본문으로 건너뛰기</a>'
        '<header><strong>UCIE · 기술 확인 안내</strong></header>'
        '<main id="main">' + content + '</main>'
        '<footer>실제 사용 환경의 호환성·권리·독립 QA 미확인 · 독립 미리보기</footer>'
        '</body></html>'
    )


def route_truth_request(method: str, target: str, *,
                        receipts: dict | None = None) -> tuple[int, str]:
    """Exact GET selectors; show only already precomputed opt-in receipts."""
    if method != "GET":
        return 405, ""
    if type(target) is not str or len(target) > 220:
        return 400, ""
    url = urlsplit(target)
    if (url.path != ROUTE or url.fragment or
            (url.netloc or url.scheme)):
        return 404, ""
    caps = build_pinned_b1_capsules()
    known = {c["case_id"]: c for c in caps}
    if not url.query:
        links = "".join(
            '<li><a href="' + ROUTE + '?' +
            escape(urlencode({"case": c["case_id"]}), quote=True) + '">' +
            ("Python" if c["source_id"] == "doc:python/cpython" else "Git") +
            ' · 공식 문서 범위 살펴보기</a></li>'
            for c in caps
        )
        return 200, _shell(
            '<section class="panel" aria-labelledby="preview-title">'
            '<h1 id="preview-title">어떤 기술 설명을 살펴볼까요?</h1>'
            '<p>준비된 두 사례만 살펴봅니다. 이 화면은 고객 코드를 받지 않습니다.</p>'
            '<h2>이 화면에서 할 수 있는 일</h2>'
            '<ol class="preview-steps"><li>아래 기술 사례를 하나 고릅니다.</li>'
            '<li>근거와 UCIE 자체 예제의 확인 범위를 읽습니다.</li>'
            '<li>지금 확인할 일과 아직 모르는 내용을 구분합니다.</li></ol>'
            '<h2>살펴볼 수 있는 기술</h2>'
            '<ol class="case-choices" aria-label="기술 사례 선택">' + links + '</ol>'
            '<p class="preview-boundary">고객 환경을 자동으로 점검하거나 '
            '코드를 수정하지 않습니다. 사용권·독립 품질 검증은 미확인입니다.</p>'
            '</section>')
    try:
        parsed = parse_qs(url.query, strict_parsing=True,
                          keep_blank_values=True, max_num_fields=2)
    except (UnicodeError, ValueError):
        return 400, ""
    if set(parsed) not in ({"case"}, {"case", "review"}):
        return 400, ""
    if len(parsed["case"]) != 1:
        return 400, ""
    chosen = parsed["case"][0]
    if chosen not in known:
        return 400, ""
    hypothetical = "review" in parsed
    if hypothetical and parsed["review"] != ["declared-mismatch"]:
        return 400, ""
    capsule = known[chosen]
    # The review-only revision is a fixed UCIE fictional declaration, NOT
    # an external fetch, customer environment observation or upstream update.
    source_tag = "UCIE_DEMO_NOT_OBSERVED" if hypothetical else capsule["source_tag"]
    # A receipt made for the pinned source MUST NOT certify a hypothetical tag.
    receipt = None if hypothetical or receipts is None else receipts.get(chosen)
    html = render_b2_receipt_truth_view(
        chosen, source_tag=source_tag, receipt=receipt)
    journey = build_truth_journey(chosen, source_tag)
    if (journey["capsule_id"] != capsule["capsule_id"]
            or journey["source_document_sha256"] != capsule["source_document_sha256"]
            or journey["source_tag"] != capsule["source_tag"]
            or journey["source_revision_decision"] != (
                "SOURCE_REVISION_MISMATCH_HOLD" if hypothetical else "UNKNOWN_NO_PROOF")
            or journey["b3_retest_proposal_count"] != (1 if hypothetical else 0)
            or journey["b3_retest_executed"] is not False
            or journey["b3_revision_authenticated"] is not False):
        raise ValueError("B1_B2_B3_PINNED_IDENTITY_DRIFT")
    # B4 book is source-linked, but its OWN direct capsule linkage is still
    # unavailable. Do not convert a preview join into a released book claim.
    book = build_b4_skillbook()
    source_parent = [row for row in book["source_provenance"]
                     if row["source_id"] == capsule["source_id"]]
    if (book["content_sha256"] != journey["skillbook_sha256"]
            or book["skillbook_id"] != journey["skillbook_id"]
            or len(source_parent) != 1
            or source_parent[0]["sha256"] != capsule["source_document_sha256"]
            or source_parent[0]["tag"] != capsule["source_tag"]
            or book["capsule_link_status"] != "NOT_AVAILABLE_DO_NOT_INVENT"
            or book["capsule_ids"] != []
            or book["rights_approved"] is not False
            or book["export_allowed"] is not False
            or book["released"] is not False
            or not book["human_chapters"]
            or book["human_chapters"][0]["claim_kind"] !=
               "UCIE_ORIGINAL_DERIVED_HYPOTHESIS"):
        raise ValueError("B4_BOOK_SOURCE_OR_DIRECT_CAPSULE_STATUS_DRIFT")
    b4 = (
        '<section class="panel" aria-labelledby="skillbook-b4">'
        '<h2 id="skillbook-b4">이 기술을 재사용할 때의 원리</h2>'
        '<p>' + escape(book["human_chapters"][0]["text"], quote=True) + '</p>'
        '<p>이 설명은 UCIE가 공식 자료를 바탕으로 정리한 검토 가설이며, '
        '공식 문서가 입증한 범용 원칙이 아닙니다.</p>'
        '<details><summary>SkillBook 근거와 미완료 상태 보기</summary>'
        '<p>SkillBook: <code>' + escape(book["skillbook_id"], quote=True) +
        '</code></p><p>SkillBook SHA-256: <code>' +
        escape(book["content_sha256"], quote=True) + '</code></p>'
        '<p>연결된 기준 Capsule: <code>' +
        escape(journey["capsule_id"], quote=True) + '</code></p>'
        '<p>출처 버전과 해시를 대조했지만 SkillBook 원본의 직접 Capsule '
        '결속은 아직 미완료입니다. 독립 품질 검증·사용권·배포 승인도 없습니다.</p>'
        '</details></section>'
    )
    title = ("Python · 제한된 폴더 탐색"
             if capsule["source_id"] == "doc:python/cpython"
             else "Git · 상태 정보 최소 공개")
    demonstration = (
        '<p class="preview-boundary"><strong>가상 버전 차이 시험:</strong> '
        'UCIE가 만들어 넣은 버전 이름이며 실제 공식 업데이트가 아닙니다. '
        '이 사례 하나만 재검토 제안으로 표시합니다.</p>'
        if hypothetical else
        '<p><a href="' + ROUTE + '?' + escape(urlencode({
            "case": chosen, "review": "declared-mismatch"}), quote=True) +
        '">버전이 달라졌다고 가정한 재확인 사례 보기</a></p>'
    )
    b3 = (
        '<section class="panel" aria-labelledby="revision-status">'
        '<h2 id="revision-status">이 설명은 업데이트 후에도 맞을까요?</h2>'
        '<p>지금은 저장된 공식 문서 버전과 같은지 내부 기록만 확인했습니다. '
        '공식 사이트에서 최신 변경이 있는지 다시 조사한 결과는 아닙니다.</p>'
        '<p>공식 자료의 변경 확인: <strong>아직 확인하지 않았습니다.</strong></p>'
        '<p>재검토 제안: <strong>' +
        ("이 사례 1건, 실행 보류" if hypothetical else "0건, 변경 관측 없음") +
        '</strong></p>' + demonstration +
        '<p>관련 예제 재시험: <strong>실행하지 않았습니다.</strong></p>'
        '<p>근거가 바뀌었다면 출처와 버전을 확인한 뒤 '
        '영향을 받은 예제만 다시 점검할 것을 제안합니다.</p>'
        '<details><summary>근거 및 개정 연결 보기</summary>'
        '<p>고정된 출처 버전: ' + escape(journey["source_tag"], quote=True) + '</p>'
        '<p>출처 SHA-256: ' + escape(journey["source_document_sha256"], quote=True) + '</p>'
        '<p>변경 재확인 제안 SHA-256: ' + escape(journey["b3_proposal_sha256"], quote=True) + '</p>'
        '<p>출처 갱신 인증: 미확인 · 재검토 제안 건수: ' +
        ("1건 (가상 버전 차이)" if hypothetical else "0건 (기준 버전 대조)") +
        '</p>'
        '</details></section>'
    )
    official_delta = ""
    if capsule["source_id"] == "doc:python/cpython":
        delta = evaluate_documented_scandir_delta(
            chosen, proposed_runtime="3.15", uses_negative_one=None)
        if (delta["capsule_id"] != capsule["capsule_id"]
                or delta["capsule_sha256"] != capsule["content_sha256"]
                or delta["recommendation"] != "CHECK_CALLSITE_FIRST_NO_EXECUTION"
                or delta["retest_candidate"] is not False
                or delta["customer_runtime_version_verified"] is not False):
            raise ValueError("B3_REAL_DOC_CAPSULE_DRIFT")
        audit = audit_trusted_scandir_recipe()
        if (audit["capsule_id"] != capsule["capsule_id"]
                or audit["actual_runtime_compatibility"] != "NOT_VERIFIED"
                or audit["other_callers_and_customer_code"] != "NOT_INSPECTED"):
            raise ValueError("B3_FIRST_PARTY_CALLSITE_AUDIT_DRIFT")
        addendum = build_python315_revision_addendum()
        if (addendum["capsule_id"] != capsule["capsule_id"]
                or addendum["static_audit_receipt_sha256"] != audit["receipt_sha256"]
                or addendum["owner_approved"] is not False
                or addendum["export_allowed"] is not False):
            raise ValueError("B4_REVISION_ADDENDUM_PROOF_DRIFT")
        local_code_note = (
            'UCIE 자체 예제의 <code>os.scandir(directory)</code> 호출은 '
            '지정된 디렉터리 변수를 사용하는 것으로 정적 코드 검토에서 확인했습니다. '
            '따라서 이 코드의 직접 호출 지점에서는 <code>-1</code> 문제 징후를 '
            '발견하지 않았습니다. 다른 호출부와 사용자 코드는 검사하지 않았습니다.'
            if audit["explicit_directory_argument"] else
            'UCIE 자체 예제의 호출 형태를 확정하지 못해 적용 여부를 보류합니다.'
        )
        official_delta = (
            '<section class="panel" aria-labelledby="documented-python-change">'
            '<h2 id="documented-python-change">Python 3.15에서 달라진 점</h2>'
            '<p>Python 3.15의 Unix 파일 기술자 경로에서는 '
            '<code>os.scandir(-1)</code>이 <code>OSError(errno.EBADF)</code>로 '
            '실패합니다. Windows에서는 정수형 경로 인자가 지원되지 않아 '
            '<code>TypeError</code>가 발생했습니다(각 환경의 CI 관측).</p>'
            '<p>' + local_code_note + '</p>'
            '<p>실제 사용자 프로그램에 <code>os.scandir(-1)</code> 호출이 '
            '있는지는 확인하지 않았으며, 그런 호출에 대해서만 점검과 재시험을 '
            '제안합니다.</p>'
            '<p>Git 사례는 이 Python 변경의 재시험 대상이 아닙니다. '
            '현재 사용자 PC의 실행 버전도 조사하지 않았습니다.</p>'
            '<details><summary>공식 문서 비교 보기</summary>'
            '<p>Python 3.14: <a href="' + escape(
                delta["older_official_document"], quote=True) +
            '">공식 API 참고</a></p>'
            '<p>Python 3.15: <a href="' + escape(
                delta["newer_official_document"], quote=True) +
            '">공식 API 참고</a></p>'
            '<p>문서 SHA·실행 환경 호환성·독립 품질 검증·배포 권한: '
            '검증 또는 승인되지 않았습니다.</p></details>'
            '<details><summary>UCIE가 정리한 재사용 안내 보기</summary>'
            '<p>' + escape(addendum["human_explanation"], quote=True) + '</p>'
            '<p>연결 SkillBook: ' + escape(addendum["skillbook_id"], quote=True) + '</p>'
            '<p>검사 기록 SHA-256: ' + escape(
                addendum["static_audit_receipt_sha256"], quote=True) + '</p>'
            '<p>정적 코드 확인만 수행했으며 고객 코드 자동 수정, 독립 검증, '
            '사용권 승인은 완료되지 않았습니다.</p></details></section>'
        )
    return 200, _shell(
        '<a class="back" href="' + ROUTE + '">다른 사례 보기</a>'
        '<h1>' + escape(title, quote=True) + '</h1>'
        '<p>준비된 사례의 근거와 시험 범위를 읽는 미리보기입니다. '
        '현재 사용 중인 PC를 진단한 결과가 아닙니다.</p>'
        '<section class="panel">' + html + '</section>' + b3 + b4 + official_delta)


class TruthPreviewHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._respond("GET")

    def do_POST(self):
        self._respond("POST")

    def _respond(self, method: str):
        # Refuse DNS-rebinding / proxy Host aliases and duplicate Host fields.
        # A valid loopback socket address alone is not a trustworthy Host claim.
        hosts = self.headers.get_all("Host", [])
        expected_host = HOST + ":" + str(self.server.server_port)
        if hosts != [expected_host]:
            status, page = 403, ""
        else:
            try:
                status, page = route_truth_request(
                    method, self.path,
                    receipts=getattr(self.server, "ucie_receipts", None))
            except (ValueError, KeyError, TypeError):
                status, page = 500, ""
        data = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def log_message(self, *_args):
        return  # Do not log selector data or private browser access.


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UCIE isolated B2 truth preview")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--open-browser", action="store_true")
    parser.add_argument("--run-synthetic-demo", action="store_true",
                        help="Explicitly run two UCIE-authored synthetic fixtures before starting; no customer code")
    args = parser.parse_args(argv)
    if args.port and not 1024 <= args.port <= 65535:
        raise ValueError("PORT_OUT_OF_RANGE")
    require_local_work("VIRTUAL_LIBRARY")
    receipts = None
    if args.run_synthetic_demo:
        # Execute only at explicit startup, once per approved fixed case.
        # Never run a trial from HTTP GET, POST or a preview render.
        from .b1_first_party_receipt_link_v01 import run_scoped_receipt
        caps = build_pinned_b1_capsules()
        if len(caps) != 2 or len({c["case_id"] for c in caps}) != 2:
            raise ValueError("UNEXPECTED_FIXED_CASES")
        receipts = {
            c["case_id"]: run_scoped_receipt(c["case_id"], c["source_tag"])
            for c in caps
        }
    with ThreadingHTTPServer((HOST, args.port), TruthPreviewHandler) as server:
        server.ucie_receipts = receipts
        url = "http://" + HOST + ":" + str(server.server_port) + ROUTE
        print("UCIE_V2_B2_TRUTH_PREVIEW_READY " + url, flush=True)
        if args.open_browser:
            import webbrowser
            webbrowser.open(url, new=2)
        server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
