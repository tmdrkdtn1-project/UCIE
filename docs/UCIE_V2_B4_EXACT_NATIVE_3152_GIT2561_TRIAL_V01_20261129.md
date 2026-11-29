# UCIE V2 B4 — 실제 CPython 3.15.2 · Git 2.56.1 일회용 네이티브 검증 V01

- PROJECT: UCIE ONLY
- WORKROOM: UCIE통합개발방
- Parent: PR #408 source `0c061353e83461119469d113c4944e17a59afa66` (Draft/unmerged)
- Scope: approved public Python/Git documents + UCIE-authored isolated runtime experiments
- Status at creation: **CODE REVIEW CANDIDATE / NATIVE CI PENDING / NO CUSTOMER RELEASE**

## 1. 변경 이유

PR #408에서 공식 저장소가 제공한 Python `v3.15.2`, Git `v2.56.1` 문서 전체 파일의 SHA-256과 Git blob SHA-1을 수신 바이트 기준으로 대조했다. 하지만 그때의 Windows/Ubuntu Python 3.13/3.15 일반 CI는 실제 Git/CPython의 **정확한 2.56.1 / 3.15.2 패치 버전 조합**을 보장하지 않는다. 이번 단계는 그 틈을 별도의 opt-in 일회용 실행 시험으로 좁힌다. 원본 문서 검증, 실제 설치된 바이너리의 버전 확인, 실제 해당 바이너리의 일회용 동작 시험, 보안/권리/출시 승인을 서로 구분한다.

## 2. 공식 공개 러너 이미지 확인

승인된 공개 저장소 `actions/runner-images`의 `images/ubuntu/Ubuntu2404-Readme.md` (조회 blob SHA `695c232c4d7884d69b6d0c48fc56fffbba7d499a`)는 이미지 버전 `20261122.23.1`에서 **Git 2.56.1**을 표시한다. `images/windows/Windows2025-Readme.md`는 Git `2.56.1.windows.1`을 표시하므로 정확히 같은 버전 표기라고 단정하지 않는다. 따라서 별도 공식 Git 소스 빌드·임의 바이너리 다운로드 없이 `ubuntu-24.04`에서 하나의 명시적 네이티브 시험을 설계했다.

GitHub Actions의 실제 실행 환경은 언제든 변경될 수 있으므로 이미지 안내를 PASS로 대체하지 않는다. 코드에서 `sys.version_info[:3] == (3,15,2)`, CPython/final/Linux, 그리고 설치된 `git --version`의 출력이 정확히 `git version 2.56.1`인지 검증한다. 틀리면 **HOLD·작업 실패**, 부분 테스트 성공을 위조하지 않는다.

## 3. 실제 네이티브 시험의 경계

- 새 모듈: `src/ucie_miner/b4_exact_native_version_trial_v01.py`
- 기본 호출은 실행하지 않는 HOLD 미리보기이다. `--run-native`를 명시해야 네이티브 경계 시험을 실행한다.
- Python 3.15.2: 기존 UCIE 직접 작성 `bounded_regular_file_names`의 임시 파일/정렬된 튜플/예산 통제 시험과, 두 스레드의 이벤트로 순서를 강제하는 `os.scandir` 반복자 종료 시험. 서로 다른 스레드가 반복자를 공유할 때 무작위로 어떤 항목을 가져가는지의 빈도는 측정하지 않으며, 새 버전에서 처음 생긴 오류라고 판단하지 않는다.
- Git 2.56.1: 오직 새 임시 폴더에서 `git init` → UCIE 고정 데이터 추가/초기 커밋 → 동일 내용 파일명 변경 후 스테이징 → 별도 미추적 파일 생성 → 실제 `git status --porcelain=v1 -z`를 관측한다. 기존 UCIE 파서가 rename 1건/untracked 1건을 안전하게 분류하는지, 실제 Git rename record의 둘째 경로 필드를 잘랐을 때 즉시 거부하는지 확인한다. 경로와 원문 상태 바이트를 결과로 반환하지 않는다.
- 임시 Git의 환경을 한정한다. `GIT_CONFIG_NOSYSTEM`, 임시 `HOME`, 빈 Git template, 빈 hook 경로, 사용자 대화형 인증 차단, `--no-gpg-sign`·`--no-verify`, subprocess 시간 제한, 최대 stdout/stderr 크기, 명령 인수 제한. 네트워크 기능/원격 저장소 접근/사용자 폴더/운영 DB 사용 없음.
- 정상 결과가 나오더라도 `EXACT_NATIVE_FIRST_PARTY_TRIAL_PASS_REVIEW_HOLD`다. CI가 검사한 것은 GitHub 임시 러너의 일회용 동작이며, 공식 바이너리 패키지 공급망의 독립 인증/모든 OS/실사용자 제품 수용성이 아니다.
- Python·Git 합계 6개 프로브. 실패·버전 불일치 때 PASS/승격/SkillBook 수정 금지.

## 4. CI 실행 통제

`.github/workflows/ucie-v2-b4-exact-native-disposable.yml`은 **신규 PR의 `ucie-native-version-trial` 명시적 라벨**만 실행한다. 해당 브랜치/부모 브랜치/Draft 조건을 동시에 확인한다. 러너는 Ubuntu 24.04 한 대, `actions/setup-python@v7`을 통해 Python `3.15.2` 정확 패치 버전 설치, UCIE PR HEAD와 병합 체크아웃의 Git 트리 동일성 확인 후 네이티브 시험을 실행한다. 작업 제한 8분, `permissions: contents: read`, checkout 자격증명 미유지, 아티팩트/고객 데이터 업로드 없음.

기존 `ucie-full-ci`는 Windows/Ubuntu의 Python 3.13/3.15 **회귀·보안·소스 범위** 4환경 확인이며, 새 한 환경의 **정확한 패치 버전 네이티브 실행**과 구분한다. 두 게이트 모두 실제 run과 HEAD 수신증이 있어야 성공으로 보고한다.

## 5. 남은 HOLD

| 항목 | 이번 단계의 한계 |
|---|---|
| 공식 문서 SHA-256/Git blob | PR #408의 실제 수신 파일 대조 근거 사용 |
| CPython 3.15.2/Git 2.56.1 일회용 실행 | CI 종료 전 결과는 UNKNOWN |
| 외부 코드 실행 | UCIE가 만든 임시 레시피만; 공식 문서 텍스트/고객 코드 실행 없음 |
| 설치 바이너리 출처·서명 인증 | 미완료 |
| Git 2.56.1의 모든 기능 및 Windows 전 범위 | 시험하지 않음 |
| 독립 QA/권리/SkillBook 개정·B5/상용 B6 | 미완료/승인 보류 |

기존 V04·운영 Windows PC, 원본 dirty worktree, SQLite, 시간별 수집 예약 작업, C40/Tunnel, 사용자 파일, 타 프로젝트 내용, 자동 학습·배포·서명·원본 대량 복제는 변경하지 않는다. 상용 초보자 화면 문구는 별도 일괄 개선 결정 유지.
