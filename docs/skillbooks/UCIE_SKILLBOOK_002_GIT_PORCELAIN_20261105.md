# UCIE SkillBook 002 — Git porcelain v1 -z 변경 개수 요약

PROJECT=UCIE ONLY. ID=`UCIE-SKILLBOOK-GIT-PORCELAIN-002`.
VERSION=0.1.0-draft. STATUS=FIRST_PARTY_DRAFT_NOT_APPROVED.
독립 QA·보안 검토·재배포 권리·소유자 승인·서명·배포 모두 미승인.

## 1. 공식 근거와 기술의 출처

기존 승인된 공개 `git/git` 저장소의 **v2.51.0** 태그에서
`Documentation/git-status.adoc`의 *Porcelain Format Version 1*와
`-z` 형식을 고정 근거로 사용한다. 공식 문서에 따르면 Porcelain v1은
스크립트용 기계 판독 형식이고, NUL 종료 레코드에서는 rename/copy
경로 둘의 순서가 바뀌며 각 경로를 NUL로 구분한다.

| 항목 | 식별자 |
| --- | --- |
| 공식 저장소 | https://github.com/git/git |
| 고정 공식 원본 | https://github.com/git/git/blob/v2.51.0/Documentation/git-status.adoc |
| 문서 설명 | https://git-scm.com/docs/git-status |
| 기존 W01 근거 ID | `doc:git/git`, `https://git-scm.com/docs/git` |
| 공식 문서 Git blob SHA-1 | `9a376886a5867a63d173d85162c57027f336f915` |
| 공식 문서 전체 SHA-256 | `1cdd1c7339dfc64093687b6e072d59feee584b8639c0203ece0a1150ce23d325` |
| 사용권 검토 원본 | https://github.com/git/git/blob/v2.51.0/COPYING |
| 공개 COPYING Git blob SHA-1 | `536e55524db72bd2acf175208aef4f3dfc148d42` |

공식 문서는 API·상태 형식의 **기술 근거**이고, 나머지 입력 제한과
요약 알고리즘은 **UCIE 작성물**이다. Git 공개 COPYING에 GPL v2
본문이 있다고 해서 UCIE 기술서적·코드·재배포 권리가 자동 승인되는
것은 아니다. 별도 법적·보안 검토가 완료돼야 한다.

## 2. 실제 재사용 레시피

기존 W01 공급원 레지스트리, W02 `build_library_entry()`, SkillBook
제품 계약, `/catalog`·`/skillbooks` 도서관과 기존 출시 게이트를
**재사용**한다. 새 네트워크 수집기, 새 브라우저 서비스, 새 승인
엔진, 별도 자동 패키저는 추가하지 않는다.

- 파일: `src/ucie_miner/skillbook_git_porcelain_recipe_v01.py`
- 호출: `summarize_porcelain_v1_z(payload: bytes, *, max_entries=64)`
- 입력: 이미 확보한 Git Porcelain v1 -z 형식의 **bytes만**
- 제한: 총 8192 bytes, 상태 엔트리 최대 64개, 경로당 최대 1024 bytes
- 정상 결과: 수정·rename·copy·충돌·미추적·무시된 파일 상태의
  개수와 안전한 고정 스키마만. 원본 경로·파일 내용 반환 없음.
- 실패: NUL 누락, 깨진 XY 상태, rename/copy 원본 경로 누락,
  초과 입력·경로 탈출 형태는 `PorcelainSummaryError`로 차단
- 경로는 처리 직후 버리며 **실제 git 실행이나 저장소 조회는 없음**.
- 유효한 특수 Git 경로도 보수적 정책 때문에 거부할 수 있다.
  따라서 Git 출력 전체를 수용하는 범용 파서나 보안 인증 제품이 아니다.

## 3. 도서관 → 계약 → 명시적 소비자 사용

1. 기존 `/catalog`에서 `git` 또는 `porcelain`을 검색한다.
2. 새 SkillBook의 공식 출처 태그·SHA 및 미승인 상태를 확인한다.
3. `/skillbooks/UCIE-SKILLBOOK-GIT-PORCELAIN-002.json`에서
   기계 판독 계약을 확인한다.
4. 브라우저는 어떤 외부 코드를 실행하지 않는다. 사용자는
   아래 **UCIE 작성 메모리 데이터** 시험을 명시적으로 실행한다.

```powershell
Set-Location 'D:\UCIE'
$env:PYTHONPATH = 'D:\UCIE\src'

# 미리보기만, 레시피를 실행하지 않음
& 'D:\UCIE\.venv\Scripts\python.exe' -B -m ucie_miner.skillbook_git_porcelain_product_v01

# Git 명령이나 저장소를 열지 않고 4개 합성 항목만 실제 함수로 처리
& 'D:\UCIE\.venv\Scripts\python.exe' -B -m ucie_miner.skillbook_git_porcelain_product_v01 --run-synthetic-demo
```

