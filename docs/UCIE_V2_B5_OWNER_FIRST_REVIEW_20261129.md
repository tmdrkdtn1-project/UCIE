# UCIE V2 B5 — 소유자 첫 화면 검수 안내 (2026-11-29)

PROJECT=UCIE ONLY | WORKROOM=UCIE통합개발방 | REVIEW_ONLY | HUMAN_RESULTS=0

기준: PR #401의 소스 HEAD 77e3f512544265e178d0868fe74a3c91d21f0a40. 이 B5 검수 화면은 별도 Draft이며 PR #401, main, 운영 V04에 병합하지 않습니다.

## 이번에 확인 가능한 실제 기능

- 브라우저의 http://127.0.0.1:<자동포트>/v2/b5-review 에서 Python 3.15 scandir / Git porcelain 두 고정 사례를 고릅니다.
- 쉬운 한국어 질문과 세 개의 고정 안전 행동 선택지를 읽습니다. 입력·전송·채점하는 폼은 없습니다.
- 익명 블록 1~12의 미리 확정된 공식 문서 / 일반 도구 / UCIE 안내 순서를 살핍니다. 기존 V02 b5_arm_order를 그대로 사용합니다.
- UCIE 안내 링크는 동일한 독립 로컬 서버의 기존 B2 /v2/truth 근거 화면으로 이어집니다. 공식 문서 링크는 사용자가 직접 클릭할 때만 외부를 엽니다.
- 출처 SHA, 버전, Capsule ID 및 미확인 권리·독립 QA를 접어서 확인합니다.

일반 도구 기준은 아직 고정되지 않았습니다. 실제 비교를 하려면 도구명·정확한 버전·동일한 공개 예제·허용 입력·동의 절차가 별도로 확정돼야 합니다. 확정 전에는 B5 사람 대상 3방식 시험을 완료했다고 간주하지 않습니다.

## Windows 독립 검수 실행 예시 — 소유자 직접 실행 전용

원본 D:\UCIE, 운영 SQLite, Windows 예약 작업, C40/Tunnel 및 기존 V04를 변경하지 않습니다. 아래 PowerShell은 D: 드라이브에 신규 전용 복제본만 만듭니다. 동일 이름의 폴더가 있으면 자동 덮어쓰기 없이 중단합니다. 별도의 ZIP 다운로드는 필요 없습니다.

    $ErrorActionPreference = 'Stop'
    $qa = 'D:\UCIE_B5_OWNER_QA_20261129'
    $branch = 'feature/ucie-v2-b5-owner-qa-preview-20261129'
    if (Test-Path -LiteralPath $qa) {
      throw 'SAFE_STOP: isolated QA directory already exists'
    }
    git clone --depth 1 --single-branch --no-tags --branch $branch https://github.com/tmdrkdtn1-project/UCIE.git $qa
    if ($LASTEXITCODE -ne 0) { throw 'SAFE_STOP: Git failed' }
    git -C $qa rev-parse HEAD
    if ($LASTEXITCODE -ne 0) { throw 'SAFE_STOP: Git HEAD not readable' }
    $env:PYTHONPATH = Join-Path $qa 'src'
    py -3.15 -m ucie_miner.b5_owner_review_preview_v01 --open-browser

검수 전에 출력된 Git SHA를 이 PR의 최종 검증 SHA와 비교합니다. 다르면 동일 버전 PASS를 주장하지 않습니다. 자동으로 열린 Edge 화면 또는 터미널에 표시된 UCIE_B5_OWNER_REVIEW_READY 주소를 이용합니다. 종료는 Ctrl+C입니다. 새 서비스나 예약 작업은 등록하지 않습니다.

## 실제 소유자 검수 항목

1. 첫 화면에서 Python/Git 둘 중 무엇을 골라야 할지 바로 이해되는가?
2. 세 행동 선택지에 어려운 표현이나 위험한 오해가 있는가?
3. 공식 문서/일반 도구 미정/UCIE 사이의 비교 절차가 분명한가?
4. 출처·버전·UCIE 자체 시험·미확인 권리 정보가 기존 B2 화면과 일치하는가?
5. Edge 폭 320/390/768/1024/1440, 200% 확대, Tab/Shift+Tab/Enter, 긴 SHA 줄바꿈이 읽히는가?
6. 이전/다음 블록, 브라우저 뒤로 가기, 공식 문서 오프라인 실패, 잘못된 주소가 안전한가?

검수 의견: 사례(Python/Git) | 블록 번호 | 화면 폭/줌 | 이상 문구 또는 동작 | 원하는 개선. 개인 정보와 고객 비공개 코드는 보내지 않습니다.

## 완료와 미완료의 구분

- 새 PR 소스 및 CI: 실제 영수증을 확인하기 전 PENDING
- 소유자 실제 Edge·키보드/반응형: PENDING
- 실제 초보자·기술 검토자 사용성: 관측 0건
- 일반 도구 버전, 실제 참여자 동의/개인정보 검토: HOLD
- 독립 QA, 라이선스/권리, B6 고객 배포: HOLD/NO-GO

이 UI는 사람 대상 실험 데이터 수집기가 아니라 미리보기입니다. B5 V02/V03 점수 계산기는 별도이며 관측이 없는 경우 실제 성과를 만들어 내지 않습니다.
