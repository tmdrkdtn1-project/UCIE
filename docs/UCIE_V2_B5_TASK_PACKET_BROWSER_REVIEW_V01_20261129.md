# UCIE V2 B5 — 독립 과제 안내 브라우저 검수 V01 (2026-11-29)

PROJECT=UCIE ONLY | WORKROOM=UCIE 통합개발방 | 독립 개발 브랜치 | REVIEW-ONLY | B5 HUMAN 0 / B6 NO-GO

## 개발한 실제 기능

`src/ucie_miner/b5_task_packet_browser_v01.py`는 기존 `b5_fixed_task_packet_v01.py`의 **동일한** B1 Capsule/공식문서 출처 핀을 소비하여 새 로컬 전용 읽기 전용 페이지 `/v2/b5-task-packet`을 제공한다. 기존 V04, 기존 B5 GET `/v2/b5-review` 또는 V02/V03 채점기는 변경하지 않는다.

- 홈에서 Python `os.scandir`, Git porcelain v1 `-z` 중 하나만 선택한다.
- 사례별 1~12 블록을 이전/다음 링크로 이동한다. 3방식 순서는 사전에 고정되어 있다.
- 단계별 과제와 세 가지 안전 행동을 보여주되, 기본 참여자용 화면에서는 정답 행동 코드를 숨긴다.
- 진행자용은 서버 시작 시 **별도 로컬 옵션 `--facilitator`**을 부여할 때만 나타난다. URL로 역할을 변경할 수 없다. 이는 로그인/비밀보안 인증 장치가 아니므로 실제 참여자에게 해당 로컬 서버를 노출해서는 안 된다.
- 공식 출처 링크는 사용자가 직접 클릭할 때만 외부로 열린다. 서버는 외부 자료를 읽거나 요청하지 않는다.
- 입력 폼, 답변 수집, POST 처리, 로그, 쿠키, 클라이언트 JS, 다운로드, 원본 변경, 고객 데이터 수집, 영구 데이터 저장은 없다.

## UCIE 전용 격리 체크아웃 실행 예시

```powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
py -3.15 -m ucie_miner.b5_task_packet_browser_v01
# 출력을 확인: UCIE_B5_TASK_PACKET_PREVIEW_READY http://127.0.0.1:<자동선택포트>/v2/b5-task-packet
# 진행자 코드를 확인하는 별도의 검수 세션만 필요하면:
py -3.15 -m ucie_miner.b5_task_packet_browser_v01 --facilitator
```

종료는 Ctrl+C. 로컬 TCP loopback만 사용하며 사용자가 직접 접속해야 한다. 별도 Windows 원본 체크아웃 또는 운영 프로세스를 사용하지 않는다.

## 부정 및 경계 시험

`tests/test_b5_task_packet_browser_v01.py`는 24개 사례/블록 GET, 정답 누설 방지, POST 405, 불법 쿼리 400, 미등록 주소 404, 256자 주소 예산, HTML escape, 위조 진행자 쿼리 거부, 증거 drift 시 fail-closed를 검증한다. C1 strict 첫 당사자 소스 상한은 정확히 한 모듈 증가(262→263)만 반영한다.

## 실제 검수 관문

1. 이전 PR #414의 최초 시험에서 발견된 두 사례 선택지 계약 검증 누락은 부모 HEAD `91106a6f7fa077447246235ef065a1e45f8eb96f`에서 수정했다. 그 **새** 소스의 별도 CI 결과를 확인해야 한다.
2. 본 PR의 새 정확한 HEAD 4환경 회귀시험은 별도 확인한다. CI 성공은 Windows 소유자 Edge 브라우저 실검수, 독립 보안, 사용권 승인이 아니다.
3. 일반 도구 제품/버전 미선정, 동의/개인정보 미승인, 실제 초보자/기술 검토자 관측 0건. 상용 B6 출시는 금지한다.

## 절대 보호

원본 `D:\UCIE`, V04 Local, 운영 SQLite/공개 마이너/예약 작업, C40/Tunnel, 고객 코드, 비공개 저장소/개인 정보, 타 프로젝트, source allowlist, 서명/배포/자동승격/학습은 변경하지 않는다. PR은 Draft·미병합이다.