예상 결과: 수정 1, rename 1, 충돌 1, 미추적 1 (총 4개).
`max_entries=3`는 해당 4개 데이터에서 오류로 거부해야 한다.
원본 파일명·사용자 파일·타 프로젝트 코드가 노출돼서는 안 된다.

## 4. SkillBook 001과의 범용 계약 재사용

| 항목 | 001 Python os.scandir | 002 Git status |
| --- | --- | --- |
| W01 공식 출처 | `doc:python/cpython` | `doc:git/git` |
| W02 공개 출처 후보 모델 | 기존 `build_library_entry` | **동일 함수** |
| 도서관 | `/catalog` 및 `/skillbooks` | **동일 경로** |
| 공식 고정 근거 | CPython v3.15.0 os 문서 | git/git v2.51.0 git-status 문서 |
| 실제 UCIE 레시피 | 제한형 일반 파일명 목록 | 제한형 Git 상태 **개수** 목록 |
| 수동 소비 | UCIE 임시 디렉터리 | UCIE 메모리 내 바이트 |
| 제3자 독립 검증 | 미검증 | 미검증 |
| 외부 패키지 권리·보안·출시 | 미승인 | 미승인 |

공통화가 검증된다면 제품 계약·검색·문서의 **기존 코드 재사용**
으로 충분하며, 두 번째 전용 도서관이나 별도 학습 엔진은 불필요하다.

## 5. 기존 시험 체계에서 재현

```powershell
Set-Location 'D:\UCIE'
$env:PYTHONPATH = 'D:\UCIE\src'
& 'D:\UCIE\.venv\Scripts\python.exe' -B -m unittest discover -s tests -p test_ucie_skillbook_002_git_porcelain_v01.py -v
```

Windows/Ubuntu의 Python 3.13/3.15 호환성은 **정확한 개발 PR
커밋**의 CI 작업으로 검증한다. 또한
`tests/test_ucie_skillbook_002_real_git_v1_integration.py`가 UCIE만의
새 임시 Git 저장소에서 `git init/add/commit/status --porcelain=v1 -z`
를 실행하고, 실제 rename·수정·미추적·무시 항목을 레시피가
해석하는지 확인한다. 소유자 PC Windows Git **2.55.0**에서
실제 4항목 요약과 입력 3개 제한 거부를 확인했다.

이는 특정 임시 환경에서의 **UCIE 자체 실제 Git 호환성 시험**이지
모든 Git 버전/OS의 완전한 호환성 보증이나 제3자 인증이 아니다.
근거 문서 태그 v2.51.0과 시험 바이너리 2.55.0은 서로 다른
식별자이며, 실행된 Git 버전으로 공식 근거의 태그를 바꿔 적지 않는다.
경로 인코딩의 모든 합법적 조합, 실제 외부 저장소 상황,
악성 데이터 위협 모델, GPL/문서 사용권 검토와 외부 재배포
승인은 여전히 미완료다.

## 6. 제품 상태와 제한

`independent_test_verified=false`,
`license_redistribution_approved=false`,
`security_review_approved=false`,
`human_approved=false`, `signed=false`, `published=false`,
`export_allowed=false`.

실제 Git 리포지터리·사용자 디렉터리·타 프로젝트를 탐색하지 않았고,
운영 수집 DB·Windows 예약 작업·공개 수집 허용 출처도 변경하지 않았다.
자동 규칙 승격·영구 학습·외부 배포도 수행하지 않았다.


## 2026-12-08 — 할당 전 상한 검사: 독립 연구 후보 (DEPENDENCY_PIN_HOLD)

- 승인 공개 근거: git/git v2.51.0 [Documentation/git-status.adoc](https://github.com/git/git/blob/v2.51.0/Documentation/git-status.adoc), Git blob 9a376886a5867a63d173d85162c57027f336f915, porcelain v1 -z 필드 규칙. [Python bytes.split/count](https://docs.python.org/3/library/stdtypes.html#bytes.split) 공식 문서의 제한 분할 및 바이트 계수 계약. Python 문서 페이지의 불변 내용 해시는 별도 미확인. 외부 원본 실행/재배포 없음.
- UCIE 원리: NUL 필드 수는 정상 항목당 최대 두 개다. 입력 전체를 목록으로 변환하기 전에 `payload.count(b"\\x00") > 2 * max_entries`이면 거부한다. 이 상한은 필요조건일 뿐 형식/항목 수 검사를 대체하지 않는다. 64개 rename/copy는 128필드를 허용한다.
- 기준 Main 535b5eb1dfe1915c5869f1c6f5696b0373975711, 원본 레시피 Git blob a08e80d70cfa3935460731bb9979439904acd0b9 / SHA256 c74b278641d0b5a8220444c5838450dd9a675a4ec12e57e5cb904eec02ea83ff. 비교한 제한 분할 후보 d65e5563e0769fcdf60029969b8cb184b33f3401; 선택한 사전 검사 후보 42894d28223b56c63ea219d7fab669f640ac7e2a / SHA256 7c62ae6ca169fb9b27d1bcd08528c99556cab4c444ae36eaa87491b3f5b74ce7.
- Python 3.13.5 격리 자체 비교: 결정적 입력/예산 조합 8679개(기준 허용1929/거부6750), 두 후보의 출력/허용 여부 불일치 0. 정상 64개 rename/copy 경계 및 초과/불완전 입력의 독립 기대값 검사 포함. 모든 Git 형식의 독립 정확도 시험은 아님.
- 7회 순서 섞은 측정 중앙값, ns/회 및 tracemalloc 최대 추적 할당 bytes: 8KiB NUL flood 기존 48301.3/75792, 제한 분할 1896.1/10081, 사전 검사 5279.5/928; 다량의 짧은 레코드 기존 140943.7/83372, 제한 분할 3199.9/14303, 사전 검사 5313.0/928. 정상 단일 항목 기존 2516.2/930, 사전 검사 2704.9/930; 정상 64개 혼합 기존117555.5/6040, 사전 검사114332.3/6040; 정상64 rename 기존151246.4/8848, 사전 검사151916.7/8848. 메모리 우선 기준으로 사전 검사 선택; 모든 실제 환경의 속도 향상 보장 아님. 프로세스 전체 RAM 수치 아님.
- 비교 스크립트 SHA256 f25c34e39dfd6f5258abb750c282ba6a42f5c9284fabba28db8fe8d8c058208d, 비교 로그 af2d1e5b380f344764af9ffbc989dfbcef4058118906a4f22d156b8481fe71d4. 세 추가 단위시험 3/3 최종 통과(첫 실행의 시험 자체 오류: 낮은 사용자 지정 한도를 지원하지 않는 capture classifier까지 호출; 테스트에서 기본 한도 조건으로 제한, 제품 코드 수정 없이 바로잡음). 최종 시험 로그 SHA256 f38aa1022e57ec49e16bf2dafaa5aa828dffc3b093b59a4c703a091aa48fc59f.
- 통합 제약: 기존 `skillbook_two_recipe_disposable_v01.py`의 0.1.1-draft 패키지는 기준 레시피 blob을 고정하고 현재 파일을 읽어 검증한다. 선택 후보를 Main에 직접 적용하면 그 소스 핀과 불일치한다. 과거 영수증과 패키지 원본을 보존하고 연구 브랜치에만 후보/시험/기록을 저장한다. 기존 패키지 검증을 우회하거나 이전 SHA를 변경하지 않는다. 이후 기존 개정 경로에서 별도 버전 검토가 필요하다. 현재 통합 CI/독립 QA/운영 적용/배포 권한 모두 미확인·미승인.


### 기존 패키지 개정 경로 연결 (2026-12-08)

- 이전 연구 기록의 DEPENDENCY_PIN_HOLD 해결 후보: 별도의 엔진/로더를 만들지 않고 기존 two-recipe disposable draft의 `0.1.2-draft`로 개정. 개정 소스 커밋 `04b25a9565232c31397b6d6d9780f6195ad80b6c`, 직전 레시피 blob `a08e80d70cfa3935460731bb9979439904acd0b9`, 신규 blob `42894d28223b56c63ea219d7fab669f640ac7e2a`. 빌더/검증기 및 내부 실행기의 동일한 네 개 버전/핀 필드를 일치시킨다. Python 레시피와 저자 원고/원리 조합기 원본 핀은 유지한다.
- 실제 이전 실행기 SHA-1 `93869b0c12d1e90773317d67e728316ce0a1ea6c`, 개정 실행기 `299a2df927186b5d7cfcd09bab41b712de22a263`. Python 3.13.5 격리 자체 시험 5/5, subprocess 16회: 두 원본 레시피/실행기 조합의 정상 실행, 신규 원리 연결, 64 rename/copy 및 입력 초과 거부, 교차 버전/레시피 거부, 권한/개정 핀 변조 거부. 실제 전체 원고 조합기 대신 UCIE 자체 합성 원고 메타데이터를 사용한 실행기 시험이며, 정식 패키지 빌더/사전 검증기 통합시험은 별도 요구. 실행기 시험 스크립트 SHA256 `67921baab96725ed69ab8e91e83f3678c15a5de0e6dbd349413eb5d0dbaed5a2`, 로그 `e53a9c59a8d7c6379656b77d1d52ff1c6a1438bd509243fd7bf3456b3257330e`.
- 기존 `0.1.1-draft`의 원본 생성·검증 코드는 병합 전 Main `3d9daa555d888d52c4a12dacd72dd4fbbd53fe1c`에서 보존한다. 새 빌더/검증기는 신규 버전만 처리한다. 이전 버전의 영수증을 신규 버전의 통과 증거로 변경하지 않으며 이전 ZIP과 새로운 ZIP의 바이트 동일성을 주장하지 않는다.
- 신규 패키지 검수는 기존 실제 격리 ZIP 실행 시험에 추가한다. 독립 QA, 운영 채택, 고객 제공 및 패키지 배포 권한은 기존 NO_GO 유지. Windows 격리 개발 경로 preflight HOLD이므로 소유자 작업본을 변경하지 않는다.


### B4 전이 — 검토 이력의 바이너리 줄 경계 예산 (2026-12-08)

- Git의 할당 전 필드 상한 검사 원리를 기존 `skillbook_pinned_source_review_v01.inspect_review_journal`에 전이한다. Python의 [bytes.splitlines 공식 계약](https://docs.python.org/3/library/stdtypes.html#bytes.splitlines)을 근거로 LF로 끝나는 바이너리 데이터의 줄 수를 LF + CR - CRLF로 계산한다. CRLF의 중복 계수를 피하고 단독 CR도 포함한다. 공식 문서 페이지의 불변 내용 해시는 미확인이다. 줄 수 필요조건을 검사한 뒤 기존 JSON/이벤트/해시 체인 검증을 유지하고 분할 목록을 한 번만 만든다.
- 부모 연구 커밋 `896da63c2b2be03368c1c62e6444a69c6fb44cbb`. 정확한 기준 전체 모듈 Git blob `2e036452d8117c660230d1b1a039ff1691b081d9` / SHA256 `ecac1e0b4499959557e95c12774989813e7c6eef07faefe8affa5a3546e5eb22`; 후보 `7dd3a038ed52c230b571fb6be6980cd80fd4e38c` / SHA256 `e5ceb2f31e60b09f557c65aa5623271dde41f6248608f8f43e89a102d7f8b58b`.
- 이전 정확 함수 비교 증거를 재사용한다: 5461개 줄 계수 및 87380개 입력/한도 판정 일치; 24개 정상/22개 비정상 합성 해시 체인 기대값 일치. 128000-byte LF 반복 입력의 tracemalloc 추적 최대 할당 1140596 -> 804 bytes, 7회 중앙값 707153.2 -> 75076.7 ns. CR/CRLF 반복 입력도 감소했으나 정상 128 CRLF는 1092415.3 -> 1126593.0 ns로 소폭 느려졌다. 비교 로그 SHA256 `5ec8655cb91540553aa7c8c5437ef818160aa993a26f55ae4f4e1752f494313f`. 메모리 폭증 방지이지 모든 환경의 속도 향상이나 프로세스 전체 RAM 감소 보장이 아니다.
- 이번 격리 Python 3.13.5 검수는 정확한 두 전체 모듈을 실행한다. 변경되지 않은 두 책 생성기의 반환 메타데이터만 UCIE 합성 fixture로 대체하고 실제 출처 핀 검사, 이벤트 검증, 체인, 순서, 중복, 원자적 임시 파일 기록/읽기, 손상 보존, 잠금 및 권한 검사 수행. 8/8 PASS, 별도 기존 회귀시험에 추가할 저장 경로 반례 1/1 PASS. 시험 코드 SHA256 `e5f84224b9433d02ae2ad88bce31020faaca309d19d028c289e0a49221597273`, 로그 `ff0c4e8d8341290289affea2d61e775ea52e2815e286e8cb7230099a3be7ed4d`, 추가 시험 로그 `7764825acddbe52be39be4197573c4131958d23f3d4b5fc11c7cb5c0a3e8199e`. 원본 소스 회수의 줄바꿈 위치 오류를 해시 검사로 실행 전에 차단, 정정 후 시험했다. 실제 책 생성기를 포함한 전체 저장소 CI/Windows 운영 이력 검증은 아직 미실행. 별도 성능 재시험 없음.
- 과거 C1 A/B와 PR305의 기록은 명시된 이전 Git 커밋에 묶인 역사적 재현용이다. 해당 원본 및 manifest 핀은 변경하지 않는다. 현행 파일의 변경을 역사적 핀에 합격했다고 해석하지 않는다. 기존 모듈과 회귀시험만 수정, 소유자 운영 파일/DB/예약 작업/권리/배포/자동 승격 변경 없음.
